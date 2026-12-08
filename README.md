# Cosimo at the movies

**English** · [Italiano](README.it.md)

**A small, production-style data pipeline built on my Letterboxd diary.**
1,532 films logged since 2020, enriched with TMDB, modelled as a star schema with dbt on DuckDB, tested, and served as an editorial dashboard (IT/EN) and a Power BI dataset.

**Live:** https://cosimode.github.io/letterboxd

![Dashboard](docs/screenshot.png)

---

## Architecture

```mermaid
flowchart LR
    A[Letterboxd export<br/>ZIP / CSV] -->|ingest.py| B[(DuckDB<br/>raw)]
    L[Letterboxd film pages] -->|resolve_letterboxd.py<br/>exact TMDB id| B
    T[TMDB API] -->|enrich_tmdb.py<br/>cached JSON| B
    B -->|dbt| S[staging<br/>views]
    S -->|dbt| C[core<br/>star schema]
    C -->|dbt| M[marts<br/>one per chart]
    M -->|export.py| J[JSON] --> W[Web dashboard<br/>GitHub Pages]
    C & M -->|export.py| P[Parquet] --> PB[Power BI]
```

| Layer | What happens | Where |
|---|---|---|
| **raw** | Each export is loaded as a dated snapshot, everything as text. Reloading the same export replaces its rows, never duplicates them. | `pipeline/ingest.py` |
| **key resolution** | For every title, the TMDB id is read from its own Letterboxd page (1 req/s, resumable). | `pipeline/resolve_letterboxd.py` |
| **enrichment** | Details, credits, genres, countries from the TMDB API. Raw JSON cached on disk, retries on 429/5xx, resumable. | `pipeline/enrich_tmdb.py` |
| **staging** | Typing, renaming, latest snapshot only; TMDB JSON unpacked straight from the cache files. | `transform/models/staging` |
| **core** | Star schema: `dim_film`, `dim_person`, `dim_genre`, `dim_country`, bridge tables for many-to-many, `fct_film_activity`. | `transform/models/core` |
| **marts** | One table per dashboard element (overview, people, decades, rating vs public…). | `transform/models/marts` |
| **serving** | Marts → JSON for the web page; core + marts → Parquet for Power BI. | `pipeline/export.py` |

### Data model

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

## The interesting problem: joining Letterboxd to TMDB

The Letterboxd export has no external id: only title, year and a short link. The first version matched films on TMDB by **title + year** (fuzzy matching with fallbacks for ±1 year and TV series).

Measured against the ground truth, it reached **97.7% precision**, but its **38 errors** were the worst kind: the most visible films.

- **Same-title, same-year homonyms**: Shyamalan's *Split*, Eggers' *The Witch*, Villeneuve's *Enemy* all landed on obscure films with identical title and year.
- **Miniseries matched to films**: *Chernobyl*, *The Last Dance*, *Maid*.
- **Episodes** logged as standalone titles.

Since Letterboxd itself sources its catalogue from TMDB, every film page carries the exact TMDB id. Reading it gives a **deterministic join key**: **99.1%** of titles are now matched exactly, and fuzzy matching is kept only as a fallback. The remaining edge cases are explicit and tracked:

| method | titles | meaning |
|---|---:|---|
| `letterboxd_id` | 1,656 | exact id from the Letterboxd page |
| `episode` | 14 | single episodes deleted from TMDB → linked to the parent series |
| `tmdb_missing` | 1 | no TMDB record exists |
| `manual` | 0 | overrides in `transform/seeds/tmdb_match_overrides.csv` (versioned, never hand-edited in the DB) |

## Data quality

71 dbt tests run on every build, including:

- unique / not-null keys on every model, referential integrity from bridges to dimensions;
- accepted values (ratings only in half-star steps, known match methods only);
- **volume checks** (`min_rows`) so an empty source or a wrong path fails loudly instead of producing an empty dashboard;
- **coverage check**: at least 97% of matched titles must have details, a genre and a director/creator.

TV genres on TMDB differ from film genres ("Sci-Fi & Fantasy"); a versioned seed (`genre_map.csv`) maps them onto film genres so they aggregate correctly. Single episodes are excluded from director/actor rankings so a series doesn't count as nine films.

## Stack

Python · DuckDB · dbt (dbt-duckdb) · TMDB API · GitHub Actions / Pages · framework-free HTML, CSS and hand-drawn SVG charts.

## Run it

Requires Python 3.12 (dbt does not support 3.15 yet) and a [TMDB API read token](https://www.themoviedb.org/settings/api).

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
echo "TMDB_TOKEN=..." > .env

python pipeline/ingest.py               # newest letterboxd-*-utc export found
python pipeline/resolve_letterboxd.py   # exact TMDB ids (~30 min the first time)
python pipeline/enrich_tmdb.py          # TMDB details, cached
cd transform && dbt seed && dbt build && cd ..
python pipeline/export.py
python -m http.server 8000 -d web       # http://localhost:8000
```

Every step is idempotent and resumable: re-running only processes what is new.

### Refreshing the data

`aggiorna.ps1` runs the whole chain in one go: it takes the newest Letterboxd export from Downloads, extracts it, runs ingestion, key resolution, enrichment, `dbt build` and export, then commits and pushes only `web/data`. If any step or any dbt test fails, it stops and nothing is published. GitHub Actions then redeploys the page.

```powershell
.\aggiorna.ps1
```

## Project layout

```
pipeline/     ingestion, key resolution, enrichment, export (Python)
transform/    dbt project: staging -> core -> marts, seeds, tests
analysis/     read-only checks (matching evaluation, quick look at the data)
web/          the dashboard (static, no build step) + data/*.json
```

## Roadmap

- Fully automatic nightly refresh from the Letterboxd RSS feed (needs films logged in the diary).
- Power BI report on the Parquet star schema.
- Self-service mode: anyone drops their own Letterboxd ZIP and gets their dashboard, processed in the browser.

---

Data from Letterboxd and TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB. Not affiliated with Letterboxd.
