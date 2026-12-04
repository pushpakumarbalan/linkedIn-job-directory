from pipeline import discover
from pipeline.http import FetchError


def test_candidates():
    assert discover.candidates({"name": "Cerebras Systems"}) == ["cerebrassystems", "cerebras-systems", "cerebras"]
    c = discover.candidates({"name": "Mistral AI", "linkedin": "https://www.linkedin.com/company/mistralai/jobs/"})
    assert c == ["mistralai", "mistral-ai", "mistral"]


def test_names_match():
    assert discover.names_match("Scale AI", "Scale AI, Inc.")
    assert discover.names_match("Cerebras Systems", "Cerebras")
    assert not discover.names_match("Box", "Box Elder County")


def test_probe_needs_evidence(monkeypatch):
    class FakeAts:
        DISCOVERABLE = True

        def __init__(self, result):
            self.result = result

        def probe(self, slug):
            if slug not in self.result:
                raise FetchError("404", 404)
            return self.result[slug]

    adapters = {
        "greenhouse": FakeAts({"acme": (40, "Some Other Company", [])}),
        "ashby": FakeAts({"acme": (12, None, ["Acme builds rockets.", "Join Acme!", "We are hiring"])}),
        "lever": FakeAts({"acme": (90, None, ["Unrelated text"] * 5)}),
        "workable": FakeAts({}), "smartrecruiters": FakeAts({}), "recruitee": FakeAts({}),
    }
    monkeypatch.setattr(discover.ats, "get", lambda name: adapters[name])
    r = discover.probe_company({"name": "Acme"})
    assert r["best"]["ats"] == "ashby" and r["best"]["jobs"] == 12
    assert {h["ats"] for h in r["unverified"]} == {"greenhouse", "lever"}


def test_mention_ratio_needs_a_proper_noun():
    assert discover.mention_ratio("Bright", ["a bright future", "Bright is hiring"]) == 0.5
    assert discover.mention_ratio("d-Matrix", ["At d-Matrix we", "d Matrix builds", "other"]) == 2 / 3
    assert discover.mention_ratio("trivago", ["Join trivago"]) == 1.0
    assert discover.mention_ratio("Cohere Health", ["Cohere builds LLMs"]) == 0.0


def test_rejected_boards_are_not_proposed_again(monkeypatch, tmp_path):
    import json
    checked = tmp_path / "discovery.json"
    checked.write_text(json.dumps({"Acme": {"rejected": ["ashby:acme"]}}))
    monkeypatch.setattr(discover, "CHECKED_FILE", checked)
    monkeypatch.setattr(discover, "companies", lambda: [{"name": "Acme"}])
    monkeypatch.setattr(discover, "probe_company", lambda c: {
        "best": {"ats": "ashby", "slug": "acme", "jobs": 3, "board_name": None, "evidence": "named"},
        "unverified": []})
    result = discover.run(dry_run=True)
    assert result["found"] == {}
    assert "rejected in an earlier review" in result["unverified"]["Acme"][0]["evidence"]
