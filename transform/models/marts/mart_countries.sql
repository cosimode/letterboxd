-- country_code = ISO 3166-1 alpha-2, per la mappa
select c.country_code, c.country_name, count(*) as films, round(avg(f.rating), 2) as avg_rating
from {{ ref('mart_films') }} f
join {{ ref('bridge_film_country') }} using (film_key)
join {{ ref('dim_country') }} c using (country_code)
group by all order by films desc
