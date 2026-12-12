#!/usr/bin/env python3
"""
Rayls Private Network - Competitor Spy Test + Passing Control + Auditor View
Runs against the OFFICIAL local multi-participant stack started with:
    rayls init --full --members 3 --public-chain local --no-blockscout   (Rayls CLI v2.1.0)
inside a GitHub Codespace (4 vCPU / 16 GB). All latency numbers are LOCAL LOOPBACK, not WAN.

Participants: A = Bank A (chain 12345, :8545), B = Bank B (chain 12346, :8546),
C = Competitor C (chain 12347, :8547), Private Network Hub / commit chain (chain 1337, :3445),
Governance/Auditor API (:9100, served to the Rayls Auditor Explorer on :8181 via /api).

Prerequisite (done with the official hardhat tasks in the contracts container, logged in the run log):
  tokens:erc20:deploy --pn A --symbol SPYA ; tokens:register ; tokens:approve-pn ; submitTokenToHub ;
  tokens:approve-hub --symbol SPYA ; tokens:erc20:mint --pn A --to <operator> --amount 1000 ;
  tokens:erc20:send --pn-origin A --pn-dest B (first teleportAtomic, hash passed as --prior-tx)
"""
import json, time, subprocess, sys, argparse, statistics, urllib.request, hashlib, datetime
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from eth_account import Account

ap = argparse.ArgumentParser()
ap.add_argument("--token-a", required=True)
ap.add_argument("--resource-id", required=True)
ap.add_argument("--endpoint", default="0x4A679253410272dd5232B3Ff7cF5dbB88f295319")
ap.add_argument("--prior-tx", default=None)
ap.add_argument("--latency-runs", type=int, default=5)
ap.add_argument("--out", default="rayls_private_network_check.json")
args = ap.parse_args()

