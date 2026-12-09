import pytest

from cvelio import report
from cvelio.llm import PROVIDERS, LLMError
from cvelio.tailor import (
    enforce_skills_wording,
    format_synthesized_job,
    gap_policy,
    normalize,
    shorten,
    synthesize_job,
    tailor,
)
from cvelio.templates import TEMPLATES


def test_gap_policy_levels():
    assert [gap_policy(x) for x in (0, 0.2, 0.5, 0.8, 0.81, 1)] == [
        "strict", "bridge", "bridge", "bridge", "free", "free"
    ]
    for bad in (-0.01, 1.5):
        with pytest.raises(LLMError):
            gap_policy(bad)


def test_normalize_drops_empty_parts_fixes_statuses_and_ignores_booleans(raw_result):
    raw_result["resume"]["sections"][0]["paragraphs"].append(True)
    raw_result["resume"]["sections"][0]["paragraphs"].append(42)
    raw_result["analysis"]["requirement_signals"] = [
        {"requirement": "Go", "groups": [["Go"], [], [None]]},
        {"requirement": "", "groups": [["Ignored"]]},
        "not-a-dict",
    ]
    result = normalize(raw_result)
    sections = result["resume"]["sections"]
    assert [s["heading"] for s in sections] == ["Summary", "Experience", "Skills"]
    assert sections[0]["paragraphs"] == ["Built 100% of the Go & REST services for $5.", "42"]
    assert sections[1]["entries"] == [
        {"title": "Tech Lead", "subtitle": "Rutalia", "dates": "2022 – Present", "bullets": ["Shipped x_y with CI/CD."]}
    ]
    assert [s["label"] for s in sections[2]["skills"]] == ["Languages"]
    assert [c["status"] for c in result["coverage"]] == ["strong", "partial"]
    assert result["analysis"]["requirement_signals"] == [{"requirement": "Go", "groups": [["Go"]]}]


@pytest.mark.parametrize("payload", [
    {"resume": {"name": "Ana", "sections": []}},
    {"resume": {"name": "", "sections": [{"heading": "Summary", "paragraphs": ["Hi"]}]}},
    {"resume": "not-a-dict"},
    {},
])
def test_normalize_rejects_incomplete_resumes(payload):
    with pytest.raises(LLMError, match="incomplete resume"):
        normalize(payload)


def test_normalize_anonymous_strips_identity_and_contact(raw_result):
    result = normalize(raw_result, anonymous=True)
    assert result["resume"]["name"] == "Candidate"
    assert result["resume"]["contact"] == []


def test_synthesize_job_uses_market_year_and_prior_history(monkeypatch):
    captured = {}

    def fake_complete_json(system, user, provider, model):
        captured["user"] = user
        return {
            "role": "Backend Developer",
            "summary": "Build backend APIs for regional commerce.",
            "must_have": ["Go", "PostgreSQL"],
            "nice_to_have": ["Terraform"],
            "keywords": ["Go", "PostgreSQL", "Docker"],
        }

    monkeypatch.setattr("cvelio.tailor.complete_json", fake_complete_json)
    prior = {"matched_count": 2, "top_keywords": [("Go", 2), ("Kafka", 1)], "top_requirements": [("REST APIs", 2)]}
    posting = synthesize_job("Backend Developer", "LATAM hybrid", "English", PROVIDERS["gemini"], "gemini-3.8-flash", prior)
    assert "LATAM hybrid" in captured["user"] and "Go (2x)" in captured["user"]
    assert "Backend Developer (LATAM hybrid)" in posting and "Go, PostgreSQL, Docker" in posting


def test_synthesize_job_without_prior_history_falls_back_to_market_expectations(monkeypatch):
    captured = {}

    def fake_complete_json(system, user, provider, model):
        captured["user"] = user
        return {"role": "", "summary": "General scope."}

    monkeypatch.setattr("cvelio.tailor.complete_json", fake_complete_json)
    posting = synthesize_job("QA Lead", "", "Spanish", PROVIDERS["anthropic"], "test", prior=None)
    assert "Global / Remote" in captured["user"]
    assert "No matching past postings" in captured["user"]
    assert posting == "QA Lead\n\nGeneral scope."


