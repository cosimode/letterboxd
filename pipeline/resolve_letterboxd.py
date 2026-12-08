"""Legge dalla pagina Letterboxd di ogni film l'ID TMDB esatto (chiave di join certa).

Letterboxd prende i dati da TMDB e scrive l'ID nella pagina del film
(attributi data-tmdb-id / data-tmdb-type). Una richiesta al secondo, riprendibile.

Uso:
    python pipeline/resolve_letterboxd.py --limit 20   # test
    python pipeline/resolve_letterboxd.py              # tutti quelli mancanti
"""
import re
import sys
import time
from pathlib import Path

import duckdb
import requests

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "letterboxd.duckdb"
PAUSE_S = 1.0

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
})


def resolve(uri):
    r = session.get(uri, timeout=20, allow_redirects=True)
    if r.status_code != 200:
        return r.status_code, r.url, None, None
    # fonte principale: il link "TMDB" della pagina (themoviedb.org/movie/123 o /tv/123)
    link = re.search(r'themoviedb\.org/(movie|tv)/(\d+)', r.text)
    if link:
        return 200, r.url, link.group(1), int(link.group(2))
    # riserva: gli attributi data-tmdb-* del body
    tmdb_id = re.search(r'data-tmdb-id="(\d+)"', r.text)
    tmdb_type = re.search(r'data-tmdb-type="(\w+)"', r.text)
    return (200, r.url,
            tmdb_type.group(1) if tmdb_type else None,
            int(tmdb_id.group(1)) if tmdb_id else None)


def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    con = duckdb.connect(str(DB_PATH))
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw.letterboxd_film (
            letterboxd_uri VARCHAR PRIMARY KEY, film_url VARCHAR, http_status INTEGER,
            tmdb_media VARCHAR, tmdb_id INTEGER, resolved_at TIMESTAMP DEFAULT now()
        )""")
    todo = [r[0] for r in con.execute("""
        SELECT DISTINCT "Letterboxd URI" FROM raw.watched
        WHERE _snapshot_date = (SELECT max(_snapshot_date) FROM raw.watched)
        UNION
        SELECT DISTINCT "Letterboxd URI" FROM raw.watchlist
        WHERE _snapshot_date = (SELECT max(_snapshot_date) FROM raw.watchlist)
        EXCEPT
        SELECT letterboxd_uri FROM raw.letterboxd_film WHERE tmdb_id IS NOT NULL
        ORDER BY 1
    """).fetchall()][:limit]
    print(f"Pagine da leggere: {len(todo)}")

    blocked = 0
    for i, uri in enumerate(todo, 1):
        try:
            status, url, media, tmdb_id = resolve(uri)
        except requests.RequestException as e:
            status, url, media, tmdb_id = -1, None, None, None
            print(f"  errore rete {uri}: {e}")
        con.execute("INSERT OR REPLACE INTO raw.letterboxd_film VALUES (?,?,?,?,?, now())",
                    [uri, url, status, media, tmdb_id])
        if limit:  # in modalita' test mostro ogni riga
            print(f"  {uri:<28} {status}  {media or '-':<6} {tmdb_id or '-':<8} {url}")
        if status in (403, 429):
            blocked += 1
            if blocked >= 3:
                sys.exit(f"Letterboxd blocca le richieste (HTTP {status}): mi fermo.")
            time.sleep(30)
        if not limit and (i % 100 == 0 or i == len(todo)):
            print(f"  {i}/{len(todo)}")
        time.sleep(PAUSE_S)

    print("\nRiepilogo:")
    for status, media, n, no_id in con.execute("""
        SELECT http_status, tmdb_media, count(*), count(*) FILTER (WHERE tmdb_id IS NULL)
        FROM raw.letterboxd_film GROUP BY ALL ORDER BY 3 DESC""").fetchall():
        print(f"  HTTP {status}  {media or '-':<6} {n:>5}  (senza ID: {no_id})")
    con.close()


if __name__ == "__main__":
    main()
