#!/usr/bin/env python3
"""Lint the publication drafts: ASCII only, no dashes/emoji, forbidden phrases, disclosure, UTM, tables, X limits."""
import re, sys, os
R = os.path.dirname(os.path.abspath(__file__))
F = {"README.md": "github", "deliverables/medium-article.md": "medium", "deliverables/binance-square.md": "binance_square",
     "deliverables/x-quick-take.md": "x", "deliverables/rayls-team-question.md": None}
DISC = "Disclosure: This is my own research, not financial or legal advice."
FORBID = ["Rayls Vault", "Rayls ambassador"]
HYPE = ["game-changer", "game changer", "revolutionary", "groundbreaking", "moon", "100x", "massive", "insane", "unbelievable", "untouchable", "huge", "best-in-class", "guaranteed", "skyrocket", "to the moon", "bullish"]
fails = 0
def bad(f, m):
    global fails; fails += 1; print("FAIL", f, "-", m)
for f, utm in F.items():
    t = open(os.path.join(R, f), encoding="utf-8").read()
    non = sorted({c for c in t if ord(c) > 127})
    if non: bad(f, "non-ASCII chars: " + repr(non))
    for ch, name in [("\u2014", "em dash"), ("\u2013", "en dash"), ("\u2192", "arrow")]:
        if ch in t: bad(f, name)
    if re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF]", t): bad(f, "emoji")
    for p in FORBID:
        if p.lower() in t.lower(): bad(f, "forbidden phrase " + p)
    for h in HYPE:
        if re.search(r"\b" + re.escape(h) + r"\b", t, re.I): bad(f, "hype word " + h)
    if f in ("README.md", "deliverables/medium-article.md", "deliverables/binance-square.md") and DISC not in t: bad(f, "disclosure missing")
    if utm:
        if "utm_source=" + utm + "&" not in t: bad(f, "utm_source=" + utm + " missing")
        others = set(re.findall(r"utm_source=([a-z_]+)", t)) - {utm}
        if others: bad(f, "other utm_source values " + str(others))
    if f in ("deliverables/medium-article.md", "deliverables/binance-square.md"):
        if re.search(r"^\s*\|.*\|\s*$", t, re.M): bad(f, "raw pipe table")
    if f == "README.md" and "assets/proof-5ledger-visibility-boundary.png" not in t: bad(f, "5-ledger graphic missing")
    print("checked", f, len(t), "chars")
x = open(os.path.join(R, "deliverables/x-quick-take.md"), encoding="utf-8").read()
posts = [p.strip() for p in re.split(r"^## Post \d+\s*$", x, flags=re.M)[1:]]
if len(posts) != 3: bad("x-quick-take", "expected 3 posts, got %d" % len(posts))
for i, p in enumerate(posts, 1):
    print("X post %d: %d chars" % (i, len(p)))
    if len(p) >= 280: bad("x-quick-take", "post %d is %d chars" % (i, len(p)))
    if p.startswith("@"): bad("x-quick-take", "post %d starts with @" % i)
q = open(os.path.join(R, "deliverables/rayls-team-question.md"), encoding="utf-8").read()
xq = q.split("## Version 2: X (under 280 characters)")[1].strip()
print("Team question X version: %d chars" % len(xq))
if len(xq) >= 280: bad("rayls-team-question", "X version %d chars" % len(xq))
if xq.startswith("@"): bad("rayls-team-question", "X version starts with @")
ERR = "get shared secret for chain 999: failed to get shared secret: no applicable shared secret for block number"
for f in ["README.md", "deliverables/rayls-team-question.md"]:
    if ERR not in open(os.path.join(R, f)).read(): bad(f, "exact relayer-c error text missing")
if q.count(ERR) < 2: bad("rayls-team-question", "error text should appear in both versions")
print("\nLINT:", "ALL PASS" if fails == 0 else "%d FAILURES" % fails)
sys.exit(1 if fails else 0)
