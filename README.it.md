# Cosimo al cinema

[English](README.md) · **Italiano**

**Una piccola pipeline dati, costruita come in produzione, sul mio diario di Letterboxd.**
1.532 film registrati dal 2020, arricchiti con TMDB, modellati come schema a stella con dbt su DuckDB, testati, e pubblicati come dashboard editoriale (IT/EN) e come dataset per Power BI.

**Online:** https://cosimode.github.io/letterboxd

![Dashboard](docs/screenshot.png)

---

## Architettura

```mermaid
flowchart LR
    A[Export Letterboxd<br/>ZIP / CSV] -->|ingest.py| B[(DuckDB<br/>raw)]
    L[Pagine film Letterboxd] -->|resolve_letterboxd.py<br/>ID TMDB esatto| B
    T[API TMDB] -->|enrich_tmdb.py<br/>JSON in cache| B
    B -->|dbt| S[staging<br/>viste]
    S -->|dbt| C[core<br/>schema a stella]
    C -->|dbt| M[mart<br/>uno per grafico]
    M -->|export.py| J[JSON] --> W[Dashboard web<br/>GitHub Pages]
    C & M -->|export.py| P[Parquet] --> PB[Power BI]
```

| Livello | Cosa succede | Dove |
|---|---|---|
| **raw** | Ogni export viene caricato come snapshot datato, tutto come testo. Ricaricare lo stesso export ne sostituisce le righe, senza mai duplicarle. | `pipeline/ingest.py` |
| **chiave** | Per ogni titolo l'ID TMDB viene letto dalla sua pagina Letterboxd (1 richiesta al secondo, riprendibile). | `pipeline/resolve_letterboxd.py` |
| **arricchimento** | Dettagli, crediti, generi e paesi dall'API di TMDB. JSON grezzi in cache su disco, nuovi tentativi su errori 429/5xx, riprendibile. | `pipeline/enrich_tmdb.py` |
| **staging** | Tipi, nomi delle colonne, solo l'ultimo snapshot; i JSON di TMDB spacchettati direttamente dai file in cache. | `transform/models/staging` |
| **core** | Schema a stella: `dim_film`, `dim_person`, `dim_genre`, `dim_country`, tabelle ponte per le relazioni molti-a-molti, `fct_film_activity`. | `transform/models/core` |
| **mart** | Una tabella per ogni elemento della dashboard (panoramica, autori, decenni, voto contro pubblico…). | `transform/models/marts` |
| **consumo** | Mart → JSON per la pagina web; core + mart → Parquet per Power BI. | `pipeline/export.py` |

### Modello dati

```mermaid
erDiagram
    dim_film ||--|| fct_film_activity : "film_key"
    dim_film ||--o{ bridge_film_person : ""
    dim_film ||--o{ bridge_film_genre : ""
    dim_film ||--o{ bridge_film_country : ""
    dim_person ||--o{ bridge_film_person : ""
    dim_genre ||--o{ bridge_film_genre : ""
    dim_country ||--o{ bridge_film_country : ""
```

## Il problema interessante: collegare Letterboxd a TMDB

L'export di Letterboxd non contiene nessun ID esterno: solo titolo, anno e un link breve. La prima versione cercava i film su TMDB per **titolo e anno** (fuzzy matching, con tentativi su anno ±1 e sulle serie TV).

Confrontata con i valori certi, arrivava al **97,7% di precisione**, ma i suoi **38 errori** erano i peggiori possibili: i film più visibili.

- **Omonimi dello stesso anno**: *Split* di Shyamalan, *The Witch* di Eggers ed *Enemy* di Villeneuve erano finiti su film sconosciuti con lo stesso titolo e lo stesso anno.
- **Miniserie scambiate per film**: *Chernobyl*, *The Last Dance*, *Maid*.
- **Episodi** registrati come titoli a sé.

Letterboxd prende il suo catalogo da TMDB, quindi ogni pagina film contiene l'ID TMDB esatto. Leggerlo dà una **chiave di join deterministica**: oggi il **99,1%** dei titoli è abbinato in modo esatto e la ricerca per titolo resta solo come riserva. I casi limite rimasti sono espliciti e tracciati:

| metodo | titoli | significato |
|---|---:|---|
| `letterboxd_id` | 1.656 | ID esatto dalla pagina Letterboxd |
| `episode` | 14 | episodi cancellati da TMDB → collegati alla serie madre |
| `tmdb_missing` | 1 | su TMDB non esiste |
| `manual` | 0 | correzioni in `transform/seeds/tmdb_match_overrides.csv` (versionate, mai a mano nel database) |

## Qualità dei dati

A ogni build girano 71 test dbt, tra cui:

- chiavi uniche e non nulle in ogni modello, integrità referenziale dalle tabelle ponte alle dimensioni;
- valori ammessi (voti solo a mezze stelle, solo metodi di abbinamento noti);
- **controlli sui volumi** (`min_rows`): una sorgente vuota o un percorso sbagliato fanno fallire la build invece di produrre una dashboard vuota;
- **controllo di copertura**: almeno il 97% dei titoli abbinati deve avere dettagli, un genere e un regista o creatore.

Su TMDB i generi delle serie sono diversi da quelli dei film ("Sci-Fi & Fantasy"): un seed versionato (`genre_map.csv`) li riconduce ai generi dei film, così si aggregano correttamente. Gli episodi singoli sono esclusi dalle classifiche di registi e attori, perché una serie non conti come nove film.

## Stack

Python · DuckDB · dbt (dbt-duckdb) · API TMDB · GitHub Actions / Pages · HTML, CSS e grafici SVG disegnati a mano, senza framework.

## Come farla girare

Serve Python 3.12 (dbt non supporta ancora il 3.15) e un [token di lettura delle API di TMDB](https://www.themoviedb.org/settings/api).

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
echo "TMDB_TOKEN=..." > .env

python pipeline/ingest.py               # l'export letterboxd-*-utc piu' recente
python pipeline/resolve_letterboxd.py   # ID TMDB esatti (~30 min la prima volta)
python pipeline/enrich_tmdb.py          # dettagli TMDB, in cache
cd transform && dbt seed && dbt build && cd ..
python pipeline/export.py
python -m http.server 8000 -d web       # http://localhost:8000
```

Ogni passo è idempotente e riprendibile: rilanciandolo, elabora solo quello che è nuovo.

### Aggiornare i dati

`aggiorna.ps1` esegue tutta la catena in un colpo solo: prende l'export Letterboxd più recente dalla cartella Download, lo estrae, lancia ingestione, chiave, arricchimento, `dbt build` ed export, poi fa commit e push solo di `web/data`. Se un passo o un test dbt fallisce si ferma e non pubblica niente. GitHub Actions poi ripubblica la pagina.

```powershell
.\aggiorna.ps1
```

## Struttura

```
pipeline/     ingestione, chiave, arricchimento, export (Python)
transform/    progetto dbt: staging -> core -> mart, seed, test
analysis/     controlli in sola lettura (valutazione dell'abbinamento, sguardo ai dati)
web/          la dashboard (statica, senza build) + data/*.json
```

## Prossimi passi

- Aggiornamento notturno completamente automatico dal feed RSS di Letterboxd (richiede i film registrati nel diario).
- Report Power BI sullo schema a stella in Parquet.
- Modalità self-service: chiunque carica il proprio ZIP di Letterboxd e ottiene la sua dashboard, elaborata nel browser.

---

Dati da Letterboxd e TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB. Progetto non affiliato a Letterboxd.
