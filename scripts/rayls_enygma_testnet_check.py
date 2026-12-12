"""Proof E: Enygma Public testnet pilot, shielded send vs plain ERC-20 transfer, read as an outsider. Read-only.
Public RPC: https://testnet-rpc.rayls.com (chainId 7295799). The explorer's eth-rpc proxy is used only as a fallback
for old receipts that the public RPC no longer serves (recorded per call). Enygma Public is a TESTNET PILOT (test tokens only).
Usage: python3 rayls_enygma_testnet_check.py <out.json>"""
import json, sys, time, os, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from rpc import rpc, topic, enc_addr, enc_uint, call, dec_uint, dec_string
RPC = "https://testnet-rpc.rayls.com"
RPC_FALLBACK = "https://testnet-explorer.rayls.com/api/eth-rpc"
EXP = "https://testnet-explorer.rayls.com/api/v2/"
RELAY = "0x57029f958917c80db8cce0ab02d380fe9778b6c3"     # EnygmaRelay (verified on explorer)
VAULT = "0x9c5ad5e5ea5b5910e7fd1e1cc7b70ce0e4bf06c2"     # SharedVaultProxy -> SharedVault
RLS = "0x07e17e17e17e17e17e17e17e17e17e17e17e17ea"
USDR = "0x0000000000000000000000000000000000000400"
# Ground truth from my own Week 5 run (5 Dec 2026, throwaway testnet wallets, faucet funds only)
A = "0x5bf9a1c18c889ffdbd42a380153a117e1b024039"; B = "0x9e3857a5ebba2a3ff5317c2a78ae47ac61471c02"
SHIELDED_TX = "0xc49dece8f81ca61402784ba0fa3b2e92e413b96f424616c2e311677329f481b8"   # A sends B 1.25 shielded USDr
CONTROL_TX = "0xd1abb004d34de9ca5ff5e46772cc48454c28b3e3ee8511d60cca4eb2d0c87b0e"    # faucet pays B 5 USDr (plain ERC-20)
AMOUNT_WEI = 1250000000000000000
TRANSFER = topic("Transfer(address,address,uint256)")
now = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def gj(u):
    req = urllib.request.Request(u, headers={"user-agent": "Mozilla/5.0", "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r: return json.loads(r.read())
def fetch(method, params):
    r = rpc(RPC, method, params, retries=2)
    if r.get("result") is not None: return r["result"], "public_rpc"
    r2 = rpc(RPC_FALLBACK, method, params, retries=2)
    return r2.get("result"), "explorer_eth_rpc_fallback"
def blob(tx, rc):
    parts = [tx["input"].lower()]
    for l in rc["logs"]: parts += [t.lower() for t in l["topics"]] + [l["data"].lower()]
    return "".join(p.replace("0x", "") for p in parts)
def needles():
    return {"sender_A_address": A[2:], "recipient_B_address": B[2:], "amount_1.25e18_hex32": enc_uint(AMOUNT_WEI), "amount_1.25e18_hex_raw": hex(AMOUNT_WEI)[2:],
            "username_A_hex": "cbrailtest5a".encode().hex(), "username_B_hex": "cbrailtest5b".encode().hex()}
def transfers(rc):
    out = []
    for l in rc["logs"]:
        if l["topics"] and l["topics"][0] == TRANSFER and len(l["topics"]) == 3:
            out.append({"token": l["address"].lower(), "from": "0x" + l["topics"][1][-40:], "to": "0x" + l["topics"][2][-40:], "value_wei": str(int(l["data"], 16))})
    return out
out = {"started_utc": now(), "label": "Enygma Public is a testnet pilot on Rayls Public Chain Testnet (test tokens only)", "rpc": RPC}
out["chainId"] = int(rpc(RPC, "eth_chainId", [])["result"], 16)
head = int(rpc(RPC, "eth_blockNumber", [])["result"], 16); out["head_block"] = head
# 1) ground-truth shielded send: search every byte of calldata + logs for the known sender, recipient, amount, usernames
tx, s1 = fetch("eth_getTransactionByHash", [SHIELDED_TX]); rc, s2 = fetch("eth_getTransactionReceipt", [SHIELDED_TX])
bl = blob(tx, rc); nd = needles()
tr = transfers(rc)
fee_parties = {VAULT, RELAY, tx["from"].lower()}
out["shielded_send"] = {"tx": SHIELDED_TX, "block": int(rc["blockNumber"], 16), "status": int(rc["status"], 16), "served_by": {"tx": s1, "receipt": s2},
    "tx_from": tx["from"].lower(), "tx_from_is_relayer_not_sender": tx["from"].lower() not in (A, B), "tx_to": tx["to"].lower(), "tx_to_is_EnygmaRelay": tx["to"].lower() == RELAY,
    "calldata_bytes": len(tx["input"]) // 2 - 1, "log_count": len(rc["logs"]),
    "needles_found": {k: (v in bl) for k, v in nd.items()},
    "transfer_logs": tr, "transfer_logs_count": len(tr),
    "usdr_transfer_logs": sum(1 for t in tr if t["token"] == USDR), "rls_fee_transfer_logs": sum(1 for t in tr if t["token"] == RLS),
    "transfer_logs_touching_A_or_B": sum(1 for t in tr if A in (t["from"], t["to"]) or B in (t["from"], t["to"]))}
out["shielded_send"]["any_plaintext_leak"] = any(out["shielded_send"]["needles_found"].values())
# 2) control: same method on a plain ERC-20 (USDr) transfer -> must find recipient and amount
ctx, c1 = fetch("eth_getTransactionByHash", [CONTROL_TX]); crc, c2 = fetch("eth_getTransactionReceipt", [CONTROL_TX])
cbl = blob(ctx, crc); ctr = transfers(crc)
usdr = [t for t in ctr if t["token"] == USDR]
out["control_plain_erc20"] = {"tx": CONTROL_TX, "block": int(crc["blockNumber"], 16), "served_by": {"tx": c1, "receipt": c2},
    "recipient_B_found_by_same_search": B[2:] in cbl, "amount_found_by_same_search": enc_uint(5 * 10**18) in cbl,
    "decoded_usdr_transfer": usdr[0] if usdr else None, "decoded_amount_usdr": int(usdr[0]["value_wei"]) / 1e18 if usdr else None}
# 3) live: latest shielded relays to EnygmaRelay (anyone's), classified from their logs via public RPC
items = gj(EXP + f"addresses/{RELAY}/transactions")["items"]
relays = [i for i in items if i.get("method") == "relay" and i.get("status") == "ok"][:10]
names = {topic(s): s.split("(")[0] for s in ["Nullifier(uint256,uint256,uint256)", "Commitment(uint256,uint256)", "EncryptedNote(uint256,uint256,bytes,bytes)",
         "FeePaidOut(uint256,address,address,uint256)", "Transfer(address,address,uint256)"]}
live = []
for i in relays:
    h = i["hash"]; t, sa = fetch("eth_getTransactionByHash", [h]); r, sb = fetch("eth_getTransactionReceipt", [h])
    if not t or not r: continue
    ev = {}
    for l in r["logs"]:
        n = names.get(l["topics"][0], "other:" + l["topics"][0][:10]) if l["topics"] else "anon"; ev[n] = ev.get(n, 0) + 1
    trs = transfers(r)
    non_fee = [x for x in trs if x["token"] != RLS or not ({x["from"], x["to"]} <= {VAULT, RELAY, t["from"].lower(), "0x71af09966cbed4434cca97c40fa38b8083548b95"})]
    kind = "shielded_no_plaintext_transfer" if (ev.get("Nullifier") and ev.get("EncryptedNote") and not non_fee) else "relay_with_public_payout"
    live.append({"tx": h, "block": int(r["blockNumber"], 16), "utc": i["timestamp"], "served_by": sb, "tx_from": t["from"].lower(), "calldata_bytes": len(t["input"]) // 2 - 1,
        "events": ev, "transfer_logs": len(trs), "non_fee_transfer_logs": len(non_fee), "class": kind})
priv = [x for x in live if x["class"] == "shielded_no_plaintext_transfer"]
out["live_relays"] = {"source": EXP + f"addresses/{RELAY}/transactions", "checked": len(live), "private_transfers": len(priv),
    "private_transfers_with_zero_non_fee_transfer_logs": sum(1 for x in priv if x["non_fee_transfer_logs"] == 0),
    "distinct_tx_senders": sorted({x["tx_from"] for x in live}), "newest_utc": live[0]["utc"] if live else None, "items": live}
# 4) live control: a fresh plain USDr Transfer on the same testnet, decoded in plaintext by an outsider
lg = []; lo = head
for k in range(8):
    hi = head - k * 2000; lo = hi - 1999
    r = rpc(RPC, "eth_getLogs", [{"address": USDR, "fromBlock": hex(lo), "toBlock": hex(hi), "topics": [TRANSFER]}], retries=2)
    if r.get("result"): lg = r["result"]; break
fresh = None
if lg:
    l = sorted(lg, key=lambda x: (int(x["blockNumber"], 16), int(x["logIndex"], 16)))[-1]
    blk = rpc(RPC, "eth_getBlockByNumber", [l["blockNumber"], False])["result"]
    frm, to = "0x" + l["topics"][1][-40:], "0x" + l["topics"][2][-40:]
    bal = dec_uint(call(RPC, USDR, "balanceOf(address)", enc_addr(to))["result"])
    fresh = {"tx": l["transactionHash"], "block": int(l["blockNumber"], 16), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(blk["timestamp"], 16))),
             "from": frm, "to": to, "amount_usdr": int(l["data"], 16) / 1e18, "outsider_reads_recipient_balance_usdr": bal / 1e18 if bal is not None else None,
             "decoded_plaintext": True, "served_by": "public_rpc"}
