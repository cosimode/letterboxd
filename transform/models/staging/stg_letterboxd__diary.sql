-- oggi vuoto: pronto per quando il diario verra' usato (data di visione reale, rewatch)
with src as (
    select * from {{ source('letterboxd', 'diary') }}
    where _snapshot_date = (select max(_snapshot_date) from {{ source('letterboxd', 'diary') }})
)

select
    "Letterboxd URI"                    as letterboxd_uri,
    "Name"                              as film_name,
    try_cast("Year" as int)             as film_year,
    try_cast("Watched Date" as date)    as watched_date,
    try_cast("Rating" as decimal(2, 1)) as rating,
    coalesce("Rewatch" = 'Yes', false)  as is_rewatch,
    "Tags"                              as tags,
    _snapshot_date
from src
