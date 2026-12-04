"""Lever postings API: https://github.com/lever/postings-api

Slugs prefixed with "eu:" use Lever's EU host (api.eu.lever.co).
"""

from __future__ import annotations

from ..http import fetch_json
from ..model import make_job

NAME = "lever"
DISCOVERABLE = True


def _host(slug: str) -> tuple[str, str]:
    if slug.startswith("eu:"):
        return "api.eu.lever.co", slug[3:]
    return "api.lever.co", slug


def board_url(slug: str) -> str:
    host, s = _host(slug)
    return f"https://jobs.{'eu.' if host.startswith('api.eu') else ''}lever.co/{s}"


def fetch(slug: str) -> list[dict]:
    host, s = _host(slug)
    data = fetch_json(f"https://{host}/v0/postings/{s}?mode=json") or []
    return [parse(p, slug) for p in data]


def parse(p: dict, slug: str) -> dict:
    cats = p.get("categories") or {}
    locs = list(cats.get("allLocations") or []) or [cats.get("location")]
    lists = " ".join(f"{x.get('text', '')} {x.get('content', '')}" for x in p.get("lists") or [])
    desc = " ".join(filter(None, [p.get("descriptionPlain"), lists, p.get("additionalPlain")]))
    salary = None
    sr = p.get("salaryRange") or {}
    if sr.get("min") and sr.get("max"):
        cur = sr.get("currency") or ""
        sym = {"USD": "$", "EUR": "€", "GBP": "£"}.get(cur, "")
        interval = sr.get("interval") or ""
        if interval.startswith("per-year") or sr["min"] >= 10_000:
            salary = f"{sym}{round(sr['min'] / 1000):,}K – {sym}{round(sr['max'] / 1000):,}K {cur}".strip()
        else:
            unit = interval.replace("per-", "/").split("-")[0]
            salary = f"{sym}{sr['min']:,} – {sym}{sr['max']:,} {cur} {unit}".strip()
    return make_job(
        ats=NAME, slug=slug, native_id=p.get("id"), title=p.get("text", ""),
        url=p.get("hostedUrl") or p.get("applyUrl"), locations=locs,
        department=cats.get("team") or cats.get("department"), employment_type=cats.get("commitment"),
        posted_at=p.get("createdAt"), description_html=None, description_text=desc,
        salary=salary, workplace=p.get("workplaceType"),
        countries=[p["country"]] if p.get("country") else None,
    )


def probe(slug: str):
    host, s = _host(slug)
    data = fetch_json(f"https://{host}/v0/postings/{s}?mode=json&limit=100", retries=0)
    if not isinstance(data, list):
        return 0, None, []
    return len(data), None, [p.get("descriptionPlain") or "" for p in data[:20]]
