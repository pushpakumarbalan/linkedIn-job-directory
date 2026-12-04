"""Build the site from generated sample data, for working on the UI without network access.

    python -m pipeline demo && python -m http.server -d dist/site 8000

The output is marked as sample data on the page and is never deployed.
"""

from __future__ import annotations

import gzip
import json
import random
import tempfile
from datetime import timedelta
from pathlib import Path

from . import classify, state
from .build import build
from .config import companies
from .locations import parse
from .text import iso, now_utc

TITLES = [
    "Software Engineer, Inference", "Senior ML Infrastructure Engineer", "Staff Engineer, Model Serving",
    "Research Engineer, Pretraining", "Member of Technical Staff, Post-Training", "GPU Kernel Engineer",
    "ML Compiler Engineer", "Machine Learning Engineer", "Applied Scientist, LLM", "New Grad Software Engineer",
    "Software Engineering Intern (Summer 2027)", "Senior Backend Engineer", "Data Engineer", "Frontend Engineer",
    "Engineering Manager, AI Platform", "Distributed Systems Engineer", "Site Reliability Engineer",
    "Research Scientist, Interpretability", "AI Engineer, Agents", "Performance Engineer, GPU",
    "Account Executive", "Product Designer", "Recruiter, Technical", "Senior Data Scientist",
]
DESCRIPTIONS = [
    "Optimize our inference stack built on vLLM, SGLang and TensorRT-LLM; KV cache and speculative decoding.",
    "Run large GPU clusters with Kubernetes, Slurm and Ray; NCCL and InfiniBand experience a plus.",
    "Write CUDA and Triton kernels; MLIR and C++ experience.", "Train models with PyTorch, FSDP and Megatron.",
    "Build product features in TypeScript and Python.", "Build data pipelines with Spark and Python.", "",
]
PLACES = ["San Francisco, CA", "New York, NY", "Seattle, WA", "London, UK", "Remote - US", "Toronto, ON",
          "Bengaluru, India", "Paris, France", "Berlin, Germany", "Zürich, Switzerland", "Singapore", "Austin, TX"]
SALARIES = [None, None, "$180K – $250K USD", "$220K – $320K USD", "$300K – $450K USD", "€90K – €140K EUR"]


def _jobs_for(c: dict, rng: random.Random, count: int) -> list[dict]:
    out = []
    for i in range(count):
        title = rng.choice(TITLES)
        desc = rng.choice(DESCRIPTIONS)
        locs = rng.sample(PLACES, rng.choice([1, 1, 2]))
        cc, remote = parse(locs)
        j = {
            "id": f"{c['ats']}:{c['slug']}:{i}", "ats": c["ats"], "board": c["slug"], "company": c["name"],
            "title": title, "url": f"https://example.com/{c['slug']}/{i}", "locations": locs, "countries": cc,
            "remote": remote, "workplace": "remote" if remote else None, "department": None,
            "employment_type": None, "posted_at": None, "updated_at": None, "salary": rng.choice(SALARIES),
        }
        j.update(classify.classify(title, desc, c.get("tags")))
        out.append(j)
    return out


def run(out: Path) -> Path:
    rng = random.Random(7)
    now = now_utc()
    live = [c for c in companies() if c.get("ats")]
    tmp = Path(tempfile.mkdtemp())
    t0 = now - timedelta(days=2)
    first = {state.board_key(c["ats"], c["slug"]): {"status": "ok", "jobs": _jobs_for(c, rng, rng.randint(3, 25))}
             for c in live}
    active = set(first)
    jobs, boards, _ = state.merge({}, {}, first, t0, active, 30)
    # Spread the first crawl's posting dates over the past weeks.
    for j in jobs.values():
        j["posted_at"] = iso(t0 - timedelta(hours=rng.randint(1, 900)))
    # Later rounds add new jobs at different times, so the board shows real arrivals.
    for step in range(12):
        t = now - timedelta(minutes=30 * (12 - step) + rng.randint(0, 20))
        results = {}
        for key, res in first.items():
            extra = _jobs_for(next(c for c in live if state.board_key(c["ats"], c["slug"]) == key), rng, 1) \
                if rng.random() < 0.08 else []
            for e in extra:
                e["id"] = f"{e['id']}-n{step}"
            res["jobs"] = res["jobs"] + extra
            results[key] = {"status": "ok", "jobs": [dict(x) for x in res["jobs"]]}
        jobs, boards, _ = state.merge(jobs, boards, results, t, active, 30)
    state.save(tmp, jobs, boards)

    lca = {}
    for c in companies():
        if rng.random() < 0.55:
            from .sponsor import normalize
            lca[normalize(c["name"])] = {"n": c["name"] + " (sample)", "fy": {"2026": rng.randint(1, 900), "2025": rng.randint(0, 900)},
                                         "w": rng.randint(120, 260) * 1000, "t": []}
    lca_path = tmp / "employers.json.gz"
    with gzip.open(lca_path, "wt") as f:
        json.dump(lca, f)

    build(tmp, out, update_readme=False, now=now, lca_path=lca_path, demo=True)
    return out / "site"
