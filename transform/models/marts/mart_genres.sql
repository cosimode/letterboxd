select g.genre_name, count(*) as films, round(avg(f.rating), 2) as avg_rating,
       round(avg(f.diff_vs_public), 2) as avg_diff_vs_public
from {{ ref('mart_films') }} f
join {{ ref('bridge_film_genre') }} using (film_key)
join {{ ref('dim_genre') }} g using (genre_id)
group by all order by films desc
