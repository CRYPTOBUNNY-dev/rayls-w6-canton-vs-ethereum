"""Proof F: BlackRock BUIDL on Ethereum L2s (Arbitrum One primary, OP Mainnet second). Read-only RPC only.
Token addresses taken from BlackRock's official token address page (archived in sources.json), not guessed.
Usage: python3 eth_l2_spy_test.py <out.json>"""
import json, sys, time, os, random
sys.path.insert(0, os.path.dirname(__file__))
from rpc import *
L1 = "https://ethereum-rpc.publicnode.com"
CHAINLINK_ETH_USD = "0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419"
OFFICIAL_SRC = "https://www.blackrock.com/corporate/compliance/scams-and-fraud/blackrock-token-addresses"
CHAINS = [
    {"name": "Arbitrum One", "rpc": "https://arb1.arbitrum.io/rpc", "chainId": 42161, "token": "0xA6525Ae43eDCd03dC08E775774dCAbd3bb925872", "chunk": 1000000, "chunks": 20},
    {"name": "OP Mainnet", "rpc": "https://mainnet.optimism.io", "chainId": 10, "token": "0xa1CDAb15bBA75a80dF4089CaFbA013e376957cF5", "chunk": 50000, "chunks": 12, "blockscout": "https://optimism.blockscout.com/api/v2/"},
]
now = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
rd = call(L1, CHAINLINK_ETH_USD, "latestRoundData()")["result"]
ETH_USD = int(rd[2 + 64:2 + 128], 16) / 1e8
out = {"official_address_source": OFFICIAL_SRC, "started_utc": now(), "chainlink_eth_usd_l1": ETH_USD, "chains": {}}
def run(ch):
    E, T = ch["rpc"], ch["token"]
    o = {"rpc": E, "token": T}
    o["chainId"] = int(rpc(E, "eth_chainId", [])["result"], 16)
    bn = int(rpc(E, "eth_blockNumber", [])["result"], 16) - 20; B = hex(bn); o["pinned_block"] = bn  # pin 20 blocks back: load-balanced RPC backends differ slightly at head; o["pinned_block"] = bn
    c = lambda to, sig, args="": call(E, to, sig, args, B)
    dec = dec_uint(c(T, "decimals()")["result"])
    o["meta"] = {"name": dec_string(c(T, "name()")["result"]), "symbol": dec_string(c(T, "symbol()")["result"]), "decimals": dec}
    o["meta"]["totalSupply"] = dec_uint(c(T, "totalSupply()")["result"]) / 10**dec
    svc = {}
    for name, sid in [("TRUST_SERVICE", 1), ("REGISTRY_SERVICE", 4), ("COMPLIANCE_SERVICE", 8)]:
        r = c(T, "getDSService(uint256)", enc_uint(sid)); svc[name] = dec_addr(r.get("result"))
    o["services"] = svc; REG, COMP = svc["REGISTRY_SERVICE"], svc["COMPLIANCE_SERVICE"]
    wc = dec_uint(c(T, "walletCount()")["result"]); wallets = []
    for i in range(1, wc + 1):
        a = dec_addr(c(T, "getWalletAt(uint256)", enc_uint(i))["result"])
        wallets.append({"wallet": a, "balance": dec_uint(c(T, "balanceOf(address)", enc_addr(a))["result"]) / 10**dec})
    nz = sorted([w for w in wallets if w["balance"] > 0], key=lambda w: -w["balance"])
    o["spy_holders"] = {"walletCount": wc, "wallets_enumerated": len(wallets), "nonzero_balance_wallets": len(nz),
        "sum_of_enumerated_balances": round(sum(w["balance"] for w in wallets), 6), "sum_matches_supply": abs(sum(w["balance"] for w in wallets) - o["meta"]["totalSupply"]) < 1e-6, "top3": nz[:3]}
    st = {}
    for s in ["getTotalInvestorsCount()", "getUSInvestorsCount()"]:
        r = c(COMP, s) if COMP else {"error": "no compliance service"}; st[s] = dec_uint(r["result"]) if "result" in r else r
    o["spy_compliance_counters"] = st; o["spy_compliance_counters_note"] = "Raw contract values; on these L2 deployments the US counter exceeds the total counter, so they are archived but not interpreted."; print(ch["name"], "holders+counters done", flush=True)
    t = topic("Transfer(address,address,uint256)"); logs = []; errs = []; scanned = 0
    for k in range(ch["chunks"]):
        hi = bn - k * ch["chunk"]; lo = hi - ch["chunk"] + 1
        r = None
        for attempt in range(2):
            r = rpc(E, "eth_getLogs", [{"address": T, "fromBlock": hex(lo), "toBlock": hex(hi), "topics": [t]}], retries=1)
            if "result" in r: break
            time.sleep(1.5)
        if "result" in r: logs += r["result"]; scanned += ch["chunk"]
        else: errs.append(str(r["error"])[:160])
        print(ch["name"], "logs chunk", k, len(logs), flush=True)
        if len(logs) >= 10: break
    logs.sort(key=lambda l: int(l["blockNumber"], 16))
    src_tr = "public_rpc_eth_getLogs"
    if len(logs) < 5 and ch.get("blockscout"):
        # fallback: public Blockscout explorer token-transfer list (outsider-readable too), each tx re-checked via public RPC receipt
        try:
            items = get_json(ch["blockscout"] + f"tokens/{T}/transfers")["items"]; seen = set(); logs = []
            for it in items:
                h = it["transaction_hash"]
                if h in seen: continue
                seen.add(h); rc = rpc(E, "eth_getTransactionReceipt", [h])["result"]
                logs += [l for l in rc["logs"] if l["address"].lower() == T.lower() and l["topics"] and l["topics"][0] == t]
                if len(seen) >= 5: break
            logs.sort(key=lambda l: int(l["blockNumber"], 16)); src_tr = "blockscout_list_then_public_rpc_receipts"
        except Exception as e: errs.append("blockscout: " + repr(e)[:120])
    sample = []
    for l in logs[-5:]:
        b = rpc(E, "eth_getBlockByNumber", [l["blockNumber"], False])["result"]
        sample.append({"tx": l["transactionHash"], "block": int(l["blockNumber"], 16), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(b["timestamp"], 16))),
            "from": "0x" + l["topics"][1][-40:], "to": "0x" + l["topics"][2][-40:], "amount": int(l["data"], 16) / 10**dec})
    o["spy_transfers"] = {"blocks_scanned": scanned, "transfer_events": len(logs), "latest5": sample, "errors": errs[:3], "source": src_tr,
        "first_utc": sample[0]["utc"] if sample else None}
    # gate test: blocked random outsider + passing registered holder (eth_call as top holder)
    frm = nz[0]["wallet"]
    rg = random.Random(2026121202 + ch["chainId"]); rnd = "0x" + "".join(rg.choice("0123456789abcdef") for _ in range(40))
    def simt(to):
        r = rpc(E, "eth_call", [{"from": frm, "to": T, "data": selector("transfer(address,uint256)") + enc_addr(to) + enc_uint(1)}, B])
        return {"reverted": "error" in r, "detail": (r.get("error") or {}).get("message") if "error" in r else r["result"]}
    gate = {"from_holder": frm, "random_outsider": rnd, "outsider_isWallet": dec_uint(c(REG, "isWallet(address)", enc_addr(rnd))["result"]) == 1}
    gate["eth_call_transfer_to_outsider"] = simt(rnd)
    ctrl = None
    for h in nz[1:]:
        s = simt(h["wallet"])
        if not s["reverted"]: ctrl = {"to_holder": h["wallet"], **s}; break
    gate["eth_call_transfer_to_registered_holder"] = ctrl
    o["gate_test"] = gate
    # finality: latest vs safe vs finalized
    samples = []
    for i in range(5):
        bl = {tag: rpc(E, "eth_getBlockByNumber", [tag, False])["result"] for tag in ["latest", "safe", "finalized"]}
        n = {k: int(v["number"], 16) for k, v in bl.items()}; ts = {k: int(v["timestamp"], 16) for k, v in bl.items()}
        samples.append({"utc": now(), **{k + "_block": n[k] for k in n}, "latest_minus_safe_blocks": n["latest"] - n["safe"], "latest_minus_finalized_blocks": n["latest"] - n["finalized"],
            "latest_minus_safe_seconds": ts["latest"] - ts["safe"], "latest_minus_finalized_seconds": ts["latest"] - ts["finalized"]})
        if i < 4: time.sleep(6)
    med = lambda k: sorted(s[k] for s in samples)[2]
    # block time over last 1000 blocks
    l0 = rpc(E, "eth_getBlockByNumber", [hex(bn), False])["result"]; l1 = rpc(E, "eth_getBlockByNumber", [hex(bn - 1000), False])["result"]
    bt = (int(l0["timestamp"], 16) - int(l1["timestamp"], 16)) / 1000
    gp = int(rpc(E, "eth_gasPrice", [])["result"], 16)
    to = ctrl["to_holder"] if ctrl else nz[1]["wallet"]
    data = selector("transfer(address,uint256)") + enc_addr(to) + enc_uint(1)
    eg = rpc(E, "eth_estimateGas", [{"from": frm, "to": T, "data": data}])
    gas = int(eg["result"], 16) if "result" in eg else None
    fee = {"gasPrice_gwei": gp / 1e9, "transfer_gas_estimate": gas, "estimate_error": eg.get("error")}
    l2fee = gas * gp / 1e18 if gas else None
    fee["l2_fee_eth"] = l2fee
    if ch["chainId"] == 10 and gas:
        # OP: L1 data fee is charged on top; GasPriceOracle upper bound for a ~ 200-byte tx
        r = call(E, "0x420000000000000000000000000000000000000F", "getL1FeeUpperBound(uint256)", enc_uint(200))
        fee["op_l1_fee_upper_bound_eth_200b"] = dec_uint(r["result"]) / 1e18 if "result" in r else r
        tot = l2fee + (fee["op_l1_fee_upper_bound_eth_200b"] if isinstance(fee["op_l1_fee_upper_bound_eth_200b"], float) else 0)
    else:
        tot = l2fee  # Arbitrum estimateGas already includes the L1 component in gas units
    fee["total_fee_eth"] = tot; fee["total_fee_usd"] = round(tot * ETH_USD, 6) if tot else None
    o["finality_cost"] = {"samples": samples, "median_latest_minus_safe_blocks": med("latest_minus_safe_blocks"), "median_latest_minus_finalized_blocks": med("latest_minus_finalized_blocks"),
        "median_latest_minus_safe_seconds": med("latest_minus_safe_seconds"), "median_latest_minus_finalized_seconds": med("latest_minus_finalized_seconds"),
        "avg_block_time_s_last_1000": bt, **fee}
    return o
for ch in CHAINS:
    try: out["chains"][ch["name"]] = run(ch)
    except Exception as e: out["chains"][ch["name"]] = {"error": repr(e)}
out["finished_utc"] = now()
json.dump(out, open(sys.argv[1], "w"), indent=2)
for k, o in out["chains"].items():
    if "error" in o: print(k, o["error"]); continue
    print(k, json.dumps({"block": o["pinned_block"], "supply": o["meta"]["totalSupply"], "holders": o["spy_holders"]["walletCount"], "nz": o["spy_holders"]["nonzero_balance_wallets"], "sum_ok": o["spy_holders"]["sum_matches_supply"], "counters": o["spy_compliance_counters"],
        "transfers": [o["spy_transfers"]["transfer_events"], o["spy_transfers"]["blocks_scanned"], o["spy_transfers"]["first_utc"], o["spy_transfers"]["errors"][:1]], "gate": o["gate_test"],
        "fin": {x: o["finality_cost"][x] for x in o["finality_cost"] if x != "samples"}}, indent=0))
