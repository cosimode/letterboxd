-- fallisce se il modello ha meno righe del previsto (protegge da sorgenti vuote o percorsi sbagliati)
{% test min_rows(model, min_count) %}
select count(*) as n from {{ model }} having count(*) < {{ min_count }}
{% endtest %}
