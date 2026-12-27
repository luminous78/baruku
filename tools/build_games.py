"""Turn data/games/*.json into web/pokemon.js, yugioh.js, onepiece.js and lorcana.js. Run after fetch_games.py."""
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

def rows(sets):
    """(set, card, number, priced printings) for every real single card."""
    for s in sets:
        if s["name"] == "Jumbo Cards": continue
        for c in s["cards"]:
            v = variants(c)
            if not v or c["x"].get("Rarity") in ("Code Card", "Token") or re.search(r"\bcode card\b", c["n"], re.I): continue
            yield s, c, c["x"].get("Number", "").strip(), v

def dates(sets):
    """Undated sets all carry the same recent day; blank it."""
    day, n = collections.Counter(s["date"] for s in sets if s["date"] >= "2026").most_common(1)[0]
    return {s["id"]: "" if n >= 5 and s["date"] == day else s["date"] for s in sets}

def write(name, tiles, cards, groups, names, src):
    seen = {c["g"] for c in cards}
    tiles.sort(key=lambda t: (t["date"], t["name"]), reverse=True)
    d = {"made": made(src), "names": names, "groups": [g for g in groups if g[0] in seen], "tiles": tiles, "cards": cards}
    p = f"{ROOT}/web/{name}.js"
    open(p, "w").write(f"(window.BARUKU??={{}}).{name}=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"{name}: {len(tiles)} sets, {len(cards)} cards, {os.path.getsize(p)//1024} KB")

def pack(found):
    """Keep every card worth WANT or more, plus its cheap look-alikes with the same number, so nobody mixes them up."""
    best = collections.defaultdict(float)
    for f in found: best[(f["s"], f["u"]) if f["u"] else f["id"]] = max(best[(f["s"], f["u"]) if f["u"] else f["id"]], f["v"][0][1])
    shown = {(f["s"], f["u"]): f["id"] for f in found if f["u"] and not f["z"]}
    for f in found:                              # no picture: show the same card's other version
        if f["z"] and f["u"] and (f["s"], f["u"]) in shown: f["w"], f["z"] = shown[(f["s"], f["u"])], 0
    return [{k: v for k, v in f.items() if v not in ("", None, 0)} for f in found if best[(f["s"], f["u"]) if f["u"] else f["id"]] >= WANT]

def card(c, tile, num, v, g, rarity, **more):
    return {"id": c["id"], "s": tile, "n": c["n"], "g": g, "u": num, "r": rarity if rarity not in ("None", "Unconfirmed") else "", "v": v, "z": 0 if c["pics"] else 1, **more}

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

def by_prefix(src, name, prefix, grouping, groups, extra=lambda c: {}):
    """Tiles follow the letters printed on the card, not TCGplayer's product list."""
    sets = load(src); when = dates(sets); found, seen = [], collections.defaultdict(collections.Counter)
    byid = {s["id"]: s for s in sets}
    for s, c, num, v in rows(sets):
        p = prefix(num)
        if p is None: p = "?" + str(s["id"])
        seen[p][s["id"]] += 1
        found.append(card(c, p, num, v, grouping(c["x"]), c["x"].get("Rarity", ""), **extra(c)))
    tiles, names = [], {}
    for p, n in seen.items():
        own = [i for i in n if norm(byid[i]["code"]) == norm(p)] or [n.most_common(1)[0][0]]
        i = max(own, key=lambda i: n[i]); title = re.sub(r"^[A-Z0-9-]{2,8}: ", "", byid[i]["name"])
        tiles.append({"k": p, "name": title, "date": when[i], "code": "" if p[0] == "?" else p}); names[p] = title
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

if __name__ == "__main__": main()
