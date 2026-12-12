#!/usr/bin/env python3
"""One-command verifier for the Q4 'Canton vs Ethereum for banks' evidence package (9 proofs, A to I).
  python3 verify.py            -> checks every SHA-256 in SHA256SUMS.txt and every claim in claim_ledger.json
  python3 verify.py --rebuild  -> regenerates SHA256SUMS.txt (evidence/, scripts/, claim_ledger.json)
Stdlib only. Exit code 0 only if everything passes."""
import hashlib, json, os, re, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""): h.update(b)
    return h.hexdigest()
def files():
    out = []
    for d in ["evidence", "scripts"]:
        for dp, dn, fn in os.walk(os.path.join(ROOT, d)):
            dn[:] = [x for x in dn if x != "__pycache__"]
            out += [os.path.relpath(os.path.join(dp, f), ROOT) for f in fn if not f.endswith(".pyc")]
    out.append("claim_ledger.json")
    return sorted(out)
def get(obj, path):
    for part in re.split(r"(?<!\\)\.", path):
        part = part.replace("\\.", ".")
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj
if "--rebuild" in sys.argv:
    with open(os.path.join(ROOT, "SHA256SUMS.txt"), "w") as f:
        for p in files(): f.write(f"{sha(os.path.join(ROOT, p))}  {p}\n")
    print("SHA256SUMS.txt rebuilt:", len(files()), "files"); sys.exit(0)
ok = fail = 0
listed = set()
for line in open(os.path.join(ROOT, "SHA256SUMS.txt")):
    h, p = line.rstrip("\n").split("  ", 1); listed.add(p)
    good = os.path.exists(os.path.join(ROOT, p)) and sha(os.path.join(ROOT, p)) == h
    ok += good; fail += not good
    print(("PASS" if good else "FAIL"), "hash ", p)
for p in files():
    if p not in listed: fail += 1; print("FAIL unlisted", p)
cache = {}
def load(f):
    if f not in cache:
        p = os.path.join(ROOT, f)
        cache[f] = json.load(open(p)) if f.endswith(".json") else open(p, encoding="utf-8", errors="replace").read()
    return cache[f]
# ops: eq / startswith (JSON path), len (length of the list or dict at a JSON path),
#      contains (raw text file includes the expected string), count (times the "path" string occurs in a text file)
for c in json.load(open(os.path.join(ROOT, "claim_ledger.json")))["claims"]:
    try:
        d, op = load(c["file"]), c["op"]
        if op == "contains": good = c["expected"] in d; v = good
        elif op == "count": v = d.count(c["path"]); good = v == c["expected"]
        elif op == "len": v = len(get(d, c["path"])); good = v == c["expected"]
        elif op == "eq": v = get(d, c["path"]); good = v == c["expected"]
        elif op == "startswith": v = get(d, c["path"]); good = str(v).startswith(str(c["expected"]))
        else: v, good = "unknown op " + op, False
    except Exception as e: v, good = repr(e), False
    ok += good; fail += not good
    print(("PASS" if good else "FAIL"), "claim", c["id"], "-", c["claim"], "=", v if not isinstance(v, str) or len(v) < 60 else v[:60] + "...")
total = ok + fail
print(f"\nRESULT: {ok}/{total} checks passed ({100*ok/total:.0f}%)", "-> ALL PASS" if fail == 0 else "-> FAILURES")
sys.exit(0 if fail == 0 else 1)