def test_format_synthesized_job_handles_minimal_and_empty_sections():
    text = format_synthesized_job({"role": "QA Engineer", "must_have": ["Playwright"], "keywords": ["Playwright"]}, "QA Engineer")
    assert text.startswith("QA Engineer\n") and "- Playwright" in text
    assert format_synthesized_job({}, "Fallback Role") == "Fallback Role"


def test_default_tailoring_bridges_gaps_and_strict_mode_drops_added(monkeypatch, raw_result, sample_profile_text):
    resume = {**raw_result["resume"], "sections": [*raw_result["resume"]["sections"], {
        "heading": "Technical Skills", "skills": [{"label": "Familiaridad con", "items": ["Kafka"]}],
    }]}
    responses = iter([
        {**raw_result, "resume": resume, "added": [{"claim": "Rust", "basis": "Uses Go"}]},
        resume,
        {**raw_result, "resume": resume, "added": [{"claim": "Rust", "basis": "Uses Go"}]},
    ])

    def complete_json(system, user, provider, model):
        assert 'Never use "Familiar with"' in system + user
        return next(responses)

    monkeypatch.setattr("cvelio.tailor.complete_json", complete_json)
    provider = PROVIDERS["anthropic"]
    # Default FILL=0.8 uses bridge policy: drops weak wording ("Familiaridad con"), keeps bridged "Rust"
    result = tailor(sample_profile_text, "Backend Engineer", TEMPLATES["corporate"], provider, "test",
                    voice="first", gender="feminine", pages=1)
    assert result["policy"] == "bridge"
    for revision in (result, shorten(result, 400, provider, "test")):
        assert revision["resume"]["sections"][-1]["skills"] == [{"label": "Languages", "items": ["Go", "Rust"]}]
        assert "Kafka" not in report.resume_text(revision["resume"])
        assert revision["added"] == [{"claim": "Rust", "basis": "Uses Go"}]
        checks = report.check(revision, sample_profile_text)
        assert "## Added beyond your profile" in report.markdown(
            revision, checks, {"template": "corporate", "provider": "anthropic", "model": "test", "pages": 1}
        )

    # Strict FILL=0 drops declared additions too
    strict_res = tailor(sample_profile_text, "Backend Engineer", TEMPLATES["corporate"], provider, "test", fill=0)
    assert strict_res["policy"] == "strict"
    assert strict_res["resume"]["sections"][-1]["skills"] == [{"label": "Languages", "items": ["Go"]}]
    checks = report.check(strict_res, sample_profile_text)
    assert "## Excluded claims" in report.markdown(
        strict_res, checks, {"template": "corporate", "provider": "anthropic", "model": "test", "pages": 1}
    )


def test_tailoring_rejects_weak_claims_in_prose(monkeypatch, raw_result, sample_profile_text):
    resume = {**raw_result["resume"], "headline": "Engineer familiar with Rust"}
    monkeypatch.setattr("cvelio.tailor.complete_json", lambda *args: {**raw_result, "resume": resume})
    with pytest.raises(LLMError, match="weak skills wording"):
        tailor(sample_profile_text, "Backend Engineer", TEMPLATES["corporate"], PROVIDERS["anthropic"], "test")


def test_enforce_skills_wording_allows_added_under_free_and_rejects_emptied_resume(raw_result):
    free_result = normalize({**raw_result, "added": [{"claim": "Rust", "basis": "Adjacent"}]})
    free_result["policy"] = "free"
    enforce_skills_wording(free_result)
    assert "Rust" in report.resume_text(free_result["resume"])

    # When every remaining skill item is disallowed, section disappears and empty resume raises LLMError
    only_disallowed = normalize({
        "resume": {
            "name": "Ana",
            "sections": [{"heading": "Skills", "skills": [{"label": "Extra", "items": ["Rust"]}]}],
        },
        "added": [{"claim": "Rust", "basis": "Adjacent"}],
    })
    only_disallowed["policy"] = "strict"
    with pytest.raises(LLMError, match="weak skills wording or unsupported claims"):
        enforce_skills_wording(only_disallowed)
