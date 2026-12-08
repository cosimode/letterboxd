"""Abbina ogni film di Letterboxd al suo ID su TMDB e scarica i dettagli.

- fonte principale: l'ID TMDB letto dalla pagina Letterboxd (raw.letterboxd_film,
  vedi resolve_letterboxd.py) -> metodo 'letterboxd_id'
- riserva, solo se l'ID manca: ricerca per titolo e anno (fuzzy matching)
- riprendibile: i film gia' abbinati vengono saltati
- le risposte di TMDB sono salvate in cache in data/tmdb/ (JSON grezzo)
- ogni abbinamento ha un metodo e un punteggio, cosi' i casi dubbi si rivedono a mano

Uso:
    python pipeline/enrich_tmdb.py           # abbina solo i film nuovi
    python pipeline/enrich_tmdb.py --redo    # rifa anche i casi dubbi (year_pm1, review, not_found)
    python pipeline/enrich_tmdb.py --rebuild # rifa tutti gli abbinamenti (i dettagli restano in cache)
"""
import csv
import json
import os
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import duckdb
import requests
from dotenv import find_dotenv, load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "letterboxd.duckdb"
CACHE = ROOT / "data" / "tmdb"
REPORT = ROOT / "data" / "report" / "match_review.csv"
API = "https://api.themoviedb.org/3"
MIN_SIM = 0.85  # somiglianza minima del titolo per accettare un abbinamento

load_dotenv(find_dotenv())
TOKEN = os.getenv("TMDB_TOKEN")
if not TOKEN:
    sys.exit("Manca TMDB_TOKEN nel file .env")

session = requests.Session()
session.headers.update({"Authorization": f"Bearer {TOKEN}", "accept": "application/json"})


def get(path, **params):
    for attempt in range(5):
        r = session.get(f"{API}{path}", params=params, timeout=20)
        if r.status_code == 429:  # rate limit: aspetta quanto chiede TMDB
            time.sleep(int(r.headers.get("Retry-After", 2)))
            continue
        if r.status_code >= 500:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"TMDB non risponde: {path}")


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = s.lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def sim(a, b):
    a, b = norm(a), norm(b)
    score = SequenceMatcher(None, a, b).ratio()
    # "Glass Onion" vs "Glass Onion: A Knives Out Mystery": il titolo Letterboxd e' l'inizio di quello TMDB
    if a and b.startswith(a + " "):
        score = max(score, 0.9)
    return score


def candidates(name, year, media):
    """Cerca su TMDB: prima con l'anno, poi senza. media = 'movie' | 'tv'."""
    year_key = "primary_release_year" if media == "movie" else "first_air_date_year"
    title_keys = ("title", "original_title") if media == "movie" else ("name", "original_name")
    date_key = "release_date" if media == "movie" else "first_air_date"
    seen, out = set(), []
    searches = ({"query": name, year_key: year}, {"query": name}) if year else ({"query": name},)
    for params in searches:
        for r in get(f"/search/{media}", **params).get("results", [])[:10]:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            ry = int(r[date_key][:4]) if r.get(date_key) else None
            out.append({
                "media": media, "id": r["id"], "title": r.get(title_keys[0]),
                "year": ry, "sim": max(sim(name, r.get(k)) for k in title_keys),
                "popularity": r.get("popularity", 0),
            })
    return out


def best_match(name, year):
    year = int(year) if year else None

    def ydiff(c):
        return abs(c["year"] - year) if (c["year"] and year) else 99

    found = candidates(name, year, "movie")
    # Letterboxd contiene anche miniserie (Chernobyl, The Undoing...) che su TMDB sono "tv":
    # se non c'e' un film con titolo e anno esatti, cerco sempre anche tra le serie
    if not any(c["sim"] >= MIN_SIM and ydiff(c) == 0 for c in found):
        found += candidates(name, year, "tv")

    good = [c for c in found if c["sim"] >= MIN_SIM]
    for diff, method in ((0, "exact"), (1, "year_pm1")):
        pool = [c for c in good if ydiff(c) <= diff]
        if pool:  # a parita' di anno vince il titolo piu' simile, poi il piu' popolare
            return max(pool, key=lambda c: (c["sim"], c["popularity"])), method

    if not found:
        return None, "not_found"
    # nessun candidato convincente: prendo il migliore ma lo segno da rivedere
    return max(found, key=lambda c: (c["sim"] - 0.05 * min(ydiff(c), 10), c["popularity"])), "review"


def parent_series(name):
    """'Black Mirror: San Junipero' -> la serie 'Black Mirror' (per episodi che TMDB non ha piu')."""
    if ":" not in name:
        return None
    found = [c for c in candidates(name.split(":")[0].strip(), None, "tv") if c["sim"] >= MIN_SIM]
    return max(found, key=lambda c: (c["sim"], c["popularity"])) if found else None


