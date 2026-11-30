import os
import json
import time
import requests
from typing import Optional
from pydantic import BaseModel

class ArtworkRecord(BaseModel):
    wikidata_id: str
    title: str
    artist: str
    movement: str
    museum: str
    is_private_collection: bool
    city: Optional[str] = None
    country: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    image_url: Optional[str] = None

CURATED_TARGETS = [
    {"slug": "vincent-van-gogh", "label": "Vincent van Gogh", "type": "artist", "qid": "Q5582", "movement": "Post-Impressionism"},
    {"slug": "claude-monet", "label": "Claude Monet", "type": "artist", "qid": "Q296", "movement": "Impressionism"},
    {"slug": "leonardo-da-vinci", "label": "Leonardo da Vinci", "type": "artist", "qid": "Q762", "movement": "High Renaissance"},
    {"slug": "johannes-vermeer", "label": "Johannes Vermeer", "type": "artist", "qid": "Q41264", "movement": "Dutch Golden Age"},
    {"slug": "rembrandt", "label": "Rembrandt van Rijn", "type": "artist", "qid": "Q5598", "movement": "Dutch Golden Age"},
    {"slug": "impressionism", "label": "Impressionism (Movement)", "type": "movement", "qid": "Q40415", "movement": "Impressionism"},
]

SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
HEADERS = {
    "User-Agent": "ArtWhereAcademicProject/1.0 (https://github.com/jeongyeon-lim/artwhere; student-project@example.edu)",
    "Accept": "application/sparql-results+json"
}

def parse_wkt_point(wkt: Optional[str]):
    if not wkt or not wkt.startswith("Point("):
        return None, None
    try:
        coords = wkt.replace("Point(", "").replace(")", "").split()
        return float(coords[1]), float(coords[0])
    except Exception:
        return None, None

def fetch_target_works(target: dict, limit: int = 15) -> list[dict]:
    if target["type"] == "artist":
        filter_clause = f"?work wdt:P170 wd:{target['qid']}."
        artist_select = ""
    else:
        filter_clause = f"?work wdt:P135 wd:{target['qid']}. ?work wdt:P170 ?creator."
        artist_select = "?creatorLabel"

    query = f"""
    SELECT DISTINCT ?work ?workLabel {artist_select} ?collection ?collectionLabel ?cityLabel ?countryLabel ?coord ?image WHERE {{
      ?work wdt:P31 wd:Q3305213.
      {filter_clause}
      ?work wdt:P195 ?collection.
      OPTIONAL {{ ?collection wdt:P131 ?city. }}
      OPTIONAL {{ ?collection wdt:P17 ?country. }}
      OPTIONAL {{ ?collection wdt:P625 ?coord. }}
      OPTIONAL {{ ?work wdt:P18 ?image. }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    LIMIT {limit}
    """
    resp = requests.get(SPARQL_ENDPOINT, params={"query": query}, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    rows = resp.json()["results"]["bindings"]

    seen = set()
    records = []
    for r in rows:
        wid = r["work"]["value"].split("/")[-1]
        if wid in seen:
            continue
        title = r["workLabel"]["value"]
        if title.startswith("Q") and title[1:].isdigit():
            continue
        seen.add(wid)

        museum_name = r["collectionLabel"]["value"]
        coll_uri = r["collection"]["value"]
        is_private = ("private collection" in museum_name.lower()) or coll_uri.endswith("Q768717")
        lat, lon = parse_wkt_point(r.get("coord", {}).get("value"))

        artist_name = target["label"] if target["type"] == "artist" else r.get("creatorLabel", {}).get("value", "Various Artists")
        img_url = r.get("image", {}).get("value")
        if img_url and img_url.startswith("http://"):
            img_url = img_url.replace("http://", "https://", 1)

        record = ArtworkRecord(
            wikidata_id=wid,
            title=title,
            artist=artist_name,
            movement=target["movement"],
            museum="Private collection" if is_private else museum_name,
            is_private_collection=is_private,
            city=None if is_private else r.get("cityLabel", {}).get("value"),
            country=None if is_private else r.get("countryLabel", {}).get("value"),
            latitude=None if is_private else lat,
            longitude=None if is_private else lon,
            image_url=img_url,
        )
        records.append(record.model_dump())
    return records

def main():
    os.makedirs("data/artworks", exist_ok=True)
    index_list = []
    for target in CURATED_TARGETS:
        out_path = f"data/artworks/{target['slug']}.json"
        try:
            print(f"Fetching {target['label']}...")
            works = fetch_target_works(target)
            if works:
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(works, f, indent=2, ensure_ascii=False)
                print(f"  -> Saved {len(works)} records to {out_path}")
            else:
                print(f"  -> Empty response for {target['label']}; preserving existing file.")
        except Exception as exc:
            print(f"  -> Failed for {target['label']} ({type(exc).__name__}); preserving existing file.")

        if os.path.exists(out_path):
            with open(out_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
            index_list.append({
                "slug": target["slug"],
                "label": target["label"],
                "movement": target["movement"],
                "count": len(existing)
            })
        time.sleep(1.2)

    if index_list:
        with open("data/artworks/index.json", "w", encoding="utf-8") as f:
            json.dump(index_list, f, indent=2, ensure_ascii=False)
        print("Updated data/artworks/index.json")

if __name__ == "__main__":
    main()
