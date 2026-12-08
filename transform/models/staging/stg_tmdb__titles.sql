-- una riga per film/serie TMDB, dai JSON in cache
with src as (
    select
        regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 1)               as tmdb_media,
        cast(regexp_extract(filename, '(movie|tv)_(\d+)\.json$', 2) as int)  as tmdb_id,
        json
    from {{ source('tmdb', 'tmdb_details') }}
)

select
    tmdb_media,
    tmdb_id,
    coalesce(json ->> 'title', json ->> 'name')                       as title,
    coalesce(json ->> 'original_title', json ->> 'original_name')     as original_title,
    json ->> 'original_language'                                      as original_language,
    try_cast(nullif(coalesce(json ->> 'release_date', json ->> 'first_air_date'), '') as date) as release_date,
    coalesce(
        nullif(try_cast(json ->> 'runtime' as int), 0),
        try_cast(json -> 'episode_run_time' ->> 0 as int)
    )                                                                 as runtime_min,
    try_cast(json ->> 'vote_average' as double)                       as tmdb_vote_avg,
    try_cast(json ->> 'vote_count' as int)                            as tmdb_vote_count,
    try_cast(json ->> 'popularity' as double)                         as tmdb_popularity,
    nullif(try_cast(json ->> 'budget' as bigint), 0)                  as budget_usd,
    nullif(try_cast(json ->> 'revenue' as bigint), 0)                 as revenue_usd,
    json ->> 'poster_path'                                            as poster_path,
    json ->> 'overview'                                               as overview
from src
