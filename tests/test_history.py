import pytest

from cvelio import history


def test_load_and_counts_return_empty_when_db_missing(isolated_env):
    assert history.load() == []
    assert history.list_runs() == []
    assert history.find_by_file(isolated_env / "nope.pdf") is None
    assert history.counts() == {"postings": 0, "runs": 0, "builds": 0}


@pytest.mark.integration
def test_history_record_load_and_match(isolated_env):
    db = history.record({
        "role": "Senior Backend Engineer", "company": "Acme", "seniority": "Senior",
        "must_have": ["Go microservices", "PostgreSQL", "  "], "nice_to_have": ["Terraform"],
        "keywords": ["Go", "PostgreSQL", "Kafka", "   "],
    }, market="LATAM hybrid")
    assert db == history.path() and db.name == "cvelio.db"
    history.record({
        "role": "Backend Developer", "company": "Beta", "seniority": "Mid",
        "must_have": ["Go microservices", "Redis caching"], "nice_to_have": [],
        "keywords": ["Go", "Redis", "Docker"],
    })
    # Blank roles are ignored on load
    history.record({"role": "", "company": "BlankRole"})
    loaded = history.load()
    assert len(loaded) == 2

    matched = history.match("Backend Engineer", loaded)
    assert matched["matched_count"] == 2
    assert matched["matched_roles"] == ["Senior Backend Engineer (Acme)", "Backend Developer (Beta)"]
    assert matched["top_keywords"][0] == ("Go", 2)
    assert matched["top_requirements"][0] == ("Go microservices", 2)
    assert history.match("Scrum Master", loaded)["matched_count"] == 0


def test_match_generic_only_query_tie_breaks_by_recency_and_respects_limit():
    entries = [
        {"role": "Software Engineer", "company": f"Co{i}", "keywords": [f"K{i}"], "must_have": []}
        for i in range(5)
    ] + [
        {"role": "Principal C++ Engineer", "keywords": ["C++", "C#"], "must_have": ["Low latency"]},
        {"role": "Designer", "company": "Studio", "keywords": ["Figma"], "must_have": []},
    ]
    generic = history.match("Senior Software Engineer", entries, limit=3)
    assert generic["matched_count"] == 3
    assert generic["matched_roles"] == [
        "Software Engineer (Co4)", "Software Engineer (Co3)", "Software Engineer (Co2)"
    ]

    cpp = history.match("C++ Developer", entries)
    assert cpp["matched_count"] == 1
    assert cpp["matched_roles"] == ["Principal C++ Engineer"]
    assert cpp["top_keywords"] == [("C++", 1), ("C#", 1)]


def test_match_with_no_overlap_on_generic_only_query():
    entries = [{"role": "Product Manager", "keywords": ["Roadmap"]}]
    assert history.match("Senior Engineer", entries)["matched_count"] == 0


@pytest.mark.integration
def test_record_run_list_filter_and_find_by_file_sha256(isolated_env, tmp_path):
    pdf = tmp_path / "resume.pdf"
    pdf.write_bytes(b"real-pdf-bytes")
    renamed = tmp_path / "uploaded-copy.pdf"
    renamed.write_bytes(b"real-pdf-bytes")

    import hashlib
    digest = hashlib.sha256(b"real-pdf-bytes").hexdigest()
    run_id = history.record_run(
        {
            "company": "Stripe", "company_dir": "stripe", "role": "Applied AI Engineer",
            "source": "posting", "fill": 0.9, "policy": "free", "baseline": 55,
            "recommended_templates": ["engineering"], "bridged_claims": ["FastAPI"],
            "report_text": "summary",
        },
        [
            {
                "sha256": digest, "pdf_path": str(pdf), "published_as": "stripe/engineering/resume.pdf",
                "template": "engineering", "provider": "gemini", "requested_model": "gemini-3.8-flash",
                "pages": 2, "match_score": 92, "grounded_score": 55, "study_gap": 37,
                "reqs_complete": 7, "reqs_partial": 0, "keywords_matched": 18, "examples_matched": 12,
                "bridged_claims": ["FastAPI"], "is_recommended": True,
            },
            {
                "sha256": "other", "pdf_path": str(tmp_path / "corp.pdf"), "published_as": "stripe/corporate/resume.pdf",
                "template": "corporate", "provider": "anthropic", "requested_model": "claude-opus-5-5",
                "pages": 2, "match_score": 84, "grounded_score": 53, "study_gap": 31,
                "reqs_complete": 6, "reqs_partial": 1, "keywords_matched": 16, "examples_matched": 10,
                "bridged_claims": [], "is_recommended": False,
            },
        ],
    )
    assert run_id == 1
    assert history.counts() == {"postings": 0, "runs": 1, "builds": 2}

    by_id = history.list_runs(run_id=1)
    assert len(by_id) == 1 and by_id[0]["builds"][0]["template"] == "engineering"
    assert history.list_runs(company="stripe", role="applied ai")[0]["id"] == 1
    assert history.list_runs(company="nope") == []

    # Finding by renamed copy matches via SHA-256!
    found = history.find_by_file(renamed)
    assert found is not None and found["id"] == 1 and found["matched_build_id"] == 1
    # Missing file falls back to path lookup
    by_missing_path = history.find_by_file(tmp_path / "corp.pdf")
    assert by_missing_path is not None and by_missing_path["matched_build_id"] == 2
    assert history.find_by_file(tmp_path / "unknown.pdf") is None
