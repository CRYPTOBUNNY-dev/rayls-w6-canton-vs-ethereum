#!/usr/bin/env python3
"""Print a short, human-readable summary of the archived evidence (read-only; reads the JSON files, changes nothing).
Usage: python3 show_proofs.py canton | ethrayls | raylspn | raylspn2"""
import json, sys, os
ROOT = os.path.dirname(os.path.abspath(__file__))
def j(p): return json.load(open(os.path.join(ROOT, p)))
def canton():
    for p in ("pass1", "pass2"):
        d = j(f"evidence/canton/{p}.json")
        print(f"{p}: BankA={d['bankA_party_acs_iou_count']}/10  BankB={d['bankB_party_acs_iou_count']}/10  CompetitorC={d['competitorC_party_acs_count']}/10")
        print(f"       C node (all parties)={d['competitorC_node_operator_acs_all_count']}  C control seen={d['competitorC_sees_control_contract']}  BankA host reads={d['bankA_node_operator_acs_all_count']}")
        print(f"       median submit->commit {d['latency_submit_to_commit']['median_ms']} ms (local loopback)")
def raylspn():
    d = j("evidence/rayls/rayls_private_network_check.json"); r1 = j("evidence/rayls/run1_rayls_private_network_check.json")
    a, c, b, au, lat = d["a_bankA_to_bankB"], d["b_competitor_C_spy"], d["b_control_same_spy_on_bankB"], d["d_auditor_view"], d["e_latency_local_loopback_NOT_WAN"]
    ids = d["chain_ids"]
    print(f"RAYLS PN  CLI v2.1.0  Axyl A={ids['A']} B={ids['B']} C={ids['C']}  Hub={ids['PNH']}  public=7331 (local)")
    print(f"  A->B  tx {a['tx_hash'][:10]}...{a['tx_hash'][-4:]}  block {a['block']}  B mirror {a['mirror_token_on_B'][:10]}...{a['mirror_token_on_B'][-4:]}  B bal {a['bankB_balance_on_B']}")
    print(f"  Competitor C node: {c['raw_block_scan_txs']} txs scanned, {len(c['raw_block_scan_hits'])} hits, tx found={c['tx_lookups'][a['tx_hash']]['eth_getTransactionByHash_found']}, detected={c['detected_anything']}")
    print(f"  Hub: {len(d['a_pnh_window']['txs'])} txs in window, {d['summary']['pnh_plaintext_hits_for_bankB_address']} plaintext Bank B address hits")
    ctl = r1["c_passing_control_spy_on_C"]["raw_block_scan_hits"][1]
    print(f"  control: Bank B node detected={b['detected_anything']} (bal {b['balanceOf_on_local_mirror']['0x22ADc52CbE984F11e528d3d2F6389406d961AaC1']}); run1 C block {ctl['block']} tx {ctl['tx'][:10]}... own addr")
    t = au["audit_tokens"]["data"][0]; cs = {x["participantId"]: x["balance"] for x in t["circulatingSupply"]}
    p0 = au["audit_participants"][0]
    print(f"  Auditor chain {p0['chainId']} ({p0['role']}): supply {t['totalSupply']}  A={cs['12345']}  B={cs['12346']}  parties={len(au['audit_participants'])}")
    e = lat["end_to_end_A_submit_to_B_balance_s"]; r = lat["A_local_receipt_s"]
    print(f"  latency (local loopback, not WAN): A->B {e['min']}/{e['median']:.2f}/{e['max']} s  A confirm {r['min']:.2f}-{r['max']:.2f} s")
