"""Proof C: Rayls Public Chain mainnet (chainId 72957). Read-only: eth_call / eth_getLogs / eth_estimateGas only, no keys, no tx.
Usage: python3 rayls_mainnet_check.py <out.json>"""
import json, sys, time, os
sys.path.insert(0, os.path.dirname(__file__))
from rpc import *
R = "https://mainnet-rpc.rayls.com"
X = "https://explorer.rayls.com/api/v2"
VAULT = "0x870c2c4cfAf895f55163385813164E5808AE7029"   # TokenOne TIDC02 (TKONE02), RwaVaultV3
PRE  = "0xa54f6ac333dC33EE1F315B758FF0508C756F66e0"   # holder from before the gate was plugged in (not attested)
ATT1 = "0xE6dfEdc5425EC7F61Af5D334EdDb990581037913"   # attested EOA (level 3)
ATT2 = "0x94bD10D7f58d02a4f01b9D45C52f1335df7A7892"   # attested Safe (level 1)
EIP1967_IMPL = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
TOKENS = {"USDr": "0x0000000000000000000000000000000000000400", "USDC.e": "0x9001dbe4D68d36ab87923A2a9Dfb0c745fd25001",
          "BRL1.p": "0xA069d3798FEAb32994aC5D98A9F011DA6024f334", "RLS": "0x07e17E17e17E17e17e17e17E17E17E17E17e17EA"}
ALGEBRA_POOL_SAMPLE = "0xBedf7A49D1fd34466A7C7693eb8d61DDe2439a04"
def now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def r(m, p): return rpc(R, m, p)
def ok(x): return x.get("result")
out = {"rpc": R, "explorer_api": X, "started_utc": now()}
out["chainId"] = int(ok(r("eth_chainId", [])), 16)
cv = r("web3_clientVersion", []); out["client_version"] = cv.get("result") or cv.get("error")
bn = int(ok(r("eth_blockNumber", [])), 16); B = hex(bn); out["pinned_block"] = bn
def c(to, sig, args=""): return call(R, to, sig, args, B)
def is_contract(a): return len(ok(r("eth_getCode", [a, B])) or "0x") > 2
# explorer stats
try:
    s = get_json(X + "/stats")
    out["explorer_stats"] = {k: s.get(k) for k in ["total_blocks", "total_transactions", "total_addresses", "transactions_today", "average_block_time", "gas_prices"]}
except Exception as e: out["explorer_stats"] = {"error": str(e)}
# --- 1. live gated RWA token: TKONE02 + ComplianceModuleV2
v = {"address": VAULT, "name": dec_string(ok(c(VAULT, "name()"))), "symbol": dec_string(ok(c(VAULT, "symbol()"))),
     "decimals": dec_uint(ok(c(VAULT, "decimals()"))), "asset": dec_addr(ok(c(VAULT, "asset()")))}
v["totalSupply"] = dec_uint(ok(c(VAULT, "totalSupply()"))) / 10**v["decimals"]
v["paused"] = dec_uint(ok(c(VAULT, "paused()"))) == 1
comp = dec_addr(ok(c(VAULT, "compliance()"))); v["compliance_proxy"] = comp
impl = "0x" + ok(r("eth_getStorageAt", [comp, EIP1967_IMPL, B]))[-40:]; v["compliance_implementation"] = impl
try:
    sc = get_json(f"{X}/smart-contracts/{impl}")
    v["compliance_impl_verified"] = {"name": sc.get("name"), "compiler": sc.get("compiler_version"), "verified_at": sc.get("verified_at"), "is_verified": sc.get("is_verified", True)}
except Exception as e: v["compliance_impl_verified"] = {"error": str(e)}
try:
    sv = get_json(f"{X}/smart-contracts/{VAULT}"); v["vault_verified"] = {"name": sv.get("name"), "compiler": sv.get("compiler_version"), "verified_at": sv.get("verified_at")}
except Exception as e: v["vault_verified"] = {"error": str(e)}
out["gated_token"] = v
# --- 2. role holders (RoleGranted / RoleRevoked logs on the vault and the compliance proxy)
RG = topic("RoleGranted(bytes32,address,address)"); RR = topic("RoleRevoked(bytes32,address,address)")
role_names = {}
for nm in ["DEFAULT_ADMIN_ROLE", "ISSUER_ROLE", "MANAGER_ROLE", "ENFORCER_ROLE", "ORACLE_ROLE", "PAUSER_ROLE"]:
    h = ok(c(VAULT, nm + "()"));
    if h: role_names[h] = nm
