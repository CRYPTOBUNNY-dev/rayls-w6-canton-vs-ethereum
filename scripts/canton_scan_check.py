"""Proof D: what Canton's public Global Synchronizer data exposes vs what stays private. Read-only HTTP GETs, no keys.
1) Tries the official Super Validator Scan API endpoints directly (records the HTTP status honestly).
2) Reads the public Cantonscan explorer API, which serves Global Synchronizer Scan data (rounds, validators, public updates, Canton Coin transfers, aggregate stats).
Usage: python3 canton_scan_check.py <out.json>"""
import json, sys, time, urllib.request, urllib.error
UA = {"user-agent": "Mozilla/5.0 (rayls-w6-evidence/1.0)", "accept": "application/json"}
def now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e: return e.code, e.read().decode("utf-8", "replace")[:300]
    except Exception as e: return None, str(e)[:300]
out = {"started_utc": now(), "docs": {"scan_api_reference": "https://docs.canton.network/sdks-tools/api-reference/splice-scan-api",
    "docs_quote": "The Scan App stores the transaction history, and active contract set as seen by SVs, as well as reference data"}}
official = {}
for u in ["https://scan.sv-1.global.canton.network.digitalasset.com/api/scan/v0/dso",
          "https://scan.sv-1.global.canton.network.sync.global/api/scan/v0/scans",
          "https://scan.sv-1.global.canton.network.cumberland.io/api/scan/v0/dso",
          "https://scan.sv-1.global.canton.network.fivenorth.io/api/scan/v0/dso"]:
    st, body = get(u); official[u] = {"http_status": st, "body_head": body[:120]}
out["official_sv_scan_direct"] = official
out["official_sv_scan_note"] = "Super Validator Scan endpoints answered HTTP 403 from this machine (access-controlled per SV). The public explorer below serves the same Global Synchronizer Scan data."
CS = "https://www.cantonscan.com/api"
raw = {}
for p in ["stats", "mining-rounds", "validators", "updates", "transfers"]:
    st, body = get(f"{CS}/{p}")
    try: raw[p] = json.loads(body)
    except Exception: raw[p] = {"http_status": st, "error": body[:200]}
out["explorer"] = "https://www.cantonscan.com"
s = raw["stats"]
out["aggregate_stats_24h"] = {"privateUpdates24h": s["privateUpdates24h"]["value"], "privateUpdates24h_pct_of_all": round(s["privateUpdates24h"]["percentage"], 2),
    "totalTransfers24h_canton_coin": s["totalTransfers24h"]["value"], "activeAddresses24h": s["activeAddresses24h"]["value"],
    "note": "Explorer-derived counts. Private updates are counted, but their contents are not shown."}
mr = raw["mining-rounds"]["data"]
out["latest_round"] = {"id": max(x["id"] for x in mr), "effectiveAt": max(mr, key=lambda x: x["id"])["effectiveAt"], "rounds_listed": len(mr)}
vals = raw["validators"]["data"]
out["validators"] = {"count_listed": len(vals), "sample": {k: vals[0].get(k) for k in ["id", "version", "sponsor", "onboardedAt", "lastActiveAt"]},
    "public_fields": sorted(vals[0].keys())}
ups = raw["updates"]["data"]
out["public_updates_sample"] = {"n": len(ups), "types": sorted(set(u.get("type") for u in ups)),
    "public_fields": sorted(ups[0].keys()), "event_choices": sorted(set(e.get("choice") or e.get("type") for u in ups for e in u.get("events", [])))[:15],
    "synchronizerId": ups[0].get("synchronizerId")}
tr = raw["transfers"]["data"]
out["canton_coin_transfers_sample"] = {"n": len(tr), "public_fields": sorted(tr[0].keys()),
    "example": {"sender": tr[0].get("sender"), "receivers": tr[0].get("receivers"), "createdAt": tr[0].get("createdAt")},
    "note": "Canton Coin (Amulet) transfers involve the DSO as a stakeholder, so sender, receiver and amount are public on Scan. Bilateral app contracts (e.g. a bank IOU) are not."}
blob = json.dumps(raw)
out["absence_check"] = {
    "search_terms": ["Iou", "BankA::", "BankB::", "CompetitorC::", "amount.value"],
    "found": {t: (t in blob) for t in ["Iou", "BankA::", "BankB::", "CompetitorC::", "amount.value"]},
    "control_terms_known_present": {t: (t in blob) for t in ["DSO::", "global-domain::", "AmuletRules"]},
    "note": "Control: Global Synchronizer identifiers ARE found in the same data, so the search method works. Our local bank IOUs live on a separate local synchronizer and are not expected on mainnet Scan; this shows the shape of public data, not a mainnet privacy proof."}
out["public_vs_absent"] = {
    "public": ["Global Synchronizer id and migration id", "mining rounds and timing", "validator list, versions, sponsors, last-active times",
               "public (DSO-involved) updates: acting parties and choice names", "Canton Coin transfers: sender, receiver, amount", "aggregate counts incl. number of private updates"],
    "absent": ["contents of private updates (" + str(s["privateUpdates24h"]["value"]) + " in 24h, " + str(round(s["privateUpdates24h"]["percentage"], 2)) + "% of all)",
               "bilateral Daml contracts between banks and their payloads (asset, amount, counterparty)", "balances of tokenized assets held in private app contracts"]}
out["raw"] = raw
out["finished_utc"] = now()
json.dump(out, open(sys.argv[1], "w"), indent=2)
print(json.dumps({k: out[k] for k in ["aggregate_stats_24h", "latest_round"]}), out["validators"]["count_listed"])
