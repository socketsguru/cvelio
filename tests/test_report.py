from cvelio import report
from cvelio.tailor import normalize


def test_contains_matches_whole_terms_only():
    assert report.contains("Built APIs in Go.", "go")
    assert not report.contains("Worked at Google.", "Go")
    assert report.contains("Wrote CI/CD pipelines", "CI/CD pipeline")
    assert report.contains("C++ and Node.js", "node.js")
    assert not report.contains("anything", "  ")


def test_check_reports_coverage_and_unverified_terms(raw_result, sample_profile_text):
    normalized = normalize(raw_result)
    checks = report.check(normalized, sample_profile_text)
    assert checks["covered"] == ["Go", "REST", "CI/CD"]
    assert checks["missing"] == ["Kafka"]
    assert checks["unverified"] == ["Rust"]
    assert checks["keyword_coverage"] == 0.75
    assert "Rust" in report.markdown(normalized, checks, {"template": "t", "provider": "p", "model": "m", "pages": 1})


def test_check_handles_empty_keywords(raw_result, sample_profile_text):
    raw_result["analysis"]["keywords"] = []
    checks = report.check(normalize(raw_result), sample_profile_text)
    assert checks["keyword_coverage"] == 0.0
    assert checks["covered"] == [] and checks["missing"] == []


def test_keyword_report_flags_terms_matching_declared_additions(raw_result, sample_profile_text):
    result = normalize(raw_result)
    result["analysis"]["keywords"] += ["RDS"]
    result["resume"]["sections"][-1]["skills"].append({"label": "Familiar with", "items": ["Amazon RDS"]})
    result["added"] = [{"claim": "Amazon RDS", "basis": "Relational database experience"}]
    checks = report.check(result, sample_profile_text)
    assert "RDS" in checks["covered"]
    assert checks["covered_added"] == ["RDS"]


def test_markdown_renders_free_additions_excluded_claims_and_gaps(raw_result, sample_profile_text):
    raw_result["coverage"].append({"requirement": "Kubernetes", "status": "gap", "evidence": "none\nhere"})
    raw_result["added"] = [{"claim": "Angular", "basis": "uses React and Vue"}, {"claim": ""}]
    result = normalize(raw_result)
    assert result["added"] == [{"claim": "Angular", "basis": "uses React and Vue"}]

    result["policy"] = "free"
    free_md = report.markdown(result, report.check(result, sample_profile_text),
                              {"template": "t", "provider": "p", "model": "m", "pages": 1, "policy": "free"})
    assert "## Added beyond your profile" in free_md
    assert "**Angular**: uses React and Vue" in free_md
    assert "## Gaps" in free_md and "- Kubernetes" in free_md
    assert "| Kubernetes | gap | none here |" in free_md

    result["policy"] = "strict"
    strict_md = report.markdown(result, report.check(result, sample_profile_text),
                                {"template": "t", "provider": "p", "model": "m", "pages": 1, "policy": "strict"})
    assert "## Excluded claims" in strict_md


def test_comparison_handles_empty_ties_and_missing_posting_terms(tmp_path, raw_result, sample_profile_text):
    assert report.comparison([], "Go developer", sample_profile_text, "Developer") == ""

    result = normalize(raw_result)
    entries = [
        report.ComparisonResume(name, tmp_path / name / "resume.pdf", "Go", result)
        for name in ("corporate", "engineering")
    ]
    summary = report.comparison(entries, "Go developer", sample_profile_text, "Developer", synthetic=True)
    assert "(role brief)" in summary
    assert "Tie on the measured criteria." in summary
    assert "Recommended" not in summary
    assert "No comparable keywords or requirements" in report.comparison(entries, "Developer", sample_profile_text, "Developer")


def test_comparison_ignores_untracked_signals_supports_draft_partial_ties_and_requirements_only(tmp_path, raw_result):
    base = normalize({
        **raw_result,
        "analysis": {
            **raw_result["analysis"],
            "keywords": [],
            "must_have": ["Go services"],
            "requirement_signals": [
                {"requirement": "Not in must_have", "groups": [["Go"]]},
                {"requirement": "Go services", "groups": [["Go"]]},
            ],
        },
    })
    entries = [
        report.ComparisonResume("corporate", tmp_path / "corp.pdf", "Go", base),
        report.ComparisonResume("engineering", tmp_path / "eng.pdf", "Go", base),
        report.ComparisonResume("academic", tmp_path / "acad.pdf", "Nothing", base),
    ]
    summary = report.comparison(entries, "We need Go.", "Built Go.", "Backend", draft=True)
    assert "Draft comparison · Backend" in summary
    assert "Recommended draft · corporate, engineering" in summary
    assert "corporate 100/100 100% 1/1 — —" in " ".join(summary.split())
    assert "academic 0/100 0% 0/1 — —" in " ".join(summary.split())
    assert "Go services (academic)" in summary


