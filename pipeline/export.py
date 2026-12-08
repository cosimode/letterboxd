"""Esporta i dati finali per chi li consuma:
- web/data/<mart>.json         -> dashboard web (un file per grafico)
- export/parquet/<tabella>.parquet -> Power BI (core = modello a stella, mart = tabelle pronte)

Uso:
    python pipeline/export.py
"""
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RUN_RESULTS = ROOT / "transform" / "target" / "run_results.json"   # scritto da dbt build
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

    # metadati della pipeline mostrati nella pagina (cosi' i numeri non sono scritti a mano)
    titles, exact = con.execute("""
        SELECT count(*), count(*) FILTER (WHERE match_method = 'letterboxd_id') FROM core.dim_film
    """).fetchone()
    updated = con.execute("SELECT max(_snapshot_date) FROM raw.watched").fetchone()[0]
    first = con.execute("""
        SELECT min(TRY_CAST("Date" AS DATE)) FROM raw.watched
        WHERE _snapshot_date = (SELECT max(_snapshot_date) FROM raw.watched)
    """).fetchone()[0]
    tests = None
    if RUN_RESULTS.exists():
        res = json.loads(RUN_RESULTS.read_text(encoding="utf-8"))["results"]
        tests = sum(1 for r in res if r["unique_id"].startswith("test.") and r["status"] == "pass")
    meta = [{"titles_tracked": titles, "pct_exact_key": round(exact / titles, 4),
             "tests_passed": tests, "updated_at": str(updated), "first_logged": str(first)}]
    (OUT_JSON / "mart_pipeline_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    print(f"  pipeline_meta: {meta[0]}")
    con.close()


if __name__ == "__main__":
    main()
