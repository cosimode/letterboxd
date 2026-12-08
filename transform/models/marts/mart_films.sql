-- tutti i titoli visti, piatti e pronti per la griglia/ricerca della dashboard
with people as (
    select b.film_key,
        string_agg(p.person_name, ', ' order by p.person_name) filter (where b.role in ('director', 'creator')) as directors,
        string_agg(p.person_name, ', ' order by b.cast_order) filter (where b.role = 'actor' and b.cast_order < 3) as top_cast
    from {{ ref('bridge_film_person') }} b join {{ ref('dim_person') }} p using (person_id)
    group by b.film_key
),

genres as (
    select film_key, string_agg(genre_name, ', ' order by genre_name) as genres
    from {{ ref('bridge_film_genre') }} join {{ ref('dim_genre') }} using (genre_id)
    group by film_key
)

select
    f.film_key, f.film_name, f.film_year, f.is_series, f.is_episode,
    f.runtime_min, f.original_language, f.poster_url,
    a.rating, a.rating_10, a.is_liked,
    f.tmdb_vote_avg, f.tmdb_vote_count,
    round(a.rating_10 - f.tmdb_vote_avg, 1) as diff_vs_public,
    p.directors, p.top_cast, g.genres
from {{ ref('dim_film') }} f
join {{ ref('fct_film_activity') }} a using (film_key)
left join people p using (film_key)
left join genres g using (film_key)
where a.is_watched
