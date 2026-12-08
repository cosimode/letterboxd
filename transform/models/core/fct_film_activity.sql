-- grana: un titolo. Cosa ho fatto con quel titolo su Letterboxd.
select
    f.film_key,
    w.letterboxd_uri is not null       as is_watched,
    w.logged_date,                      -- data di inserimento su Letterboxd, non di visione
    r.rating,                           -- 0.5 .. 5
    r.rating_10,                        -- 1 .. 10, confrontabile con tmdb_vote_avg
    r.rated_date,
    lk.letterboxd_uri is not null      as is_liked,
    wl.letterboxd_uri is not null      as in_watchlist,
    wl.added_date                      as watchlist_added_date
from {{ ref('dim_film') }} f
left join {{ ref('stg_letterboxd__watched') }}   w  on w.letterboxd_uri  = f.film_key
left join {{ ref('stg_letterboxd__ratings') }}   r  on r.letterboxd_uri  = f.film_key
left join {{ ref('stg_letterboxd__likes') }}     lk on lk.letterboxd_uri = f.film_key
left join {{ ref('stg_letterboxd__watchlist') }} wl on wl.letterboxd_uri = f.film_key
