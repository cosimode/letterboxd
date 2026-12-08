select
    count(*)                                                   as films_watched,
    count(rating)                                              as films_rated,
    count(*) filter (where is_liked)                           as films_liked,
    count(*) filter (where is_series and not is_episode)       as series_watched,
    round(sum(runtime_min) filter (where not is_series) / 60)  as hours_of_film,
    round(avg(rating), 2)                                      as avg_rating,
    (select count(*) from {{ ref('fct_film_activity') }} where in_watchlist) as watchlist_size,
    (select count(distinct country_code) from {{ ref('bridge_film_country') }} b
        join {{ ref('fct_film_activity') }} a using (film_key) where a.is_watched) as countries,
    (select count(distinct person_id) from {{ ref('bridge_film_person') }} b
        join {{ ref('fct_film_activity') }} a using (film_key)
        where a.is_watched and b.role = 'director')            as directors
from {{ ref('mart_films') }}
