select rating, count(*) as films
from {{ ref('mart_films') }}
where rating is not null
group by rating order by rating
