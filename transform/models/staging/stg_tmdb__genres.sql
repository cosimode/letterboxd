with src as (
    select
        regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 1)               as tmdb_media,
        cast(regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 2) as int)  as tmdb_id,
        unnest(from_json(json -> 'genres', '[{"id": "INTEGER", "name": "VARCHAR"}]')) as g
    from {{ source('tmdb', 'tmdb_details') }}
)

select tmdb_media, tmdb_id, g.id as genre_id, g.name as genre_name
from src
