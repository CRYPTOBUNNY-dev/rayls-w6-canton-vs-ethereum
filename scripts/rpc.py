"""Minimal JSON-RPC helpers (stdlib only). Read-only: eth_call / eth_getLogs / eth_getBlockByNumber etc."""
import json, time, urllib.request, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from keccak import keccak256, selector
UA = {"content-type": "application/json", "user-agent": "rayls-w6-evidence/1.0"}
def rpc(url, method, params, retries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, data=body, headers=UA)
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read())
            if "error" in d: return {"error": d["error"]}
            return {"result": d["result"]}
        except Exception as e:
            last = str(e); time.sleep(1.5 * (i + 1))
    return {"error": {"message": last}}
def get_json(url):
    req = urllib.request.Request(url, headers={"user-agent": "rayls-w6-evidence/1.0", "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())
def enc_addr(a): return a.lower().replace("0x", "").rjust(64, "0")
def enc_uint(v): return hex(int(v))[2:].rjust(64, "0")
def call(url, to, sig, args="", block="latest"):
    data = selector(sig) + args
    return rpc(url, "eth_call", [{"to": to, "data": data}, block])
def dec_uint(h): return int(h, 16) if h and h != "0x" else None
def dec_addr(h): return "0x" + h[-40:] if h and len(h) >= 42 else None
def dec_string(h):
    try:
        b = bytes.fromhex(h[2:]); off = int.from_bytes(b[0:32], "big"); ln = int.from_bytes(b[off:off+32], "big")
        return b[off+32:off+32+ln].decode("utf-8", "replace")
    except Exception: return None
def topic(sig): return "0x" + keccak256(sig.encode()).hex()
