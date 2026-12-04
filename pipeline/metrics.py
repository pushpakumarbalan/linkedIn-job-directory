"""Weekly project metrics snapshot (stars, forks, traffic, data coverage).

GitHub only keeps traffic data (views, clones, referrers) for 14 days, so the
weekly workflow saves a copy under metrics/. Over time this is the project's
public, dated usage history. Traffic needs a token with push access to the repo
(set the METRICS_TOKEN secret); without it, traffic is skipped.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .config import ROOT, settings
from .http import FetchError, fetch_json
from .text import now_utc


def _gh(path: str, token: str | None):
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return fetch_json(f"https://api.github.com{path}", headers=headers, retries=1)


def snapshot(out_dir: Path = ROOT / "metrics") -> Path:
    repo = settings()["site"]["repo"]
    token = os.environ.get("METRICS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    info = _gh(f"/repos/{repo}", token) or {}
    snap = {
        "date": now_utc().strftime("%Y-%m-%d"),
        "repo": repo,
        "stars": info.get("stargazers_count"),
        "forks": info.get("forks_count"),
        "watchers": info.get("subscribers_count"),
        "open_issues": info.get("open_issues_count"),
    }
    try:
        contributors = _gh(f"/repos/{repo}/contributors?per_page=100&anon=1", token) or []
        snap["contributors"] = len(contributors)
    except FetchError:
        pass
    traffic_token = os.environ.get("METRICS_TOKEN")
    if traffic_token:
        for kind in ("views", "clones"):
            try:
                t = _gh(f"/repos/{repo}/traffic/{kind}", traffic_token) or {}
                snap[f"{kind}_14d"] = {"count": t.get("count"), "uniques": t.get("uniques"), "daily": t.get(kind)}
            except FetchError as e:
                snap[f"{kind}_14d"] = f"unavailable: {e}"
        try:
            snap["referrers_14d"] = _gh(f"/repos/{repo}/traffic/popular/referrers", traffic_token)
        except FetchError:
            pass
    stats_file = ROOT / "data" / "stats.json"
    if stats_file.exists():
        s = json.loads(stats_file.read_text())
        snap["data"] = {k: s.get(k) for k in ("open_jobs", "ai_jobs", "companies_live", "companies_listed",
                                               "sponsor_companies", "new_24h")}
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{snap['date']}.json"
    path.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    return path
