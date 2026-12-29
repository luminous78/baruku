"""Turn data/*.json into web/magic.js. Run after fetch_prices.py: python3 tools/build.py"""
import json, os, re, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP, MAYBE, STAR = 2.0, 1.0, 10.0
# Printed with no set symbol at all, so they share one "no symbol" tile.
NO_SYMBOL = {"lea", "leb", "2ed", "3ed", "fbb", "4ed", "4bb", "5ed", "sum"}
# These reprint sets carry the ORIGINAL set's symbol, card by card.
REPRINT = {"ren", "rin", "bchr", "chr"}
FOREIGN_ONLY = {"fbb", "4bb", "ren", "rin", "bchr"}
# Other sets that print older symbols on some or all cards. Checked by eye against the card pictures.
PRINTED = {
    "ugin": {n: "ktk" for n in ("Ainok Tracker", "Altar of the Brood", "Arc Lightning", "Briber's Purse", "Debilitating Injury", "Dragonscale Boon", "Ghostfire Blade", "Grim Haruspex", "Jeering Instigator", "Mystic of the Hidden Way", "Ruthless Ripper", "Smite the Monstrous", "Watcher of the Roost")},
    "cst": {n: "all" for n in ("Gorilla Shaman", "Lat-Nam's Legacy", "Reinforcements")},
    "ath": {"Brushland": "ice", "Goblin Grenade": "fem", "Hymn to Tourach": "fem", "Goblin Matron": "p02", "Goblin Recruiter": "vis", "Mirri, Cat Warrior": "exo", "Mogg Fanatic": "tmp", "Pendelhaven": "leg", "Pyrokinesis": "all", "Strip Mine": "atq"},
}
REST = {"cst": "ice", "ath": "4ed"}          # the symbol on that set's other cards (4ed: no symbol)
# Promos numbered like, and carrying the symbol of, the set they advertise.
ADVERTS = {"psdc", "ps14", "ps16", "ps17", "ps18", "p09", "p10", "p11"}
GUILD = {"gk1", "gk2"}                       # guild symbols instead of a set symbol: found by the letters in the corner
OLD_KOREAN = {"4bb", "5ed", "vis", "wth", "tmp", "sth", "exo", "usg"}   # keep every card: old Korean ones are never bulk
ORIGINALS = ["arn", "atq", "leg", "drk"]

def price(c):
    """Foreign listings are thin: if dollars look wild next to euros, trust euros."""
    u, e = c["usd"], c["eur"]
    if u and e and c["lang"] != "en" and u > 4 * e: return round(e * 1.1, 2)
    return u

def level(p):
    """0 = bulk, 1 = maybe money, 2 = keep, 3 = star. The page applies the per-language rules."""
    return 0 if not p or p < MAYBE else 1 if p < KEEP else 2 if p < STAR else 3

def group(c):
    if "Land" in c["type"].split("//")[0]: return "L"
    return "M" if len(c["colors"]) > 1 else (c["colors"] or ["C"])[0]

def english_images(cards):
    """Some foreign scans are missing; borrow the English picture of the same card."""
    need = sorted({c["name"] for c in cards if c["lang"] != "en" and c["imgstatus"] in ("placeholder", "missing")})
    out = {}
    for s in ("4ed", "3ed", None):
        todo = [n for n in need if n not in out]
        for i in range(0, len(todo), 75):
            ids = [{"name": n, "set": s} if s else {"name": n} for n in todo[i:i+75]]
            r = urllib.request.Request("https://api.scryfall.com/cards/collection", json.dumps({"identifiers": ids}).encode(),
                {"User-Agent": "card-lookup/1.0", "Accept": "application/json", "Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=40) as f:
                for c in json.load(f)["data"]:
                    if "image_uris" in c: out[c["name"]] = c["image_uris"]["normal"]
            time.sleep(0.6)
    return out

def ask(url):
    time.sleep(0.6)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "card-lookup/1.0", "Accept": "application/json"}), timeout=40) as f:
        return json.load(f)

def originals():
    """card name -> original set, plus those sets' details."""
    path = f"{ROOT}/data/originals.json"
    if not os.path.exists(path):
        names, meta = {}, {}
        for s in ORIGINALS:
            m = ask(f"https://api.scryfall.com/sets/{s}")
            meta[s] = {"name": m["name"], "date": m["released_at"], "icon": m["icon_svg_uri"], "type": m["set_type"], "langs": []}
            url = f"https://api.scryfall.com/cards/search?q=set%3A{s}&unique=cards"
            while url:
                d = ask(url); url = d.get("next_page")
                for c in d["data"]: names.setdefault(c["name"], s)
        json.dump({"names": names, "meta": meta}, open(path, "w"))
    return json.load(open(path))

