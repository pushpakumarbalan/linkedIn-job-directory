import json
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from pipeline import build as build_mod
from pipeline import update
from pipeline.ats import greenhouse

from conftest import ROOT, fixture


def fake_fetcher(company):
    """Anthropic's board returns the Greenhouse fixture; every other board is empty."""
    if company["name"] == "Anthropic":
        jobs = [greenhouse.parse(j, company["slug"]) for j in fixture("greenhouse")["jobs"]]
        for j in jobs:
            j["company"] = company["name"]
            j.update(update.classify.classify(j["title"], j["description"], company.get("tags")))
            j.pop("description")
        return jobs
    return []


def test_update_then_build_end_to_end(tmp_path, monkeypatch):
    # Work on a copy of the README and data folder so the repo isn't touched.
    fake_root = tmp_path / "repo"
    (fake_root / "data").mkdir(parents=True)
    shutil.copy(ROOT / "README.md", fake_root / "README.md")
    monkeypatch.setattr(build_mod, "ROOT", fake_root)

    state_dir = tmp_path / "state"
    summary = update.run(state_dir, fetcher=fake_fetcher)
    assert summary["open"] == 3 and summary["new"] == []  # first crawl is backfill

    # A second round with one extra job: it must show up as new.
    def with_new_job(company):
        jobs = fake_fetcher(company)
        if company["name"] == "Anthropic":
            extra = dict(jobs[0], id="greenhouse:anthropic:9999", title="Staff Engineer, Model Serving",
                         url="https://job-boards.greenhouse.io/anthropic/jobs/9999")
            jobs.append(extra)
        return jobs

    summary = update.run(state_dir, fetcher=with_new_job)
    assert summary["new"] == ["greenhouse:anthropic:9999"]

    out = tmp_path / "dist"
    stats = build_mod.build(state_dir, out, update_readme=True,
                            now=datetime.now(timezone.utc).replace(microsecond=0))
    assert stats["open_jobs"] == 4 and stats["new_24h"] == 1

    site = out / "site"
    jobs = json.loads((site / "data" / "jobs.json").read_text())
    companies = json.loads((site / "data" / "companies.json").read_text())
    assert len(jobs) == 4
    assert companies[jobs[0]["c"]]["name"] == "Anthropic"
    for feed in (site / "feeds").glob("*.xml"):
        ET.parse(feed)  # every feed is well-formed XML
    inference = ET.parse(site / "feeds" / "inference.xml").getroot()
    titles = [i.findtext("title") for i in inference.iter("item")]
    assert titles == ["Anthropic: Staff Engineer, Model Serving"]  # backfilled jobs stay out of feeds

    readme = (fake_root / "README.md").read_text()
    assert "Staff Engineer, Model Serving" in readme
    assert readme.count("<!-- JOBS:START -->") == 1
    assert json.loads((fake_root / "data" / "stats.json").read_text())["open_jobs"] == 4
    lines = (site / "data" / "jobs.csv").read_text().splitlines()
    assert lines[0].startswith("id,company,title,url") and len(lines) == 5
