"""Turn data/games/*.json into web/<game>.js for every game except Magic. Run after fetch_games.py."""
import collections, json, os, re, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WANT = 1.0                      # below this, no language counts it as even a MAYBE
load = lambda n: json.load(open(f"{ROOT}/data/games/{n}.json"))
made = lambda n: time.strftime("%B %-d, %Y", time.localtime(os.path.getmtime(f"{ROOT}/data/games/{n}.json")))
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("&", "and").replace("é", "e"))

def variants(c):
    """[printing, price, 1 if it is only an asking price]. Dearest first."""
    out = [[s, m if m else low, 0 if m else 1] for s, m, low in c["v"] if m or low]
    return sorted(([a, b, x] if x else [a, b] for a, b, x in out), key=lambda v: -v[1])

def rows(sets, unpriced=False):
    """(set, card, number, priced printings) for every real single card.
    unpriced: keep cards nobody has priced (often rare prizes) as price 0, mark 2, so the app does not call them bulk."""
    for s in sets:
        if s["name"] == "Jumbo Cards": continue
        for c in s["cards"]:
            v = variants(c) or ([[c["v"][0][0] if c["v"] else "", 0, 2]] if unpriced else [])
            if not v or c["x"].get("Rarity") in ("Code Card", "Token") or re.search(r"\bcode card\b", c["n"], re.I): continue
            c["gid"] = s["id"]
            yield s, c, c["x"].get("Number", "").strip(), v

def dates(sets):
    """Undated sets all carry the same recent day; blank it."""
    day, n = collections.Counter(s["date"] for s in sets if s["date"] >= "2026").most_common(1)[0]
    return {s["id"]: "" if n >= 5 and s["date"] == day else s["date"] for s in sets}

