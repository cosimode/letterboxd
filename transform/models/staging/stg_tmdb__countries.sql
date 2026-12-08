with src as (
    select
        regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 1)               as tmdb_media,
        cast(regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 2) as int)  as tmdb_id,
        unnest(from_json(json -> 'production_countries',
                         '[{"iso_3166_1": "VARCHAR", "name": "VARCHAR"}]')) as c
    from {{ source('tmdb', 'tmdb_details') }}
)

select tmdb_media, tmdb_id, c.iso_3166_1 as country_code, c.name as country_name
from src
