import gzip
import json

import pytest

from pipeline.sponsor import Lookup, build, normalize


@pytest.mark.parametrize("raw,norm", [
    ("Scale AI, Inc.", "SCALE AI"),
    ("Amazon.com Services LLC", "AMAZON COM SERVICES"),
    ("ANTHROPIC, PBC", "ANTHROPIC"),
    ("The Boeing Company", "BOEING"),
    ("Meta Platforms, Inc.", "META PLATFORMS"),
    ("Google L.L.C.", "GOOGLE"),
    ("Ernst & Young U.S. LLP", "ERNST AND YOUNG"),
])
def test_normalize(raw, norm):
    assert normalize(raw) == norm


EMPLOYERS = {
    "AMAZON COM SERVICES": {"n": "Amazon.com Services LLC", "fy": {"2026": 900, "2025": 1000}, "w": 180000, "t": ["Software Development Engineer"]},
    "AMAZON WEB SERVICES": {"n": "Amazon Web Services, Inc.", "fy": {"2026": 300}, "w": 190000, "t": ["Solutions Architect"]},
    "ANTHROPIC": {"n": "Anthropic, PBC", "fy": {"2026": 40}, "w": 320000, "t": ["Member Of Technical Staff"]},
    "BOX": {"n": "Box, Inc.", "fy": {"2025": 20}, "w": 170000, "t": []},
    "BOX ELDER COUNTY SCHOOL DISTRICT": {"n": "Box Elder County School District", "fy": {"2025": 5}, "w": 50000, "t": []},
    "META PLATFORMS": {"n": "Meta Platforms, Inc.", "fy": {"2026": 2000}, "w": 210000, "t": []},
    "AMAZON ADVERTISING": {"n": "Amazon Advertising LLC", "fy": {"2026": 10}, "w": 1, "t": []},
    "COHERE US": {"n": "Cohere US, Inc.", "fy": {"2026": 37}, "w": 1, "t": []},
    "COHERE HEALTH": {"n": "Cohere Health, Inc.", "fy": {"2026": 20}, "w": 1, "t": []},
}


def test_lookup_exact_prefix_and_aliases():
    lk = Lookup(EMPLOYERS, [2026, 2025, 2024])
    amazon = lk.find({"name": "Amazon"})
    assert amazon["total"] == 2200 and len(amazon["entities"]) == 2
    assert lk.find({"name": "Anthropic"})["by_fy"] == {"2026": 40}
    # Short names don't prefix-match unrelated employers.
    assert lk.find({"name": "Box"})["total"] == 20
    # "Platforms" is a corporate word, so "Meta" finds "Meta Platforms" on its own.
    assert lk.find({"name": "Meta"})["total"] == 2000
    assert lk.find({"name": "Meta", "aliases": ["Meta Platforms"]})["total"] == 2000
    assert lk.find({"name": "Unknown Startup"}) is None


def test_lookup_overrides():
    lk = Lookup(EMPLOYERS, [2026, 2025])
    assert lk.find({"name": "Amazon", "lca_entities": ["Amazon Web Services, Inc."]})["total"] == 300
    assert lk.find({"name": "Amazon", "lca": False}) is None


def test_build_from_xlsx(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["CASE_NUMBER", "CASE_STATUS", "VISA_CLASS", "JOB_TITLE", "EMPLOYER_NAME",
               "WAGE_RATE_OF_PAY_FROM", "WAGE_UNIT_OF_PAY"])
    ws.append(["I-1", "Certified", "H-1B", "ML Engineer", "Scale AI, Inc.", 200000, "Year"])
    ws.append(["I-2", "Certified - Withdrawn", "H-1B", "ML Engineer", "SCALE AI INC", 100, "Hour"])
    ws.append(["I-3", "Denied", "H-1B", "ML Engineer", "Scale AI, Inc.", 1, "Year"])
    ws.append(["I-4", "Certified", "E-3", "Analyst", "Scale AI, Inc.", 1, "Year"])
    ws.append(["I-1", "Certified", "H-1B", "ML Engineer", "Scale AI, Inc.", 200000, "Year"])  # duplicate case
    path = tmp_path / "LCA_Disclosure_Data_FY2026_Q4.xlsx"
    wb.save(path)
    out = tmp_path / "employers.json.gz"
    result = build({2026: [path]}, out)
    assert result == {"employers": 1, "cases": 2}
    with gzip.open(out, "rt") as f:
        data = json.load(f)
    assert data["SCALE AI"]["fy"] == {"2026": 2}
    assert data["SCALE AI"]["w"] == 204000  # median of 200,000 and 100*2080


def test_find_links_reads_dol_page(monkeypatch):
    from pipeline import lca_cli

    page = ('<a href="/media/LCA_Disclosure_Data_FY2026_Q4.xlsx">FY26 Q4</a>'
            '<a href="https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Disclosure_Data_FY2025_Q1.xlsx">x</a>')

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return page.encode()

    monkeypatch.setattr(lca_cli, "_get", lambda url, timeout=600: Resp())
    links = lca_cli.find_links()
    assert links[(2026, 4)] == "https://www.dol.gov/media/LCA_Disclosure_Data_FY2026_Q4.xlsx"
    assert links[(2025, 1)].endswith("/pdfs/LCA_Disclosure_Data_FY2025_Q1.xlsx")


def test_prefix_match_needs_corporate_words():
    lk = Lookup(EMPLOYERS, [2026, 2025])
    # "AMAZON ADVERTISING" isn't counted: "ADVERTISING" isn't a corporate word.
    assert lk.find({"name": "Amazon"})["total"] == 2200
    cohere = lk.find({"name": "Cohere"})
    assert cohere["total"] == 37 and cohere["entities"] == ["Cohere US, Inc."]
    assert lk.find({"name": "Cohere Health"})["total"] == 20


def test_build_is_reproducible(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.active.append(["CASE_NUMBER", "CASE_STATUS", "VISA_CLASS", "EMPLOYER_NAME"])
    wb.active.append(["I-1", "Certified", "H-1B", "Acme, Inc."])
    x = tmp_path / "LCA_Disclosure_Data_FY2026_Q1.xlsx"
    wb.save(x)
    a, b = tmp_path / "a.json.gz", tmp_path / "b.json.gz"
    build({2026: [x]}, a)
    build({2026: [x]}, b)
    assert a.read_bytes() == b.read_bytes()
