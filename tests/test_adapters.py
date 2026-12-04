from pipeline.ats import ashby, greenhouse, lever, recruitee, smartrecruiters, workable, workday


def test_greenhouse(patch_http, load_fixture):
    patch_http(greenhouse, load_fixture("greenhouse"))
    jobs = greenhouse.fetch("acme")
    assert len(jobs) == 3
    j = jobs[0]
    assert j["id"] == "greenhouse:acme:4001"
    assert j["title"] == "Software Engineer, Inference"
    assert j["url"] == "https://job-boards.greenhouse.io/acme/jobs/4001"
    assert j["countries"] == ["US"]
    assert j["salary"] == "$300K – $405K USD"
    assert "vLLM" in j["description"] and "<" not in j["description"]
    assert j["posted_at"] == "2026-11-28T14:00:00Z"
    assert jobs[2]["remote"] is True


def test_lever(patch_http, load_fixture):
    patch_http(lever, load_fixture("lever"))
    jobs = lever.fetch("mistral")
    assert [j["title"] for j in jobs] == ["ML Compiler Engineer", "Research Intern, LLM Evaluation (Summer 2027)"]
    j = jobs[0]
    assert j["countries"] == ["FR", "GB"]
    assert j["workplace"] == "hybrid"
    assert j["salary"] == "€90K – €140K EUR"
    assert "MLIR" in j["description"] and "CUDA" in j["description"]
    assert j["posted_at"].startswith("2025-11-30")


def test_lever_eu_host(patch_http):
    calls = []
    patch_http(lever, lambda url, **k: calls.append(url) or [])
    lever.fetch("eu:acme")
    assert calls == ["https://api.eu.lever.co/v0/postings/acme?mode=json"]
    assert lever.board_url("eu:acme") == "https://jobs.eu.lever.co/acme"


def test_ashby_skips_unlisted(patch_http, load_fixture):
    patch_http(ashby, load_fixture("ashby"))
    jobs = ashby.fetch("openai")
    assert len(jobs) == 2
    assert jobs[0]["salary"] == "$310K - $460K"
    assert jobs[0]["countries"] == ["US"]
    assert jobs[1]["remote"] is True and jobs[1]["workplace"] == "remote"


def test_workable(patch_http, load_fixture):
    patch_http(workable, load_fixture("workable"))
    [j] = workable.fetch("huggingface")
    assert j["countries"] == ["FR", "US"]
    assert j["remote"] is True
    assert j["url"] == "https://apply.workable.com/j/ABC123"


def test_smartrecruiters(patch_http, load_fixture):
    patch_http(smartrecruiters, load_fixture("smartrecruiters"))
    [j] = smartrecruiters.fetch("Visa")
    assert j["url"] == "https://jobs.smartrecruiters.com/Visa/744000012345"
    assert j["countries"] == ["IN"]


def test_recruitee(patch_http, load_fixture):
    patch_http(recruitee, load_fixture("recruitee"))
    [j] = recruitee.fetch("example")
    assert j["countries"] == ["NL"] and j["workplace"] == "hybrid"


def test_workday_paging(patch_http, load_fixture):
    page = load_fixture("workday")
    bodies = []

    def fake(url, method="GET", body=None, **k):
        bodies.append(body)
        return page if body["offset"] == 0 else {"total": 0, "jobPostings": []}

    patch_http(workday, fake)
    jobs = workday.fetch("nvidia.wd5/NVIDIAExternalCareerSite")
    assert len(jobs) == 2
    assert jobs[0]["url"] == ("https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite"
                              "/job/US-CA-Santa-Clara/Senior-Deep-Learning-Inference-Engineer_JR2001")
    assert jobs[0]["countries"] == ["US"]
    assert jobs[0]["posted_at"] is not None
    assert jobs[1]["locations"] == []  # "2 Locations" is not a place
    assert bodies[0]["offset"] == 0
