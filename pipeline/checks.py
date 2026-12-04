"""Data validation (CI) and live adapter smoke tests."""

from __future__ import annotations

import re

from . import ats
from .config import companies, taxonomy, universities

URL = re.compile(r"^https://[^\s]+$")
SLUG = {
    "workday": re.compile(r"^[a-z0-9-]+\.wd\d+/[A-Za-z0-9_-]+$"),
    "lever": re.compile(r"^(eu:)?[a-z0-9-]+$"),
}
DEFAULT_SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
TAGS = {"ai-lab", "ai-infra", "ai-chips", "ai-apps", "ai-data"}


def validate() -> list[str]:
    errors: list[str] = []
    seen_names, seen_boards = {}, {}
    for i, c in enumerate(companies()):
        where = f"companies.yaml entry {i + 1} ({c.get('name', '?')})"
        if not c.get("name"):
            errors.append(f"{where}: missing name")
            continue
        key = re.sub(r"[^a-z0-9]", "", c["name"].lower())
        if key in seen_names:
            errors.append(f"{where}: duplicate of {seen_names[key]!r}")
        seen_names[key] = c["name"]
        if bool(c.get("ats")) != bool(c.get("slug")):
            errors.append(f"{where}: `ats` and `slug` must be set together")
        if c.get("ats"):
            if c["ats"] not in ats.ADAPTERS:
                errors.append(f"{where}: unknown ats {c['ats']!r} (expected one of {sorted(ats.ADAPTERS)})")
            elif not SLUG.get(c["ats"], DEFAULT_SLUG).match(str(c["slug"])):
                errors.append(f"{where}: slug {c['slug']!r} doesn't look like a {c['ats']} board name")
            board = f"{c['ats']}:{c['slug']}"
            if board in seen_boards:
                errors.append(f"{where}: board {board} is already used by {seen_boards[board]!r}")
            seen_boards[board] = c["name"]
        for field in ("careers", "linkedin"):
            if c.get(field) and not URL.match(c[field]):
                errors.append(f"{where}: {field} must be an https:// URL")
        for t in c.get("tags") or []:
            if t not in TAGS:
                errors.append(f"{where}: unknown tag {t!r} (expected one of {sorted(TAGS)})")
    for i, u in enumerate(universities()):
        if not u.get("name") or not u.get("country"):
            errors.append(f"universities.yaml entry {i + 1}: needs name and country")
        if u.get("linkedin") and not URL.match(u["linkedin"]):
            errors.append(f"universities.yaml entry {i + 1}: linkedin must be an https:// URL")
    tax = taxonomy()
    for f in tax["families"]:
        for field in ("title", "title_ai_lab", "keywords"):
            for p in f.get(field) or []:
                try:
                    re.compile(p)
                except re.error as e:
                    errors.append(f"taxonomy.yaml {f['id']}.{field}: bad regex {p!r}: {e}")
    for name, p in (tax.get("skills") or {}).items():
        try:
            re.compile(p)
        except re.error as e:
            errors.append(f"taxonomy.yaml skills.{name}: bad regex {p!r}: {e}")
    return errors


def smoke(per_ats: int = 2) -> dict[str, list[tuple[str, str]]]:
    """Fetch a few real boards per adapter. Returns {ats: [(board, 'ok N' | error)]}."""
    out: dict[str, list[tuple[str, str]]] = {}
    for name, adapter in ats.ADAPTERS.items():
        boards = [c for c in companies() if c.get("ats") == name][:per_ats]
        for c in boards:
            try:
                jobs = adapter.fetch(c["slug"])
                bad = [j for j in jobs if not j["title"] or not j["url"]]
                msg = f"ok {len(jobs)} jobs" + (f", {len(bad)} missing title/url" if bad else "")
            except Exception as e:  # report, don't raise
                msg = f"FAIL {type(e).__name__}: {e}"
            out.setdefault(name, []).append((c["slug"], msg))
    return out
