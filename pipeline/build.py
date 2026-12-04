"""Build everything people see: the site data, RSS feeds, the open dataset, the README section."""

from __future__ import annotations

import csv
import json
import re
import shutil
from collections import Counter
from datetime import timedelta
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

from . import ats, classify, state
from .config import ROOT, SITE_SRC, companies, settings, universities
from .sponsor import Lookup
from .text import iso, now_utc, parse_time

README_START = "<!-- JOBS:START -->"
README_END = "<!-- JOBS:END -->"

FEEDS = {
    "all": ("All new jobs", lambda j, c: True),
    "ai": ("AI / ML jobs", lambda j, c: j["ai"]),
    "inference": ("Inference & serving jobs", lambda j, c: "inference" in j["tags"]),
    "kernels-compilers": ("GPU kernel & ML compiler jobs", lambda j, c: "kernels-compilers" in j["tags"]),
    "ml-infra": ("ML infrastructure jobs", lambda j, c: "ml-infra" in j["tags"]),
    "research": ("AI research jobs", lambda j, c: "research" in j["tags"]),
    "new-grad": ("New-grad & entry-level jobs", lambda j, c: j["level"] == "new-grad"),
    "intern": ("Internships", lambda j, c: j["level"] == "intern"),
    "remote": ("Remote jobs", lambda j, c: j["remote"]),
    "sponsors": ("Jobs at H-1B sponsors", lambda j, c: bool(c.get("lca"))),
    "sponsors-ai": ("AI / ML jobs at H-1B sponsors", lambda j, c: j["ai"] and bool(c.get("lca"))),
}


def job_time(j: dict):
    """When the job was posted: the ATS date if it has one, else when we first saw it."""
    first = parse_time(j["first_seen"])
    posted = parse_time(j.get("posted_at"))
    if posted and posted <= first + timedelta(hours=1):
        return posted
    return first


def build(state_dir: Path, out: Path, update_readme: bool = False, now=None,
          lca_path: Path | None = None, demo: bool = False) -> dict:
    now = now or now_utc()
    cfg = settings()
    jobs_state, boards_state = state.load(state_dir)
    lookup = Lookup.load(cfg["sponsorship"]["fiscal_years"], **({"path": lca_path} if lca_path else {}))
    badge_min = cfg["sponsorship"]["badge_min"]

    open_jobs = [j for j in jobs_state.values() if not j.get("closed_at")]
    open_jobs.sort(key=lambda j: (job_time(j), j["id"]), reverse=True)
    open_by_company = Counter(j["company"] for j in open_jobs)

    # Companies: one entry per company in companies.yaml.
    comp_list, comp_index = [], {}
    for c in sorted(companies(), key=lambda c: c["name"].lower()):
        lca = lookup.find(c) if lookup else None
        if lca and lca["total"] < badge_min:
            lca = None
        board = None
        if c.get("ats") and c.get("slug"):
            board = ats.get(c["ats"]).board_url(c["slug"])
            bstate = boards_state.get(state.board_key(c["ats"], c["slug"]), {})
        else:
            bstate = {}
        entry = {
            "name": c["name"], "tags": c.get("tags", []), "ats": c.get("ats"),
            "board": board, "careers": c.get("careers"), "linkedin": c.get("linkedin"),
            "open": open_by_company.get(c["name"], 0), "status": bstate.get("status"),
            "lca": lca,
        }
        comp_index[c["name"]] = len(comp_list)
        comp_list.append(entry)

    site = out / "site"
    if site.exists():
        shutil.rmtree(site)
    shutil.copytree(SITE_SRC, site)
    (site / "data").mkdir(exist_ok=True)
    (site / "feeds").mkdir(exist_ok=True)

    # Compact job list for the browser.
    compact = []
    for j in open_jobs:
        if j["company"] not in comp_index:
            continue
        compact.append({
            "c": comp_index[j["company"]], "t": j["title"], "u": j["url"],
            "l": "; ".join(j["locations"])[:140], "cc": j["countries"],
            "w": (j.get("workplace") or "")[:1] or None, "d": int(job_time(j).timestamp()),
            "r": j["role"], "g": j["tags"], "v": j["level"], "s": j.get("salary"), "k": j.get("skills", []),
            **({"b": 1} if j.get("backfill") else {}),
        })
    _write_json(site / "data" / "jobs.json", compact)
    _write_json(site / "data" / "companies.json", comp_list)
    _write_json(site / "data" / "universities.json", universities())

    stats = _stats(open_jobs, comp_list, boards_state, now)
    meta = {**stats, "site": cfg["site"], "families": classify.families(),
            "fiscal_years": cfg["sponsorship"]["fiscal_years"], "demo": demo}
    _write_json(site / "data" / "meta.json", meta)

    # Open dataset (full fields) for download and reuse.
    _write_dataset(site / "data", open_jobs, comp_index, comp_list)

    # RSS feeds.
    comp_by_name = {c["name"]: c for c in comp_list}
    for slug, (title, pred) in FEEDS.items():
        items = [j for j in open_jobs if not j.get("backfill") and pred(j, comp_by_name.get(j["company"], {}))][:100]
        _write_feed(site / "feeds" / f"{slug}.xml", title, slug, items, comp_by_name, cfg, now)

    if demo:
        return stats  # sample data never touches tracked files
    _write_json(ROOT / "data" / "stats.json", stats, pretty=True)
    if update_readme:
        update_readme_file(ROOT / "README.md", open_jobs, comp_by_name, stats, now)
    return stats


