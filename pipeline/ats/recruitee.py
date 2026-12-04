"""Recruitee careers-site API: https://docs.recruitee.com/reference/offers"""

from __future__ import annotations

from ..http import fetch_json
from ..model import make_job
from ..text import html_to_text

NAME = "recruitee"
DISCOVERABLE = True


def board_url(slug: str) -> str:
    return f"https://{slug}.recruitee.com/"


def fetch(slug: str) -> list[dict]:
    data = fetch_json(f"https://{slug}.recruitee.com/api/offers/") or {}
    return [parse(o, slug) for o in data.get("offers", [])]


def parse(o: dict, slug: str) -> dict:
    locs = [o.get("location")]
    codes = [o.get("country_code")] if o.get("country_code") else []
    for l in o.get("locations") or []:
        locs.append(", ".join(x for x in (l.get("city"), l.get("state"), l.get("country")) if x))
        if l.get("country_code"):
            codes.append(l["country_code"])
    workplace = "remote" if o.get("remote") else ("hybrid" if o.get("hybrid") else ("onsite" if o.get("on_site") else None))
    desc = " ".join(x for x in (o.get("description"), o.get("requirements")) if x)
    return make_job(
        ats=NAME, slug=slug, native_id=o.get("id"), title=o.get("title", ""),
        url=o.get("careers_url") or f"{board_url(slug)}o/{o.get('slug')}", locations=locs,
        department=o.get("department"), employment_type=o.get("employment_type_code"),
        posted_at=o.get("published_at") or o.get("created_at"), description_html=desc,
        workplace=workplace, countries=codes,
    )


def probe(slug: str):
    data = fetch_json(f"https://{slug}.recruitee.com/api/offers/", retries=0) or {}
    offers = data.get("offers") or []
    return len(offers), None, [html_to_text(o.get("description")) for o in offers[:20]]
