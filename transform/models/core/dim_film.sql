-- una riga per titolo presente su Letterboxd (visto e/o in watchlist), arricchito con TMDB
with letterboxd as (
    select letterboxd_uri, film_name, film_year from {{ ref('stg_letterboxd__watched') }}
    union
    select letterboxd_uri, film_name, film_year from {{ ref('stg_letterboxd__watchlist') }}
),

-- un URI puo' comparire in entrambi: tengo una sola riga
letterboxd_dedup as (
    select letterboxd_uri, any_value(film_name) as film_name, any_value(film_year) as film_year
    from letterboxd group by letterboxd_uri
)

select
    l.letterboxd_uri                                   as film_key,
    l.film_name,
    l.film_year,
    m.tmdb_media,
    m.tmdb_id,
    m.match_method,
    m.tmdb_media = 'tv'                                as is_series,
    m.match_method = 'episode'                         as is_episode,
    t.title                                            as tmdb_title,
    t.original_title,
    t.original_language,
    t.release_date,
    t.runtime_min,
    t.tmdb_vote_avg,
    t.tmdb_vote_count,
    t.tmdb_popularity,
    t.budget_usd,
    t.revenue_usd,
    'https://image.tmdb.org/t/p/w342' || t.poster_path as poster_url,
    t.overview
from letterboxd_dedup l
left join {{ ref('stg_tmdb__match') }} m using (letterboxd_uri)
left join {{ ref('stg_tmdb__titles') }} t using (tmdb_media, tmdb_id)
