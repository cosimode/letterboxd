select person_id, any_value(person_name) as person_name
from {{ ref('stg_tmdb__credits') }}
where person_id in (select person_id from {{ ref('bridge_film_person') }})
group by person_id
