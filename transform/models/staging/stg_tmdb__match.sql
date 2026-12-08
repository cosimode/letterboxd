-- abbinamento automatico + correzioni manuali (seed). La correzione vince sempre.
with auto as (
    select * from {{ source('tmdb', 'tmdb_match') }}
),

overrides as (
    select * from {{ ref('tmdb_match_overrides') }}
)

select
    auto.letterboxd_uri,
    coalesce(o.tmdb_media, auto.tmdb_media)               as tmdb_media,
    coalesce(o.tmdb_id, auto.tmdb_id)                     as tmdb_id,
    case when o.letterboxd_uri is not null then 'manual' else auto.method end as match_method,
    auto.title_sim
from auto
left join overrides o using (letterboxd_uri)
