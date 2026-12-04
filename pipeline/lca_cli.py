"""Download DOL LCA disclosure files and rebuild data/lca/employers.json.gz."""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from pathlib import Path

from .config import settings
from .sponsor import DOL_URL, build

# dol.gov rejects some non-browser clients, so identify as a regular browser.
_BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def _download(url: str, dest: Path) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_UA})
    try:
        with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        return True
    except urllib.error.HTTPError as e:
        if dest.exists():
            dest.unlink()
        if e.code == 404:
            return False
        raise


def download(folder: Path) -> dict[int, list[Path]]:
    """For each configured fiscal year, fetch the latest quarter published (Q4, else Q3...).

    Each quarterly file is cumulative for its fiscal year, so one file per year is enough.
    """
    folder.mkdir(parents=True, exist_ok=True)
    found: dict[int, list[Path]] = {}
    for fy in settings()["sponsorship"]["fiscal_years"]:
        for q in (4, 3, 2, 1):
            dest = folder / f"LCA_Disclosure_Data_FY{fy}_Q{q}.xlsx"
            if dest.exists() or _download(DOL_URL.format(fy=fy, q=q), dest):
                found[fy] = [dest]
                break
    return found


def run(files: list[Path], do_download: bool, folder: Path) -> dict:
    by_fy: dict[int, list[Path]] = {}
    if do_download:
        by_fy = download(folder)
    for f in files:
        m = re.search(r"FY(\d{4})", f.name)
        if not m:
            raise SystemExit(f"can't tell the fiscal year from {f.name}; expected ...FY2026...xlsx")
        by_fy.setdefault(int(m.group(1)), []).append(f)
    if not by_fy:
        raise SystemExit("no LCA files: pass .xlsx paths or --download")
    result = build(by_fy)
    result["fiscal_years"] = {fy: [p.name for p in ps] for fy, ps in sorted(by_fy.items())}
    return result
