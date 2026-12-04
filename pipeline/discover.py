"""Find the ATS board for companies that don't have one yet.

For each company without `ats`, try a few likely board names on each supported
ATS. A board is accepted only with evidence that it belongs to this company:

  - the ATS reports a company name that matches (Greenhouse, Workable,
    SmartRecruiters), or
  - the ATS reports no name, but the company's name appears in at least 30% of
    the sampled job descriptions (Lever, Ashby, Recruitee).

Boards without that evidence are listed as "unverified" in the report and are
never written. To stop a wrong match from being proposed again, add it to
`rejected` for that company in data/discovery.json, e.g.
    "Capital": {"rejected": ["lever:capital"]} Accepted results go into data/companies.yaml through a pull
request, so a person still reviews every match.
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
MENTION_RATIO = 0.3
ORDER = ["greenhouse", "ashby", "lever", "workable", "smartrecruiters", "recruitee"]
_NOISE = {"inc", "llc", "ltd", "corp", "corporation", "company", "co", "the", "plc"}
# Words that often trail a company's distinctive name ("Cerebras Systems" -> "cerebras").
_GENERIC = {"ai", "labs", "lab", "systems", "technologies", "technology", "software", "group", "holdings",
            "industries", "global", "international", "solutions", "networks", "hq", "io", "app"}


def candidates(company: dict) -> list[str]:
    """Likely board names, most specific first (at most 5)."""
    words = [w for w in re.findall(r"[a-z0-9]+", company["name"].lower()) if w not in _NOISE]
    out: list[str] = []
    if words:
        out += ["".join(words), "-".join(words)]
        core = list(words)
        while len(core) > 1 and core[-1] in _GENERIC:
            core.pop()
        if core != words:
            out.append("".join(core))
    handle = re.search(r"linkedin\.com/company/([^/]+)/", company.get("linkedin") or "")
    if handle:
        h = handle.group(1).lower()
        out += [h, h.replace("-", "")]
    if company.get("careers"):
        host = re.sub(r"^https?://(www\.|careers\.|jobs\.)?", "", company["careers"]).split("/")[0]
        out.append(host.split(".")[0])
    seen, uniq = set(), []
    for slug in out:
        if slug and slug not in seen and re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            seen.add(slug)
            uniq.append(slug)
    return uniq[:5]


def names_match(company: str, board_name: str | None) -> bool:
    if not board_name:
        return False
    a, b = normalize(company), normalize(board_name)
    if not a or not b:
        return False
    if a == b:
        return True
    # "Cerebras Systems" vs "Cerebras", "Scale AI" vs "Scale": compare without generic words.
    core = lambda s: " ".join(w for w in s.split() if w.lower() not in _GENERIC) or s
    return core(a) == core(b)


def mention_ratio(company: str, texts: list[str]) -> float:
    """Share of postings that name the company as a proper noun.

    "d-Matrix" matches "d-Matrix" and "d Matrix"; a capitalized name only
    counts when capitalized in the text, so "Bright" isn't found in
    "a bright future".
    """
    texts = [t for t in texts if t]
    if not texts:
        return 0.0
    words = [w for w in re.findall(r"[A-Za-z0-9]+", company) if w.lower() not in _NOISE]
    core = list(words)
    while len(core) > 1 and core[-1].lower() in _GENERIC:
        core.pop()
    needles = {tuple(words), tuple(core)} - {()}
    pattern = re.compile("|".join(r"\b" + r"[\s\-.]?".join(map(re.escape, n)) + r"\b" for n in needles), re.I)
    proper = company[:1].isupper()

    def names_it(text: str) -> bool:
        return any(not proper or m.group(0)[:1].isupper() for m in pattern.finditer(text))

    return sum(1 for t in texts if names_it(t)) / len(texts)


def probe_company(company: dict) -> dict:
    """Returns {"best": hit or None, "unverified": [hits without evidence]}."""
    best, unverified = None, []
    for ats_name in ORDER:
        adapter = ats.get(ats_name)
        if not adapter.DISCOVERABLE:
            continue
        for slug in candidates(company):
            try:
                count, board_name, texts = adapter.probe(slug)
            except FetchError:
                continue
            except Exception:
                continue
            if count <= 0:
                continue
            hit = {"ats": ats_name, "slug": slug, "jobs": count, "board_name": board_name}
            if board_name is not None:
                ok = names_match(company["name"], board_name)
                hit["evidence"] = f"board name '{board_name}'"
            else:
                ratio = mention_ratio(company["name"], texts)
                ok = ratio >= MENTION_RATIO
                hit["evidence"] = f"named in {round(ratio * 100)}% of sampled postings"
            if ok:
                if best is None or count > best["jobs"]:
                    best = hit
            else:
                unverified.append(hit)
    return {"best": best, "unverified": unverified}


def run(limit: int | None = None, workers: int = 12, force: bool = False, names: list[str] | None = None,
        dry_run: bool = False, include_mapped: bool = False) -> dict:
    now = now_utc()
    checked = json.loads(CHECKED_FILE.read_text()) if CHECKED_FILE.exists() else {}
    todo = []
    for c in companies():
        if names and c["name"] not in names:
            continue
        if c.get("ats") and not include_mapped:
            continue
        last = checked.get(c["name"], {}).get("checked")
        if not (force or names) and last and now - parse_time(last) < timedelta(days=RECHECK_DAYS):
            continue
        todo.append(c)
    if limit:
        todo = todo[:limit]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = dict(zip([c["name"] for c in todo], pool.map(probe_company, todo)))

    # A board already assigned to another company is never a new match
    # ("Cohere Health" must not get Cohere's board).
    taken = {(c["ats"], str(c["slug"])): c["name"] for c in companies() if c.get("ats")}
    for name, r in results.items():
        b = r["best"]
        if not b:
            continue
        if taken.get((b["ats"], b["slug"]), name) != name:
            b["evidence"] += f"; board already used by {taken[(b['ats'], b['slug'])]}"
        elif f"{b['ats']}:{b['slug']}" in checked.get(name, {}).get("rejected", []):
            b["evidence"] += "; rejected in an earlier review"
        else:
            continue
        r["unverified"].append(b)
        r["best"] = None

    hits = {n: r["best"] for n, r in results.items() if r["best"]}
    unverified = {n: r["unverified"] for n, r in results.items() if r["unverified"] and not r["best"]}
    if not dry_run:
        for name, r in results.items():
            b = r["best"]
            entry = checked.setdefault(name, {})
            entry.update(checked=iso(now), found=f"{b['ats']}:{b['slug']}" if b else None)
        CHECKED_FILE.write_text(json.dumps(checked, indent=1, sort_keys=True) + "\n")
        if hits:
            apply_hits(hits)
    return {"probed": len(todo), "found": hits, "unverified": unverified}


def apply_hits(hits: dict[str, dict], path: Path = DATA / "companies.yaml") -> None:
    text = path.read_text(encoding="utf-8")
    header = "".join(line for line in text.splitlines(keepends=True) if line.startswith("#"))
    data = yaml.safe_load(text)
    for c in data:
        if c["name"] in hits:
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
    lines = [f"Probed {result['probed']} companies; found boards for {len(result['found'])}.", ""]
    if result["found"]:
        lines += ["| Company | ATS | Board | Open jobs | Evidence |", "|---|---|---|---|---|"]
        for name, r in sorted(result["found"].items()):
            url = ats.get(r["ats"]).board_url(r["slug"])
            lines.append(f"| {name} | {r['ats']} | [{r['slug']}]({url}) | {r['jobs']} | {r['evidence']} |")
        lines += ["", "Open a board link or two to confirm it is the right company before merging."]
    if result.get("unverified"):
        lines += ["", "Boards that exist but couldn't be confirmed as the same company (not added):", ""]
        for name, hs in sorted(result["unverified"].items()):
            for h in hs:
                lines.append(f"- {name}: {h['ats']}/{h['slug']} ({h['jobs']} jobs; {h['evidence']})")
    return "\n".join(lines)
