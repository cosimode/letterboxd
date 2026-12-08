-- persone legate a ogni titolo: registi (film), creatori (serie), primi 10 attori
with src as (
    select
        regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 1)               as tmdb_media,
        cast(regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 2) as int)  as tmdb_id,
        json
    from {{ source('tmdb', 'tmdb_details') }}
),

crew as (
    select tmdb_media, tmdb_id,
        unnest(from_json(json -> 'credits' -> 'crew',
                         '[{"id": "INTEGER", "name": "VARCHAR", "job": "VARCHAR"}]')) as p
    from src
),

creators as (
    select tmdb_media, tmdb_id,
        unnest(from_json(json -> 'created_by', '[{"id": "INTEGER", "name": "VARCHAR"}]')) as p
    from src
),

cast_ as (
    select tmdb_media, tmdb_id,
        unnest(from_json(json -> 'credits' -> 'cast',
                         '[{"id": "INTEGER", "name": "VARCHAR", "character": "VARCHAR", "order": "INTEGER"}]')) as p
    from src
)

select tmdb_media, tmdb_id, p.id as person_id, p.name as person_name, 'director' as role, null::int as cast_order
from crew where p.job = 'Director'
union all
select tmdb_media, tmdb_id, p.id, p.name, 'creator', null
from creators
union all
select tmdb_media, tmdb_id, p.id, p.name, 'actor', p."order"
from cast_ where p."order" < 10
