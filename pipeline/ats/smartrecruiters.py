"""SmartRecruiters public Posting API: https://developers.smartrecruiters.com/docs/posting-api

The list endpoint has no descriptions, so these jobs are classified by title only.
"""

from __future__ import annotations

from ..http import fetch_json
from ..model import make_job

NAME = "smartrecruiters"
DISCOVERABLE = True
API = "https://api.smartrecruiters.com/v1/companies/{slug}/postings"
PAGE = 100
MAX_PAGES = 50


def board_url(slug: str) -> str:
    return f"https://jobs.smartrecruiters.com/{slug}"


def fetch(slug: str) -> list[dict]:
    out, offset = [], 0
    for _ in range(MAX_PAGES):
        data = fetch_json(f"{API.format(slug=slug)}?limit={PAGE}&offset={offset}") or {}
        content = data.get("content") or []
        out.extend(parse(p, slug) for p in content)
        offset += len(content)
        if not content or offset >= int(data.get("totalFound") or 0):
            break
    return out


def parse(p: dict, slug: str) -> dict:
    l = p.get("location") or {}
    loc = l.get("fullLocation") or ", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x)
    workplace = "remote" if l.get("remote") else ("hybrid" if l.get("hybrid") else None)
    company = (p.get("company") or {}).get("identifier") or slug
    return make_job(
        ats=NAME, slug=slug, native_id=p.get("id"), title=p.get("name", ""),
        url=f"https://jobs.smartrecruiters.com/{company}/{p.get('id')}", locations=[loc],
        department=(p.get("department") or {}).get("label"),
        employment_type=(p.get("typeOfEmployment") or {}).get("label"),
        posted_at=p.get("releasedDate"), workplace=workplace,
        countries=[l["country"]] if l.get("country") and len(l["country"]) == 2 else None,
    )


def probe(slug: str):
    data = fetch_json(f"{API.format(slug=slug)}?limit=1", retries=0) or {}
    total = int(data.get("totalFound") or 0)
    name = None
    if data.get("content"):
        name = (data["content"][0].get("company") or {}).get("name")
    return total, name, []
