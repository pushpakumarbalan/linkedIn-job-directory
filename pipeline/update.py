"""One refresh round: fetch every board, classify jobs, fold them into the state."""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import ats, classify, state
from .config import companies, settings
from .text import now_utc, parse_time

log = logging.getLogger(__name__)


def boards() -> dict[str, dict]:
    """{board_key: company} for every company with a supported ATS board."""
    out = {}
    for c in companies():
        if c.get("ats") and c.get("slug"):
            out[state.board_key(c["ats"], c["slug"])] = c
    return out


def _due(key: str, company: dict, prev_boards: dict, now) -> bool:
    minutes = settings()["fetch"]["min_interval_minutes"]
    interval = minutes.get(company["ats"], minutes.get("default", 0))
    last = prev_boards.get(key, {}).get("last_ok")
    if not interval or not last:
        return True
    return (now - parse_time(last)).total_seconds() >= interval * 60


def fetch_board(company: dict) -> list[dict]:
    adapter = ats.get(company["ats"])
    jobs = adapter.fetch(company["slug"])
    tags = company.get("tags") or []
    for j in jobs:
        j["company"] = company["name"]
        j.update(classify.classify(j["title"], j.get("description", ""), tags))
        j.pop("description", None)  # never stored or published
    return [j for j in jobs if j["title"] and j["url"]]


def run(state_dir: Path, only: list[str] | None = None, fetcher=fetch_board) -> dict:
    now = now_utc()
    prev_jobs, prev_boards = state.load(state_dir)
    all_boards = boards()
    targets = {k: c for k, c in all_boards.items()
               if not only or c["name"] in only or k in only}

    results: dict[str, dict] = {}
    to_fetch = {}
    for key, company in targets.items():
        if _due(key, company, prev_boards, now):
            to_fetch[key] = company
        else:
            results[key] = {"status": "skipped", "jobs": []}

    started = time.time()
    workers = settings()["fetch"]["workers"]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetcher, c): k for k, c in to_fetch.items()}
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                results[key] = {"status": "ok", "jobs": fut.result()}
            except Exception as e:  # one broken board must never stop the run
                log.warning("board %s failed: %s", key, e)
                results[key] = {"status": "error", "jobs": [], "error": str(e)}

    active = set(all_boards)
    jobs, boards_state, summary = state.merge(
        prev_jobs, prev_boards, results, now, active, settings()["retention"]["closed_days"])
    state.save(state_dir, jobs, boards_state)
    summary["seconds"] = round(time.time() - started, 1)
    summary["open"] = sum(1 for j in jobs.values() if not j.get("closed_at"))
    log.info("update: %s", {k: (len(v) if isinstance(v, list) else v) for k, v in summary.items()})
    return summary
