select country_code, any_value(country_name) as country_name
from {{ ref('stg_tmdb__countries') }}
where country_code in (select country_code from {{ ref('bridge_film_country') }})
group by country_code
