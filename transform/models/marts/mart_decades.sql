-- i decenni prima del 1950 hanno pochissimi film: li raggruppo in un'unica colonna
select
    case when film_year < 1950 then 'pre1950' else cast((film_year // 10) * 10 as varchar) end as decade,
    count(*)              as films,
    round(avg(rating), 2) as avg_rating
from {{ ref('mart_films') }}
where film_year is not null
group by all
order by min(film_year)
