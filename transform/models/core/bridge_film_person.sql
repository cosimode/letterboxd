-- una persona puo' avere piu' crediti nello stesso ruolo (es. due personaggi): ne tengo uno
select
    f.film_key,
    c.person_id,
    c.role,
    min(c.cast_order) as cast_order
from {{ ref('dim_film') }} f
join {{ ref('stg_tmdb__credits') }} c using (tmdb_media, tmdb_id)
group by all
