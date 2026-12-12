"""Proof B: Ethereum mainnet, BlackRock BUIDL (Securitize DSToken). Read-only: eth_call / eth_getLogs only.
Usage: python3 eth_buidl_spy_test.py <out.json>"""
import json, sys, time, os, random
sys.path.insert(0, os.path.dirname(__file__))
from rpc import *
E = "https://ethereum-rpc.publicnode.com"
T = "0x7712c34205737192402172409a8F7ccef8aA2AEc"
CHAINLINK_ETH_USD = "0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419"
out = {"rpc": E, "token": T, "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
bn = int(rpc(E, "eth_blockNumber", [])["result"], 16)
B = hex(bn)  # pin every state read to one block
out["pinned_block"] = bn
def c(to, sig, args=""): return call(E, to, sig, args, B)
dec = dec_uint(c(T, "decimals()")["result"])
out["meta"] = {"name": dec_string(c(T, "name()")["result"]), "symbol": dec_string(c(T, "symbol()")["result"]),
    "decimals": dec, "totalSupply_raw": dec_uint(c(T, "totalSupply()")["result"]),
    "isPaused": dec_uint(c(T, "isPaused()")["result"]) == 1}
out["meta"]["totalSupply"] = out["meta"]["totalSupply_raw"] / 10**dec
# admin / proxy
owner = dec_addr(c(T, "owner()")["result"]); impl = dec_addr(c(T, "target()")["result"])
owner_code = rpc(E, "eth_getCode", [owner, B])["result"]
out["admin"] = {"proxy_owner": owner, "proxy_owner_is_contract": len(owner_code) > 2,
    "implementation": impl, "contractOwner": dec_addr(c(T, "contractOwner()")["result"])}
try:
    s = get_json(f"https://sourcify.dev/server/v2/contract/1/{impl}?fields=compilation")
    out["admin"]["implementation_sourcify"] = {"name": s.get("compilation", {}).get("fullyQualifiedName"), "match": s.get("match")}
except Exception as e: out["admin"]["implementation_sourcify"] = {"error": str(e)}
svc = {}
for name, sid in [("TRUST_SERVICE", 1), ("REGISTRY_SERVICE", 4), ("COMPLIANCE_SERVICE", 8)]:
    svc[name] = dec_addr(c(T, "getDSService(uint256)", enc_uint(sid))["result"])
out["services"] = svc
TR, REG, COMP = svc["TRUST_SERVICE"], svc["REGISTRY_SERVICE"], svc["COMPLIANCE_SERVICE"]
out["admin"]["trust_role_of_proxy_owner"] = dec_uint(c(TR, "getRole(address)", enc_addr(owner))["result"])
out["admin"]["trust_role_codes_doc"] = {"NONE": dec_uint(c(TR, "NONE()")["result"]), "MASTER": dec_uint(c(TR, "MASTER()")["result"]),
    "ISSUER": dec_uint(c(TR, "ISSUER()")["result"]), "EXCHANGE": dec_uint(c(TR, "EXCHANGE()")["result"]), "TRANSFER_AGENT": dec_uint(c(TR, "TRANSFER_AGENT()")["result"])}
# Spy 1: enumerate every wallet + balance straight from the token contract
wc = dec_uint(c(T, "walletCount()")["result"])
wallets = []
for i in range(1, wc + 1):
    a = dec_addr(c(T, "getWalletAt(uint256)", enc_uint(i))["result"])
    bal = dec_uint(c(T, "balanceOf(address)", enc_addr(a))["result"])
    inv = dec_string(c(REG, "getInvestor(address)", enc_addr(a))["result"])
    wallets.append({"index": i, "wallet": a, "balance": bal / 10**dec, "investor_id_present": bool(inv)})
    out.setdefault("_investor_ids", {})[a] = inv
nonzero = [w for w in wallets if w["balance"] > 0]
out["spy_holders"] = {"walletCount": wc, "wallets_enumerated": len(wallets), "nonzero_balance_wallets": len(nonzero),
    "sum_of_enumerated_balances": round(sum(w["balance"] for w in wallets), 6),
    "top5": sorted(nonzero, key=lambda w: -w["balance"])[:5]}
# Spy 2: aggregate investor statistics exposed by the compliance contract
st = {}
for s in ["getTotalInvestorsCount()", "getUSInvestorsCount()", "getUSAccreditedInvestorsCount()", "getAccreditedInvestorsCount()", "getJPInvestorsCount()"]:
    r = c(COMP, s); st[s] = dec_uint(r["result"]) if "result" in r else r
out["spy_compliance_counters"] = st
countries = {}
for a, inv in out["_investor_ids"].items():
    if inv:
        cc = dec_string(c(REG, "getCountry(string)", "0000000000000000000000000000000000000000000000000000000000000020" + hex(len(inv.encode()))[2:].rjust(64, "0") + inv.encode().hex().ljust(((len(inv.encode()) + 31) // 32) * 64, "0"))["result"])
        countries[cc or "(empty)"] = countries.get(cc or "(empty)", 0) + 1
out["spy_registry_country_of_wallets"] = countries
del out["_investor_ids"]
# Spy 3: recent Transfer events (who, whom, how much, when)
t = topic("Transfer(address,address,uint256)")
logs = []
for k in range(3):
    hi = bn - k * 5000; lo = hi - 4999
    for attempt in range(6):
        time.sleep(3 + 4 * attempt)
        r = rpc(E, "eth_getLogs", [{"address": T, "fromBlock": hex(lo), "toBlock": hex(hi), "topics": [t]}], retries=1)
        if "result" in r: break
    if "result" in r: logs += r["result"]
    else: out.setdefault("log_errors", []).append(r["error"])
logs.sort(key=lambda l: int(l["blockNumber"], 16))
ts_cache = {}
def ts(blk):
    if blk not in ts_cache: ts_cache[blk] = int(rpc(E, "eth_getBlockByNumber", [blk, False])["result"]["timestamp"], 16)
    return ts_cache[blk]
sample = []
for l in logs[-5:]:
    sample.append({"tx": l["transactionHash"], "block": int(l["blockNumber"], 16), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts(l["blockNumber"]))),
        "from": "0x" + l["topics"][1][-40:], "to": "0x" + l["topics"][2][-40:], "amount": int(l["data"], 16) / 10**dec})
out["spy_transfers"] = {"window_blocks": [bn - 14999, bn], "transfer_events": len(logs), "latest5": sample}
# Gate test with passing control (preTransferCheck returns (code, reason))
def ptc(frm, to, v):
    r = c(T, "preTransferCheck(address,address,uint256)", enc_addr(frm) + enc_addr(to) + enc_uint(v))
    if "error" in r: return {"error": r["error"]}
    h = r["result"]; code = int(h[2:66], 16)
    b = bytes.fromhex(h[2:]); off = int.from_bytes(b[32:64], "big"); ln = int.from_bytes(b[off:off + 32], "big")
    reason = b[off + 32:off + 32 + ln].decode("utf-8", "replace")
    return {"code": code, "reason": reason}
holders = sorted(nonzero, key=lambda w: -w["balance"])
frm = holders[0]["wallet"]
_rng = random.Random(2026121201)
rnd = "0x" + "".join(_rng.choice("0123456789abcdef") for _ in range(40))
reg_flag = lambda a: dec_uint(c(REG, "isWallet(address)", enc_addr(a))["result"]) == 1
gate = {"from_holder": frm, "random_outsider": rnd, "outsider_isWallet": reg_flag(rnd)}
gate["blocked_case"] = ptc(frm, rnd, 1)
ctrl = None
for h in holders[1:]:
    res = ptc(frm, h["wallet"], 1)
    if res.get("code") == 0: ctrl = {"to_holder": h["wallet"], "to_isWallet": reg_flag(h["wallet"]), **res}; break
gate["passing_control"] = ctrl
# raw transfer simulation (eth_call as the holder)
def simt(to):
    r = rpc(E, "eth_call", [{"from": frm, "to": T, "data": selector("transfer(address,uint256)") + enc_addr(to) + enc_uint(1)}, B])
    return {"reverted": "error" in r, "detail": (r.get("error") or {}).get("message") if "error" in r else r["result"]}
gate["eth_call_transfer_to_outsider"] = simt(rnd)
if ctrl: gate["eth_call_transfer_to_control_holder"] = simt(ctrl["to_holder"])
out["gate_test"] = gate
# Finality + cost samples
samples = []
for i in range(5):
    lat = rpc(E, "eth_getBlockByNumber", ["latest", False])["result"]; fin = rpc(E, "eth_getBlockByNumber", ["finalized", False])["result"]
    samples.append({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "latest": int(lat["number"], 16), "finalized": int(fin["number"], 16),
        "gap_blocks": int(lat["number"], 16) - int(fin["number"], 16), "gap_seconds": int(lat["timestamp"], 16) - int(fin["timestamp"], 16),
        "baseFee_gwei": int(lat.get("baseFeePerGas", "0x0"), 16) / 1e9})
    if i < 4: time.sleep(12)
gp = int(rpc(E, "eth_gasPrice", [])["result"], 16)
est_to = ctrl["to_holder"] if ctrl else holders[1]["wallet"]
eg = rpc(E, "eth_estimateGas", [{"from": frm, "to": T, "data": selector("transfer(address,uint256)") + enc_addr(est_to) + enc_uint(1)}])
gas = int(eg["result"], 16) if "result" in eg else None
rd = call(E, CHAINLINK_ETH_USD, "latestRoundData()")["result"]
eth_usd = int(rd[2 + 64:2 + 128], 16) / 1e8
out["finality_cost"] = {"samples": samples, "gasPrice_gwei": gp / 1e9, "buidl_transfer_gas_estimate": gas, "estimate_error": eg.get("error"),
    "fee_eth": (gas * gp / 1e18) if gas else None, "chainlink_eth_usd": eth_usd, "fee_usd": round(gas * gp / 1e18 * eth_usd, 4) if gas else None,
    "median_gap_blocks": sorted(s["gap_blocks"] for s in samples)[2], "median_gap_seconds": sorted(s["gap_seconds"] for s in samples)[2]}
out["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
json.dump(out, open(sys.argv[1], "w"), indent=2)
print(json.dumps({k: out[k] for k in ["pinned_block", "meta", "admin", "spy_holders", "spy_compliance_counters", "spy_registry_country_of_wallets", "spy_transfers", "gate_test", "finality_cost"]}, indent=1)[:9000])
