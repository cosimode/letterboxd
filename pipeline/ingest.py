"""Carica un export di Letterboxd nel layer raw di DuckDB.

Ogni export e' uno snapshot: le righe vengono marcate con la data dell'export,
e ricaricare lo stesso export sostituisce solo le sue righe (idempotente).

Uso:
    python pipeline/ingest.py                 # prende l'export piu' recente trovato
    python pipeline/ingest.py <cartella>      # export specifico
"""
import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "letterboxd.duckdb"
SEARCH_DIR = ROOT.parent  # la cartella "progetto letterboxd" con gli export

# file dell'export -> tabella raw
FILES = {
    "watched.csv": "watched",
    "ratings.csv": "ratings",
    "diary.csv": "diary",
    "watchlist.csv": "watchlist",
    "likes/films.csv": "likes_films",
}


def find_latest_export() -> Path:
    exports = [p for p in SEARCH_DIR.rglob("letterboxd-*-utc") if p.is_dir()]
    if not exports:
        sys.exit(f"Nessun export 'letterboxd-*-utc' trovato sotto {SEARCH_DIR}")
    return max(exports, key=lambda p: p.name)  # il nome contiene la data


def export_date(folder: Path) -> str:
    m = re.search(r"(\d{4}-\d{2}-\d{2})-\d{2}-\d{2}-utc$", folder.name)
    if not m:
        sys.exit(f"Non riesco a leggere la data dal nome: {folder.name}")
    return m.group(1)


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else find_latest_export()
    snap = export_date(folder)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")

    print(f"Export: {folder.name}  (snapshot {snap})")
    for rel, table in FILES.items():
        path = folder / rel
        if not path.exists():
            print(f"  {rel:<18} mancante, salto")
            continue
        # tutto come testo: i tipi si sistemano nello staging, non qui
        src = (f"read_csv('{path.as_posix()}', header=true, all_varchar=true)")
        con.execute(f"""
            CREATE TABLE IF NOT EXISTS raw.{table} AS
            SELECT *, NULL::DATE AS _snapshot_date, NULL::TIMESTAMP AS _loaded_at
            FROM {src} LIMIT 0
        """)
        con.execute(f"DELETE FROM raw.{table} WHERE _snapshot_date = ?", [snap])
        con.execute(f"""
            INSERT INTO raw.{table} BY NAME
            SELECT *, ?::DATE AS _snapshot_date, now() AS _loaded_at FROM {src}
        """, [snap])
        n = con.execute(f"SELECT count(*) FROM raw.{table} WHERE _snapshot_date = ?", [snap]).fetchone()[0]
        print(f"  {rel:<18} -> raw.{table:<12} {n:>5} righe")
    con.close()


if __name__ == "__main__":
    main()