def fetch_details(media, tmdb_id):
    path = CACHE / f"{media}_{tmdb_id}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    extra = "credits,keywords" if media == "movie" else "credits,keywords,content_ratings"
    data = get(f"/{media}/{tmdb_id}", append_to_response=extra)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def from_letterboxd_id(name, media, tmdb_id):
    d = fetch_details(media, tmdb_id)
    title = d.get("title") or d.get("name")
    date = d.get("release_date") or d.get("first_air_date") or ""
    return {"media": media, "id": tmdb_id, "title": title,
            "year": int(date[:4]) if date else None, "sim": sim(name, title)}


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw.tmdb_match (
            letterboxd_uri VARCHAR PRIMARY KEY, name VARCHAR, year INTEGER,
            tmdb_media VARCHAR, tmdb_id INTEGER, tmdb_title VARCHAR, tmdb_year INTEGER,
            title_sim DOUBLE, method VARCHAR, matched_at TIMESTAMP DEFAULT now()
        )""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw.letterboxd_film (
            letterboxd_uri VARCHAR PRIMARY KEY, film_url VARCHAR, http_status INTEGER,
            tmdb_media VARCHAR, tmdb_id INTEGER, resolved_at TIMESTAMP DEFAULT now()
        )""")
    if "--rebuild" in sys.argv:
        n = con.execute("SELECT count(*) FROM raw.tmdb_match").fetchone()[0]
        con.execute("DELETE FROM raw.tmdb_match")
        print(f"--rebuild: rifaccio tutti i {n} abbinamenti")
    elif "--redo" in sys.argv:
        dubbi = "method IN ('year_pm1', 'review', 'not_found')"
        n = con.execute(f"SELECT count(*) FROM raw.tmdb_match WHERE {dubbi}").fetchone()[0]
        con.execute(f"DELETE FROM raw.tmdb_match WHERE {dubbi}")
        print(f"--redo: rifaccio {n} abbinamenti dubbi")
    # tutti i film distinti (visti + watchlist) dell'ultimo snapshot, non ancora abbinati
    todo = con.execute("""
        WITH films AS (
            SELECT "Letterboxd URI" AS uri, Name AS name, TRY_CAST(Year AS INT) AS year
            FROM raw.watched WHERE _snapshot_date = (SELECT max(_snapshot_date) FROM raw.watched)
            UNION
            SELECT "Letterboxd URI", Name, TRY_CAST(Year AS INT)
            FROM raw.watchlist WHERE _snapshot_date = (SELECT max(_snapshot_date) FROM raw.watchlist)
        )
        SELECT f.uri, f.name, f.year, l.tmdb_media, l.tmdb_id
        FROM films f
        LEFT JOIN raw.letterboxd_film l ON l.letterboxd_uri = f.uri
        WHERE f.uri NOT IN (SELECT letterboxd_uri FROM raw.tmdb_match)
        ORDER BY f.name
    """).fetchall()
    print(f"Film da abbinare: {len(todo)}")

    for i, (uri, name, year, lb_media, lb_id) in enumerate(todo, 1):
        try:
            m, method = None, None
            if lb_id:
                try:
                    m, method = from_letterboxd_id(name, lb_media, lb_id), "letterboxd_id"
                except requests.HTTPError as e:
                    if e.response is None or e.response.status_code != 404:
                        raise
                    # Letterboxd conserva titoli che TMDB ha cancellato (es. singoli episodi)
                    m = parent_series(name)
                    method = "episode" if m else "tmdb_missing"
            else:
                m, method = best_match(name, year)
                if method in ("review", "not_found") and parent_series(name):
                    m, method = parent_series(name), "episode"
            if m:
                fetch_details(m["media"], m["id"])
            con.execute("INSERT INTO raw.tmdb_match VALUES (?,?,?,?,?,?,?,?,?, now())", [
                uri, name, year,
                m and m["media"], m and m["id"], m and m["title"], m and m["year"],
                m and round(m["sim"], 3), method,
            ])
        except Exception as e:  # un film che fallisce non blocca gli altri; si riprova al prossimo giro
            print(f"  ERRORE {name} ({year}): {e}")
        if i % 50 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)}")

    print("\nRiepilogo abbinamenti:")
    for method, media, n in con.execute(
            "SELECT method, tmdb_media, count(*) FROM raw.tmdb_match GROUP BY ALL ORDER BY 3 DESC").fetchall():
        print(f"  {method:<14} {media or '-':<6} {n:>5}")

    rows = con.execute("""
        SELECT name, year, tmdb_media, tmdb_title, tmdb_year, title_sim, method, letterboxd_uri, tmdb_id
        FROM raw.tmdb_match WHERE method <> 'letterboxd_id'
        ORDER BY method, name
    """).fetchall()
    with REPORT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "year", "tmdb_media", "tmdb_title", "tmdb_year", "title_sim",
                    "method", "letterboxd_uri", "tmdb_id"])
        w.writerows(rows)
    print(f"\nDa rivedere: {len(rows)} righe -> {REPORT.relative_to(ROOT)}")
    con.close()


if __name__ == "__main__":
    main()
