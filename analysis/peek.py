"""Sguardo veloce ai dati del livello core (sola lettura): numeri di controllo e spunti per la dashboard."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
con = duckdb.connect(str(ROOT / "data" / "letterboxd.duckdb"), read_only=True)

# film visti, con dati TMDB e attivita' (CTE: il database e' aperto in sola lettura)
SEEN = """
WITH seen AS (
    SELECT f.*, a.rating, a.rating_10, a.is_liked
    FROM core.dim_film f JOIN core.fct_film_activity a USING (film_key)
    WHERE a.is_watched
)
"""


def show(title, sql, rows=15):
    print(f"\n=== {title}")
    con.sql(SEEN + sql).show(max_rows=rows, max_width=200)


show("Panoramica", """
    SELECT
        count(*) FILTER (WHERE a.is_watched)                                        AS visti,
        count(*) FILTER (WHERE a.rating IS NOT NULL)                                AS votati,
        count(*) FILTER (WHERE a.is_liked)                                          AS like,
        count(*) FILTER (WHERE a.in_watchlist)                                      AS watchlist,
        count(*) FILTER (WHERE a.is_watched AND f.is_series AND NOT f.is_episode)   AS serie_viste,
        round(sum(f.runtime_min) FILTER (WHERE a.is_watched AND NOT f.is_series) / 60) AS ore_di_film,
        round(avg(a.rating), 2)                                                     AS media_voto
    FROM core.dim_film f JOIN core.fct_film_activity a USING (film_key)
""")

show("Registi piu' visti", """
    SELECT p.person_name AS regista, count(*) AS film, round(avg(s.rating), 2) AS mio_voto
    FROM seen s
    JOIN core.bridge_film_person b ON b.film_key = s.film_key AND b.role = 'director'
    JOIN core.dim_person p USING (person_id)
    GROUP BY ALL ORDER BY film DESC, mio_voto DESC LIMIT 15
""")

show("Attori piu' visti (primi 5 del cast)", """
    SELECT p.person_name AS attore, count(*) AS film, round(avg(s.rating), 2) AS mio_voto
    FROM seen s
    JOIN core.bridge_film_person b ON b.film_key = s.film_key AND b.role = 'actor' AND b.cast_order < 5
    JOIN core.dim_person p USING (person_id)
    GROUP BY ALL ORDER BY film DESC, mio_voto DESC LIMIT 15
""")

show("Il mio voto contro il pubblico TMDB (film con almeno 500 voti)", """
    SELECT count(*) AS film,
           round(avg(rating_10), 2)             AS mio_voto_10,
           round(avg(tmdb_vote_avg), 2)         AS tmdb_10,
           round(corr(rating_10, tmdb_vote_avg), 2) AS correlazione
    FROM seen WHERE rating IS NOT NULL AND tmdb_vote_count >= 500
""")

show("Dove sono piu' generoso del pubblico", """
    SELECT film_name, film_year, rating AS mio, round(tmdb_vote_avg / 2, 1) AS tmdb_stelle,
           round(rating_10 - tmdb_vote_avg, 1) AS scarto_10
    FROM seen WHERE rating IS NOT NULL AND tmdb_vote_count >= 500
    ORDER BY scarto_10 DESC LIMIT 10
""", rows=10)

show("Dove sono piu' severo del pubblico", """
    SELECT film_name, film_year, rating AS mio, round(tmdb_vote_avg / 2, 1) AS tmdb_stelle,
           round(rating_10 - tmdb_vote_avg, 1) AS scarto_10
    FROM seen WHERE rating IS NOT NULL AND tmdb_vote_count >= 500
    ORDER BY scarto_10 ASC LIMIT 10
""", rows=10)

show("Decenni", """
    SELECT (film_year // 10) * 10 AS decennio, count(*) AS film, round(avg(rating), 2) AS mio_voto
    FROM seen GROUP BY ALL ORDER BY decennio
""", rows=20)

show("Generi", """
    SELECT g.genre_name AS genere, count(*) AS film, round(avg(s.rating), 2) AS mio_voto
    FROM seen s JOIN core.bridge_film_genre USING (film_key) JOIN core.dim_genre g USING (genre_id)
    GROUP BY ALL ORDER BY film DESC
""", rows=25)

show("Paesi di produzione", """
    SELECT c.country_name AS paese, count(*) AS film, round(avg(s.rating), 2) AS mio_voto
    FROM seen s JOIN core.bridge_film_country USING (film_key) JOIN core.dim_country c USING (country_code)
    GROUP BY ALL ORDER BY film DESC LIMIT 15
""")

show("Lingua originale", """
    SELECT original_language AS lingua, count(*) AS film, round(avg(rating), 2) AS mio_voto
    FROM seen GROUP BY ALL ORDER BY film DESC LIMIT 10
""", rows=10)
