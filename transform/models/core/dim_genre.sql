select genre_id, any_value(genre_name) as genre_name
from {{ ref('stg_tmdb__genres') }}
where genre_id in (select genre_id from {{ ref('bridge_film_genre') }})
group by genre_id
