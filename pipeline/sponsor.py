"""H-1B sponsorship history from U.S. Department of Labor LCA disclosure data.

Source: OFLC public disclosure files for LCA (H-1B, H-1B1, E-3) programs,
https://www.dol.gov/agencies/eta/foreign-labor/performance

What the badge means: the number of *certified H-1B Labor Condition
Applications* an employer filed in the configured fiscal years. An LCA is a step
before an H-1B petition; it is not a visa approval and not a promise to sponsor
any particular role. The site says so next to every badge.

`build` turns the raw DOL spreadsheets into data/lca/employers.json.gz:
    {normalized employer name: {"n": display name, "fy": {"2026": count, ...},
                                "w": median annual wage, "t": [top job titles]}}
`Lookup` matches company names (and their `aliases`) against that file.
"""

from __future__ import annotations

import gzip
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from .config import DATA

LCA_FILE = DATA / "lca" / "employers.json.gz"

_SUFFIXES = {
    "INC", "INCORPORATED", "LLC", "L L C", "LLP", "LP", "L P", "CORP", "CORPORATION", "CO", "COMPANY", "LTD",
    "LIMITED", "PLC", "PBC", "GMBH", "AG", "SA", "BV", "NV", "PC", "PLLC", "THE", "DBA", "USA", "US", "U S",
}
# An employer entity matches a company by prefix only when every extra word is
# a generic corporate word: "AMAZON WEB SERVICES" and "GOOGLE PUBLIC SECTOR"
# count, "COHERE HEALTH" (a different company) does not.
_ENTITY_WORDS = {
    "US", "USA", "AMERICA", "AMERICAS", "NORTH", "GLOBAL", "INTERNATIONAL", "HOLDINGS", "GROUP", "TECHNOLOGIES",
    "TECHNOLOGY", "TECH", "SYSTEMS", "SOFTWARE", "LABS", "LAB", "SERVICES", "SERVICE", "SOLUTIONS", "COM", "WEB",
    "CLIENT", "PUBLIC", "SECTOR", "DEVELOPMENT", "CENTER", "CENTRE", "OPCO", "OPERATIONS", "OPERATING", "PLATFORMS",
    "PAYMENTS", "CLOUD", "DIGITAL", "ENTERPRISE", "ENTERPRISES", "RESEARCH", "AI", "INFORMATION", "NETWORKS",
    "INDIA", "CANADA", "DATA", "CENTERS",
}


def normalize(name: str) -> str:
    """'Scale AI, Inc.' -> 'SCALE AI'; 'Amazon.com Services LLC' -> 'AMAZON COM SERVICES'."""
    s = (name or "").upper().replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    words = s.split()
    while words and words[-1] in _SUFFIXES:
        words.pop()
    while words and words[0] == "THE":
        words.pop(0)
    # Two-token suffixes such as "L L C" / "U S".
    out = " ".join(words)
    for suf in ("L L C", "U S A", "U S", "L P"):
        if out.endswith(" " + suf):
            out = out[: -len(suf) - 1]
    return out.strip()


class Lookup:
    """Find a company's LCA history, by exact normalized name, alias, or entity prefix."""

    def __init__(self, employers: dict[str, dict], fiscal_years: list[int]):
        self.employers = employers
        self.fys = [str(fy) for fy in fiscal_years]
        self._by_first: dict[str, list[str]] = defaultdict(list)
        for key in employers:
            first = key.split(" ", 1)[0]
            self._by_first[first].append(key)

    @classmethod
    def load(cls, fiscal_years: list[int], path: Path = LCA_FILE) -> "Lookup":
        if not path.exists():
            return cls({}, fiscal_years)
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return cls(json.load(f), fiscal_years)

    def __bool__(self) -> bool:
        return bool(self.employers)

    def find(self, company: dict) -> dict | None:
        if company.get("lca") is False:
            return None
        keys: set[str] = set()
        if company.get("lca_entities"):
            # Exact override when automatic matching picks up the wrong entities.
            keys = {normalize(n) for n in company["lca_entities"]} & self.employers.keys()
            names = []
        else:
            names = [company["name"], *(company.get("aliases") or [])]
        for n in names:
            k = normalize(n)
            if not k:
                continue
            if k in self.employers:
                keys.add(k)
            # Entities that start with the company's full name followed only by
            # corporate words ("AMAZON" -> "AMAZON WEB SERVICES", "UBER" ->
            # "UBER TECHNOLOGIES"), never "BOX ELDER COUNTY SCHOOL DISTRICT".
            for cand in self._by_first.get(k.split(" ", 1)[0], []):
                extra = cand[len(k) + 1:].split() if cand.startswith(k + " ") else None
                if extra and len(extra) <= 3 and all(w in _ENTITY_WORDS for w in extra):
                    keys.add(cand)
        if not keys:
            return None
        per_fy = Counter()
        wages, titles, entities = [], Counter(), []
        for k in sorted(keys):
            e = self.employers[k]
            for fy in self.fys:
                per_fy[fy] += e.get("fy", {}).get(fy, 0)
            if e.get("w"):
                wages.append(e["w"])
            titles.update({t: 1 for t in e.get("t", [])})
            entities.append(e.get("n", k))
        total = sum(per_fy.values())
        if total == 0:
            return None
        return {
            "total": total,
            "by_fy": {fy: per_fy[fy] for fy in self.fys if per_fy[fy]},
            "median_wage": int(statistics.median(wages)) if wages else None,
            "top_titles": [t for t, _ in titles.most_common(3)],
            "entities": entities[:5],
        }


