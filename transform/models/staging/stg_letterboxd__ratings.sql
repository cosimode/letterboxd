with src as (
    select * from {{ source('letterboxd', 'ratings') }}
    where _snapshot_date = (select max(_snapshot_date) from {{ source('letterboxd', 'ratings') }})
)

select
    "Letterboxd URI"               as letterboxd_uri,
    "Name"                         as film_name,
    try_cast("Year" as int)        as film_year,
    try_cast("Date" as date)       as rated_date,
    try_cast("Rating" as decimal(2, 1)) as rating,       -- 0.5 .. 5 stelle
    try_cast("Rating" as double) * 2    as rating_10,    -- stessa scala di TMDB
    _snapshot_date
from src
