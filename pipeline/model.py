"""The normalized job record every ATS adapter produces."""

from __future__ import annotations

import re

from . import locations as loc
from .text import extract_salary, html_to_text, iso, parse_time

DESCRIPTION_LIMIT = 20_000  # characters kept for classification (never published)


def make_job(*, ats: str, slug: str, native_id, title: str, url: str,
             locations: list[str] | None = None, department: str | None = None,
             employment_type: str | None = None, posted_at=None, updated_at=None,
             description_html: str | None = None, description_text: str | None = None,
             salary: str | None = None, remote: bool | None = None,
             workplace: str | None = None, countries: list[str] | None = None) -> dict:
    locs = _clean_locations(locations or [])
    parsed_cc, parsed_remote = loc.parse(locs)
    cc = sorted(set(parsed_cc) | {c.upper() for c in (countries or []) if c and len(c) == 2})
    text = description_text or html_to_text(description_html)
    wp = _workplace(workplace, remote, parsed_remote)
    return {
        "id": f"{ats}:{slug}:{native_id}",
        "ats": ats,
        "board": slug,
        "title": " ".join((title or "").split()),
        "url": url,
        "locations": locs,
        "countries": cc,
        "remote": wp == "remote",
        "workplace": wp,
        "department": (department or "").strip() or None,
        "employment_type": (employment_type or "").strip() or None,
        "posted_at": iso(parse_time(posted_at)),
        "updated_at": iso(parse_time(updated_at)),
        "salary": salary or extract_salary(text),
        "description": text[:DESCRIPTION_LIMIT],
    }


def _clean_locations(raw: list[str]) -> list[str]:
    """Split "A | B" / "A; B" strings and drop repeats of the same city.

    "San Francisco, CA | New York, NY" + "San Francisco, CA, United States"
    becomes ["San Francisco, CA", "New York, NY"].
    """
    out, cities = [], set()
    for item in raw:
        if not item:
            continue
        for part in re.split(r"\s*[|;]\s*", str(item)):
            part = part.strip()
            city = part.split(",")[0].strip().lower()
            if not part or city in cities:
                continue
            cities.add(city)
            out.append(part)
    return out


def _workplace(value: str | None, remote_flag: bool | None, parsed_remote: bool) -> str | None:
    v = (value or "").lower().replace("-", "").replace("_", "").replace(" ", "")
    if v in ("remote", "fullyremote"):
        return "remote"
    if v == "hybrid":
        return "hybrid"
    if v in ("onsite", "inoffice", "office"):
        return "onsite"
    if remote_flag or parsed_remote:
        return "remote"
    return None