def test_comparison_keywords_only_excludes_declared_additions_from_backed_terms(tmp_path, raw_result):
    with_addition = normalize({
        **raw_result,
        "analysis": {**raw_result["analysis"], "keywords": ["Go", "REST"], "must_have": [], "requirement_signals": []},
        "added": [{"claim": "REST", "basis": "API experience"}],
    })
    clean = normalize({
        **raw_result,
        "analysis": {**raw_result["analysis"], "keywords": ["Go", "REST"], "must_have": [], "requirement_signals": []},
    })
    entries = [
        report.ComparisonResume("corporate", tmp_path / "corp.pdf", "Go REST", clean),
        report.ComparisonResume("engineering", tmp_path / "eng.pdf", "Go REST", with_addition),
    ]
    summary = report.comparison(entries, "Go and REST", "Go and REST", "Backend")
    assert "Recommended · corporate" in summary
    assert "corporate 100/100 100% — 2/2 2/2" in " ".join(summary.split())
    assert "engineering 50/100 50% — 1/2 1/2" in " ".join(summary.split())


def test_comparison_with_fill_target_scores_bridged_pdf_and_reports_grounded_baseline(tmp_path, raw_result):
    bridged = normalize({
        **raw_result,
        "analysis": {
            **raw_result["analysis"],
            "keywords": ["Go", "Kafka"],
            "must_have": ["Go", "Kafka"],
            "requirement_signals": [
                {"requirement": "Go", "groups": [["Go"]]},
                {"requirement": "Kafka", "groups": [["Kafka"]]},
            ],
        },
        "resume": {
            **raw_result["resume"],
            "sections": [{"heading": "Summary", "paragraphs": ["Built Go and Kafka services."]}],
        },
        "added": [{"claim": "Kafka", "basis": "Messaging with SQS"}],
    })
    strict_only = normalize({
        **raw_result,
        "analysis": bridged["analysis"],
        "resume": {
            **raw_result["resume"],
            "sections": [{"heading": "Summary", "paragraphs": ["Built Go services."]}],
        },
    })
    entries = [
        report.ComparisonResume("engineering", tmp_path / "eng.pdf", "Go Kafka", bridged),
        report.ComparisonResume("corporate", tmp_path / "corp.pdf", "Go", strict_only),
    ]
    summary = report.comparison(entries, "Go and Kafka", "Built Go.", "Backend", fill=0.8)
    assert "Profile baseline 50/100 · 1/2 requirements, 0 partial · Target FILL 80%" in summary
    assert "engineering 100/100 +20% 50/100 +50 pts 2/2 2/2 2/2" in " ".join(summary.split())
    assert "corporate 50/100 -30% 50/100 0 1/2 1/2 1/2" in " ".join(summary.split())
    assert "Recommended · engineering (meets FILL 80% target)" in summary
    assert "How to read these scores" in summary
    assert "Match (100/100): What recruiters & ATS see" in summary
    assert "Baseline (50/100):" in summary
    assert "Grounded (50/100):" in summary
    assert "Study gap (+50 pts):" in summary
    assert "Bridged claims to prep for interviews (recommended)" in summary
    assert "• Kafka" in summary

    # Single-template below 75 reports actionable adjustment guidance
    single = report.comparison([entries[1]], "Go and Kafka", "Built Go.", "Backend", fill=0.8)
    assert "Below FILL 80% target (50/100)" in single
    assert "Below 75 — consider another template, higher FILL, or adding real evidence to profile.yaml." in single
    assert "Study gap (0 pts):" in single

    # Ungrounded posting keywords present in PDF are surfaced even when `added` is empty
    undeclared = normalize({**bridged, "added": []})
    unlisted = report.comparison(
        [report.ComparisonResume("engineering", tmp_path / "eng.pdf", "Go Kafka", undeclared)],
        "Go and Kafka", "Built Go.", "Backend", fill=0.8,
    )
    assert "Bridged claims to prep for interviews (recommended)" in unlisted
    assert "• Kafka" in unlisted
