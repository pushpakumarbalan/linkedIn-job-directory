"""Find the ATS board for companies that don't have one yet.

For each company without `ats`, try a few likely board names on each supported
ATS. A hit is accepted only when it is unlikely to be a different company with
the same name: either the ATS reports a matching company name, or the board
name equals the company's full name or its LinkedIn handle. Results go into
data/companies.yaml through a pull request, so a person reviews every match.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import yaml

from . import ats
from .config import DATA, companies
from .http import FetchError
from .sponsor import normalize
from .text import iso, now_utc, parse_time

CHECKED_FILE = DATA / "discovery.json"
RECHECK_DAYS = 45
ORDER = ["greenhouse", "ashby", "lever", "workable", "smartrecruiters", "recruitee"]
_NOISE = {"inc", "llc", "ltd", "corp", "corporation", "company", "co", "the", "group", "holdings", "plc"}


def candidates(company: dict) -> list[tuple[str, bool]]:
    """[(slug, strong)] where strong means the slug is the company's full name or LinkedIn handle."""
    name = company["name"]
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in _NOISE]
    out: list[tuple[str, bool]] = []
    if words:
        out.append(("".join(words), True))
        if len(words) > 1:
            out.append(("-".join(words), True))
    handle = re.search(r"linkedin\.com/company/([^/]+)/", company.get("linkedin") or "")
    if handle:
        h = handle.group(1).lower()
        out.append((h, True))
        out.append((h.replace("-", ""), True))
    if company.get("careers"):
        host = re.sub(r"^https?://(www\.|careers\.|jobs\.)?", "", company["careers"]).split("/")[0]
        out.append((host.split(".")[0], False))
    seen, uniq = set(), []
    for slug, strong in out:
        if slug and slug not in seen:
            seen.add(slug)
            uniq.append((slug, strong))
    return uniq[:4]


def _names_match(company: str, board_name: str | None) -> bool:
    if not board_name:
        return False
    a, b = normalize(company), normalize(board_name)
    return bool(a) and (a == b or a in b or b in a)


def probe_company(company: dict) -> dict | None:
    best = None
    for ats_name in ORDER:
        adapter = ats.get(ats_name)
        if not adapter.DISCOVERABLE:
            continue
        for slug, strong in candidates(company):
            try:
                count, board_name = adapter.probe(slug)
            except FetchError:
                continue
            except Exception:
                continue
            if count <= 0:
                continue
            confident = _names_match(company["name"], board_name) or (strong and board_name is None)
            if board_name and not _names_match(company["name"], board_name):
                confident = False
            if confident and (best is None or count > best["jobs"]):
                best = {"ats": ats_name, "slug": slug, "jobs": count, "board_name": board_name}
    return best


def run(limit: int | None = None, workers: int = 12, force: bool = False) -> dict:
    now = now_utc()
    checked = json.loads(CHECKED_FILE.read_text()) if CHECKED_FILE.exists() else {}
    todo = []
    for c in companies():
        if c.get("ats"):
            continue
        last = checked.get(c["name"], {}).get("checked")
        if not force and last and now - parse_time(last) < timedelta(days=RECHECK_DAYS):
            continue
        todo.append(c)
    if limit:
        todo = todo[:limit]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        found = dict(zip([c["name"] for c in todo], pool.map(probe_company, todo)))

    hits = {n: r for n, r in found.items() if r}
    for name, r in found.items():
        checked[name] = {"checked": iso(now), "found": f"{r['ats']}:{r['slug']}" if r else None}
    CHECKED_FILE.write_text(json.dumps(checked, indent=1, sort_keys=True) + "\n")
    if hits:
        apply_hits(hits)
    return {"probed": len(todo), "found": hits}


def apply_hits(hits: dict[str, dict], path: Path = DATA / "companies.yaml") -> None:
    text = path.read_text(encoding="utf-8")
    header = "".join(line for line in text.splitlines(keepends=True) if line.startswith("#"))
    data = yaml.safe_load(text)
    for c in data:
        if c["name"] in hits and not c.get("ats"):
            h = hits[c["name"]]
            c["ats"], c["slug"] = h["ats"], h["slug"]
    write_companies(data, header, path)


def write_companies(data: list[dict], header: str, path: Path) -> None:
    order = ["name", "ats", "slug", "careers", "linkedin", "tags", "aliases", "lca_entities", "lca"]
    rows = [{k: c[k] for k in order if k in c} | {k: v for k, v in c.items() if k not in order} for c in data]
    rows.sort(key=lambda c: c["name"].lower())
    with open(path, "w", encoding="utf-8") as f:
        f.write(header)
        yaml.safe_dump(rows, f, sort_keys=False, allow_unicode=True, width=200)


def report(result: dict) -> str:
    lines = [f"Probed {result['probed']} companies without a board; found {len(result['found'])}.", ""]
    if result["found"]:
        lines += ["| Company | ATS | Board | Open jobs | Name on board |", "|---|---|---|---|---|"]
        for name, r in sorted(result["found"].items()):
            url = ats.get(r["ats"]).board_url(r["slug"])
            lines.append(f"| {name} | {r['ats']} | [{r['slug']}]({url}) | {r['jobs']} | {r['board_name'] or '—'} |")
        lines += ["", "Open a board link or two to confirm it is the right company before merging."]
    return "\n".join(lines)
