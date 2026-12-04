# Contributing

Thanks for helping people find jobs. Most useful contributions need no Python at all.

## Add companies (no code)

- **Easiest:** [open the "Add a company" form](../../issues/new?template=add-company.yml) and paste a careers link.
- **Pull request:** add an entry to [`data/companies.yaml`](data/companies.yaml). Keep the list alphabetical.

```yaml
- name: Example AI
  ats: ashby          # greenhouse | lever | ashby | workable | smartrecruiters | recruitee | workday
  slug: exampleai     # the board name from its URL
  tags: [ai-infra]    # ai-lab | ai-infra | ai-chips | ai-apps | ai-data (optional)
```

How to find the `ats` and `slug` from a careers link:

| The jobs page URL looks like | ats | slug |
|---|---|---|
| `job-boards.greenhouse.io/exampleai` or `boards.greenhouse.io/exampleai` | `greenhouse` | `exampleai` |
| `jobs.lever.co/exampleai` (`jobs.eu.lever.co/...` in the EU) | `lever` | `exampleai` (`eu:exampleai`) |
| `jobs.ashbyhq.com/exampleai` | `ashby` | `exampleai` |
| `apply.workable.com/exampleai` | `workable` | `exampleai` |
| `jobs.smartrecruiters.com/ExampleAI` | `smartrecruiters` | `ExampleAI` |
| `exampleai.recruitee.com` | `recruitee` | `exampleai` |
| `exampleai.wd5.myworkdayjobs.com/External` | `workday` | `exampleai.wd5/External` |

Not sure? Add only `name` (and `careers`). The weekly discovery workflow tries to find the board and opens a pull request.

## Improve the role tags

Role, level and skill tags come from regexes in [`data/taxonomy.yaml`](data/taxonomy.yaml). If a job is tagged wrong, adjust a pattern and add the title to [`tests/test_classify.py`](tests/test_classify.py) so it stays fixed.

## Fix an H-1B match

Company names are matched to Department of Labor employer names automatically. If the match is wrong, set one of these on the company in `companies.yaml`:

```yaml
  aliases: [Meta Platforms]                 # extra legal names to match
  lca_entities: ["Example AI, Inc."]        # use exactly these DOL employer names
  lca: false                                # hide the H-1B number
```

## Work on the code

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q                    # tests (no network needed)
python -m pipeline validate            # checks data files
python -m pipeline demo                # builds the site from sample data
python -m http.server -d dist/site     # open http://localhost:8000
python -m pipeline update && python -m pipeline build   # real data (needs internet)
```

Adding a new ATS? Copy one of the small modules in [`pipeline/ats/`](pipeline/ats/), add a fixture in `tests/fixtures/` and a test in `tests/test_adapters.py`. The architecture is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Ground rules

- Only use public job-board APIs that companies publish for this purpose. No scraping of LinkedIn, Indeed, Glassdoor or other aggregators, and nothing behind a login.
- Don't republish full job descriptions; link to the original posting.
- Be kind in issues and reviews.