def printed_as(c, sets, orig, twins):
    """Which set's symbol is really on this card?"""
    if c["set"] in REPRINT: return orig["names"].get(c["name"], "4ed")
    if c["set"] in PRINTED: return PRINTED[c["set"]].get(c["name"]) or REST.get(c["set"], c["set"])
    if c["set"] == "dbl": return "mid" if int(re.sub(r"\D", "", c["cn"])) <= 267 else "vow"
    if c["set"] in ADVERTS:
        same = [s for s in twins.get((c["name"], re.sub(r"\D", "", c["cn"])), ()) if sets[s]["date"][:4] <= sets[c["set"]]["date"][:4]]
        return max(same, key=lambda s: sets[s]["date"]) if same else c["set"]
    m = re.match(r"([A-Z0-9]{3,5})-", c["cn"]) if c["set"] in ("plst", "mb1") else None  # The List reuses old symbols
    return m[1].lower() if m and m[1].lower() in sets else c["set"]

def main():
    sets = json.load(open(f"{ROOT}/data/sets.json")); raw = json.load(open(f"{ROOT}/data/cards.json"))
    raw = [c for c in raw if c["set"] in sets]
    borrowed = english_images(raw)
    orig = originals()
    lost = sorted({c["name"] for c in raw if c["set"] in REPRINT and c["name"] not in orig["names"]})
    if lost: print("no original symbol found, filed under no symbol:", lost)
    prints = {}
    for c in raw: prints.setdefault((c["set"], c["cn"]), {})[c["lang"]] = c
    for o in ORIGINALS:
        sets.setdefault(o, orig["meta"][o])
        sets[o]["langs"] = sorted(set(sets[o]["langs"]) | {l for r in REPRINT if r in sets for l in sets[r]["langs"]})
    twins = {}
    for c in raw:
        if sets[c["set"]]["type"] in ("core", "expansion"): twins.setdefault((c["name"], re.sub(r"\D", "", c["cn"])), set()).add(c["set"])
    # TCGplayer has no pictures of the black-edged foreign printings, so borrow the white-edged card with the same art.
    white = {}
    for c in raw:
        if c["set"] in ("3ed", "4ed") and c["lang"] == "en" and c.get("tcg"): white.setdefault((c["set"], c["name"]), []).append(c)
    def like(name, cn, s):
        for w in ("4ed", "3ed") if s == "4bb" else ("3ed", "4ed"):
            same = white.get((w, name), []); hit = [c for c in same if c["cn"] == cn] if len(same) > 1 else same
            if hit: return hit[0]["tcg"]
    cards, art = [], {}
    for (s, cn), by in prints.items():
        en = by.get("en"); base = en or next(iter(by.values()))
        if not base["img"]: continue
        own = {l: [price(c), c["foil"]] for l, c in by.items() if l != "en" and l in sets[s]["langs"]}
        if not en:
            native = sorted(v[0] for v in own.values() if v[0])
            if s in FOREIGN_ONLY and native:
                for l in sets[s]["langs"]: own[l] = [own.get(l, [None])[0] or native[len(native)//2], own.get(l, [None, None])[1]]
        prices = [v for pair in own.values() for v in pair] + ([en["usd"], en["foil"]] if en else [])
        if not any(level(v) for v in prices) and s not in OLD_KOREAN: continue
        img, lent = base["img"], False
        if not en and base["imgstatus"] in ("placeholder", "missing"): img = borrowed.get(base["name"], img); lent = base["border"] == "black"
        c = {"id": f"{s}/{cn}", "s": printed_as(base, sets, orig, twins), "n": base["name"], "g": group(base), "b": base["border"][0], "i": img}
        tcg = (like(base["name"], cn, s) if s in ("4bb", "fbb") else None) or base.get("tcg")
        if tcg: c["t"] = tcg   # TCGplayer has a picture too, for when Scryfall's will not load
        if en and en["usd"]: c["p"] = en["usd"]
        if en and en["foil"]: c["f"] = en["foil"]
        if own: c["o"] = own        # prices for one language, instead of the English ones
        if not en: c["x"] = 1       # exists only in the languages under "o"
        if lent: c["e"] = 1         # borrowed picture: the page paints the edge black
        art[c["id"]] = base.get("ill"); cards.append(c)
    # Stamped promos and List copies look like the normal card: drop them when the normal one,
    # with the same art, says the same or better. Promos with their own art always stay.
    icon = lambda s: sets[s]["icon"].split("?")[0]
    copy = lambda c: sets[c["id"].split("/")[0]]["type"] == "promo" or c["id"].split("/")[0] in ("plst", "mb1")
    normal = {}
    for c in cards:
        if not copy(c) and "x" not in c:
            v = normal.setdefault((icon(c["s"]), c["n"], art[c["id"]]), [0, 0, set()])
            v[0] = max(v[0], level(c.get("p"))); v[1] = max(v[1], level(c.get("f"))); v[2] |= set(sets[c["s"]]["langs"])
    def spare(c):
        v = normal.get((icon(c["s"]), c["n"], art[c["id"]]))
        return bool(v) and copy(c) and "x" not in c and "o" not in c and v[0] >= level(c.get("p")) and v[1] >= level(c.get("f")) and set(sets[c["id"].split("/")[0]]["langs"]) <= v[2]
    cards = [c for c in cards if not spare(c)]
    lost = [c["id"] + " " + c["n"] for c in cards if c["s"] in ("plst", "mb1")]
    if lost: print("left out, original symbol unknown:", lost)
    cards = [c for c in cards if c["s"] not in ("plst", "mb1")]
    tiles = {}
    for code, m in sets.items():
        if code in REPRINT or code in ("plst", "mb1", "ath"): continue
        key = "none" if code in NO_SYMBOL else code if code in GUILD else m["icon"].split("?")[0]
        t = tiles.setdefault(key, {"k": key, "icon": None if key == "none" or code in GUILD else m["icon"], **({"code": code.upper()} if code in GUILD else {}), "sets": [], "langs": set()})
        t["sets"].append([m["date"], m["name"], code]); t["langs"] |= set(m["langs"])
    out = []
    for t in tiles.values():
        t["sets_"] = [x[2] for x in t["sets"]]; t["sets"].sort(); t["langs"] = sorted(t["langs"])
        kind = lambda x: sets[x[2]]["type"]          # name the tile after the real set, not a side product
        main_ = min(t["sets"], key=lambda x: 0 if kind(x) in ("core", "expansion") else 1 if kind(x) in ("masters", "draft_innovation") else 3 if kind(x) in ("promo", "token") else 2)
        t_ = {k: v for k, v in t.items() if k != "sets_"}
        out.append({**t_, "name": "No symbol" if t["k"] == "none" else "Promos and Secret Lair" if "sld" in t["sets_"] else "Old promos" if len(t["sets_"]) > 12 else main_[1], "date": main_[0], "sets": [x[2] for x in t["sets"]]})
    out.sort(key=lambda t: t["date"])
    with open(f"{ROOT}/web/magic.js", "w") as f:
        f.write("(window.BARUKU??={}).magic=" + json.dumps({"made": time.strftime("%B %-d, %Y"), "names": {k: m["name"] for k, m in sets.items()}, "tcg": tcg_names(sets), "langs": {k: m["langs"] for k, m in sets.items()}, "tiles": out, "cards": cards}, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(len(out), "symbols,", len(cards), "wanted cards,", os.path.getsize(f"{ROOT}/web/magic.js")//1024, "KB")

# TCGplayer's names for Magic sets, by set code. These have no code there, or a different one.
TCG = {"fbb": "Revised Edition (Foreign Black Border)", "4bb": "Fourth Edition (Foreign Black Border)", "bchr": "Chronicles", "mp2": "Masterpiece Series: Amonkhet Invocations", "gk1": "Guilds of Ravnica: Guild Kits", "plst": "The List Reprints"}
def tcg_names(codes):
    with urllib.request.urlopen(urllib.request.Request("https://tcgcsv.com/tcgplayer/1/groups", headers={"User-Agent": "card-lookup/1.0"}), timeout=40) as f: groups = json.load(f)["results"]
    out = {k: [v] for k, v in TCG.items() if k in codes}
    for g in groups:
        k = (g["abbreviation"] or "").lower()
        if k in codes: out.setdefault(k, []).append(g["name"])
    return out

if __name__ == "__main__": main()