RPC = {"A": "http://127.0.0.1:8545", "B": "http://127.0.0.1:8546", "C": "http://127.0.0.1:8547", "PNH": "http://127.0.0.1:3445"}
CHAIN = {"A": 12345, "B": 12346, "C": 12347}
GOV = "http://127.0.0.1:9100"
w3 = {k: Web3(Web3.HTTPProvider(v, request_kwargs={"timeout": 30})) for k, v in RPC.items()}
for _w in w3.values(): _w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)  # PNH is Besu QBFT (97-byte extraData)
TRANSFER = Web3.to_hex(Web3.keccak(text="Transfer(address,address,uint256)"))
ERC20_ABI = [
 {"name":"balanceOf","type":"function","stateMutability":"view","inputs":[{"name":"a","type":"address"}],"outputs":[{"type":"uint256"}]},
 {"name":"totalSupply","type":"function","stateMutability":"view","inputs":[],"outputs":[{"type":"uint256"}]},
 {"name":"symbol","type":"function","stateMutability":"view","inputs":[],"outputs":[{"type":"string"}]},
 {"name":"getLockedAmount","type":"function","stateMutability":"view","inputs":[{"name":"a","type":"address"}],"outputs":[{"type":"uint256"}]},
 {"name":"teleportAtomic","type":"function","stateMutability":"nonpayable","inputs":[{"name":"to","type":"address"},{"name":"value","type":"uint256"},{"name":"chainId","type":"uint256"}],"outputs":[{"type":"bool"}]},
]
EP_ABI = [{"name":"getAddressByResourceId","type":"function","stateMutability":"view","inputs":[{"name":"r","type":"bytes32"}],"outputs":[{"type":"address"}]}]
ZERO = "0x0000000000000000000000000000000000000000"
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.append(s)
def now_iso(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def gov(path):
    try:
        with urllib.request.urlopen(GOV + path, timeout=10) as r: return json.loads(r.read())
    except Exception as e: return {"error": str(e)}

# operator key = PRIVATE_KEY_SYSTEM of the demo stack (genesis-funded local dev key); read, never printed
pk = subprocess.check_output(["docker","exec","stack-contracts-1","printenv","PRIVATE_KEY_SYSTEM"]).decode().strip()
op = Account.from_key(pk)
tokenA = w3["A"].eth.contract(address=Web3.to_checksum_address(args.token_a), abi=ERC20_ABI)
RID = args.resource_id

# fresh, never-before-used recipient addresses so a hit cannot come from genesis/deploy data
bankB_user = Account.create().address
compC_user = Account.create().address
log("Bank A sender (operator):", op.address)
log("Bank B recipient (fresh):", bankB_user)
log("Competitor C recipient (fresh, used only in passing control):", compC_user)

def mirror(chain):
    ep = w3[chain].eth.contract(address=Web3.to_checksum_address(args.endpoint), abi=EP_ABI)
    try: return ep.functions.getAddressByResourceId(RID).call()
    except Exception as e: return "call-error: " + str(e)[:120]

def bal(chain, token, who):
    if not token or token == ZERO or str(token).startswith("call-error"): return None
    c = w3[chain].eth.contract(address=token, abi=ERC20_ABI)
    try: return c.functions.balanceOf(who).call()
    except Exception as e: return "call-error"

def locked(chain, token, who):
    if not token or token == ZERO or str(token).startswith("call-error"): return None
    c = w3[chain].eth.contract(address=token, abi=ERC20_ABI)
    try: return c.functions.getLockedAmount(who).call()
    except Exception: return "call-error"

def send_teleport(to, amount, dest_chain):
    w = w3["A"]
    nonce = w.eth.get_transaction_count(op.address, "pending")
    tx = tokenA.functions.teleportAtomic(to, amount, dest_chain).build_transaction(
        {"from": op.address, "nonce": nonce, "gas": 3_000_000, "gasPrice": w.eth.gas_price, "chainId": CHAIN["A"]})
    signed = op.sign_transaction(tx)
    pnh_start = w3["PNH"].eth.block_number
    t0 = time.time()
    h = w.eth.send_raw_transaction(signed.raw_transaction)
    rc = w.eth.wait_for_transaction_receipt(h, timeout=120, poll_latency=0.05)
    t1 = time.time()
    blk = w.eth.get_block(rc.blockNumber)
    return {"tx_hash": Web3.to_hex(h), "status": rc.status, "block": rc.blockNumber, "gas_used": rc.gasUsed,
            "block_timestamp": blk.timestamp, "t_submit": t0, "t_receipt_A": t1, "pnh_block_at_submit": pnh_start,
            "amount": amount, "dest_chain": dest_chain, "to": to}

def wait_dest(chain, who, expect, timeout=180):
    t = time.time()
    while time.time() - t < timeout:
        m = mirror(chain)
        b = bal(chain, m, who)
        if isinstance(b, int) and b >= expect: return time.time(), m, b
        time.sleep(0.1)
    return None, mirror(chain), None

def spy(chain, tx_hashes, watch_addrs, token_addrs, amounts, from_block=0):
    """Identical spy routine used for the Competitor test AND both controls."""
    w = w3[chain]; latest = w.eth.block_number
    r = {"chain": chain, "chain_id": w.eth.chain_id, "latest_block": latest, "scanned_blocks": [from_block, latest]}
    r["tx_lookups"] = {}
    for h in tx_hashes:
        tx = w.eth.get_transaction(h) if _safe(lambda: w.eth.get_transaction(h)) else None
        rc = _safe(lambda: w.eth.get_transaction_receipt(h))
        r["tx_lookups"][h] = {"eth_getTransactionByHash_found": tx is not None, "eth_getTransactionReceipt_found": rc is not None}
    m = mirror(chain); r["endpoint_getAddressByResourceId"] = m
    r["eth_getCode_bytes"] = {}
    for t in set(list(token_addrs) + ([m] if m and m != ZERO and not str(m).startswith("call-error") else [])):
        r["eth_getCode_bytes"][t] = (len(w.eth.get_code(Web3.to_checksum_address(t))))
    r["balanceOf_on_local_mirror"] = {a: bal(chain, m, a) for a in watch_addrs}
    r["getLockedAmount_on_local_mirror"] = {a: locked(chain, m, a) for a in watch_addrs}
    # eth_getLogs: every Transfer event on the chain, filtered for watched addresses
    logs = w.eth.get_logs({"fromBlock": from_block, "toBlock": latest, "topics": [TRANSFER]})
    watch_topics = {("0x" + "0"*24 + a[2:].lower()) for a in watch_addrs}
    hits = [ {"block": l["blockNumber"], "tx": Web3.to_hex(l["transactionHash"]), "address": l["address"]}
             for l in logs if any(Web3.to_hex(t).lower() in watch_topics for t in l["topics"][1:]) ]
    r["eth_getLogs_transfer_total"] = len(logs); r["eth_getLogs_hits_for_watched_addresses"] = hits
    tl = []
    for t in token_addrs:
        tl += w.eth.get_logs({"fromBlock": from_block, "toBlock": latest, "address": Web3.to_checksum_address(t)})
    r["eth_getLogs_by_token_address_count"] = len(tl)
    # raw scan of every tx input/from/to in every block for watched addresses and exact amount words
    needles = {a[2:].lower(): "addr:" + a for a in watch_addrs}
    for amt in amounts: needles[format(amt, "064x")] = "amount_word:" + str(amt)
    raw_hits = []; ntx = 0
    for n in range(from_block, latest + 1):
        b = w.eth.get_block(n, full_transactions=True)
        for tx in b.transactions:
            ntx += 1
            blob = (Web3.to_hex(tx["input"]) + str(tx.get("to") or "") + str(tx["from"])).lower()
            for nd, lab in needles.items():
                if nd in blob: raw_hits.append({"block": n, "tx": Web3.to_hex(tx["hash"]), "match": lab})
    r["raw_block_scan_txs"] = ntx
    r["raw_block_scan_hits"] = [h for h in raw_hits if h["match"].startswith("addr:")]
    # small uint256 amount words also occur by coincidence in bytecode/headers -> informational only, not used in verdict
    r["amount_word_hits_informational"] = [h for h in raw_hits if h["match"].startswith("amount_word:")]
    r["detected_anything"] = bool(hits) or bool(r["raw_block_scan_hits"]) or any(isinstance(v, int) and v > 0 for v in r["getLockedAmount_on_local_mirror"].values()) or any(v["eth_getTransactionByHash_found"] for v in r["tx_lookups"].values()) \
        or any(isinstance(v, int) and v > 0 for v in r["balanceOf_on_local_mirror"].values())
    return r

def _safe(f):
    try: return f()
    except Exception: return None

def pnh_window(start, end, watch_addrs, amounts):
    w = w3["PNH"]; out = {"blocks": [start, end], "txs": [], "plaintext_hits": []}
    needles = {a[2:].lower(): "addr:" + a for a in watch_addrs}
    for amt in amounts: needles[format(amt, "064x")] = "amount_word:" + str(amt)
    for n in range(start, end + 1):
        b = w.eth.get_block(n, full_transactions=True)
        for tx in b.transactions:
            inp = Web3.to_hex(tx["input"]).lower()
            out["txs"].append({"block": n, "hash": Web3.to_hex(tx["hash"]), "from": tx["from"], "to": tx.get("to"), "input_bytes": (len(inp) - 2)//2, "selector": inp[:10]})
            for nd, lab in needles.items():
                if nd in inp: (out["plaintext_hits"] if lab.startswith("addr:") else out.setdefault("amount_word_hits_informational", [])).append({"block": n, "tx": Web3.to_hex(tx["hash"]), "match": lab})
    return out

RESULT = {"generated_at_utc": now_iso(), "environment": "GitHub Codespace standardLinux32gb (4 vCPU, 16 GB), local loopback",
          "chain_ids": {k: w3[k].eth.chain_id for k in RPC}, "token": {"symbol_on_A": tokenA.functions.symbol().call(), "address_on_A": args.token_a, "resource_id": RID},
          "actors": {"bank_a_sender_operator": op.address, "bank_b_recipient": bankB_user, "competitor_c_recipient": compC_user}}

# ---- (a) Bank A -> Bank B private teleport -------------------------------------------------------
log("\n[a] Bank A -> Bank B teleportAtomic (42 units)")
pB0 = bal("B", mirror("B"), bankB_user) or 0
s = send_teleport(bankB_user, 42, CHAIN["B"])
tB, mB, bB = wait_dest("B", bankB_user, 42)
s["t_visible_on_B"] = tB; s["mirror_token_on_B"] = mB; s["bankB_balance_on_B"] = bB
s["latency_A_receipt_s"] = round(s["t_receipt_A"] - s["t_submit"], 3)
s["latency_end_to_end_B_balance_s"] = round(tB - s["t_submit"], 3) if tB else None
pnh_end = w3["PNH"].eth.block_number
s["bankA_view"] = {"receipt_status": s["status"], "token_balance_operator_on_A": tokenA.functions.balanceOf(op.address).call(), "totalSupply_on_A": tokenA.functions.totalSupply().call()}
RESULT["a_bankA_to_bankB"] = s
log(json.dumps({k: s[k] for k in ["tx_hash","status","block","gas_used","latency_A_receipt_s","latency_end_to_end_B_balance_s","mirror_token_on_B","bankB_balance_on_B"]}))
txsAB = [s["tx_hash"]] + ([args.prior_tx] if args.prior_tx else [])

# what the hub carried during this transfer
RESULT["a_pnh_window"] = pnh_window(s["pnh_block_at_submit"], pnh_end, [bankB_user], [42])
log("PNH txs in window:", len(RESULT["a_pnh_window"]["txs"]), "plaintext hits:", RESULT["a_pnh_window"]["plaintext_hits"])

# ---- (b) Competitor C spy test --------------------------------------------------------------------
log("\n[b] Competitor C spy (target = A->B transfers)")
spyC = spy("C", txsAB, [bankB_user], [args.token_a, mB], [42])
RESULT["b_competitor_C_spy"] = spyC
log(json.dumps({k: spyC[k] for k in ["latest_block","tx_lookups","endpoint_getAddressByResourceId","eth_getCode_bytes","balanceOf_on_local_mirror","eth_getLogs_transfer_total","eth_getLogs_hits_for_watched_addresses","raw_block_scan_txs","raw_block_scan_hits","amount_word_hits_informational","getLockedAmount_on_local_mirror","detected_anything"]}, default=str))
# Same routine on Bank B (a party) = positive control that the method detects data where it exists
spyB = spy("B", txsAB, [bankB_user], [args.token_a, mB], [42])
RESULT["b_control_same_spy_on_bankB"] = {k: spyB[k] for k in spyB}
log("same spy on Bank B detected_anything:", spyB["detected_anything"], "logs hits:", len(spyB["eth_getLogs_hits_for_watched_addresses"]), "raw hits:", len(spyB["raw_block_scan_hits"]))

# ---- (c) Passing control: A -> C ------------------------------------------------------------------
log("\n[c] Passing control: Bank A -> Competitor C (25 units)")
c = send_teleport(compC_user, 25, CHAIN["C"])
tC, mC, bC = wait_dest("C", compC_user, 25, timeout=120)
c["compC_locked_on_C_after_wait"] = locked("C", mirror("C"), compC_user)
c["operator_balance_on_A_after_wait"] = tokenA.functions.balanceOf(op.address).call()
c["t_visible_on_C"] = tC; c["mirror_token_on_C"] = mC; c["compC_balance_on_C"] = bC
c["latency_end_to_end_C_balance_s"] = round(tC - c["t_submit"], 3) if tC else None
RESULT["c_passing_control_tx"] = c
spyC2 = spy("C", [c["tx_hash"]], [compC_user, bankB_user], [args.token_a, mC], [25, 42])
RESULT["c_passing_control_spy_on_C"] = spyC2
log(json.dumps({k: spyC2[k] for k in ["endpoint_getAddressByResourceId","balanceOf_on_local_mirror","getLockedAmount_on_local_mirror","eth_getLogs_hits_for_watched_addresses","raw_block_scan_hits","amount_word_hits_informational","detected_anything"]}, default=str))

# ---- (d) Auditor / Governance view ------------------------------------------------------------------
log("\n[d] Auditor / Governance API view")
time.sleep(5)
aud = {"audit_tokens": gov("/audit/tokens"), "audit_transactions": gov("/audit/transactions?limit=50"),
       "audit_participants": gov("/audit/participants"), "token_status": gov("/token_status/" + RID),
       "resource_info_all_chains": gov("/resource_info_all_chains/" + RID), "flagged": gov("/flagged")}
details = []
for t in (aud["audit_transactions"].get("data") or []):
    details.append({"id": t.get("id"), "detail": gov("/audit/transactions/" + t.get("id",""))})
aud["audit_transaction_details"] = details
RESULT["d_auditor_view"] = aud
log(json.dumps(aud["audit_tokens"])[:1500])
log("auditor transactions:", aud["audit_transactions"].get("total"))

# ---- (e) Local latency: repeated A->B teleports ---------------------------------------------------
log("\n[e] Local loopback latency, %d x A->B" % args.latency_runs)
runs = []; expect = (bal("B", mirror("B"), bankB_user) or 0)
for i in range(args.latency_runs):
    expect += 1
    r = send_teleport(bankB_user, 1, CHAIN["B"])
    t, _, b = wait_dest("B", bankB_user, expect)
    runs.append({"tx_hash": r["tx_hash"], "block": r["block"], "gas_used": r["gas_used"], "A_receipt_s": round(r["t_receipt_A"] - r["t_submit"], 3), "end_to_end_B_s": round(t - r["t_submit"], 3) if t else None})
    log(runs[-1])
e2e = [x["end_to_end_B_s"] for x in runs if x["end_to_end_B_s"]] + ([s["latency_end_to_end_B_balance_s"]] if s["latency_end_to_end_B_balance_s"] else [])
rA = [x["A_receipt_s"] for x in runs] + [s["latency_A_receipt_s"]]
RESULT["e_latency_local_loopback_NOT_WAN"] = {"runs": runs, "n_end_to_end": len(e2e),
   "end_to_end_A_submit_to_B_balance_s": {"min": min(e2e), "median": statistics.median(e2e), "max": max(e2e), "mean": round(statistics.mean(e2e),3)} if e2e else None,
   "A_local_receipt_s": {"min": min(rA), "median": statistics.median(rA), "max": max(rA)},
   "label": "Local Codespace loopback (all containers on one VM). Not a WAN or production figure."}

RESULT["summary"] = {
  "bankB_saw_transfer": isinstance(bB, int) and bB >= 42,
  "competitorC_detected_A_to_B": spyC["detected_anything"],
  "competitorC_mirror_token_before_control": spyC["endpoint_getAddressByResourceId"],
  "same_spy_detects_on_bankB": spyB["detected_anything"],
  "passing_control_C_detected_own_receipt": spyC2["detected_anything"],
  "passing_control_C_still_sees_no_bankB_data": not any(h["match"].endswith(bankB_user) for h in spyC2["raw_block_scan_hits"]) and spyC2["balanceOf_on_local_mirror"].get(bankB_user) in (0, None),
  "pnh_plaintext_hits_for_bankB_address": len(RESULT["a_pnh_window"]["plaintext_hits"]),
  "passing_control_completed_balance_on_C": bC,
  "passing_control_locked_on_C": c["compC_locked_on_C_after_wait"],
  "passing_control_end_to_end_s": c["latency_end_to_end_C_balance_s"],
}
RESULT["caveats"] = [
  "Local single-host demo stack (Rayls CLI v2.1.0, images tagged :latest) - not a production or multi-host deployment.",
  "All 'participants' share one Docker host and one operator key (PRIVATE_KEY_SYSTEM) as the demo issues it; isolation shown is per-ledger RPC data, not host/OS isolation.",
  "Competitor C was tested through its own Sovereign RPC (what a C node operator can query). It does not prove C cannot learn anything via other channels (e.g. hub metadata, timing, governance API if exposed to C).",
  "The Private Network Hub window scan only searches for plaintext recipient address and 32-byte amount words; absence of plaintext does not prove the hub learns nothing (message metadata, source chain, timing are visible).",
  "The governance-api/listener/flagger initially crash-looped (postgres auth mismatch in the CLI v2.1.0 generated stack); fixed locally with ALTER USER governance PASSWORD matching the generated governance .env, then restarted. No Rayls code changed.",
  "First init without --public-chain failed (contracts deploy: PUBLIC_CHAIN_ID not set); re-run with --public-chain local (in-stack Axyl chain 7331, no testnet funds).",
  "teleportAtomic is marked @deprecated in the contracts repo task source ('Decommissioning Teleport'); it is still the official cross-PN ERC20 path used by tokens:erc20:send in this image.",
  "If passing_control_completed_balance_on_C is None, the A->C atomic teleport did not finalize: in the first run relayer-c logged 'failed to encrypt additional data: get shared secret for chain 999 (Auditor): no applicable shared secret for block number', A refunded the 25 (revert) and C kept 25 as getLockedAmount for the recipient. C's ledger still recorded the inbound message, which is what the control needs to prove the spy detects data when C is a party.",
  "Latency is local loopback inside one Codespace VM and includes 100 ms polling granularity.",
]
RESULT["log"] = LOG
with open(args.out, "w") as f: json.dump(RESULT, f, indent=2, default=str)
print("\nSUMMARY", json.dumps(RESULT["summary"], indent=2))
print("sha256", hashlib.sha256(open(args.out,"rb").read()).hexdigest())
