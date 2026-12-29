"""Refresh the price list from Scryfall. Run: python3 tools/fetch_prices.py
Writes data/sets.json and data/cards.json. Polite: about 2 searches a second."""
import json, os, time, urllib.error, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = {"User-Agent": "card-lookup/1.0", "Accept": "application/json"}
LANGS = ["ja", "ko", "zhs", "zht", "ru", "de", "fr", "it", "es", "pt"]
# Printed only in other languages, so English never applies.
FOREIGN_ONLY = {"fbb", "4bb", "ren", "rin", "bchr"}
# Every old set printed in Korean. Collectors pay well even for commons, so fetch these whole, cheap cards too.
OLD_KOREAN = ["4bb", "5ed", "vis", "wth", "tmp", "sth", "exo", "usg"]
SKIP_TYPES = {"token", "memorabilia", "minigame", "alchemy", "vanguard"}
last = 0.0

def get(url):
    global last
    for attempt in range(5):
        time.sleep(max(0, last + 0.5 - time.time()))
        last = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return {"data": []}
            if e.code != 429 and e.code < 500: raise
            time.sleep(30 if e.code == 429 else 3)
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3)
    raise SystemExit("Scryfall did not answer: " + url)

def search(q):
    url = "https://api.scryfall.com/cards/search?" + urllib.parse.urlencode({"q": q, "unique": "prints"})
    while url:
        d = get(url)
        yield from d["data"]
        url = d.get("next_page") if d.get("has_more") else None

def num(x): return float(x) if x else None

def slim(c):
    f = c if "image_uris" in c else (c.get("card_faces") or [{}])[0]
    im = f.get("image_uris") or {}
    return {"id": c["id"], "name": c["name"], "set": c["set"], "cn": c["collector_number"], "lang": c["lang"],
            "rarity": c["rarity"], "colors": c.get("colors", f.get("colors", [])) or [], "type": c.get("type_line", ""),
            "border": c["border_color"], "frame": c["frame"], "effects": c.get("frame_effects", []),
            "full": c.get("full_art", False), "promo": c.get("promo_types", []), "finishes": c["finishes"],
            "usd": num(c["prices"]["usd"]), "foil": num(c["prices"]["usd_foil"]), "eur": num(c["prices"]["eur"]),
            "img": im.get("normal"), "tcg": c.get("tcgplayer_id") or c.get("tcgplayer_etched_id"), "art": im.get("art_crop"), "imgstatus": c.get("image_status"), "ill": c.get("illustration_id") or f.get("illustration_id")}

def main():
    langs = {}
    for l in LANGS:
        for c in search(f"lang:{l} game:paper (cn:1 or cn:7 or cn:20 or cn:60)"):
            langs.setdefault(c["set"], set()).add(l)
        print(l, sum(l in v for v in langs.values()), "sets", flush=True)
    meta = {s["code"]: s for s in get("https://api.scryfall.com/sets")["data"]}
    for k, m in meta.items():
        if not m["digital"] and m["set_type"] not in SKIP_TYPES and k not in FOREIGN_ONLY: langs.setdefault(k, set()).add("en")
    sets = {k: {"name": meta[k]["name"], "date": meta[k]["released_at"], "icon": meta[k]["icon_svg_uri"],
                "type": meta[k]["set_type"], "count": meta[k]["card_count"], "langs": sorted(v)} for k, v in langs.items()}
    # If today's run was already partly done, only fetch the sets it lacks.
    cards, have, path = {}, set(), f"{ROOT}/data/cards.json"
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 43200:
        cards = {c["id"]: c for c in json.load(open(path))}
        have = set(json.load(open(f"{ROOT}/data/sets.json")))
    foreign = [s for s in sorted(sets) if set(sets[s]["langs"]) - {"en"} and s not in have]
    english = [s for s in sorted(sets) if set(sets[s]["langs"]) == {"en"} and s not in have]
    jobs = [(g[i:i+25], low) for g, low in ((foreign, 1), (english, 2)) for i in range(0, len(g), 25)]
    for n, (codes, low) in enumerate(jobs, 1):
        q = " or ".join("s:" + s for s in codes)
        for c in search(f"lang:en game:paper usd>={low} ({q})"): cards[c["id"]] = slim(c)
        print(f"batch {n}/{len(jobs)}: {len(cards)} cards", flush=True)
    # The usd filter ignores shiny prices on cards that also come non-shiny, so ask for those separately.
    for c in search("lang:en game:paper usdfoil>=1 usd<2"):
        if c["set"] in sets: cards[c["id"]] = slim(c)
    print("with shiny:", len(cards), flush=True)
    for c in search("-lang:en game:paper usd>=1"): cards[c["id"]] = slim(c)
    q = " or ".join("s:" + s for s in OLD_KOREAN + ["4ed"])      # 4ed: spare pictures for 4bb
    for c in search(f"(lang:en or (lang:ko s:4bb)) game:paper ({q})"): cards[c["id"]] = slim(c)
    json.dump(sets, open(f"{ROOT}/data/sets.json", "w"))
    json.dump(list(cards.values()), open(f"{ROOT}/data/cards.json", "w"))
    print("done", len(sets), "sets", len(cards), "cards")

if __name__ == "__main__": main()