for nm in ["UPGRADER_ROLE"]:
    h = ok(c(comp, nm + "()"))
    if h: role_names[h] = nm
def creation_block(addr):
    try:
        a = get_json(f"{X}/addresses/{addr}"); txh = a.get("creation_transaction_hash") or a.get("creation_tx_hash")
        return int(ok(r("eth_getTransactionByHash", [txh]))["blockNumber"], 16)
    except Exception: return None
def holders(addr):
    cb = creation_block(addr)
    if cb is None: return {"error": "creation block not found"}
    logs = []; frm = cb
    while frm <= bn:
        to = min(frm + 99999, bn)
        lg = r("eth_getLogs", [{"address": addr, "fromBlock": hex(frm), "toBlock": hex(to), "topics": [[RG, RR]]}])
        if "error" in lg: return {"error": lg["error"], "at": frm}
        logs += lg["result"]; frm = to + 1
    st = {}
    for e in logs:
        role = role_names.get(e["topics"][1], e["topics"][1]); acct = "0x" + e["topics"][2][-40:]
        st[(role, acct)] = e["topics"][0] == RG
    res = {}
    for (role, acct), g in st.items():
        if g:
            # confirm live with hasRole at the pinned block
            rh = [k for k, n in role_names.items() if n == role]
            live = dec_uint(ok(c(addr, "hasRole(bytes32,address)", (rh[0][2:] if rh else role[2:]) + enc_addr(acct)))) == 1
            if live: res.setdefault(role, []).append({"account": acct, "is_contract": is_contract(acct)})
    return {"creation_block": cb, "scanned_to": bn, "log_events": len(logs), "live_holders": res}
out["role_holders"] = {"vault": holders(VAULT), "compliance_proxy": holders(comp)}
# eth_getLogs returned no RoleGranted events on this RPC, so also test hasRole directly for every address named in the
# vault constructor (admin / manager / oracle / enforcer, decoded from the verified creation input) and the deployer.
CANDIDATES = {"deployer_and_constructor_admin_oracle_enforcer": "0x14f918B1739E325ef588b725F1EE63c6215DB335",
              "constructor_manager": "0xc2ffea55357abe49c5ad4d7e8241f033ff4cc342"}
direct = {}
for scope, addr, roles in [("vault", VAULT, ["DEFAULT_ADMIN_ROLE", "ISSUER_ROLE", "MANAGER_ROLE", "ENFORCER_ROLE", "ORACLE_ROLE", "PAUSER_ROLE"]),
                           ("compliance_proxy", comp, ["DEFAULT_ADMIN_ROLE", "MANAGER_ROLE", "UPGRADER_ROLE"])]:
    for role in roles:
        rh = ok(c(addr, role + "()"))
        if not rh: continue
        for label, cand in CANDIDATES.items():
            if dec_uint(ok(c(addr, "hasRole(bytes32,address)", rh[2:] + enc_addr(cand)))) == 1:
                direct.setdefault(scope, {}).setdefault(role, []).append({"account": cand, "label": label, "is_contract": is_contract(cand)})
out["role_holders"]["direct_hasRole_checks"] = direct
out["role_holders"]["candidates_tested"] = CANDIDATES

# Safe check for any contract admin
for scope in [v for k, v in out["role_holders"].items() if k in ("vault", "compliance_proxy")] + list(direct.values()):
    for role, lst in (scope.get("live_holders", scope) if isinstance(scope, dict) else {}).items():
        for h in lst:
            if h["is_contract"]:
                th = c(h["account"], "getThreshold()"); ow = c(h["account"], "getOwners()")
                if th.get("result") and th["result"] != "0x":
                    h["safe_threshold"] = dec_uint(th["result"])
                    raw = bytes.fromhex(ow["result"][2:]); n = int.from_bytes(raw[32:64], "big")
                    h["safe_owners"] = ["0x" + raw[64+32*i+12:64+32*(i+1)].hex() for i in range(n)]
