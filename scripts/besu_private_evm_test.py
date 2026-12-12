"""Proof G: local single-node Hyperledger Besu 26.11.3 (QBFT, 1 validator) private EVM bank-ledger test.
Labelled honestly: this is LOCAL Besu on loopback, NOT Rayls's proprietary Private Network binary. It benchmarks the
private-EVM half of a 'Canton + private Besu' stack (as in DTCC's Oct 28 2026 announcement).
Needs: Besu 26.11.3 + JDK 25 (in /workspace/rayls-w6-feasibility), solc 0.8.24, python eth-account.
Throwaway keys are derived from fixed test labels (local chain only, no value) and are never printed.
Usage: <venv>/python besu_private_evm_test.py <out.json> <log_out>"""
import json, sys, os, time, subprocess, hashlib, socket, shutil, urllib.request, statistics, signal
from eth_account import Account
from eth_utils import to_checksum_address
HERE = os.path.dirname(os.path.abspath(__file__))
FEAS = "/workspace/rayls-w6-feasibility"
BESU = f"{FEAS}/besu-26.11.3/bin/besu"; JAVA_HOME = f"{FEAS}/j25/jdk-25.0.5.1+2"
SOLC = os.path.expanduser("~/.solcx/solc-v0.8.24")
RUN = f"{FEAS}/besu-proofG-run"; PORT = 18545; P2P = 30399
URL = f"http://127.0.0.1:{PORT}"
OUT, LOG = sys.argv[1], sys.argv[2]
now = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def rpc(m, p, url=URL, timeout=15):
    req = urllib.request.Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read())
key = lambda label: Account.from_key(hashlib.sha256(("w6-proofG-local-only:" + label).encode()).digest())
admin, bankA, bankB, compC, auditor = [key(x) for x in ["admin", "bankA", "bankB", "competitorC", "auditor"]]
roles = {"admin": admin.address, "bankA": bankA.address, "bankB": bankB.address, "competitorC": compC.address, "auditor": auditor.address}
out = {"label": "LOCAL single-node Hyperledger Besu 26.11.3 (QBFT, 1 validator, loopback only). NOT Rayls's proprietary Private Network binary.",
       "started_utc": now(), "roles": roles}
# 1) fresh chain config
shutil.rmtree(RUN, ignore_errors=True); os.makedirs(RUN)
alloc = {a[2:]: {"balance": "0x3635c9adc5dea00000"} for a in roles.values()}  # 1000 test ether each (gas is free anyway)
cfg = {"genesis": {"config": {"chainId": 2026121, "berlinBlock": 0, "londonBlock": 0, "shanghaiTime": 0, "zeroBaseFee": True,
        "qbft": {"blockperiodseconds": 1, "epochlength": 30000, "requesttimeoutseconds": 4}}, "nonce": "0x0", "timestamp": "0x0", "gasLimit": "0x1fffffffffffff",
        "difficulty": "0x1", "mixHash": "0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365", "coinbase": "0x0000000000000000000000000000000000000000", "alloc": alloc},
       "blockchain": {"nodes": {"generate": True, "count": 1}}}
json.dump(cfg, open(f"{RUN}/cfg.json", "w"))
env = dict(os.environ, JAVA_HOME=JAVA_HOME, PATH=f"{JAVA_HOME}/bin:" + os.environ["PATH"])
subprocess.run([BESU, "operator", "generate-blockchain-config", f"--config-file={RUN}/cfg.json", f"--to={RUN}/net", "--private-key-file-name=key"], env=env, check=True, capture_output=True, timeout=120)
kd = os.path.join(RUN, "net/keys", os.listdir(f"{RUN}/net/keys")[0]); os.makedirs(f"{RUN}/data")
shutil.copy(f"{kd}/key", f"{RUN}/data/key")
logf = open(LOG, "w")
cmd = [BESU, f"--data-path={RUN}/data", f"--genesis-file={RUN}/net/genesis.json", "--rpc-http-enabled", "--rpc-http-host=127.0.0.1", f"--rpc-http-port={PORT}",
       "--rpc-http-api=ETH,NET,WEB3,QBFT", "--host-allowlist=*", "--min-gas-price=0", "--discovery-enabled=false", f"--p2p-port={P2P}", "--p2p-host=127.0.0.1",
       "--data-storage-format=BONSAI", "--logging=INFO"]
