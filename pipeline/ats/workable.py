"""Workable public widget API (the feed behind embeddable Workable job widgets)."""

from __future__ import annotations

from ..http import fetch_json
from ..model import make_job

NAME = "workable"
DISCOVERABLE = True
API = "https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true"


def board_url(slug: str) -> str:
    return f"https://apply.workable.com/{slug}/"


def fetch(slug: str) -> list[dict]:
    data = fetch_json(API.format(slug=slug)) or {}
    return [parse(j, slug) for j in data.get("jobs", [])]


def parse(j: dict, slug: str) -> dict:
    locs = []
    for l in j.get("locations") or []:
        if l.get("hidden"):
            continue
        locs.append(", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x))
    if not locs:
        locs.append(", ".join(x for x in (j.get("city"), j.get("state"), j.get("country")) if x))
    codes = [l.get("countryCode") for l in j.get("locations") or [] if l.get("countryCode")]
    return make_job(
        ats=NAME, slug=slug, native_id=j.get("shortcode") or j.get("code"), title=j.get("title", ""),
        url=j.get("url") or j.get("shortlink") or f"{board_url(slug)}j/{j.get('shortcode')}/",
        locations=locs, department=j.get("department"), employment_type=j.get("employment_type"),
        posted_at=j.get("published_on") or j.get("created_at"),
        description_html=j.get("description"), remote=j.get("telecommuting"), countries=codes,
    )


def probe(slug: str):
    data = fetch_json(f"https://apply.workable.com/api/v1/widget/accounts/{slug}", retries=0) or {}
    if "jobs" not in data:
        return 0, None
    return len(data["jobs"]), data.get("name")
