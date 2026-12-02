import json

import pytest

from cvelio import history


def test_load_returns_empty_when_missing_and_skips_bad_entries(isolated_env):
    assert history.load() == []

    target = history.path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "\n"
        "not-json\n"
        "[]\n"
        '{"company": "NoRole"}\n'
        '{"role": "", "company": "BlankRole"}\n'
        '{"role": "Backend Engineer", "company": "Acme"}\n',
        encoding="utf-8",
    )
    assert history.load() == [{"role": "Backend Engineer", "company": "Acme"}]


@pytest.mark.integration
def test_history_record_load_and_match(isolated_env):
    history.record({
        "role": "Senior Backend Engineer", "company": "Acme", "seniority": "Senior",
        "must_have": ["Go microservices", "PostgreSQL", "  "], "nice_to_have": ["Terraform"],
        "keywords": ["Go", "PostgreSQL", "Kafka", "   "],
    }, market="LATAM hybrid")
    history.record({
        "role": "Backend Developer", "company": "Beta", "seniority": "Mid",
        "must_have": ["Go microservices", "Redis caching"], "nice_to_have": [],
        "keywords": ["Go", "Redis", "Docker"],
    })
    history.path().write_text(history.path().read_text(encoding="utf-8") + "not-json\n", encoding="utf-8")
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


def test_record_build_appends_timestamped_jsonl(tmp_path):
    target = history.record_build(tmp_path, {"sha256": "abc", "template": "corporate"})
    assert target == tmp_path / ".cvelio-builds.jsonl"
    row = json.loads(target.read_text(encoding="utf-8").strip())
    assert row["sha256"] == "abc" and row["template"] == "corporate" and "generated_at" in row
