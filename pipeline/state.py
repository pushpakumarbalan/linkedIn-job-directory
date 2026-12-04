"""Persistent job state: when each job was first seen, last seen and closed.

The state lives on the repo's `data` branch (see .github/workflows/update.yml),
not on main, so the main history only gets small README/stats commits.
"""

from __future__ import annotations

import gzip
import json
from datetime import datetime, timedelta
from pathlib import Path

from .text import iso, parse_time


def load(state_dir: Path) -> tuple[dict, dict]:
    jobs_path, boards_path = state_dir / "jobs.json.gz", state_dir / "boards.json"
    jobs, boards = {}, {}
    if jobs_path.exists():
        with gzip.open(jobs_path, "rt", encoding="utf-8") as f:
            jobs = json.load(f)
    if boards_path.exists():
        boards = json.loads(boards_path.read_text(encoding="utf-8"))
    return jobs, boards


def save(state_dir: Path, jobs: dict, boards: dict) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(state_dir / "jobs.json.gz", "wt", encoding="utf-8") as f:
        json.dump(jobs, f, separators=(",", ":"), sort_keys=True)
    (state_dir / "boards.json").write_text(json.dumps(boards, indent=1, sort_keys=True), encoding="utf-8")


def merge(prev_jobs: dict, prev_boards: dict, results: dict, now: datetime,
          active_boards: set[str], closed_days: int) -> tuple[dict, dict, dict]:
    """Fold one fetch round into the state.

    results: {board_key: {"status": "ok"|"error"|"skipped", "jobs": [...], "error": str}}
    active_boards: boards still listed in companies.yaml (others are dropped).
    Returns (jobs, boards, summary).
    """
    ts = iso(now)
    jobs = {jid: j for jid, j in prev_jobs.items() if _board_key(j) in active_boards}
    boards = {k: v for k, v in prev_boards.items() if k in active_boards}
    summary = {"new": [], "closed": 0, "reopened": 0, "boards_ok": 0, "boards_error": 0, "boards_skipped": 0}

    for key, res in results.items():
        b = boards.setdefault(key, {})
        b["last_attempt"] = ts
        status = res["status"]
        if status == "skipped":
            summary["boards_skipped"] += 1
            continue
        if status == "error":
            summary["boards_error"] += 1
            b["status"] = "error"
            b["error"] = res.get("error", "")[:300]
            b["failures"] = b.get("failures", 0) + 1
            continue  # keep this board's previous jobs untouched

        summary["boards_ok"] += 1
        first_time = "last_ok" not in b
        b.update(status="ok", last_ok=ts, failures=0, count=len(res["jobs"]))
        b.pop("error", None)
        seen = set()
        for job in res["jobs"]:
            jid = job["id"]
            seen.add(jid)
            old = jobs.get(jid)
            if old:
                if old.get("closed_at"):
                    summary["reopened"] += 1
                job["first_seen"] = old["first_seen"]
                if old.get("backfill"):
                    job["backfill"] = True
            else:
                job["first_seen"] = ts
                posted = parse_time(job.get("posted_at"))
                recent = posted is not None and timedelta(0) <= now - posted <= timedelta(hours=24)
                if first_time and not recent:
                    # First crawl of a board: these jobs were already open, so
                    # they must not show up as "new" in the README or feeds
                    # (unless the ATS says they were posted in the last day).
                    job["backfill"] = True
                else:
                    summary["new"].append(jid)
            job["last_seen"] = ts
            job["closed_at"] = None
            jobs[jid] = job
        for jid, j in list(jobs.items()):
            if _board_key(j) == key and jid not in seen and not j.get("closed_at"):
                j["closed_at"] = ts
                summary["closed"] += 1

    cutoff = now - timedelta(days=closed_days)
    for jid in [jid for jid, j in jobs.items() if j.get("closed_at") and parse_time(j["closed_at"]) < cutoff]:
        del jobs[jid]
    return jobs, boards, summary


def _board_key(job: dict) -> str:
    return f"{job['ats']}:{job['board']}"


def board_key(ats: str, slug: str) -> str:
    return f"{ats}:{slug}"