t0 = time.time(); proc = subprocess.Popen(cmd, env=env, stdout=logf, stderr=subprocess.STDOUT)
out["besu_cmd"] = " ".join(c.replace(RUN, "<run>").replace(FEAS, "<feas>") for c in cmd)
try:
    v = None
    for _ in range(120):
        try:
            v = rpc("web3_clientVersion", [], timeout=3)["result"]
            if int(rpc("eth_blockNumber", [])["result"], 16) >= 1: break
        except Exception: pass
        time.sleep(1)
    out["client_version"] = v; out["startup_seconds"] = round(time.time() - t0, 1)
    out["chainId"] = int(rpc("eth_chainId", [])["result"], 16)
    # 2) compile + deploy
    src = os.path.join(HERE, "besu", "PrivateBankToken.sol")
    comp = json.loads(subprocess.run([SOLC, "--combined-json", "abi,bin", "--optimize", src], capture_output=True, text=True, check=True).stdout)
    c = [v for k, v in comp["contracts"].items() if k.endswith(":PrivateBankToken")][0]
    out["solc"] = subprocess.run([SOLC, "--version"], capture_output=True, text=True).stdout.strip().splitlines()[-1]
    nonces = {}
    def send(acct, to, data, gas=None):
        n = nonces.get(acct.address)
        if n is None: n = int(rpc("eth_getTransactionCount", [acct.address, "pending"])["result"], 16)
        tx = {"chainId": out["chainId"], "nonce": n, "gasPrice": 0, "gas": gas or 3_000_000, "data": data, "value": 0}
        if to: tx["to"] = to_checksum_address(to)
        raw = Account.sign_transaction(tx, acct.key).raw_transaction.hex()
        ts = time.time(); h = rpc("eth_sendRawTransaction", ["0x" + raw.removeprefix("0x")])
        if "error" in h: return {"send_error": h["error"]}
        nonces[acct.address] = n + 1; h = h["result"]
        while True:
            r = rpc("eth_getTransactionReceipt", [h])["result"]
            if r: break
            time.sleep(0.05)
        return {"tx": h, "status": int(r["status"], 16), "gasUsed": int(r["gasUsed"], 16), "block": int(r["blockNumber"], 16), "submit_to_receipt_ms": round((time.time() - ts) * 1000, 1), "logs": r["logs"]}
    sel = lambda sig: __import__("eth_utils").keccak(text=sig)[:4].hex() if False else None
    from eth_utils import keccak
    S = lambda sig: keccak(text=sig)[:4].hex()
    A = lambda a: a.lower()[2:].rjust(64, "0"); U = lambda v: hex(v)[2:].rjust(64, "0")
    dep = send(admin, None, "0x" + c["bin"] + A(auditor.address))
    rc = rpc("eth_getTransactionReceipt", [dep["tx"]])["result"]; T = rc["contractAddress"]
    out["contract"] = {"address": T, "deploy_status": dep["status"], "deploy_gas": dep["gasUsed"]}
    ec = lambda frm, data: rpc("eth_call", [{"from": frm, "to": T, "data": data}, "latest"])
    for w in (bankA, bankB): send(admin, T, "0x" + S("setApproved(address,bool)") + A(w.address) + U(1))
    mint = send(admin, T, "0x" + S("mint(address,uint256)") + A(bankA.address) + U(1_000_000 * 10**18))
    # 3) gate tests: passing control, then blocked cases (eth_call AND real on-chain tx with receipts)
    xfer = lambda to, v: "0x" + S("transfer(address,uint256)") + A(to) + U(v)
    passing = send(bankA, T, xfer(bankB.address, 250_000 * 10**18))
    call_to_C = ec(bankA.address, xfer(compC.address, 10**18))
    tx_to_C = send(bankA, T, xfer(compC.address, 10**18), gas=200_000)
    call_from_C = ec(compC.address, xfer(bankB.address, 10**18))
    tx_from_C = send(compC, T, xfer(bankB.address, 10**18), gas=200_000)
    nap = S("NotApproved(address,address)")
    can = lambda f, t: int(ec(roles["admin"], "0x" + S("canTransfer(address,address)") + A(f) + A(t))["result"], 16) == 1
    out["gate_test"] = {
        "passing_control_bankA_to_bankB": {"status": passing["status"], "gasUsed": passing["gasUsed"], "tx": passing["tx"], "canTransfer": can(bankA.address, bankB.address)},
        "blocked_bankA_to_competitorC": {"canTransfer": can(bankA.address, compC.address), "eth_call_reverted": "error" in call_to_C,
            "revert_selector": (call_to_C.get("error") or {}).get("data", "")[:10], "onchain_status": tx_to_C["status"], "onchain_gasUsed": tx_to_C["gasUsed"], "tx": tx_to_C["tx"]},
        "blocked_competitorC_to_bankB": {"canTransfer": can(compC.address, bankB.address), "eth_call_reverted": "error" in call_from_C,
            "revert_selector": (call_from_C.get("error") or {}).get("data", "")[:10], "onchain_status": tx_from_C["status"], "onchain_gasUsed": tx_from_C["gasUsed"], "tx": tx_from_C["tx"]},
        "NotApproved_selector": "0x" + nap}
    # 4) auditor view (auditor is given node RPC access): reads every balance + every Transfer log
    bal = lambda w: int(ec(auditor.address, "0x" + S("balanceOf(address)") + A(w))["result"], 16) / 1e18
    tlogs = rpc("eth_getLogs", [{"address": T, "fromBlock": "0x0", "toBlock": "latest", "topics": ["0x" + keccak(text="Transfer(address,address,uint256)").hex()]}])["result"]
    out["auditor_view_with_node_access"] = {"balances": {k: bal(roles[k]) for k in ["bankA", "bankB", "competitorC"]},
        "auditor_address_onchain": "0x" + ec(auditor.address, "0x" + S("auditor()"))["result"][-40:], "transfer_events_visible": len(tlogs)}
    # 5) network-level privacy: RPC bound to loopback; try the box's own non-loopback IP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("10.255.255.255", 1)); ip = s.getsockname()[0]; s.close()
    except Exception: ip = None
    reach = None
    if ip and not ip.startswith("127."):
        try: rpc("eth_blockNumber", [], url=f"http://{ip}:{PORT}", timeout=3); reach = True
        except Exception as e: reach = False
    out["network_access"] = {"rpc_bound_to": "127.0.0.1", "reachable_on_loopback": True, "box_non_loopback_ip_tested": ip is not None, "reachable_on_non_loopback_ip": reach,
        "note": "Private Besu privacy here comes from who can reach the node (network access control), not from encryption: anyone with node RPC access, like the auditor, reads everything."}
    # 6) finality + gas: 20 sequential transfers; QBFT gives immediate finality (finalized tag == block once included)
    lat, gas, fin = [], [], []
    for i in range(20):
        r = send(bankA, T, xfer(bankB.address, 10**18)); lat.append(r["submit_to_receipt_ms"]); gas.append(r["gasUsed"])
        f = rpc("eth_getBlockByNumber", ["finalized", False]); l = rpc("eth_getBlockByNumber", ["latest", False])
        fin.append({"tx_block": r["block"], "latest": int(l["result"]["number"], 16), "finalized": int(f["result"]["number"], 16) if f.get("result") else None, "finalized_error": f.get("error")})
    out["finality_cost"] = {"transfers": 20, "median_submit_to_receipt_ms": statistics.median(lat), "min_ms": min(lat), "max_ms": max(lat),
        "blockperiodseconds": 1, "transfer_gasUsed_median": int(statistics.median(gas)), "gasPrice": 0, "fee_per_transfer": 0,
        "finalized_tag_supported_by_besu_qbft": any(x["finalized"] is not None for x in fin),
        "tx_included_in_latest_block_when_receipt_returned": sum(1 for x in fin if x["latest"] >= x["tx_block"]),
        "qbft_validators": len(rpc("qbft_getValidatorsByBlockNumber", ["latest"]).get("result") or []),
        "finality_model": "QBFT is a BFT protocol with immediate finality: a block is final once the validators commit it (no reorgs), so the receipt time is the finality time. Besu does not serve the 'finalized' block tag on this QBFT chain (returns Unknown block), recorded in samples.",
        "samples": fin[:5],
        "note": "Local loopback, 1 validator, 1 s block period: latency is mostly waiting for the next block. Not a WAN or multi-validator number. Gas is free (min-gas-price 0), typical for private networks."}
finally:
    proc.send_signal(signal.SIGTERM)
    try: proc.wait(timeout=60); out["besu_stopped_cleanly"] = proc.returncode in (0, 143)
    except subprocess.TimeoutExpired: proc.kill(); out["besu_stopped_cleanly"] = False
    out["besu_exit_code"] = proc.returncode
    logf.close(); out["finished_utc"] = now()
    json.dump(out, open(OUT, "w"), indent=2)
g = out.get("gate_test", {}); f = out.get("finality_cost", {})
print(json.dumps({"client": out.get("client_version"), "chain": out.get("chainId"), "contract": out.get("contract"), "gate": g, "auditor": out.get("auditor_view_with_node_access"),
  "net": out.get("network_access"), "fin": {k: v for k, v in f.items() if k not in ("samples",)}, "stopped": out.get("besu_stopped_cleanly"), "exit": out.get("besu_exit_code")}, indent=0))
