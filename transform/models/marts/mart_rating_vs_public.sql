-- scatter: il mio voto contro il pubblico TMDB (solo film con abbastanza voti per essere significativi)
select film_key, film_name, film_year, poster_url, rating, rating_10, tmdb_vote_avg, tmdb_vote_count, diff_vs_public
from {{ ref('mart_films') }}
where rating is not null and tmdb_vote_count >= 500
