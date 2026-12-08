-- registi (almeno 3 film) e attori principali (primi 5 del cast, almeno 5 film)
with base as (
    select
        case when b.role = 'actor' then 'actor' else 'director' end as role,
        b.person_id, f.film_key, f.film_name, f.film_year, f.rating, f.is_liked, f.poster_url
    from {{ ref('bridge_film_person') }} b
    join {{ ref('mart_films') }} f using (film_key)
    where (b.role in ('director', 'creator') or (b.role = 'actor' and b.cast_order < 5))
      -- gli episodi (es. 9 di Love, Death & Robots) non devono gonfiare creatore e cast della serie
      and not f.is_episode
)

select
    role, person_id, p.person_name,
    count(*)                              as films,
    round(avg(rating), 2)                 as avg_rating,
    count(*) filter (where is_liked)      as liked,
    -- il film votato meglio, per la card
    arg_max(film_name, coalesce(rating, 0)) as best_film,
    arg_max(poster_url, coalesce(rating, 0)) as best_poster
from base join {{ ref('dim_person') }} p using (person_id)
group by all
having (role = 'director' and count(*) >= 3) or (role = 'actor' and count(*) >= 5)
order by role, films desc, avg_rating desc
