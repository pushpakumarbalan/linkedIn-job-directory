from datetime import datetime, timedelta, timezone

from pipeline import state

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def job(n, board="acme"):
    return {"id": f"greenhouse:{board}:{n}", "ats": "greenhouse", "board": board, "title": f"Job {n}"}


def ok(*jobs):
    return {"status": "ok", "jobs": [dict(j) for j in jobs]}


def test_first_crawl_is_backfill_then_new_jobs_are_new():
    active = {"greenhouse:acme"}
    jobs, boards, s = state.merge({}, {}, {"greenhouse:acme": ok(job(1), job(2))}, T0, active, 30)
    assert all(j["backfill"] for j in jobs.values()) and s["new"] == []

    t1 = T0 + timedelta(minutes=30)
    jobs, boards, s = state.merge(jobs, boards, {"greenhouse:acme": ok(job(1), job(2), job(3))}, t1, active, 30)
    assert s["new"] == ["greenhouse:acme:3"]
    assert "backfill" not in jobs["greenhouse:acme:3"]
    assert jobs["greenhouse:acme:1"]["first_seen"] == "2026-12-01T12:00:00Z"


def test_missing_job_closes_and_reopens():
    active = {"greenhouse:acme"}
    jobs, boards, _ = state.merge({}, {}, {"greenhouse:acme": ok(job(1), job(2))}, T0, active, 30)
    jobs, boards, s = state.merge(jobs, boards, {"greenhouse:acme": ok(job(1))}, T0 + timedelta(hours=1), active, 30)
    assert s["closed"] == 1 and jobs["greenhouse:acme:2"]["closed_at"]
    jobs, boards, s = state.merge(jobs, boards, {"greenhouse:acme": ok(job(1), job(2))}, T0 + timedelta(hours=2), active, 30)
    assert s["reopened"] == 1 and jobs["greenhouse:acme:2"]["closed_at"] is None


def test_failed_board_keeps_its_jobs_open():
    active = {"greenhouse:acme"}
    jobs, boards, _ = state.merge({}, {}, {"greenhouse:acme": ok(job(1))}, T0, active, 30)
    jobs, boards, s = state.merge(jobs, boards, {"greenhouse:acme": {"status": "error", "jobs": [], "error": "HTTP 500"}},
                                  T0 + timedelta(hours=1), active, 30)
    assert s["closed"] == 0 and jobs["greenhouse:acme:1"]["closed_at"] is None
    assert boards["greenhouse:acme"]["status"] == "error" and boards["greenhouse:acme"]["failures"] == 1


def test_old_closed_jobs_are_dropped_and_removed_boards_forgotten():
    active = {"greenhouse:acme", "greenhouse:gone"}
    jobs, boards, _ = state.merge({}, {}, {"greenhouse:acme": ok(job(1)), "greenhouse:gone": ok(job(9, "gone"))},
                                  T0, active, 30)
    jobs, boards, _ = state.merge(jobs, boards, {"greenhouse:acme": ok()}, T0 + timedelta(hours=1), active, 30)
    assert jobs["greenhouse:acme:1"]["closed_at"]
    jobs, boards, _ = state.merge(jobs, boards, {"greenhouse:acme": ok()}, T0 + timedelta(days=31),
                                  {"greenhouse:acme"}, 30)
    assert jobs == {} and "greenhouse:gone" not in boards


def test_save_and_load_roundtrip(tmp_path):
    jobs, boards, _ = state.merge({}, {}, {"greenhouse:acme": ok(job(1))}, T0, {"greenhouse:acme"}, 30)
    state.save(tmp_path, jobs, boards)
    assert state.load(tmp_path) == (jobs, boards)


def test_first_crawl_counts_jobs_the_ats_says_are_recent_as_new():
    fresh = dict(job(1), posted_at="2026-12-01T06:00:00Z")   # 6h before T0
    old = dict(job(2), posted_at="2026-11-01T06:00:00Z")
    unknown = job(3)
    jobs, _, s = state.merge({}, {}, {"greenhouse:acme": ok(fresh, old, unknown)}, T0, {"greenhouse:acme"}, 30)
    assert s["new"] == ["greenhouse:acme:1"]
    assert "backfill" not in jobs["greenhouse:acme:1"]
    assert jobs["greenhouse:acme:2"]["backfill"] and jobs["greenhouse:acme:3"]["backfill"]
