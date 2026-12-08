"""Valuta l'abbinamento per titolo (raw.tmdb_match) contro l'ID esatto letto da Letterboxd
(raw.letterboxd_film). Sola lettura: stampa le metriche e scrive i disaccordi in un CSV."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "report" / "fuzzy_vs_letterboxd.csv"

con = duckdb.connect(str(ROOT / "data" / "letterboxd.duckdb"), read_only=True)
con.execute("""
    CREATE TEMP VIEW cmp AS
    SELECT m.letterboxd_uri, m.name, m.year, m.method,
           m.tmdb_media AS fuzzy_media, m.tmdb_id AS fuzzy_id, m.tmdb_title AS fuzzy_title,
           l.tmdb_media AS true_media,  l.tmdb_id AS true_id,  l.film_url,
           CASE WHEN l.tmdb_id IS NULL THEN 'no_truth'
                WHEN m.tmdb_id = l.tmdb_id AND m.tmdb_media = l.tmdb_media THEN 'ok'
                ELSE 'wrong' END AS esito
    FROM raw.tmdb_match m
    LEFT JOIN raw.letterboxd_film l USING (letterboxd_uri)
""")

print("Per metodo di abbinamento:")
for row in con.execute("""
    SELECT method, count(*) n,
           count(*) FILTER (WHERE esito = 'ok')    ok,
           count(*) FILTER (WHERE esito = 'wrong') wrong,
           round(100.0 * count(*) FILTER (WHERE esito = 'ok') / count(*) FILTER (WHERE esito <> 'no_truth'), 1) pct_ok
    FROM cmp GROUP BY method ORDER BY n DESC""").fetchall():
    print("  {:<10} {:>5} titoli  ok {:>5}  sbagliati {:>4}  precisione {}%".format(*row))

tot = con.execute("""
    SELECT count(*) FILTER (WHERE esito = 'ok'), count(*) FILTER (WHERE esito = 'wrong'),
           count(*) FILTER (WHERE esito = 'no_truth') FROM cmp""").fetchone()
print(f"\nTotale: {tot[0]} giusti, {tot[1]} sbagliati, {tot[2]} senza ID Letterboxd")

con.execute(f"""COPY (SELECT * FROM cmp WHERE esito <> 'ok' ORDER BY esito, method, name)
                TO '{OUT.as_posix()}' (HEADER)""")
print(f"Disaccordi -> {OUT.relative_to(ROOT)}")