# --------------------------------------------------------------------------
# Building employers.json.gz from DOL spreadsheets (runs in the lca workflow)

_UNIT_TO_YEAR = {"YEAR": 1, "HOUR": 2080, "WEEK": 52, "BI-WEEKLY": 26, "MONTH": 12}


def build(xlsx_paths: dict[int, list[Path]], out: Path = LCA_FILE) -> dict:
    """xlsx_paths: {fiscal_year: [quarterly/annual disclosure .xlsx files]}."""
    from openpyxl import load_workbook  # only needed in the lca workflow

    counts: dict[str, Counter] = defaultdict(Counter)
    names: dict[str, Counter] = defaultdict(Counter)
    wages: dict[str, list[float]] = defaultdict(list)
    titles: dict[str, Counter] = defaultdict(Counter)
    seen_cases: set[str] = set()

    for fy, paths in sorted(xlsx_paths.items(), reverse=True):
        for path in paths:
            wb = load_workbook(path, read_only=True, data_only=True)
            ws = wb.worksheets[0]
            rows = ws.iter_rows(values_only=True)
            header = [str(h or "").strip().upper() for h in next(rows)]
            col = {h: i for i, h in enumerate(header)}
            need = ["CASE_NUMBER", "CASE_STATUS", "VISA_CLASS", "EMPLOYER_NAME"]
            missing = [c for c in need if c not in col]
            if missing:
                raise ValueError(f"{path}: missing columns {missing}")
            for r in rows:
                case = r[col["CASE_NUMBER"]]
                if not case or case in seen_cases:
                    continue  # later quarterly files repeat earlier cases
                status = str(r[col["CASE_STATUS"]] or "").upper()
                if str(r[col["VISA_CLASS"]] or "").upper() != "H-1B" or not status.startswith("CERTIFIED"):
                    continue
                seen_cases.add(case)
                emp_raw = str(r[col["EMPLOYER_NAME"]] or "")
                key = normalize(emp_raw)
                if not key:
                    continue
                counts[key][str(fy)] += 1
                names[key][emp_raw.strip()] += 1
                if "JOB_TITLE" in col and r[col["JOB_TITLE"]]:
                    titles[key][str(r[col["JOB_TITLE"]]).strip().title()] += 1
                wage = _annual_wage(r, col)
                if wage:
                    wages[key].append(wage)
            wb.close()

    employers = {}
    for key, c in counts.items():
        employers[key] = {
            "n": names[key].most_common(1)[0][0],
            "fy": dict(c),
            "w": int(statistics.median(wages[key])) if wages[key] else None,
            "t": [t for t, _ in titles[key].most_common(3)],
        }
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(employers, separators=(",", ":"), sort_keys=True).encode("utf-8")
    with open(out, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as f:
        f.write(payload)  # mtime=0: rebuilding from the same files gives identical bytes
    return {"employers": len(employers), "cases": len(seen_cases)}


def _annual_wage(r, col) -> float | None:
    for field in ("WAGE_RATE_OF_PAY_FROM", "PREVAILING_WAGE"):
        if field not in col:
            continue
        raw = r[col[field]]
        try:
            value = float(str(raw).replace("$", "").replace(",", ""))
        except (TypeError, ValueError):
            continue
        unit_col = "WAGE_UNIT_OF_PAY" if field == "WAGE_RATE_OF_PAY_FROM" else "PW_UNIT_OF_PAY"
        unit = str(r[col[unit_col]] or "YEAR").upper() if unit_col in col else "YEAR"
        mult = _UNIT_TO_YEAR.get(unit, 1)
        annual = value * mult
        if 20_000 <= annual <= 2_000_000:
            return annual
    return None
