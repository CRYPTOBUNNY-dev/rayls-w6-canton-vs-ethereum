#!/usr/bin/env python3
"""
Rayls Private Network - Proof I: 5-Ledger Selective Visibility Boundary Test (clean deployment #2)
Stack: OFFICIAL rayls-sovereign-cli, Rayls CLI v2.1.0:
    ./rayls init --full --members 3 --public-chain local --no-blockscout
in a fresh GitHub Codespace (4 vCPU / 16 GB). All latency numbers are LOCAL LOOPBACK, not WAN.

Ledgers: A = Bank A PN (12345,:8545) | B = Bank B PN (12346,:8546) | C = Competitor C PN (12347,:8547)
         PUB = in-stack public chain (7331,:8845) | PNH = Private Network Hub (1337,:3445)
         AUD = Governance/Auditor API (:9100, "chain 999" Auditor role)

Setup done beforehand with the official hardhat tasks in stack-contracts-1 (see setup_pass2.log):
  tokens:erc20:deploy SPYB -> tokens:register -> tokens:approve-pn -> submitTokenToHub -> tokens:approve-last-hub
  (private PN<->PN path) AND submitTokenToPublicChain (public path, pubrelayer deploys mirror on 7331)
  -> tokens:erc20:mint 1,000,000 SPYB to the operator on A.
Leg 1: 3 x teleportAtomic A->B (137421 each) to a fresh Bank B address.
Leg 2: teleportToPublicChain A->7331 (88513) to a fresh public address (same contract call that
       'rayls verify public-chain' makes through the sendTokenToPublicChain task).
Original checks: identical spy routine on every ledger with positive controls, cross-ledger supply conservation,
public-chain sender/relayer attribution, PNH carriage scan, Auditor reconciliation.
"""
import json, time, subprocess, argparse, statistics, urllib.request, hashlib, datetime
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from eth_account import Account

ap = argparse.ArgumentParser()
ap.add_argument("--token-a", required=True)
ap.add_argument("--resource-id", required=True)
ap.add_argument("--public-token", required=True)
ap.add_argument("--endpoint", default="0x4A679253410272dd5232B3Ff7cF5dbB88f295319")
ap.add_argument("--minted", type=int, default=1000000)
ap.add_argument("--priv-amount", type=int, default=137421)
ap.add_argument("--priv-repeats", type=int, default=3)
ap.add_argument("--pub-amount", type=int, default=88513)
ap.add_argument("--out", default="rayls_private_network_pass2_bridge.json")
ap.add_argument("--prior-private-total", type=int, default=0, help="A->B units already teleported earlier on this same stack (attempt 1)")
ap.add_argument("--prior-bankB", default=None, help="bankB_priv address from attempt 1, also watched on every ledger")
ap.add_argument("--gate-negative-tx", default=None, help="attempt-1 teleportToPublicChain tx that reverted before the operator was a registered user")
args = ap.parse_args()

RPC = {"A": "http://127.0.0.1:8545", "B": "http://127.0.0.1:8546", "C": "http://127.0.0.1:8547",
       "PUB": "http://127.0.0.1:8845", "PNH": "http://127.0.0.1:3445"}