# --- 3. gate test with controls
g = {"wallets": {"pre_gate_holder": PRE, "attested_1": ATT1, "attested_2": ATT2}}
for k, a in g["wallets"].items():
    g.setdefault("eligibility", {})[k] = {"vault_canSend": dec_uint(ok(c(VAULT, "canSend(address)", enc_addr(a)))) == 1, "vault_canReceive": dec_uint(ok(c(VAULT, "canReceive(address)", enc_addr(a)))) == 1,
        "module_isKycApproved_global_flag": dec_uint(ok(c(comp, "isKycApproved(address)", enc_addr(a)))) == 1,
        "balance": dec_uint(ok(c(VAULT, "balanceOf(address)", enc_addr(a)))), "is_contract": is_contract(a)}
def can(a, b): return dec_uint(ok(c(VAULT, "canTransfer(address,address,uint256)", enc_addr(a) + enc_addr(b) + enc_uint(1)))) == 1
def sim(frm, to):
    data = selector("transfer(address,uint256)") + enc_addr(to) + enc_uint(1)
    x = rpc(R, "eth_call", [{"from": frm, "to": VAULT, "data": data}, B])
    if "error" in x: return {"reverted": True, "detail": x["error"].get("message"), "data": x["error"].get("data")}
    return {"reverted": False, "detail": x["result"]}
g["blocked_case"] = {"desc": "pre-gate holder -> attested wallet", "canTransfer": can(PRE, ATT1), "eth_call_transfer": sim(PRE, ATT1)}
g["blocked_case_reverse"] = {"desc": "attested wallet -> pre-gate holder", "canTransfer": can(ATT1, PRE), "eth_call_transfer": sim(ATT1, PRE)}
g["passing_control"] = {"desc": "attested -> attested", "canTransfer": can(ATT1, ATT2), "eth_call_transfer": sim(ATT1, ATT2)}
g["CannotTransfer_selector"] = selector("CannotTransfer(address,address,uint256,uint256)")
est = rpc(R, "eth_estimateGas", [{"from": ATT1, "to": VAULT, "data": selector("transfer(address,uint256)") + enc_addr(ATT2) + enc_uint(1)}, B])
g["passing_transfer_gas_estimate"] = dec_uint(est["result"]) if "result" in est else est
out["gate_test"] = g
# observer view: holders of the gated token are public on the Public Chain
try:
    hh = get_json(f"{X}/tokens/{VAULT}/holders")
    out["observer_view_public_chain"] = {"holders_listed_by_explorer": len(hh.get("items", [])),
        "balances_public": True, "note": "Public Chain is a public EVM: holders and balances of TKONE02 are readable by anyone, like on Ethereum. Shielding is a Private Network / Enygma feature, not a Public Chain feature."}
except Exception as e: out["observer_view_public_chain"] = {"error": str(e)}
# --- 4. DEX / liquidity side
liq = {}
fac = dec_addr(ok(c(ALGEBRA_POOL_SAMPLE, "factory()")) or "0x"); liq["algebra_factory"] = fac
pools = {}
if fac:
    for nm, t in TOKENS.items():
        p = dec_addr(ok(c(fac, "poolByPair(address,address)", enc_addr(VAULT) + enc_addr(t))) or "0x")
        pools["TKONE02/" + nm] = p
liq["tkone02_pools"] = pools
liq["vault_redemption_side"] = {"asset": v["asset"], "asset_symbol": dec_string(ok(c(v["asset"], "symbol()"))),
    "totalAssets": dec_uint(ok(c(VAULT, "totalAssets()"))) / 10**(dec_uint(ok(c(v["asset"], "decimals()"))) or 18)}
liq["tkone02_has_any_pool"] = any(p and int(p, 16) != 0 for p in pools.values())
gen = {}
names = list(TOKENS.items())
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        p = dec_addr(ok(c(fac, "poolByPair(address,address)", enc_addr(names[i][1]) + enc_addr(names[j][1]))) or "0x")
        if p and int(p, 16) != 0: gen[names[i][0] + "/" + names[j][0]] = {"pool": p, "liquidity": dec_uint(ok(c(p, "liquidity()")))}
liq["general_pools"] = gen
if gen:
    ALGEBRA_POOL_SAMPLE = max(gen.values(), key=lambda x: x["liquidity"] or 0)["pool"]
t0 = dec_addr(ok(c(ALGEBRA_POOL_SAMPLE, "token0()"))); t1 = dec_addr(ok(c(ALGEBRA_POOL_SAMPLE, "token1()")))
def bal(t, a):
    x = ok(c(t, "balanceOf(address)", enc_addr(a))); d = dec_uint(ok(c(t, "decimals()")))
    return {"token": t, "symbol": dec_string(ok(c(t, "symbol()"))), "balance": (dec_uint(x) or 0) / 10**(d or 18)}
