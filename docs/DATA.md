# Data dictionary

Files are rebuilt every 30 minutes on the site, and released weekly on the [Releases page](../../../releases). License: CC0 1.0.

## jobs.csv / jobs.jsonl

One row per open job. In the CSV, list fields are joined with `; `.

| Field | Meaning |
|---|---|
| `id` | Stable ID: `<ats>:<board>:<posting id>` |
| `company` | Company name as listed in `data/companies.yaml` |
| `title` | Job title as posted |
| `url` | The company's own posting |
| `locations` | Location strings as posted |
| `countries` | ISO 3166-1 alpha-2 codes parsed from the locations (empty when unclear) |
| `workplace` | `remote`, `hybrid`, `onsite`, or empty when the posting doesn't say |
| `remote` | `true` when the job is remote |
| `department`, `employment_type` | As posted, when the ATS provides them |
| `role` | Primary role family from the title (see below) |
| `tags` | Every role family that matched |
| `ai` | `true` when any AI/ML family matched |
| `level` | `intern`, `new-grad`, `mid`, `senior`, `staff+` or `management`, from the title |
| `skills` | Technologies mentioned in the title or description (`data/taxonomy.yaml` → `skills`) |
| `salary` | Salary range when the posting lists one |
| `posted_at` | Publish date from the ATS, when it provides one |
| `first_seen`, `last_seen` | When this project first and last saw the job (UTC) |
| `ats`, `board` | Where the job came from |
| `h1b_lca_total` | The employer's certified H-1B LCAs in the configured fiscal years (see below) |

### Role families

`inference`, `kernels-compilers`, `ml-infra`, `training`, `research`, `applied-ml` (AI/ML); `data`, `hardware`, `swe`; `other` when no family matched. Definitions are the regexes in [`data/taxonomy.yaml`](../data/taxonomy.yaml).

## companies.json

| Field | Meaning |
|---|---|
| `name`, `tags`, `ats` | From `data/companies.yaml` |
| `board`, `careers`, `linkedin` | Links to the company's job pages |
| `open` | Open jobs right now |
| `status` | Last fetch result for the board: `ok` or `error` |
| `lca` | `null`, or `{total, by_fy, median_wage, top_titles, entities}` |

## H-1B LCA data

Source: U.S. Department of Labor, Office of Foreign Labor Certification, LCA disclosure data (H-1B, H-1B1, E-3), <https://www.dol.gov/agencies/eta/foreign-labor/performance>.

- Counted: cases with visa class `H-1B` and a status starting with `Certified` (including "Certified - Withdrawn"), de-duplicated by case number.
- `median_wage`: median of the offered wage (or prevailing wage when missing), converted to a yearly amount.
- Data: every quarterly disclosure file for the configured fiscal years (DOL publishes one file per quarter).
- Employer names are normalized (case, punctuation and suffixes like Inc/LLC/Corp removed) and matched to companies as described in [ARCHITECTURE.md](ARCHITECTURE.md). `entities` lists exactly which DOL employer names were counted, so every number can be checked.

**Limits.** An LCA is filed before an H-1B petition; it is not a visa approval, and it says nothing about whether a specific role sponsors. Name matching can be wrong for companies with common names. Treat the number as a research starting point.
