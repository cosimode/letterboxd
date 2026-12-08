"""Esporta i dati finali per chi li consuma:
- web/data/<mart>.json         -> dashboard web (un file per grafico)
- export/parquet/<tabella>.parquet -> Power BI (core = modello a stella, mart = tabelle pronte)

Uso:
    python pipeline/export.py
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "web" / "data"   # letti direttamente dal sito
OUT_PARQUET = ROOT / "export" / "parquet"


def main():
    OUT_JSON.mkdir(parents=True, exist_ok=True)
    OUT_PARQUET.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(ROOT / "data" / "letterboxd.duckdb"), read_only=True)
    tables = con.execute("""
        SELECT table_schema, table_name FROM information_schema.tables
        WHERE table_schema IN ('core', 'mart') ORDER BY 1, 2
    """).fetchall()

    for schema, name in tables:
        n = con.execute(f"SELECT count(*) FROM {schema}.{name}").fetchone()[0]
        con.execute(f"COPY {schema}.{name} TO '{(OUT_PARQUET / f'{name}.parquet').as_posix()}' (FORMAT PARQUET)")
        line = f"  {schema}.{name:<26} {n:>6} righe  -> parquet"
        if schema == "mart":
            con.execute(f"COPY {schema}.{name} TO '{(OUT_JSON / f'{name}.json').as_posix()}' (FORMAT JSON, ARRAY true)")
            line += " + json"
        print(line)
    con.close()


if __name__ == "__main__":
    main()
