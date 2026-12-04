# Architecture

Everything runs on free GitHub infrastructure: Actions for the work, Pages for the site, the repo for data. There is no server or database.

```
                    data/companies.yaml   data/taxonomy.yaml   data/lca/employers.json.gz
                              │                    │                     │
 every 30 min  ┌──────────────▼───────┐   ┌────────▼────────┐   ┌────────▼──────────┐
 (update.yml)  │ pipeline/update.py   │──►│ classify.py     │   │ sponsor.py Lookup │
               │ fetch boards (ats/*) │   │ role/level/skill│   │ company ↔ DOL name│
               └──────────┬───────────┘   └─────────────────┘   └────────┬──────────┘
                          │ state.merge: first_seen / last_seen / closed │
                          ▼                                              │
               `data` branch: state/jobs.json.gz, boards.json            │
                          │                                              │
               ┌──────────▼──────────────────────────────────────────────▼─┐
               │ pipeline/build.py                                         │
               │  site/ + data/jobs.json, companies.json, meta.json        │
               │  feeds/*.xml (RSS)   data/jobs.csv, jobs.jsonl (dataset)  │
               │  README table + data/stats.json (committed to main)       │
               └──────────┬────────────────────────────────────────────────┘
                          ▼
                    GitHub Pages
```

## Pieces

| Path | Job |
|---|---|
| `pipeline/ats/*.py` | One small module per applicant tracking system. Each turns that ATS's public JSON into the common job record (`pipeline/model.py`). |
| `pipeline/update.py` | Fetches every board in parallel (16 workers). A failing board keeps its previous jobs, so an outage never "closes" jobs. Workday boards refresh every 3 hours because they page 20 jobs per request. |
| `pipeline/state.py` | Tracks when each job was first and last seen and when it closed. The first crawl of a new board is marked `backfill`, so a newly added company doesn't flood the "new jobs" table. Closed jobs are kept 30 days, then dropped. |
| `pipeline/classify.py` | Applies `data/taxonomy.yaml`: role families from the title, extra AI tags from description keywords (only when the title is an engineering or research role), level from the title, skills from title and description. Descriptions are used only here and are never stored or published. |
| `pipeline/sponsor.py` | Builds and queries the H-1B LCA employer table. Matching is exact on a normalized name, then by entity prefix when the extra words are only corporate ones ("Amazon" → "Amazon Web Services", but never "Cohere" → "Cohere Health"), with overrides in `companies.yaml`. |
| `pipeline/build.py` | Writes everything people see. |
| `pipeline/discover.py` | Guesses board names for companies without one and accepts only confident matches; results go through a pull request. |
| `site/` | Static page, plain HTML/CSS/JS, no build step. Filters live in the URL so every search is a shareable link. |

## Workflows

| Workflow | When | Does |
|---|---|---|
| `update.yml` | every 30 min | update → build → save state to `data` branch → commit README/stats → deploy Pages |
| `ci.yml` | every push/PR | validate data, unit tests, demo build; live adapter smoke test (non-blocking); on non-default branches, a full real-data preview uploaded as an artifact |
| `discover.yml` | weekly | probe ATS boards for unmapped companies, open a PR |
| `lca.yml` | monthly | rebuild H-1B data from DOL disclosure files |
| `weekly.yml` | weekly | metrics snapshot in `metrics/`, dataset release |

## Why the state lives on a separate branch

The full job state changes every run. Committing it to `main` 48 times a day would grow the repo by gigabytes a year. The `data` branch is force-pushed as a single commit each run, so it never grows; weekly releases keep dated snapshots of the dataset.

## Being a good API citizen

Each board gets one request per run (Workday and SmartRecruiters page through results), with a descriptive User-Agent, retries with backoff on 429/5xx, and `Retry-After` respected. These endpoints exist so companies can syndicate their postings; we link back to the original posting for every job.
