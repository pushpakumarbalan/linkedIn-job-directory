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
            "title_ai_company": _rx(f.get("title_ai_company")),
            "keywords": _rx(f.get("keywords")), "exclude": _rx(f.get("exclude")),
        })
    levels = [(l["id"], _rx(l["title"]), _rx(l.get("unless"))) for l in tax["levels"]]
    skills = [(name, re.compile(rx, re.I)) for name, rx in (tax.get("skills") or {}).items()]
    rules = {
        "cue": re.compile(tax.get("engineering_cue") or ".", re.I),
        "non_eng": _rx(tax.get("non_engineering")),
        "override": re.compile(tax["engineering_override"], re.I) if tax.get("engineering_override") else None,
        "min_kw": int(tax.get("min_description_keywords") or 1),
    }
    return fams, levels, skills, rules


def families() -> list[dict]:
    """[{id, label, ai}] in priority order, for the site and docs."""
    return [{"id": f["id"], "label": f["label"], "ai": f["ai"]} for f in _compiled()[0]]


def is_engineering_title(title: str) -> bool:
    """True when a title can carry role families (see rules 5 in taxonomy.yaml)."""
    _, _, _, rules = _compiled()
    if not rules["cue"].search(title):
        return False
    if any(p.search(title) for p in rules["non_eng"]):
        return bool(rules["override"] and rules["override"].search(title))
    return True


def classify(title: str, description: str = "", company_tags: list[str] | None = None) -> dict:
    fams, levels, skills, rules = _compiled()
    title = title or ""
    description = description or ""
    is_ai_lab = "ai-lab" in (company_tags or [])
    is_ai_company = any(t.startswith("ai-") for t in company_tags or [])

    by_title = []
    if is_engineering_title(title):
        for f in fams:
            pats = (f["title"] + (f["title_ai_lab"] if is_ai_lab else [])
                    + (f["title_ai_company"] if is_ai_company else []))
            if any(p.search(title) for p in pats) and not any(p.search(title) for p in f["exclude"]):
                by_title.append(f)

    tags = [f["id"] for f in by_title]
    if any(f["engineering"] for f in by_title) and description:
        for f in fams:
            if f["id"] in tags or not f["ai"] or not f["keywords"]:
                continue
            hits = sum(1 for p in f["keywords"] if p.search(description))
            if hits >= min(rules["min_kw"], len(f["keywords"])):
                tags.append(f["id"])

    order = {f["id"]: i for i, f in enumerate(fams)}
    tags.sort(key=order.get)
    # The primary role comes from the title; description keywords only add tags.
    role = by_title[0]["id"] if by_title else "other"
    ai = any(f["ai"] for f in fams if f["id"] in tags)

    level = "mid"
    for lid, pats, unless in levels:
        if any(p.search(title) for p in pats) and not any(p.search(title) for p in unless):
            level = lid
            break

    found_skills = []
    haystack = f"{title}\n{description}"
    for name, rx in skills:
        if rx.search(haystack):
            found_skills.append(name)

    return {"role": role, "tags": tags, "ai": ai, "level": level, "skills": found_skills}
