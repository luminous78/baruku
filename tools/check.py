"""Sanity checks on web/magic.js. Run after build.py."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = json.loads(open(f"{ROOT}/web/magic.js").read()[len("(window.BARUKU??={}).magic="):].rstrip(";\n"))
raw = json.load(open(f"{ROOT}/data/cards.json")); sets = json.load(open(f"{ROOT}/data/sets.json"))
by = {c["id"]: c for c in D["cards"]}; names = {}; art = {f'{c["set"]}/{c["cn"]}': c.get("ill") for c in raw if c["lang"] == "en"}; bad = []; merged = 0
for c in D["cards"]: names.setdefault(c["n"], []).append(c)
copies = {k for k, m in sets.items() if m["type"] == "promo"} | {"plst", "mb1"}
for c in raw:
    if c["lang"] != "en" or c["set"] not in sets or not c["img"]: continue
    for key, short in (("usd", "p"), ("foil", "f")):
        if (c[key] or 0) < 2: continue
        k = by.get(f'{c["set"]}/{c["cn"]}')
        if k: 
            if k.get(short) != c[key]: bad.append(("price", k["id"], short))
        elif c["set"] in copies and any((x.get(short) or 0) >= 2 and art.get(x["id"]) == c.get("ill") for x in names.get(c["name"], [])): merged += 1
        else: bad.append(("missing", c["set"], c["cn"], c["name"], key))
tiles = {s for t in D["tiles"] for s in t["sets"]}
bad += [("no tile", c["id"], c["s"]) for c in D["cards"] if c["s"] not in tiles]
# Cards whose printed symbol is not their own set's.
for i, s in (("ugin/216", "ktk"), ("ugin/1", "ugin"), ("ps16/104", "ogw"), ("ath/38", "vis")):
    if i in by and by[i]["s"] != s: bad.append(("wrong symbol", i, by[i]["s"]))
old = {s: sum(c["id"].startswith(s + "/") for c in D["cards"]) for s in ("4bb", "5ed", "vis", "wth", "tmp", "sth", "exo", "usg")}
bad += [("old Korean set is not complete", s, n, sets[s]["count"]) for s, n in old.items() if n < sets[s]["count"] * .95 or "ko" not in D["langs"][s]]
if len(by) != len(D["cards"]): bad.append("duplicate ids")
if len(D["cards"]) < 25000: bad.append("too few cards: a download probably went wrong")
print(len(D["cards"]), "cards,", len(D["tiles"]), "symbols,", merged, "look-alike copies merged,", len(bad), "problems", bad[:10])
sys.exit(bool(bad))