def _stats(open_jobs, comp_list, boards_state, now) -> dict:
    roles = Counter(j["role"] for j in open_jobs)
    tags = Counter(t for j in open_jobs for t in j["tags"])
    levels = Counter(j["level"] for j in open_jobs)
    countries = Counter(cc for j in open_jobs for cc in j["countries"])
    day_ago = now - timedelta(hours=24)
    return {
        "updated_at": iso(now),
        "open_jobs": len(open_jobs),
        "new_24h": sum(1 for j in open_jobs if not j.get("backfill") and parse_time(j["first_seen"]) >= day_ago),
        "ai_jobs": sum(1 for j in open_jobs if j["ai"]),
        "inference_jobs": tags.get("inference", 0),
        "remote_jobs": sum(1 for j in open_jobs if j["remote"]),
        "companies_listed": len(comp_list),
        "companies_live": sum(1 for b in boards_state.values() if b.get("status") == "ok"),
        "boards_failing": sum(1 for b in boards_state.values() if b.get("status") == "error"),
        "sponsor_companies": sum(1 for c in comp_list if c.get("lca")),
        "by_role": dict(roles.most_common()),
        "by_tag": dict(tags.most_common()),
        "by_level": dict(levels.most_common()),
        "top_countries": dict(countries.most_common(15)),
    }


def _write_json(path: Path, obj, pretty: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        if pretty:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
        else:
            json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)


DATASET_FIELDS = ["id", "company", "title", "url", "locations", "countries", "workplace", "remote", "department",
                  "employment_type", "role", "tags", "ai", "level", "skills", "salary", "posted_at", "first_seen",
                  "last_seen", "ats", "board", "h1b_lca_total"]


def _write_dataset(folder: Path, open_jobs, comp_index, comp_list) -> None:
    with open(folder / "jobs.jsonl", "w", encoding="utf-8") as fj, \
            open(folder / "jobs.csv", "w", encoding="utf-8", newline="") as fc:
        w = csv.writer(fc)
        w.writerow(DATASET_FIELDS)
        for j in open_jobs:
            comp = comp_list[comp_index[j["company"]]] if j["company"] in comp_index else {}
            row = {k: j.get(k) for k in DATASET_FIELDS}
            row["h1b_lca_total"] = (comp.get("lca") or {}).get("total")
            fj.write(json.dumps(row, ensure_ascii=False) + "\n")
            w.writerow(["; ".join(v) if isinstance(v, list) else v for v in row.values()])


