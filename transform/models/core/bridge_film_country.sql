select distinct f.film_key, c.country_code
from {{ ref('dim_film') }} f
join {{ ref('stg_tmdb__countries') }} c using (tmdb_media, tmdb_id)