def raylspn2():
    d = j("evidence/rayls/rayls_private_network_pass2_bridge.json"); a1 = j("evidence/rayls/attempt1_pass2_bridge_gate_revert.json")
    m, s, l2 = d["selective_visibility_matrix"], d["supply_conservation"], d["leg2_private_A_to_public"]
    lat = d["leg1_private_A_to_B"]["latency_local_loopback_NOT_WAN"]["end_to_end_B_s"]
    ok = sum(t["status"] for t in a1["leg1_private_A_to_B"]["transfers"] + d["leg1_private_A_to_B"]["transfers"])
    g = a1["leg2_private_A_to_public"]; rel = d["leg2_public_chain_delivery_txs"][0]["from"]
    print(f"RAYLS PN #2  clean deploy 2, CLI v2.1.0  private A->B {ok}/6 ok  B bal {m['B_12346']['bankB_priv_balance']:,}  ({lat['min']}/{lat['median']}/{lat['max']} s, local loopback)")
    print(f"  gate onlyRegisteredUsers: {g['tx_hash'][:10]}... status {g['status']} ({d['compliance_gate_negative_control']['gas_used']:,} gas) -> approve -> {l2['tx_hash'][:10]}... status {l2['status']}")
    print(f"  bridge A->7331: {l2['amount']:,} arrived in {l2['latency_end_to_end_PUB_s']} s via relayer {rel[:6]}...{rel[-4:]}")
    print(f"  A    12345: private txs {m['A_12345']['private_leg_txs_found']}/3  bridge tx {m['A_12345']['bridge_tx_found']}")
    print(f"  B    12346: Bank B hits {m['B_12346']['hits_bankB_priv']}  public recipient hits {m['B_12346']['hits_pub_recip']}")
    print(f"  C    12347: tx lookups {m['C_12347']['tx_lookups_found']}  Bank B hits {m['C_12347']['hits_bankB_priv']}/{m['C_12347']['txs_scanned']} txs  public hits {m['C_12347']['hits_pub_recip']}")
    print(f"  PUB   7331: mirror supply {m['PUB_7331']['mirror_totalSupply']:,}  Bank B hits {m['PUB_7331']['hits_bankB_priv']}/{m['PUB_7331']['txs_scanned']}  137,421 hits {m['PUB_7331']['amount_word_hits_priv_amount']}  control {m['PUB_7331']['hits_pub_recip_positive_control']}")
    print(f"  Hub   1337: plaintext hits {m['PNH_1337']['hits_bankB_priv_plaintext']}+{m['PNH_1337']['hits_pub_recip_plaintext']} in {m['PNH_1337']['txs_in_window']} txs (metadata visible)")
    cs = {x["participantId"]: int(x["balance"]) for x in d["auditor_view"]["audit_tokens"]["data"][0]["circulatingSupply"]}
    print(f"  Auditor 999: {m['AUDITOR_999']['transactions_total']} records  A={cs['12345']:,}  B={cs['12346']:,}  public recipient listed={m['AUDITOR_999']['pub_recip']}")
    print(f"  supply: {s['A_operator_left']:,} + {s['PUB_mirror_totalSupply']:,} locked/mirrored + {s['B_mirror_totalSupply']:,} = {s['A_left_plus_B_plus_PUB']:,}  conserved={s['conserved']}")
def ethrayls():
    e = j("evidence/ethereum/buidl_spy_test.json"); r = j("evidence/rayls/mainnet_check.json")
    print(f"ETH BUIDL  block {e['pinned_block']}  supply {e['meta']['totalSupply']:,.2f}")
    print(f"  outsider reads: {e['spy_holders']['walletCount']} wallets, {e['spy_compliance_counters']['getTotalInvestorsCount()']} investors ({e['spy_compliance_counters']['getUSInvestorsCount()']} US)")
    print(f"  unregistered -> {e['gate_test']['eth_call_transfer_to_outsider']['detail']}")
    print(f"  registered control reverted: {e['gate_test']['eth_call_transfer_to_control_holder']['reverted']}")
    print(f"  finality gap: {e['finality_cost']['median_gap_blocks']} blocks (~{e['finality_cost']['median_gap_seconds']} s)")
    g = r['gate_test']
    print(f"RAYLS TKONE02  chain {r['chainId']}  block {r['pinned_block']}  module {r['gated_token']['compliance_impl_verified']['name']}")
    print(f"  not approved -> canTransfer={g['blocked_case']['canTransfer']}  revert {g['blocked_case']['eth_call_transfer']['data'][:10]} (CannotTransfer)")
    print(f"  approved control -> canTransfer={g['passing_control']['canTransfer']}  gas {g['passing_transfer_gas_estimate']:,}")
    print(f"  finality gap: {r['finality_cost']['median_gap_blocks']} blocks in {len(r['finality_cost']['samples'])}/10 samples, gas {r['finality_cost']['gasPrice_gwei']} gwei (USDr)")
{"canton": canton, "ethrayls": ethrayls, "raylspn": raylspn, "raylspn2": raylspn2}[sys.argv[1]]()
