"""Ashby public job posting API: https://developers.ashbyhq.com/docs/public-job-posting-api"""

from __future__ import annotations

from ..http import fetch_json
from ..locations import parse as parse_locations
from ..model import make_job

NAME = "ashby"
DISCOVERABLE = True
API = "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"


def board_url(slug: str) -> str:
    return f"https://jobs.ashbyhq.com/{slug}"


def fetch(slug: str) -> list[dict]:
    data = fetch_json(API.format(slug=slug)) or {}
    return [parse(j, slug) for j in data.get("jobs", []) if j.get("isListed", True)]


def parse(j: dict, slug: str) -> dict:
    locs = [j.get("location")]
    country_names = []
    for extra in j.get("secondaryLocations") or []:
        locs.append(extra.get("location"))
        country_names.append(((extra.get("address") or {}).get("postalAddress") or {}).get("addressCountry"))
    country_names.append(((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry"))
    # Countries come as names ("United States"); turn them into ISO codes.
    countries, _ = parse_locations([n for n in country_names if n])
    comp = j.get("compensation") or {}
    salary = comp.get("scrapeableCompensationSalarySummary") or None
    return make_job(
        ats=NAME, slug=slug, native_id=j.get("id"), title=j.get("title", ""),
        url=j.get("jobUrl") or f"{board_url(slug)}/{j.get('id')}", locations=locs,
        department=j.get("department") or j.get("team"), employment_type=j.get("employmentType"),
        posted_at=j.get("publishedAt"), updated_at=j.get("updatedAt"),
        description_html=j.get("descriptionHtml"), description_text=j.get("descriptionPlain"),
        salary=salary, remote=j.get("isRemote"), workplace=j.get("workplaceType"), countries=countries,
    )


def probe(slug: str):
    data = fetch_json(API.format(slug=slug), retries=0) or {}
    jobs = [j for j in data.get("jobs", []) if j.get("isListed", True)]
    return len(jobs), None, [j.get("descriptionPlain") or "" for j in jobs[:20]]
