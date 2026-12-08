-- i generi delle serie TMDB ("Sci-Fi & Fantasy"...) vengono ricondotti a quelli dei film (seed genre_map)
select distinct f.film_key, coalesce(m.genre_id, g.genre_id) as genre_id
from {{ ref('dim_film') }} f
join {{ ref('stg_tmdb__genres') }} g using (tmdb_media, tmdb_id)
left join {{ ref('genre_map') }} m on m.source_genre_id = g.genre_id
