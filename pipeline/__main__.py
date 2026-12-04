"""Command line: python -m pipeline <command>

  update     fetch all boards and update the state           (GitHub Actions, every 30 min)
  build      build the site, feeds, dataset and README table
  discover   find ATS boards for companies without one       (weekly, opens a PR)
  lca        rebuild H-1B sponsorship data from DOL files    (quarterly)
  validate   check data files (CI)
  smoke      fetch a few real boards per ATS (adapter health check)
  probe      check one board, e.g. probe greenhouse anthropic
  report     data-quality report for the current state
  metrics    save a project metrics snapshot                 (weekly)
  demo       build the site from bundled sample data (no network needed)
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

DEFAULT_STATE = Path(".data/state")
DEFAULT_OUT = Path("dist")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m pipeline", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    u = sub.add_parser("update")
    u.add_argument("--state", type=Path, default=DEFAULT_STATE)
    u.add_argument("--only", nargs="*", help="company names or board keys (ats:slug) to fetch")

    b = sub.add_parser("build")
    b.add_argument("--state", type=Path, default=DEFAULT_STATE)
    b.add_argument("--out", type=Path, default=DEFAULT_OUT)
    b.add_argument("--readme", action="store_true", help="also rewrite the README jobs section")

    d = sub.add_parser("discover")
    d.add_argument("--limit", type=int)
    d.add_argument("--force", action="store_true", help="re-probe companies checked recently")
    d.add_argument("--report", type=Path, help="write a markdown report here")
    d.add_argument("--json", type=Path, help="write the raw results as JSON here")
    d.add_argument("--dry-run", action="store_true", help="only report; don't change any files")
    d.add_argument("--names", nargs="*", help="only these companies (also re-checks ones that have a board)")

    l = sub.add_parser("lca")
    l.add_argument("files", nargs="*", type=Path,
                   help="DOL LCA disclosure .xlsx files named like LCA_Disclosure_Data_FY2026_Q4.xlsx")
    l.add_argument("--download", action="store_true", help="download the files from dol.gov first")
    l.add_argument("--dir", type=Path, default=Path(".data/lca"))

    sub.add_parser("validate")
    s = sub.add_parser("smoke")
    s.add_argument("--per-ats", type=int, default=2)
    s.add_argument("--strict", action="store_true", help="exit 1 if any adapter fails everywhere")
    sub.add_parser("metrics")
    pr = sub.add_parser("probe")
    pr.add_argument("ats")
    pr.add_argument("slug")
    rp = sub.add_parser("report")
    rp.add_argument("--state", type=Path, default=DEFAULT_STATE)

    dm = sub.add_parser("demo")
    dm.add_argument("--out", type=Path, default=DEFAULT_OUT)

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.cmd == "update":
        from .update import run
        summary = run(args.state, only=args.only)
        print(json.dumps({**summary, "new": len(summary["new"])}))
        _github_output(new_jobs=len(summary["new"]), open_jobs=summary["open"])
    elif args.cmd == "build":
        from .build import build
        stats = build(args.state, args.out, update_readme=args.readme)
        print(json.dumps({k: stats[k] for k in ("open_jobs", "ai_jobs", "new_24h", "companies_live")}))
    elif args.cmd == "discover":
        from .discover import report, run
        result = run(limit=args.limit, force=args.force, names=args.names, dry_run=args.dry_run,
                     include_mapped=bool(args.names))
        text = report(result)
        print(text)
        if args.report:
            args.report.write_text(text + "\n")
        if args.json:
            args.json.write_text(json.dumps(result, indent=1) + "\n")
        _github_output(found=len(result["found"]))
    elif args.cmd == "lca":
        from .lca_cli import run as lca_run
        print(json.dumps(lca_run(args.files, args.download, args.dir)))
    elif args.cmd == "validate":
        from .checks import validate
        errors = validate()
        for e in errors:
            print(f"::error::{e}")
        print(f"{len(errors)} problem(s) found" if errors else "data files OK")
        return 1 if errors else 0
    elif args.cmd == "smoke":
        from .checks import smoke
        result = smoke(args.per_ats)
        dead = []
        for name, rows in result.items():
            for board, msg in rows:
                print(f"{name:16} {board:40} {msg}")
            if rows and all(m.startswith("FAIL") for _, m in rows):
                dead.append(name)
        if dead:
            print(f"::warning::adapters failing on every sampled board: {', '.join(dead)}")
        return 1 if (dead and args.strict) else 0
    elif args.cmd == "probe":
        from . import ats
        try:
            count, name, texts = ats.get(args.ats).probe(args.slug)
            print(json.dumps({"jobs": count, "board_name": name, "sample": (texts or [""])[0][:200]}))
        except Exception as e:
            print(f"{type(e).__name__}: {e}")
            return 1
    elif args.cmd == "report":
        from .qa import report as qa_report
        print(qa_report(args.state))
    elif args.cmd == "metrics":
        from .metrics import snapshot
        print(snapshot())
    elif args.cmd == "demo":
        from .demo import run as demo_run
        print(demo_run(args.out))
    return 0


def _github_output(**values) -> None:
    import os
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            for k, v in values.items():
                f.write(f"{k}={v}\n")


if __name__ == "__main__":
    sys.exit(main())
