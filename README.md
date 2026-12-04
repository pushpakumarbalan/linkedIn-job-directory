<h1 align="center">Open Job Directory</h1>

<p align="center">
  <b>Live AI/ML, inference and software jobs, pulled straight from company career boards every 30 minutes,<br>
  with each employer's H-1B sponsorship history. Free, open source, no sign-up.</b>
</p>

<p align="center">
  <a href="https://pushpakumarbalan.github.io/linkedIn-job-directory/"><b>Search the jobs</b></a> ·
  <a href="https://pushpakumarbalan.github.io/linkedIn-job-directory/#data">RSS alerts</a> ·
  <a href="https://pushpakumarbalan.github.io/linkedIn-job-directory/data/jobs.csv">Download the data</a> ·
  <a href="https://pushpakumarbalan.github.io/linkedIn-job-directory/#companies">Company &amp; university directory</a> ·
  <a href="../../issues/new?template=add-company.yml">Add a company</a>
</p>

<p align="center">
  <img alt="Open jobs" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fpushpakumarbalan%2FlinkedIn-job-directory%2Fmain%2Fdata%2Fstats.json&query=%24.open_jobs&label=open%20jobs&color=1f5fd1">
  <img alt="AI/ML jobs" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fpushpakumarbalan%2FlinkedIn-job-directory%2Fmain%2Fdata%2Fstats.json&query=%24.ai_jobs&label=AI%2FML%20jobs&color=1d7a50">
  <img alt="Companies" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fpushpakumarbalan%2FlinkedIn-job-directory%2Fmain%2Fdata%2Fstats.json&query=%24.companies_live&label=live%20company%20boards&color=56636f">
  <img alt="Last update" src="https://img.shields.io/github/last-commit/pushpakumarbalan/linkedIn-job-directory/main?label=updated">
  <img alt="License CC0" src="https://img.shields.io/badge/license-CC0-blue">
</p>

<!-- Add the demo GIF here once it's recorded: ![Demo](docs/demo.gif) -->

> ⭐ **Star the repo** to keep it handy, or **Watch → Custom → Releases** for the weekly digest.

<!-- JOBS:START -->
_The first scheduled update fills this section with the newest jobs._
<!-- JOBS:END -->

## What's different

- **Straight from the source.** Jobs come from each company's own applicant tracking system (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Workday) through public job-board APIs. No scraping of LinkedIn or other job boards. Apply links go to the real posting.
- **Built for AI and ML-systems roles.** Every job is tagged by open rules: inference & serving, GPU kernels & ML compilers, ML infrastructure, training, research, ML engineering, plus data, hardware and software. Skills such as vLLM, SGLang, TensorRT, CUDA, Triton and Ray are searchable.
- **H-1B sponsorship history for every employer**, from U.S. Department of Labor filings, shown next to each job. [What the number means](#what-the-h-1b-number-means).
- **Fresh.** Boards are re-read every 30 minutes. Closed jobs disappear; new ones show up on the arrivals board.
- **Open data.** Every open job is downloadable as CSV or JSON Lines under CC0. Build on it.

## Get new jobs automatically

| Feed | Link |
|---|---|
| All new jobs | [feeds/all.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/all.xml) |
| AI / ML | [feeds/ai.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/ai.xml) |
| Inference & serving | [feeds/inference.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/inference.xml) |
| GPU kernels & ML compilers | [feeds/kernels-compilers.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/kernels-compilers.xml) |
| New grad & entry level | [feeds/new-grad.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/new-grad.xml) |
| Internships | [feeds/intern.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/intern.xml) |
| AI / ML at companies with H-1B history | [feeds/sponsors-ai.xml](https://pushpakumarbalan.github.io/linkedIn-job-directory/feeds/sponsors-ai.xml) |

More feeds (remote, research, ML infra) are listed on the site. Paste a link into any RSS reader, or into Slack/Discord with an RSS bot.

## Add a company (1 minute, no code)

[Open the "Add a company" form](../../issues/new?template=add-company.yml) and paste the company's careers page. If you know the ATS board, add one entry to [`data/companies.yaml`](data/companies.yaml) in a pull request:

```yaml
- name: Example AI
  ats: greenhouse      # greenhouse | lever | ashby | workable | smartrecruiters | recruitee | workday
  slug: exampleai      # from the board URL, e.g. job-boards.greenhouse.io/exampleai
  tags: [ai-infra]
```

Don't know the ATS? Add just the name and `careers` URL. A weekly workflow probes the supported ATS APIs and opens a pull request with what it finds.

## What the H-1B number means

It's the number of **certified H-1B Labor Condition Applications (LCAs)** the employer filed with the U.S. Department of Labor in recent fiscal years ([OFLC disclosure data](https://www.dol.gov/agencies/eta/foreign-labor/performance)). Employers file an LCA before an H-1B petition, so a high count shows a habit of sponsoring. It is **not** a count of approved visas, and it does not mean a specific role is open to sponsorship. Always confirm with the employer. Matching employer names to companies is automatic and can be wrong; [report a mismatch](../../issues/new?template=wrong-data.yml).

## Use the data

| File | What's in it |
|---|---|
| [`jobs.csv`](https://pushpakumarbalan.github.io/linkedIn-job-directory/data/jobs.csv) / [`jobs.jsonl`](https://pushpakumarbalan.github.io/linkedIn-job-directory/data/jobs.jsonl) | Every open job: title, company, URL, locations, countries, remote, role tags, level, skills, salary (when listed), dates, H-1B LCA total |
| [`companies.json`](https://pushpakumarbalan.github.io/linkedIn-job-directory/data/companies.json) | Every tracked company: board, open-job count, H-1B history |
| [`data/stats.json`](data/stats.json) | Totals by role, level and country |

Field definitions are in [docs/DATA.md](docs/DATA.md). If you use the data in research, please cite it ([CITATION.cff](CITATION.cff)).

## How it works

```
data/companies.yaml ──► GitHub Actions (every 30 min)
                          ├─ fetch each company's ATS board (public JSON APIs)
                          ├─ tag role, level, skills       (data/taxonomy.yaml)
                          ├─ join H-1B LCA history         (DOL disclosure data, quarterly)
                          ├─ track first seen / closed     (state on the `data` branch)
                          └─ publish: site + RSS + CSV/JSONL + this README table
```

Run it yourself:

```bash
pip install -r requirements.txt
python -m pipeline update            # fetch every board (needs internet)
python -m pipeline build             # site, feeds and dataset in dist/site
python -m http.server -d dist/site   # open http://localhost:8000
```

No network? `python -m pipeline demo` builds the site from sample data. More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Contributing

Adding companies, fixing tags and improving the taxonomy are the most useful contributions, and none of them need Python. See [CONTRIBUTING.md](CONTRIBUTING.md). Issues labeled [`good first issue`](../../labels/good%20first%20issue) are a good start.

## License

Code and data are released under [CC0 1.0](LICENSE). Job postings belong to the companies that published them; this project links to them and stores only titles, locations and tags.
