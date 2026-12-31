"""Refresh every game except Magic. Run: python3 tools/fetch_games.py
TCGplayer catalog and market prices come from tcgcsv.com (rebuilt once a day). Writes data/games/*.json."""
import json, os, sys, time, threading, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/games"
CATS = {"pokemon": 3, "pokemonjp": 85, "yugioh": 2, "onepiece": 68, "lorcana": 71, "gundam": 86, "cyberpunk": 92}
KEEP = {"Number", "Rarity", "Card Type", "CardType", "Color", "InkType", "MonsterType"}
gate, last = threading.Lock(), [0.0]

def get(url):
    for attempt in range(6):
        with gate:                               # at most about 8 requests a second in total
            time.sleep(max(0, last[0] + 0.12 - time.time())); last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "card-sorter/1.0"}), timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return {"results": []}
            time.sleep(5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError): time.sleep(3 * (attempt + 1))
    raise SystemExit("No answer: " + url)

def group(cat, g):
    base = f"https://tcgcsv.com/tcgplayer/{cat}/{g['groupId']}"
    price = {}
    for p in get(base + "/prices")["results"]:
        price.setdefault(p["productId"], []).append([p["subTypeName"], p["marketPrice"], p["lowPrice"]])
    cards = []
    for p in get(base + "/products")["results"]:
        x = {e["name"]: e["value"] for e in p.get("extendedData") or [] if e["name"] in KEEP}  # announced cards may have no details yet
        if "Number" in x or "Rarity" in x:       # sealed boxes have neither
            cards.append({"id": p["productId"], "n": p["name"], "pics": p["imageCount"], "x": x, "v": price.get(p["productId"], [])})
    return {"id": g["groupId"], "name": g["name"], "code": g["abbreviation"] or "", "date": g["publishedOn"][:10], "cards": cards}

def main():
    os.makedirs(OUT, exist_ok=True)
    for name, cat in CATS.items():
        path = f"{OUT}/{name}.json"
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < 43200: print(name, "is fresh"); continue
        gs = get(f"https://tcgcsv.com/tcgplayer/{cat}/groups")["results"]
        if not gs: raise SystemExit("No sets for " + name)
        with ThreadPoolExecutor(4) as pool: sets = list(pool.map(lambda g: group(cat, g), gs))
        json.dump(sets, open(path + ".new", "w")); os.replace(path + ".new", path)
        print(name, len(sets), "sets", sum(len(s["cards"]) for s in sets), "cards", flush=True)
    for name, url in (("symbols", "https://raw.githubusercontent.com/PokemonTCG/pokemon-tcg-data/master/sets/en.json"),
                      ("passcodes", "https://db.ygoprodeck.com/api/v7/cardinfo.php")):
        d = get(url)
        if name == "passcodes": d = {c["name"]: c["id"] for c in d["data"]}
        json.dump(d, open(f"{OUT}/{name}.json", "w")); print(name, len(d), flush=True)

if __name__ == "__main__": main()
