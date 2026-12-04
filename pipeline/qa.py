"""Data-quality report: how well tagging, locations and dates work on real data.

    python -m pipeline report --state .data/state

CI prints this after the preview crawl, so tagging problems show up in review.
"""

from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import state

_ENGINEERING = re.compile(r"(?i)\b(engineer|developer|scientist|researcher|architect|programmer|technical staff|sre|swe)\b")


def report(state_dir: Path, samples: int = 12, seed: int = 1) -> str:
    jobs, boards = state.load(state_dir)
    open_jobs = [j for j in jobs.values() if not j.get("closed_at")]
    rng = random.Random(seed)
    out: list[str] = []
    n = len(open_jobs) or 1

    def pct(k):
        return f"{k} ({round(100 * k / n)}%)"

    out.append(f"open jobs: {len(open_jobs)}; boards ok: {sum(b.get('status') == 'ok' for b in boards.values())}, "
               f"failing: {sum(b.get('status') == 'error' for b in boards.values())}")
    out.append(f"ai: {pct(sum(j['ai'] for j in open_jobs))}; with countries: {pct(sum(bool(j['countries']) for j in open_jobs))}; "
               f"remote: {pct(sum(j['remote'] for j in open_jobs))}; salary: {pct(sum(bool(j.get('salary')) for j in open_jobs))}; "
               f"posted_at: {pct(sum(bool(j.get('posted_at')) for j in open_jobs))}; skills: {pct(sum(bool(j.get('skills')) for j in open_jobs))}")

    by_ats = defaultdict(list)
    for j in open_jobs:
        by_ats[j["ats"]].append(j)
    for a, js in sorted(by_ats.items()):
        out.append(f"  {a:16} jobs={len(js):6} posted_at={sum(bool(j.get('posted_at')) for j in js):6} "
                   f"countries={sum(bool(j['countries']) for j in js):6} salary={sum(bool(j.get('salary')) for j in js):6}")

    out.append("\nroles: " + ", ".join(f"{k}={v}" for k, v in Counter(j["role"] for j in open_jobs).most_common()))
    out.append("tags: " + ", ".join(f"{k}={v}" for k, v in Counter(t for j in open_jobs for t in j["tags"]).most_common()))
    out.append("levels: " + ", ".join(f"{k}={v}" for k, v in Counter(j["level"] for j in open_jobs).most_common()))
    out.append("skills: " + ", ".join(f"{k}={v}" for k, v in Counter(s for j in open_jobs for s in j.get("skills", [])).most_common(30)))

    per_company = defaultdict(lambda: [0, 0])
    for j in open_jobs:
        per_company[j["company"]][0] += 1
        per_company[j["company"]][1] += j["ai"]
    out.append("\nAI share by company (top 30 by size):")
    for name, (total, ai) in sorted(per_company.items(), key=lambda x: -x[1][0])[:30]:
        out.append(f"  {name:32} {ai:5}/{total:<5} {round(100 * ai / total)}%")

    by_role = defaultdict(list)
    for j in open_jobs:
        by_role[j["role"]].append(j)
    for role, js in sorted(by_role.items()):
        out.append(f"\nsample titles: {role} ({len(js)})")
        for j in rng.sample(js, min(samples, len(js))):
            out.append(f"  [{j['level']}] {j['title']}  ({j['company']}) tags={','.join(j['tags'])}")

    missed = Counter(j["title"] for j in by_role.get("other", []) if _ENGINEERING.search(j["title"]))
    out.append(f"\n'other' titles that look technical (possible misses): {sum(missed.values())}")
    for t, k in missed.most_common(40):
        out.append(f"  {k:3}x {t}")

    no_country = Counter("; ".join(j["locations"]) for j in open_jobs if not j["countries"] and j["locations"])
    out.append(f"\nlocations with no country: {sum(no_country.values())}")
    for loc, k in no_country.most_common(40):
        out.append(f"  {k:4}x {loc[:100]}")

    failing = {k: b for k, b in boards.items() if b.get("status") == "error"}
    if failing:
        out.append("\nfailing boards:")
        for k, b in sorted(failing.items()):
            out.append(f"  {k}: {b.get('error', '')[:160]}")
    return "\n".join(out)
