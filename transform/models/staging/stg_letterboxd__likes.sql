with src as (
    select * from {{ source('letterboxd', 'likes_films') }}
    where _snapshot_date = (select max(_snapshot_date) from {{ source('letterboxd', 'likes_films') }})
)

select
    "Letterboxd URI"          as letterboxd_uri,
    "Name"                    as film_name,
    try_cast("Year" as int)   as film_year,
    try_cast("Date" as date)  as liked_date,
    _snapshot_date
from src