liq["deepest_general_pool"] = {"address": ALGEBRA_POOL_SAMPLE, "token0": bal(t0, ALGEBRA_POOL_SAMPLE), "token1": bal(t1, ALGEBRA_POOL_SAMPLE),
    "liquidity": dec_uint(ok(c(ALGEBRA_POOL_SAMPLE, "liquidity()")))}
liq["note"] = "TKONE02 is a gated RWA vault share: it is redeemed against its asset through the vault, not traded on an open AMM. General EVM liquidity (Algebra pools, SwapRouter) exists on the same chain."
out["liquidity"] = liq
# --- 5. finality + cost, 10 samples
samples = []
for i in range(10):
    lt = ok(r("eth_getBlockByNumber", ["latest", False])); fn = ok(r("eth_getBlockByNumber", ["finalized", False]))
    l, f = int(lt["number"], 16), int(fn["number"], 16)
    samples.append({"utc": now(), "latest": l, "finalized": f, "gap_blocks": l - f,
        "gap_seconds": int(lt["timestamp"], 16) - int(fn["timestamp"], 16), "baseFee_gwei": int(lt.get("baseFeePerGas", "0x0"), 16) / 1e9})
    time.sleep(2.5)
gp = int(ok(r("eth_gasPrice", [])), 16)
gaps = sorted(s["gap_blocks"] for s in samples)
ts = [int(ok(r("eth_getBlockByNumber", [hex(samples[-1]["latest"] - k), False]))["timestamp"], 16) for k in range(0, 21)]
out["finality_cost"] = {"samples": samples, "median_gap_blocks": gaps[len(gaps)//2], "max_gap_blocks": gaps[-1],
    "avg_block_time_s_last20": round((ts[0] - ts[-1]) / 20, 3),
    "gasPrice_gwei": gp / 1e9, "gas_token": "USDr (USD-denominated native gas token)",
    "native_transfer_gas": 21000, "native_transfer_fee_usdr": 21000 * gp / 1e18,
    "tkone02_transfer_gas_estimate": g["passing_transfer_gas_estimate"] if isinstance(g["passing_transfer_gas_estimate"], int) else None}
if out["finality_cost"]["tkone02_transfer_gas_estimate"]:
    out["finality_cost"]["tkone02_transfer_fee_usdr"] = out["finality_cost"]["tkone02_transfer_gas_estimate"] * gp / 1e18
# --- 6. what is live where (docs-sourced, not measured here)
out["product_status"] = {
    "Rayls Public Chain": {"status": "mainnet live (measured above, chainId 72957)", "visibility": "public EVM: balances and transfers readable by anyone", "source": "https://docs.rayls.com/docs/a-warm-intro-do-rayls-public-chain"},
    "Rayls Private Network / Enygma Sovereign": {"status": "live (per Rayls docs and Rayls Rail guidance)", "visibility": "per-institution private EVM ledgers; shielded from the public, not from the auditor", "source": "https://docs.rayls.com/docs/connecting-rayls-sovereign-to-the-public-chain", "measured_here": False},
    "Enygma Public": {"status": "testnet pilot", "visibility": "shielded payments on the public chain, auditor view", "source": "https://www.rayls.com/blog/rayls-enygma-public-testnet-pilot", "measured_here": False},
    "BN254_note": "Enygma's zero-knowledge proofs use the BN254 curve. In Dec 2026 an Ethereum Foundation advisory flagged BN254's security margin; Rayls added editor's notes to its Enygma posts. Enygma is not described as post-quantum here. Nothing in this check depends on BN254."}
out["what_this_does_not_prove"] = ["KYC quality or who stands behind a wallet (eligibility here is the per-asset allowlist enforced by canTransfer)", "legal/regulatory compliance of the issuer",
    "anything about Private Network / Enygma confidentiality (not measured here)", "liquidity depth or price of any token"]
out["finished_utc"] = now()
json.dump(out, open(sys.argv[1], "w"), indent=2)
print(json.dumps({k: out[k] for k in ["chainId", "pinned_block"]}), "gate:", g["blocked_case"]["canTransfer"], g["passing_control"]["canTransfer"])
