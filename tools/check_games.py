"""Sanity checks on every game except Magic. Run after build_games.py."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); total = 0
LEAST = {"pokemon": 25000, "yugioh": 12000, "onepiece": 3800, "lorcana": 750, "gundam": 900, "cyberpunk": 120}  # fewer means a download probably went wrong
for name, srcs in {"pokemon": ["pokemon", "pokemonjp"], "yugioh": ["yugioh"], "onepiece": ["onepiece"], "lorcana": ["lorcana"], "gundam": ["gundam"], "cyberpunk": ["cyberpunk"]}.items():
    D = json.loads(open(f"{ROOT}/web/{name}.js").read().split("=", 2)[2].rstrip(";\n")); by = {c["id"]: c for c in D["cards"]}; bad = []; rich = 0
    if len(by) < LEAST[name]: bad.append("too few cards")
    if len(by) != len(D["cards"]): bad.append("duplicate ids")
    tiles = {t["k"] for t in D["tiles"]}; groups = {g[0] for g in D["groups"]}
    if len(tiles) != len(D["tiles"]): bad.append("duplicate tiles")
    bad += [("no tile or group", c["id"]) for c in D["cards"] if c["s"] not in tiles or c["g"] not in groups or c["s"] not in D["names"]]
    for src in srcs:
        for s in json.load(open(f"{ROOT}/data/games/{src}.json")):
            if s["name"] == "Jumbo Cards": continue
            for c in s["cards"]:
                top = max((v[1] or v[2] or 0 for v in c["v"]), default=0)
                if top < 2 or c["x"].get("Rarity") in ("Code Card", "Token") or "code card" in c["n"].lower(): continue
                rich += 1
                if c["id"] not in by or by[c["id"]]["v"][0][1] != top: bad.append(("missing or wrong price", c["id"], c["n"]))
    total += len(bad)
    print(f"{name}: {len(by)} cards, {len(tiles)} sets, {rich} worth $2 or more, no picture {sum('z' in c for c in D['cards'])}, {len(bad)} problems", bad[:5])
sys.exit(bool(total))