out["live_plain_erc20_control"] = {"scanned_blocks": head - lo + 1, "usdr_transfer_events_in_window": len(lg), "latest": fresh}
out["usdr_meta"] = {"symbol": dec_string(call(RPC, USDR, "symbol()")["result"]), "decimals": dec_uint(call(RPC, USDR, "decimals()")["result"])}
out["public_rpc_serves_old_receipt"] = (s2 == "public_rpc")
out["caveats"] = ["Enygma Public is a testnet pilot with test tokens only, not a production bank deployment.",
    "Dec 6 2026 Ethereum Foundation BN254 advisory: Enygma proofs currently use BN254; Rayls added editor's notes from Dec 7 2026 and says it is moving Enygma proofs off BN254.",
    "Shield and unshield steps DO reveal the depositing or receiving address and amount (see Week 5 observations); only the in-vault shielded send hides them.",
    "This test proves what an outsider reading public RPC/explorer data cannot see; it does not prove the encryption is unbreakable or show an auditor view."]
out["finished_utc"] = now()
json.dump(out, open(sys.argv[1], "w"), indent=2)
s = out["shielded_send"]; c = out["control_plain_erc20"]; L = out["live_relays"]; F = out["live_plain_erc20_control"]["latest"]
print(json.dumps({"chainId": out["chainId"], "head": head, "shielded_leak": s["any_plaintext_leak"], "needles": s["needles_found"], "tx_from_relayer": s["tx_from_is_relayer_not_sender"],
  "calldata": s["calldata_bytes"], "transfers": [s["transfer_logs_count"], s["usdr_transfer_logs"], s["rls_fee_transfer_logs"], s["transfer_logs_touching_A_or_B"]],
  "control": [c["recipient_B_found_by_same_search"], c["amount_found_by_same_search"], c["decoded_amount_usdr"]],
  "live": [L["checked"], L["private_transfers"], L["private_transfers_with_zero_non_fee_transfer_logs"], L["distinct_tx_senders"], L["newest_utc"]],
  "fresh": F, "served": [s["served_by"], c["served_by"]]}, indent=0))