CHAIN = {"A": 12345, "B": 12346, "C": 12347, "PUB": 7331}
GOV = "http://127.0.0.1:9100"
w3 = {k: Web3(Web3.HTTPProvider(v, request_kwargs={"timeout": 30})) for k, v in RPC.items()}
for _w in w3.values(): _w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
TRANSFER = Web3.to_hex(Web3.keccak(text="Transfer(address,address,uint256)"))
ERC20 = [
 {"name":"balanceOf","type":"function","stateMutability":"view","inputs":[{"name":"a","type":"address"}],"outputs":[{"type":"uint256"}]},
 {"name":"totalSupply","type":"function","stateMutability":"view","inputs":[],"outputs":[{"type":"uint256"}]},
 {"name":"symbol","type":"function","stateMutability":"view","inputs":[],"outputs":[{"type":"string"}]},
 {"name":"getLockedAmount","type":"function","stateMutability":"view","inputs":[{"name":"a","type":"address"}],"outputs":[{"type":"uint256"}]},
 {"name":"teleportAtomic","type":"function","stateMutability":"nonpayable","inputs":[{"name":"to","type":"address"},{"name":"value","type":"uint256"},{"name":"chainId","type":"uint256"}],"outputs":[{"type":"bool"}]},
 {"name":"teleportToPublicChain","type":"function","stateMutability":"nonpayable","inputs":[{"name":"to","type":"address"},{"name":"value","type":"uint256"},{"name":"destinationChainId","type":"uint256"}],"outputs":[]},
]
EP = [{"name":"getAddressByResourceId","type":"function","stateMutability":"view","inputs":[{"name":"r","type":"bytes32"}],"outputs":[{"type":"address"}]}]
ZERO = "0x0000000000000000000000000000000000000000"
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.append(s)
def now_iso(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def safe(f):
    try: return f()
    except Exception: return None
def gov(path):
    try:
        with urllib.request.urlopen(GOV + path, timeout=10) as r: return json.loads(r.read())
    except Exception as e: return {"error": str(e)}

pk = subprocess.check_output(["docker","exec","stack-contracts-1","printenv","PRIVATE_KEY_SYSTEM"]).decode().strip()
op = Account.from_key(pk)   # demo operator key (genesis-funded local dev key); never printed
tokA = w3["A"].eth.contract(address=Web3.to_checksum_address(args.token_a), abi=ERC20)
RID = args.resource_id
bankB_priv = Account.create().address      # fresh: cannot appear in genesis/deploy data
pub_recip = Account.create().address       # fresh: cannot appear in genesis/deploy data
log("Bank A operator/sender:", op.address)
log("bankB_priv (fresh):", bankB_priv)
log("pub_recip (fresh):", pub_recip)

def mirror(ch):
    c = w3[ch].eth.contract(address=Web3.to_checksum_address(args.endpoint), abi=EP)
    return safe(lambda: c.functions.getAddressByResourceId(RID).call()) or "call-error"
def ok_addr(t): return bool(t) and t != ZERO and not str(t).startswith("call-error")
def bal(ch, tok, who):
    if not ok_addr(tok): return None
    return safe(lambda: w3[ch].eth.contract(address=Web3.to_checksum_address(tok), abi=ERC20).functions.balanceOf(who).call())
def supply(ch, tok):
    if not ok_addr(tok): return None
    return safe(lambda: w3[ch].eth.contract(address=Web3.to_checksum_address(tok), abi=ERC20).functions.totalSupply().call())

def send(fn_name, to, amount, dest):
    w = w3["A"]; nonce = w.eth.get_transaction_count(op.address, "pending")
    fn = getattr(tokA.functions, fn_name)(to, amount, dest)
    tx = fn.build_transaction({"from": op.address, "nonce": nonce, "gas": 3_000_000, "gasPrice": w.eth.gas_price, "chainId": CHAIN["A"]})
    sg = op.sign_transaction(tx)
    marks = {k: w3[k].eth.block_number for k in ("PNH", "PUB", "B", "C")}
    t0 = time.time(); h = w.eth.send_raw_transaction(sg.raw_transaction)
    rc = w.eth.wait_for_transaction_receipt(h, timeout=120, poll_latency=0.05); t1 = time.time()
    return {"fn": fn_name, "tx_hash": Web3.to_hex(h), "status": rc.status, "block_A": rc.blockNumber, "gas_used": rc.gasUsed,
            "to": to, "amount": amount, "dest_chain": dest, "t_submit": t0, "latency_A_receipt_s": round(t1 - t0, 3),
            "block_marks_at_submit": marks}

def wait_until(pred, timeout=180):
    t = time.time()
    while time.time() - t < timeout:
        v = pred()
        if v: return time.time(), v
        time.sleep(0.1)
    return None, None

def scan(ch, watch, tx_hashes=(), amounts=(), tokens=(), from_block=0):
    """IDENTICAL routine for every ledger: tx lookups, Transfer-log topic hits, raw tx scan (input/from/to)."""
    w = w3[ch]; latest = w.eth.block_number
    r = {"ledger": ch, "chain_id": w.eth.chain_id, "blocks_scanned": [from_block, latest]}
    r["tx_lookups"] = {h: {"getTransaction": safe(lambda: w.eth.get_transaction(h)) is not None,
                           "getReceipt": safe(lambda: w.eth.get_transaction_receipt(h)) is not None} for h in tx_hashes}
    logs = w.eth.get_logs({"fromBlock": from_block, "toBlock": latest, "topics": [TRANSFER]})
    r["transfer_logs_total"] = len(logs)
    r["log_topic_hits"] = {}
    for name, a in watch.items():
        tp = "0x" + "0"*24 + a[2:].lower()
        r["log_topic_hits"][name] = [{"block": l["blockNumber"], "tx": Web3.to_hex(l["transactionHash"]), "contract": l["address"],
                                     "value": int(Web3.to_hex(l["data"]), 16) if len(l["data"]) else None}
                                    for l in logs if any(Web3.to_hex(t).lower() == tp for t in l["topics"][1:])]
    r["code_at"] = {t: len(w.eth.get_code(Web3.to_checksum_address(t))) for t in tokens}
    needles = {a[2:].lower(): "addr:" + n for n, a in watch.items()}
    for amt in amounts: needles[format(amt, "064x")] = "amount_word:" + str(amt)
    hits = []; ntx = 0; senders = {}
    for n in range(from_block, latest + 1):
        b = w.eth.get_block(n, full_transactions=True)
        for tx in b.transactions:
            ntx += 1; senders[tx["from"]] = senders.get(tx["from"], 0) + 1
            blob = (Web3.to_hex(tx["input"]) + str(tx.get("to") or "") + str(tx["from"])).lower()
            for nd, lab in needles.items():
                if nd in blob: hits.append({"block": n, "tx": Web3.to_hex(tx["hash"]), "match": lab})
    r["raw_txs_scanned"] = ntx
    r["raw_addr_hits"] = {name: [h for h in hits if h["match"] == "addr:" + name] for name in watch}
    r["raw_amount_word_hits"] = [h for h in hits if h["match"].startswith("amount_word:")]
    r["tx_senders"] = senders
    r["counts"] = {name: {"log_hits": len(r["log_topic_hits"][name]), "raw_hits": len(r["raw_addr_hits"][name])} for name in watch}
    return r

R = {"generated_at_utc": now_iso(), "proof": "I - 5-Ledger Selective Visibility Boundary Test (clean deployment #2)",
     "environment": "GitHub Codespace standardLinux32gb (4 vCPU, 16 GB), Rayls CLI v2.1.0, local loopback",
     "chain_ids": {k: w3[k].eth.chain_id for k in RPC},
     "token": {"symbol": tokA.functions.symbol().call(), "private_token_A": args.token_a, "resource_id": RID,
               "public_mirror_7331": args.public_token, "minted_on_A": args.minted},
     "actors": {"bank_a_operator": op.address, "bankB_priv": bankB_priv, "pub_recip": pub_recip},
     "amounts": {"private_A_to_B_each": args.priv_amount, "private_repeats": args.priv_repeats, "public_bridge": args.pub_amount}}
watch = {"bankB_priv": bankB_priv, "pub_recip": pub_recip}
if args.prior_bankB: watch["bankB_priv_attempt1"] = Web3.to_checksum_address(args.prior_bankB)
if args.gate_negative_tx:
    _t = w3["A"].eth.get_transaction(args.gate_negative_tx); _r = w3["A"].eth.get_transaction_receipt(args.gate_negative_tx)
    R["compliance_gate_negative_control"] = {"tx_hash": args.gate_negative_tx, "block_A": _r.blockNumber, "status": _r.status, "gas_used": _r.gasUsed,
        "reason": "onlyRegisteredUsers (RaylsApp.sol): operator not yet approved in RaylsNodeUserGovernance on A; custom error data 0x7c5e32d0",
        "fix": "official createUser + approveUser tasks (same as 'rayls verify public-chain' steps 2-3), then checkUserIsApprovedByPrivateAddress == true"}
    log("gate negative control:", json.dumps(R["compliance_gate_negative_control"]))

R["t0_state"] = {"A_supply": supply("A", args.token_a), "A_operator": bal("A", args.token_a, op.address),
                 "B_mirror": mirror("B"), "C_mirror": mirror("C"),
                 "PUB_mirror_code_bytes": len(w3["PUB"].eth.get_code(Web3.to_checksum_address(args.public_token))),
                 "PUB_supply": supply("PUB", args.public_token)}
log("t0", json.dumps(R["t0_state"]))

# ---- Leg 1: private A -> B, repeated ----
log("\n[Leg 1] private teleportAtomic A->B x%d (%d each)" % (args.priv_repeats, args.priv_amount))
leg1 = []; exp = 0
for i in range(args.priv_repeats):
    exp += args.priv_amount
    s = send("teleportAtomic", bankB_priv, args.priv_amount, CHAIN["B"])
    t, v = wait_until(lambda: (lambda b: b if isinstance(b, int) and b >= exp else None)(bal("B", mirror("B"), bankB_priv)))
    s["B_balance_after"] = v; s["latency_end_to_end_B_s"] = round(t - s["t_submit"], 3) if t else None
    leg1.append(s); log(json.dumps({k: s[k] for k in ("tx_hash","status","block_A","gas_used","latency_A_receipt_s","latency_end_to_end_B_s","B_balance_after")}))
mB = mirror("B")
e2e = [x["latency_end_to_end_B_s"] for x in leg1 if x["latency_end_to_end_B_s"]]; rA = [x["latency_A_receipt_s"] for x in leg1]
R["leg1_private_A_to_B"] = {"transfers": leg1, "mirror_on_B": mB,
   "latency_local_loopback_NOT_WAN": {"end_to_end_B_s": {"min": min(e2e), "median": statistics.median(e2e), "max": max(e2e)} if e2e else None,
                                      "A_receipt_s": {"min": min(rA), "median": statistics.median(rA), "max": max(rA)}}}
leg1_hashes = [x["tx_hash"] for x in leg1]

log("\n[pre-bridge] scans on C and PUB for bankB_priv")
pre_C = scan("C", {"bankB_priv": bankB_priv}, leg1_hashes, [args.priv_amount], [args.token_a])
pre_PUB = scan("PUB", {"bankB_priv": bankB_priv}, leg1_hashes, [args.priv_amount], [args.public_token])
pre_PUB["mirror_supply"] = supply("PUB", args.public_token)
R["pre_bridge"] = {"C": pre_C, "PUB": pre_PUB}
log("pre C:", json.dumps(pre_C["counts"]), "lookups found:", sum(v["getTransaction"] for v in pre_C["tx_lookups"].values()), "txs:", pre_C["raw_txs_scanned"])
log("pre PUB:", json.dumps(pre_PUB["counts"]), "lookups found:", sum(v["getTransaction"] for v in pre_PUB["tx_lookups"].values()), "txs:", pre_PUB["raw_txs_scanned"], "mirror supply:", pre_PUB["mirror_supply"])

# ---- Leg 2: private A -> public chain 7331 ----
log("\n[Leg 2] teleportToPublicChain A->7331 (%d) to pub_recip" % args.pub_amount)
b2 = send("teleportToPublicChain", pub_recip, args.pub_amount, CHAIN["PUB"])
t, v = wait_until(lambda: (lambda b: b if isinstance(b, int) and b >= args.pub_amount else None)(bal("PUB", args.public_token, pub_recip)), timeout=240)
b2["PUB_balance_after"] = v; b2["latency_end_to_end_PUB_s"] = round(t - b2["t_submit"], 3) if t else None
R["leg2_private_A_to_public"] = b2
log(json.dumps({k: b2[k] for k in ("tx_hash","status","block_A","gas_used","latency_A_receipt_s","latency_end_to_end_PUB_s","PUB_balance_after")}))
time.sleep(3)
pw = w3["PUB"]; deliver = []
for n in range(b2["block_marks_at_submit"]["PUB"], pw.eth.block_number + 1):
    for tx in pw.eth.get_block(n, full_transactions=True).transactions:
        rc = pw.eth.get_transaction_receipt(tx["hash"])
        deliver.append({"block": n, "tx": Web3.to_hex(tx["hash"]), "from": tx["from"], "to": tx.get("to"), "status": rc.status,
                        "selector": Web3.to_hex(tx["input"])[:10], "input_bytes": len(tx["input"]),
                        "logs": [{"contract": l["address"], "topic0": Web3.to_hex(l["topics"][0])[:18] if l["topics"] else None,
                                  "topics_tail": [Web3.to_hex(x)[-40:] for x in l["topics"][1:]]} for l in rc.logs]})
R["leg2_public_chain_delivery_txs"] = deliver
log("public-chain delivery txs:", json.dumps([{k: d[k] for k in ("block","tx","from","to","status","selector")} for d in deliver]))

# ---- 5-ledger matrix ----
log("\n[matrix] identical scan on every ledger, watching bankB_priv AND pub_recip")
all_h = leg1_hashes + [b2["tx_hash"]]
amts = [args.priv_amount, args.pub_amount]
S = {}
S["A"] = scan("A", watch, all_h, amts, [args.token_a])
S["B"] = scan("B", watch, all_h, amts, [args.token_a] + ([mB] if ok_addr(mB) else []))
S["C"] = scan("C", watch, all_h, amts, [args.token_a] + ([mB] if ok_addr(mB) else []))
S["PUB"] = scan("PUB", watch, all_h + ([args.gate_negative_tx] if args.gate_negative_tx else []), amts, [args.public_token, args.token_a])
pnh_from = min(x["block_marks_at_submit"]["PNH"] for x in leg1)
S["PNH"] = scan("PNH", watch, all_h, amts, [], from_block=pnh_from)
for k in S: log(k, json.dumps(S[k]["counts"]), "lookups found:", sum(v["getTransaction"] for v in S[k]["tx_lookups"].values()), "txs scanned:", S[k]["raw_txs_scanned"])
R["scans_post_bridge"] = S

mC = mirror("C")
state = {
 "A": {"operator_balance": bal("A", args.token_a, op.address), "totalSupply": supply("A", args.token_a),
       "bankB_priv_balance": bal("A", args.token_a, bankB_priv), "pub_recip_balance": bal("A", args.token_a, pub_recip)},
 "B": {"mirror": mB, "bankB_priv_balance": bal("B", mB, bankB_priv), "totalSupply": supply("B", mB), "pub_recip_balance": bal("B", mB, pub_recip)},
 "C": {"mirror": mC, "bankB_priv_balance": bal("C", mC, bankB_priv), "totalSupply": supply("C", mC),
       "code_at_B_mirror_addr": len(w3["C"].eth.get_code(mB)) if ok_addr(mB) else None},
 "PUB": {"mirror": args.public_token, "pub_recip_balance": bal("PUB", args.public_token, pub_recip), "totalSupply": supply("PUB", args.public_token),
         "bankB_priv_balance": bal("PUB", args.public_token, bankB_priv), "operator_balance": bal("PUB", args.public_token, op.address),
         "code_at_B_mirror_addr": len(w3["PUB"].eth.get_code(mB)) if ok_addr(mB) else None},
}
R["balances_post_bridge"] = state
log("balances", json.dumps(state))

# ---- Auditor ----
time.sleep(8)
aud = {"audit_tokens": gov("/audit/tokens"), "audit_transactions": gov("/audit/transactions?limit=50"),
       "audit_participants": gov("/audit/participants"), "token_status": gov("/token_status/" + RID),
       "resource_info_all_chains": gov("/resource_info_all_chains/" + RID)}
aud["audit_transaction_details"] = [{"id": t.get("id"), "detail": gov("/audit/transactions/" + t.get("id", ""))}
                                    for t in (aud["audit_transactions"].get("data") or [])]
R["auditor_view"] = aud
blob = json.dumps(aud).lower()
aud_sees = {"bankB_priv": bankB_priv[2:].lower() in blob, "pub_recip": pub_recip[2:].lower() in blob,
            "leg1_tx_hashes_found": sum(h[2:].lower() in blob for h in leg1_hashes), "leg2_tx_hash_found": b2["tx_hash"][2:].lower() in blob,
            "transactions_total": aud["audit_transactions"].get("total")}
R["auditor_sees"] = aud_sees
log("auditor sees", json.dumps(aud_sees)); log(json.dumps(aud["audit_tokens"])[:1200])

# ---- Original: cross-ledger supply conservation ----
priv_total = args.priv_amount * args.priv_repeats + args.prior_private_total
cons = {"minted_on_A": args.minted, "A_operator_left": state["A"]["operator_balance"], "A_totalSupply": state["A"]["totalSupply"],
        "B_mirror_totalSupply": state["B"]["totalSupply"], "PUB_mirror_totalSupply": state["PUB"]["totalSupply"],
        "expected_B": priv_total, "expected_PUB": args.pub_amount}
cons["A_left_plus_B_plus_PUB"] = (cons["A_operator_left"] or 0) + (cons["B_mirror_totalSupply"] or 0) + (cons["PUB_mirror_totalSupply"] or 0)
cons["conserved"] = cons["A_left_plus_B_plus_PUB"] == args.minted
cons["PUB_supply_is_exactly_bridged_amount"] = cons["PUB_mirror_totalSupply"] == args.pub_amount
cons["B_supply_is_exactly_private_amount"] = cons["B_mirror_totalSupply"] == priv_total
R["supply_conservation"] = cons
log("conservation", json.dumps(cons))

def seen(ch, name):
    c = S[ch]["counts"][name]; return c["log_hits"] + c["raw_hits"]
M = {
 "A_12345": {"private_leg_txs_found": sum(v["getTransaction"] for k, v in S["A"]["tx_lookups"].items() if k in leg1_hashes),
             "bridge_tx_found": S["A"]["tx_lookups"][b2["tx_hash"]]["getTransaction"], "hits_bankB_priv": seen("A", "bankB_priv"), "hits_pub_recip": seen("A", "pub_recip")},
 "B_12346": {"bankB_priv_balance": state["B"]["bankB_priv_balance"], "hits_bankB_priv": seen("B", "bankB_priv"), "hits_pub_recip": seen("B", "pub_recip"),
             "bridge_tx_found": S["B"]["tx_lookups"][b2["tx_hash"]]["getTransaction"]},
 "C_12347": {"tx_lookups_found": sum(v["getTransaction"] for v in S["C"]["tx_lookups"].values()), "hits_bankB_priv": seen("C", "bankB_priv"),
             "hits_pub_recip": seen("C", "pub_recip"), "bankB_priv_balance": state["C"]["bankB_priv_balance"], "txs_scanned": S["C"]["raw_txs_scanned"]},
 "PUB_7331": {"mirror_totalSupply": state["PUB"]["totalSupply"], "pub_recip_balance": state["PUB"]["pub_recip_balance"],
              "hits_bankB_priv": seen("PUB", "bankB_priv"), "hits_pub_recip_positive_control": seen("PUB", "pub_recip"),
              "private_leg_tx_lookups_found": sum(v["getTransaction"] for k, v in S["PUB"]["tx_lookups"].items() if k in leg1_hashes),
              "amount_word_hits_priv_amount": sum(1 for h in S["PUB"]["raw_amount_word_hits"] if h["match"] == "amount_word:%d" % args.priv_amount),
              "B_mirror_code_on_PUB": state["PUB"]["code_at_B_mirror_addr"], "txs_scanned": S["PUB"]["raw_txs_scanned"]},
 "PNH_1337": {"hits_bankB_priv_plaintext": seen("PNH", "bankB_priv"), "hits_pub_recip_plaintext": seen("PNH", "pub_recip"), "txs_in_window": S["PNH"]["raw_txs_scanned"]},
 "AUDITOR_999": aud_sees,
}
if args.prior_bankB:
    M["attempt1_bankB_priv_hits"] = {k: seen(k, "bankB_priv_attempt1") for k in S}
R["selective_visibility_matrix"] = M
R["caveats"] = [
 "Local single-host demo stack (Rayls CLI v2.1.0, images :latest) - not production or multi-host; latencies are local loopback incl. 100 ms polling.",
 "All participants share one Docker host and the demo operator key (PRIVATE_KEY_SYSTEM = public Anvil dev account #0); isolation shown is per-ledger RPC data.",
 "Spy scans search plaintext 20-byte fresh addresses in tx input/from/to and Transfer-log topics, plus 32-byte amount words (informational). Absence of plaintext is not proof that encrypted payloads/metadata reveal nothing; PNH sees source chain, timing and message size.",
 "The public bridge is public by design: pub_recip, the amount and the mirror token are visible to anyone on 7331 - the test shows ONLY that leg is visible, not the private A->B leg.",
 "Governance DB password mismatch reproduced on this clean deploy; fixed with ALTER USER governance PASSWORD matching the generated .env (no Rayls code changed).",
 "teleportAtomic / teleportToPublicChain are marked @deprecated ('Decommissioning Teleport') in the contracts task sources but are the paths the v2.1.0 image and 'rayls verify public-chain' use.",
 "Deterministic dev genesis: token, resourceId and setup tx hashes repeat exactly across clean deployments 1 and 2 (same deployer nonces) - expected, and shows a reproducible clean start, not reuse of the old stack.",
]
R["log"] = LOG
with open(args.out, "w") as f: json.dump(R, f, indent=2, default=str)
print("\nMATRIX", json.dumps(M, indent=2, default=str))
print("sha256", hashlib.sha256(open(args.out, "rb").read()).hexdigest())