def _write_feed(path: Path, title: str, slug: str, items, comp_by_name, cfg, now) -> None:
    site = cfg["site"]
    base = site["url"].rstrip("/") + "/"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
        f"<title>{escape(site['name'])}: {escape(title)}</title>",
        f"<link>{escape(base)}</link>",
        f'<atom:link href="{escape(base)}feeds/{slug}.xml" rel="self" type="application/rss+xml"/>',
        f"<description>{escape(title)} from company career boards, updated every 30 minutes.</description>",
        f"<lastBuildDate>{format_datetime(now)}</lastBuildDate>",
    ]
    for j in items:
        comp = comp_by_name.get(j["company"], {})
        bits = [", ".join(j["locations"][:3]) or "Location not listed", j["level"]]
        if j.get("salary"):
            bits.append(j["salary"])
        if comp.get("lca"):
            bits.append(f"H-1B LCAs: {comp['lca']['total']:,}")
        parts += [
            "<item>",
            f"<title>{escape(j['company'])}: {escape(j['title'])}</title>",
            f"<link>{escape(j['url'])}</link>",
            f'<guid isPermaLink="false">{escape(j["id"])}</guid>',
            f"<pubDate>{format_datetime(job_time(j))}</pubDate>",
            f"<description>{escape(' · '.join(bits))}</description>",
            "</item>",
        ]
    parts.append("</channel></rss>")
    path.write_text("\n".join(parts), encoding="utf-8")


# ---------------------------------------------------------------------------
# README section

def _md(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def _table(rows, comp_by_name, limit) -> list[str]:
    lines = ["| Company | Role | Location | Level | H-1B history | Posted |",
             "|---|---|---|---|---|---|"]
    for j in rows[:limit]:
        comp = comp_by_name.get(j["company"], {})
        loc = ", ".join(j["locations"][:2]) or "—"
        if len(j["locations"]) > 2:
            loc += f" +{len(j['locations']) - 2}"
        if j["remote"] and "remote" not in loc.lower():
            loc += " (remote)"
        lca = comp.get("lca")
        h1b = f"{lca['total']:,} LCA{'' if lca['total'] == 1 else 's'}" if lca else "—"
        posted = job_time(j).strftime("%b %d")
        lines.append(f"| **{_md(j['company'])}** | [{_md(j['title'])}]({j['url']}) | {_md(loc)} | "
                     f"{j['level']} | {h1b} | {posted} |")
    if len(rows) > limit:
        lines.append(f"\n…and {len(rows) - limit} more on the site.")
    return lines


def readme_section(open_jobs, comp_by_name, stats, now) -> str:
    cfg = settings()
    hours = cfg["readme"]["new_window_hours"]
    limit = cfg["readme"]["max_rows"]
    since = now - timedelta(hours=hours)
    fresh = [j for j in open_jobs if not j.get("backfill") and parse_time(j["first_seen"]) >= since]
    ai_fresh = [j for j in fresh if j["ai"]]
    early = [j for j in fresh if j["level"] in ("new-grad", "intern")]
    site = cfg["site"]["url"]
    tag_counts = stats["by_tag"]
    fams = {f["id"]: f["label"] for f in classify.families()}

    out = [
        f"**{stats['open_jobs']:,} open jobs** at **{stats['companies_live']:,} companies** · "
        f"**{stats['ai_jobs']:,} AI/ML** · **{stats['new_24h']:,} new in the last 24h** · "
        f"updated {now.strftime('%Y-%m-%d %H:%M')} UTC",
        "",
        "| " + " | ".join(f"[{fams[t]}]({site}?role={t})" for t in fams if t in tag_counts) + " |",
        "|" + "---|" * sum(1 for t in fams if t in tag_counts),
        "| " + " | ".join(f"{tag_counts[t]:,}" for t in fams if t in tag_counts) + " |",
        "",
        f"### 🔥 New AI/ML roles in the last {hours}h",
        "",
    ]
    out += _table(ai_fresh, comp_by_name, limit) if ai_fresh else ["_No new AI/ML roles in this window yet._"]
    out += ["", f"### 🎓 New grad & internships in the last {hours}h", ""]
    out += _table(early, comp_by_name, limit // 2) if early else ["_No new early-career roles in this window yet._"]
    out += ["", f"👉 **[Search all {stats['open_jobs']:,} jobs with filters]({site})** "
                "(role, level, country, remote, salary, H-1B history)."]
    return "\n".join(out)


def update_readme_file(path: Path, open_jobs, comp_by_name, stats, now) -> bool:
    text = path.read_text(encoding="utf-8")
    if README_START not in text or README_END not in text:
        raise ValueError(f"{path} is missing the {README_START} / {README_END} markers")
    section = readme_section(open_jobs, comp_by_name, stats, now)
    new = re.sub(re.escape(README_START) + r".*?" + re.escape(README_END),
                 lambda _: f"{README_START}\n{section}\n{README_END}", text, flags=re.S)
    if new != text:
        path.write_text(new, encoding="utf-8")
        return True
    return False
