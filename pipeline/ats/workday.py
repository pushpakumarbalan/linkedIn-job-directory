"""Workday career sites (the JSON endpoint behind *.myworkdayjobs.com).

Slug format: "<tenant>.<wdN>/<site>", e.g. "nvidia.wd5/NVIDIAExternalCareerSite".
The list endpoint pages 20 jobs at a time and stops at 2,000 results, and has no
descriptions, so Workday jobs are classified by title only.
"""

from __future__ import annotations

from ..http import fetch_json
from ..model import make_job
from ..text import now_utc, parse_relative_posted

NAME = "workday"
DISCOVERABLE = False  # tenant, wdN and site name can't be guessed reliably
PAGE = 20
CAP = 2000


def _parts(slug: str) -> tuple[str, str, str]:
    host_part, site = slug.split("/", 1)
    tenant, wd = host_part.split(".", 1)
    return tenant, wd, site


def board_url(slug: str) -> str:
    tenant, wd, site = _parts(slug)
    return f"https://{tenant}.{wd}.myworkdayjobs.com/{site}"


def fetch(slug: str) -> list[dict]:
    tenant, wd, site = _parts(slug)
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    out, offset, total = [], 0, None
    now = now_utc()
    while offset < CAP:
        data = fetch_json(api, method="POST",
                          body={"appliedFacets": {}, "limit": PAGE, "offset": offset, "searchText": ""}) or {}
        posts = data.get("jobPostings") or []
        if total is None:
            total = int(data.get("total") or 0)
        out.extend(parse(p, slug, now) for p in posts if p.get("externalPath"))
        offset += PAGE
        if not posts or offset >= (total or 0):
            break
    return out


def parse(p: dict, slug: str, now=None) -> dict:
    path = p.get("externalPath", "")
    native = path.rstrip("/").split("/")[-1] or (p.get("bulletFields") or [path])[0]
    locs = [p.get("locationsText")] if p.get("locationsText") and "Locations" not in p.get("locationsText") else []
    return make_job(
        ats=NAME, slug=slug, native_id=native, title=p.get("title", ""),
        url=board_url(slug) + path, locations=locs,
        posted_at=_iso_or_none(parse_relative_posted(p.get("postedOn"), now)),
    )


def _iso_or_none(dt):
    return dt.isoformat() if dt else None


def probe(slug: str):
    tenant, wd, site = _parts(slug)
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    data = fetch_json(api, method="POST", retries=0,
                      body={"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""}) or {}
    return int(data.get("total") or 0), None, []
