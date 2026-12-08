-- Tra i titoli abbinati a TMDB, almeno il 97% deve avere: dettagli, un genere, un regista/creatore.
-- Restituisce una riga (= test fallito) per ogni copertura sotto soglia.
with matched as (
    select * from {{ ref('stg_tmdb__match') }} where tmdb_id is not null
),

coverage as (
    select
        avg(case when t.tmdb_id is not null then 1.0 else 0 end) as pct_details,
        avg(case when exists (
                select 1 from {{ ref('stg_tmdb__genres') }} g
                where g.tmdb_media = m.tmdb_media and g.tmdb_id = m.tmdb_id) then 1.0 else 0 end) as pct_genre,
        avg(case when exists (
                select 1 from {{ ref('stg_tmdb__credits') }} c
                where c.tmdb_media = m.tmdb_media and c.tmdb_id = m.tmdb_id
                  and c.role in ('director', 'creator')) then 1.0 else 0 end) as pct_director
    from matched m
    left join {{ ref('stg_tmdb__titles') }} t using (tmdb_media, tmdb_id)
)

select * from (
    select 'details' as what, pct_details as pct from coverage
    union all select 'genre', pct_genre from coverage
    union all select 'director_or_creator', pct_director from coverage
) where pct < 0.97
