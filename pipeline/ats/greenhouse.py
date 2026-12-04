"""Greenhouse job board API: https://developers.greenhouse.io/job-board.html"""

from __future__ import annotations

from ..http import fetch_json
from ..model import make_job

NAME = "greenhouse"
DISCOVERABLE = True
API = "https://boards-api.greenhouse.io/v1/boards/{slug}"


def board_url(slug: str) -> str:
    return f"https://job-boards.greenhouse.io/{slug}"


def fetch(slug: str) -> list[dict]:
    data = fetch_json(API.format(slug=slug) + "/jobs?content=true") or {}
    return [parse(j, slug) for j in data.get("jobs", [])]


def parse(j: dict, slug: str) -> dict:
    locs = [(j.get("location") or {}).get("name")]
    for office in j.get("offices") or []:
        locs.append(office.get("location") or office.get("name"))
    depts = [d.get("name") for d in j.get("departments") or [] if d.get("name")]
    return make_job(
        ats=NAME, slug=slug, native_id=j.get("id"), title=j.get("title", ""),
        url=j.get("absolute_url") or f"{board_url(slug)}/jobs/{j.get('id')}",
        locations=locs, department=", ".join(depts) or None,
        posted_at=j.get("first_published"), updated_at=j.get("updated_at"),
        description_html=j.get("content"),
    )


def probe(slug: str):
    board = fetch_json(API.format(slug=slug), retries=0) or {}
    jobs = fetch_json(API.format(slug=slug) + "/jobs", retries=0) or {}
    return len(jobs.get("jobs", [])), board.get("name"), []