def write(name, tiles, cards, groups, names, src):
    seen = {c["g"] for c in cards}
    tiles.sort(key=lambda t: (t["date"], t["name"]), reverse=True)
    # TCGplayer's own set names, for filling in a seller's TCGplayer file. "t" stays only on cards from a set's side products.
    full = {s["id"]: s["name"] for f in ([src, "pokemonjp"] if src == "pokemon" else [src]) for s in load(f)}
    count = collections.defaultdict(collections.Counter)
    for c in cards: count[c["s"]][c["t"]] += 1
    first = {k: n.most_common(1)[0][0] for k, n in count.items()}
    for c in cards:
        if c["t"] == first[c["s"]]: del c["t"]
    side = {str(c["t"]): full[c["t"]] for c in cards if "t" in c}
    d = {"made": made(src), "names": names, "tcg": {**side, **{"s" + k: full[g] for k, g in first.items()}}, "groups": [g for g in groups if g[0] in seen], "tiles": tiles, "cards": cards}
    p = f"{ROOT}/web/{name}.js"
    open(p, "w").write(f"(window.BARUKU??={{}}).{name}=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"{name}: {len(tiles)} sets, {len(cards)} cards, {os.path.getsize(p)//1024} KB")

def pack(found, key=lambda f: (f["s"], f["u"])):
    """Keep every card worth WANT or more, plus its cheap look-alikes (same key: set and number), so nobody mixes them up."""
    best = collections.defaultdict(float)
    k = lambda f: key(f) if f["u"] else f["id"]
    for f in found: best[k(f)] = max(best[k(f)], WANT if f["v"][0][2:] == [2] else f["v"][0][1])
    shown = {(f["s"], f["u"]): f["id"] for f in found if f["u"] and not f["z"]}
    for f in found:                              # no picture: show the same card's other version
        if f["z"] and f["u"] and (f["s"], f["u"]) in shown: f["w"], f["z"] = shown[(f["s"], f["u"])], 0
    return [{a: b for a, b in f.items() if b not in ("", None, 0)} for f in found if best[k(f)] >= WANT]

def card(c, tile, num, v, g, rarity, **more):
    return {"id": c["id"], "s": tile, "n": c["n"], "g": g, "u": num, "r": rarity if rarity not in ("None", "Unconfirmed") else "", "v": v, "z": 0 if c["pics"] else 1, "t": c["gid"], **more}

PK = [["Grass","Grass"],["Fire","Fire"],["Water","Water"],["Lightning","Lightning"],["Psychic","Psychic"],["Fighting","Fighting"],["Darkness","Dark"],["Metal","Metal"],["Fairy","Fairy"],["Dragon","Dragon"],["Colorless","Colorless (white star)"],["Energy","Energy"],["Trainer","Trainer and others"]]
def pokemon():
    sym = load("symbols"); byname = {norm(s["name"]): s for s in sym}
    alias = {"baseset": "base", "wotcpromo": "wizardsblackstarpromos", "nintendopromos": "nintendoblackstarpromos", "expedition": "expeditionbaseset", "blackandwhitepromos": "bwblackstarpromos", "diamondandpearlpromos": "dpblackstarpromos", "xypromos": "xyblackstarpromos", "smpromos": "smblackstarpromos", "hgsspromos": "hgssblackstarpromos", "smbaseset": "sunandmoon", "xybaseset": "xy", "baseshadowless": "base", "basesetshadowless": "base", "swordandshieldbaseset": "swordandshield", "scarletandvioletbaseset": "scarletandviolet", "swordandshieldpromocards": "swshblackstarpromos", "scarletandvioletpromocards": "scarletandvioletblackstarpromos", "scarletandviolet151": "151", "galariangallery": "crownzenithgalariangallery", "heartgoldsoulsilver": "heartgoldandsoulsilver", "triumphant": "hstriumphant", "undaunted": "hsundaunted", "unleashed": "hsunleashed", "rumble": "pokemonrumble", "bestofpromos": "bestofgame", "mcdonalds25thanniversarypromos": "mcdonaldscollection2021"}
    alias |= {f"mcdonaldspromos{y}": f"mcdonaldscollection{y}" for y in range(2011, 2027)}
    found, tiles, names, lost = [], [], {}, []
    for src, asia in (("pokemon", 0), ("pokemonjp", 1)):
        sets = load(src); when = dates(sets); live = set()
        for s, c, num, v in rows(sets):
            t = c["x"].get("Card Type") or c["x"].get("CardType") or ""
            g = "Energy" if "Energy" in t else next((k for k, _ in PK[:11] if k in t), "Trainer")
            live.add(s["id"]); found.append(card(c, str(s["id"]), num, v, g, c["x"].get("Rarity", ""), o=asia))
        for s in sets:
            if s["id"] not in live: continue
            m = re.match(r"^([A-Za-z0-9.+-]{1,9}): (.+)$", s["name"]); short = m[2] if m else re.sub(r"^(XY|SM|EX) - ", "", s["name"])
            t = {"k": str(s["id"]), "name": short, "date": when[s["id"]], "code": (s["code"] if s["code"] not in ("PR", "") else "") or (m[1] if m else "")}
            if asia: t["o"] = 1; t["code"] = m[1] if m else s["code"]
            else:
                e = next((byname[x] for n in (short, s["name"], re.sub(r"^EX ", "", short), short.split(":")[0]) for x in (alias.get(norm(n)), norm(n)) if x in byname), None)
                if e: t["icon"] = e["images"]["symbol"]
                else: lost.append(s["name"])
            tiles.append(t); names[t["k"]] = short
    print("no symbol picture, shown as letters:", lost)
    write("pokemon", tiles, pack(found), PK, names, "pokemon")

def by_prefix(src, name, prefix, grouping, groups, extra=lambda c: {}, tell=False):
    """Tiles follow the letters printed on the card, not TCGplayer's product list.
    tell: also name the product a card came from when it is not the set's own (reprints share a number)."""
    sets = load(src); when = {s["id"]: s["date"] for s in sets} if tell else dates(sets); found, seen = [], collections.defaultdict(collections.Counter)
    byid = {s["id"]: s for s in sets}
    for s, c, num, v in rows(sets, tell):
        p = prefix(num)
        if p is None: p = "?" + str(s["id"])
        seen[p][s["id"]] += 1
        found.append(card(c, p, num, v, grouping(c["x"]), c["x"].get("Rarity", ""), **extra(c), **({"m": s["name"]} if tell else {})))
    tiles, names = [], {}
    for p, n in seen.items():
        own = [i for i in n if norm(byid[i]["code"]) == norm(p)] or [n.most_common(1)[0][0]]
        i = max(own, key=lambda i: n[i]); title = re.sub(r"^[A-Z0-9-]{2,8}: ", "", byid[i]["name"])
        if tell: title = {"R": "Resource cards", "EXR": "EX Resource cards", "EXB": "EX Base cards", "T": "Token cards"}.get(p, title)
        tiles.append({"k": p, "name": title, "date": when[i], "code": "" if p[0] == "?" else p}); names[p] = title
        for f in found:
            if f["s"] == p and f.get("m") == byid[i]["name"]: f["m"] = ""
    write(name, tiles, pack(found), groups, names, src)

YG = [["n","Yellow"],["e","Orange"],["r","Blue monster (Ritual)"],["f","Purple (Fusion)"],["s","White (Synchro)"],["x","Black (Xyz)"],["l","Dark blue (Link)"],["p","Half green (Pendulum)"],["m","Green (Spell)"],["t","Pink (Trap)"],["o","Other"]]
def yugi(x):
    t = (x.get("Card Type") or x.get("CardType") or "") + " " + (x.get("MonsterType") or "")
    for word, k in (("Spell Card","m"),("Trap Card","t"),("Pendulum","p"),("Link","l"),("Xyz","x"),("XYZ","x"),("Synchro","s"),("Fusion","f"),("Ritual","r"),("Effect","e"),("Tuner","e"),("Normal","n"),("Spell","m"),("Trap","t")):
        if word in t: return k
    return "o"
def multi(field, keys):
    def f(x):
        v = [k for k in keys if k in re.split(r"[;/, ]+", x.get(field) or "")]
        return "Multi" if len(v) > 1 else v[0] if v else "Other"
    return f

def main():
    pokemon()
    pc = {norm(k): v for k, v in load("passcodes").items()}
    base = lambda n: norm(re.sub(r"\s*\([^()]*\)", "", n))
    by_prefix("yugioh", "yugioh", lambda n: (m := re.match(r"^([A-Z0-9]{2,5})-", n.upper())) and m[1], yugi, YG,
              lambda c: {"pc": pc.get(norm(c["n"])) or pc.get(base(c["n"]))})
    op = ["Red","Green","Blue","Purple","Black","Yellow"]
    by_prefix("onepiece", "onepiece", lambda n: (m := re.match(r"^([A-Z]+\d*)-", n.upper())) and m[1], multi("Color", op), [[c, c] for c in op] + [["Multi","Two colors"],["Other","Other"]])
    ink = ["Amber","Amethyst","Emerald","Ruby","Sapphire","Steel"]; lor = load("lorcana")
    found, tiles, names, live, when = [], [], {}, set(), dates(lor)
    for s, c, num, v in rows(lor):
        live.add(s["id"]); found.append(card(c, str(s["id"]), num, v, multi("InkType", ink)(c["x"]), c["x"].get("Rarity", "")))
    for s in lor:
        if s["id"] in live: tiles.append({"k": str(s["id"]), "name": s["name"], "date": when[s["id"]], "code": s["code"]}); names[str(s["id"])] = s["name"]
    write("lorcana", tiles, pack(found), [["Amber","Amber (yellow)"],["Amethyst","Amethyst (purple)"],["Emerald","Emerald (green)"],["Ruby","Ruby (red)"],["Sapphire","Sapphire (blue)"],["Steel","Steel (gray)"],["Multi","Two colors"],["Other","Other"]], names, "lorcana")
    gd = ["Blue","Green","Red","White","Purple"]
    by_prefix("gundam", "gundam", lambda n: (m := re.match(r"^([A-Z]+\d*)-", n.upper())) and m[1], multi("Color", gd), [[c, c] for c in gd] + [["Multi","Two colors"],["Other","No color (Resource, EX, tokens)"]], tell=True)
    cyberpunk()

# The letters printed beside the yellow number tag, where TCGplayer has none or uses others.
CY = {"Welcome to Night City": "WNC", "Box Toppers": "WNC", "Embracing Power": "EBP", "The Heist": "HEI", "Edgerunners: Burn Bright": "BUR", "Set 1 Promos": "PRM01", "Pre-Release Beta": "PR01", "Pre-Release Retail": "PR02"}
def cyberpunk():
    sets = load("cyberpunk"); col = ["Red","Blue","Green","Yellow"]
    found = [card(c, str(s["id"]), num, v, multi("Color", col)(c["x"]), c["x"].get("Rarity", "")) for s, c, num, v in rows(sets, True)]
    live = {f["s"] for f in found}; tiles, names = [], {}
    for s in sets:
        k = str(s["id"])
        if k not in live: continue
        tiles.append({"k": k, "name": s["name"], "date": s["date"], "code": next((v for a, v in CY.items() if s["name"].startswith(a)), s["code"])}); names[k] = s["name"]
    # Numbers restart in every set, so the same card can carry the same number in two of them.
    write("cyberpunk", tiles, pack(found, lambda f: (f["u"], re.sub(r"( \([^()]*\))+$", "", f["n"]))), [[c, c] for c in col] + [["Multi","Two colors"],["Other","Other"]], names, "cyberpunk")

if __name__ == "__main__": main()
