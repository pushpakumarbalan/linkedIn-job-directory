"""Download DOL LCA disclosure files and rebuild data/lca/employers.json.gz.

DOL publishes one file per fiscal-year quarter (each covers only that quarter),
linked from the OFLC performance page. File locations have changed over time
(FY2026 moved from /sites/dolgov/files/ETA/oflc/pdfs/ to /media/), so the links
are read from the page rather than guessed.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .config import settings, user_agent
from .sponsor import build

PAGE = "https://www.dol.gov/agencies/eta/foreign-labor/performance"
FALLBACK_URLS = [
    "https://www.dol.gov/media/LCA_Disclosure_Data_FY{fy}_Q{q}.xlsx",
    "https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Disclosure_Data_FY{fy}_Q{q}.xlsx",
]
_LINK = re.compile(r'href="([^"]*LCA_Disclosure_Data_FY(\d{4})_Q(\d)\.xlsx)"', re.I)


def _get(url: str, timeout: int = 600):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": user_agent()}), timeout=timeout)


def find_links() -> dict[tuple[int, int], str]:
    """{(fiscal_year, quarter): url} from DOL's performance-data page; {} if unreachable."""
    try:
        with _get(PAGE, timeout=60) as r:
            html = r.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"Couldn't read {PAGE} ({e}); trying known file locations.")
        return {}
    return {(int(fy), int(q)): urllib.parse.urljoin(PAGE, href) for href, fy, q in _LINK.findall(html)}


def _download(url: str, dest: Path) -> bool:
    try:
        with _get(url) as r, open(dest, "wb") as f:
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
    """Fetch every published quarter of each configured fiscal year."""
    folder.mkdir(parents=True, exist_ok=True)
    links = find_links()
    found: dict[int, list[Path]] = {}
    for fy in settings()["sponsorship"]["fiscal_years"]:
        for q in (1, 2, 3, 4):
            dest = folder / f"LCA_Disclosure_Data_FY{fy}_Q{q}.xlsx"
            urls = [links[(fy, q)]] if (fy, q) in links else [u.format(fy=fy, q=q) for u in FALLBACK_URLS]
            if dest.exists() or any(_download(u, dest) for u in urls):
                found.setdefault(fy, []).append(dest)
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
