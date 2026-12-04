"""Tag jobs with role families, seniority level and skills using data/taxonomy.yaml.

The rules are plain regexes kept in YAML so anyone can review or improve them
without touching code; tests/test_classify.py pins the expected behaviour.
"""

from __future__ import annotations

import functools
import re

from .config import taxonomy


def _rx(patterns) -> list[re.Pattern]:
    return [re.compile(p, re.I) for p in patterns or []]


@functools.lru_cache(maxsize=None)
def _compiled():
    tax = taxonomy()
    fams = []
    for f in tax["families"]:
        fams.append({
            "id": f["id"], "label": f["label"], "ai": bool(f.get("ai")),
            "engineering": bool(f.get("engineering")),
            "title": _rx(f.get("title")), "title_ai_lab": _rx(f.get("title_ai_lab")),
            "keywords": _rx(f.get("keywords")),
        })
    levels = [(l["id"], _rx(l["title"])) for l in tax["levels"]]
    skills = [(name, re.compile(rx, re.I)) for name, rx in (tax.get("skills") or {}).items()]
    return fams, levels, skills


def families() -> list[dict]:
    """[{id, label, ai}] in priority order, for the site and docs."""
    return [{"id": f["id"], "label": f["label"], "ai": f["ai"]} for f in _compiled()[0]]


def classify(title: str, description: str = "", company_tags: list[str] | None = None) -> dict:
    fams, levels, skills = _compiled()
    title = title or ""
    description = description or ""
    is_ai_lab = "ai-lab" in (company_tags or [])

    by_title = []
    for f in fams:
        pats = f["title"] + (f["title_ai_lab"] if is_ai_lab else [])
        if any(p.search(title) for p in pats):
            by_title.append(f)

    tags = [f["id"] for f in by_title]
    if any(f["engineering"] for f in by_title) and description:
        for f in fams:
            if f["id"] not in tags and f["ai"] and any(p.search(description) for p in f["keywords"]):
                tags.append(f["id"])

    order = {f["id"]: i for i, f in enumerate(fams)}
    tags.sort(key=order.get)
    # The primary role comes from the title; description keywords only add tags.
    role = by_title[0]["id"] if by_title else "other"
    ai = any(f["ai"] for f in fams if f["id"] in tags)

    level = "mid"
    for lid, pats in levels:
        if any(p.search(title) for p in pats):
            level = lid
            break

    found_skills = []
    haystack = f"{title}\n{description}"
    for name, rx in skills:
        if rx.search(haystack):
            found_skills.append(name)

    return {"role": role, "tags": tags, "ai": ai, "level": level, "skills": found_skills}
