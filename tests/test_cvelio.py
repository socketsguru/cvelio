import hashlib
import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

import pytest
import yaml

from cvelio import cli, config, enrich, history, profile, render, report
from cvelio.cli import cmd_show, parser, slug
from cvelio.llm import PROVIDERS, LLMError, pick_model
from cvelio.tailor import format_synthesized_job, gap_policy, normalize, shorten, synthesize_job, tailor
from cvelio.templates import TEMPLATES

SAMPLE_PROFILE = """\
# Sample profile for tests
name: Ana Torres
headline: Senior Software Engineer
experience:
  - company: Rutalia
    title: Tech Lead
    start: Mar 2022
    end: Present
    highlights:
      - Built Go services and REST APIs.
"""

RAW = {
    "analysis": {"role": "Backend Engineer", "company": "Acme", "keywords": ["Go", "REST", "Kafka", "CI/CD"]},
    "resume": {
        "name": "Ana Torres",
        "headline": "Senior Engineer, R&D",
        "contact": ["Guadalajara, Mexico", "ana_t@example.com", "github.com/ana", "+52 55 5555 0101"],
        "sections": [
            {"heading": "Summary", "paragraphs": ["Built 100% of the Go & REST services for $5."]},
            {"heading": "Experience", "entries": [
                {"title": "Tech Lead", "subtitle": "Rutalia", "dates": "2022 – Present",
                 "bullets": ["Shipped x_y with CI/CD.", "", None]},
                {"title": "", "bullets": []},
            ]},
            {"heading": "Skills", "skills": [{"label": "Languages", "items": ["Go", "Rust"]}, {"label": "Empty", "items": []}]},
            {"heading": "Nothing here"},
        ],
    },
    "coverage": [{"requirement": "Go", "status": "strong", "evidence": "x"}, {"requirement": "Kafka", "status": "weird"}],
}
PROFILE = "Built Go services and REST APIs. Set up CI/CD pipelines."


@pytest.mark.integration
def test_build_versions_existing_filename_with_new_posting_title(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    for name in ("ROLE", "MARKET", "COMPANY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(profile, "load", lambda path: (yaml.safe_load(SAMPLE_PROFILE), PROFILE))
    monkeypatch.setattr(cli, "plan", lambda args: [(TEMPLATES["corporate"], PROVIDERS["anthropic"], "test")])
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt: "Full posting")

    def tailor_posting(profile_text, job, *args, **kwargs):
        assert job == "Full posting"
        return normalize({**RAW, "analysis": {**RAW["analysis"], "role": "Cloud Developer"}})

    def build_pdf(resume, template, target, *args):
        target.write_bytes(b"new PDF")
        return render.Built(1, "", True, 1)

    monkeypatch.setattr(cli, "tailor", tailor_posting)
    monkeypatch.setattr(render, "build_pdf", build_pdf)
    args = parser().parse_args(["build", "--company", "Acme", "--out", str(tmp_path / "out"),
                                "--file-role", "Backend Engineer"])

    target = tmp_path / "out/acme/corporate/ana-torres-backend-engineer.pdf"
    args.run(args)
    assert list(target.parent.iterdir()) == [target]
    target.write_bytes(b"original PDF")
    old_day = datetime(2025, 12, 1, 12).timestamp()
    os.utime(target, (old_day, old_day))

    args.run(args)
    args.run(args)

    today = date.today().isoformat()
    assert {pdf.relative_to(target.parent).as_posix(): pdf.read_bytes()
            for pdf in target.parent.rglob("*.pdf")} == {
        f"2025-12-01/{target.name}": b"original PDF",
        f"{today}/{target.name}": b"new PDF",
        f"{today}-2/{target.name}": b"new PDF",
    }
    assert history.load()[-1]["role"] == "Cloud Developer"
    manifest = tmp_path / "out/.cvelio-builds.jsonl"
    first, second, third = [json.loads(line) for line in manifest.read_text().splitlines()]
    assert first["published_as"].endswith(target.name)
    assert second["published_as"].endswith(f"/{today}/{target.name}")
    assert third["published_as"].endswith(f"/{today}-2/{target.name}")
    assert third["sha256"] == hashlib.sha256(b"new PDF").hexdigest()
    assert (third["provider"], third["requested_model"], third["source"]) == ("anthropic", "test", "posting")
    assert third["fill"] == 0.8


@pytest.mark.integration
def test_build_compares_final_pdfs_with_one_rubric(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    for name in ("ROLE", "MARKET", "COMPANY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(profile, "load", lambda path: (
        yaml.safe_load(SAMPLE_PROFILE), "Used EC2, S3, Python and Docker."
    ))
    monkeypatch.setattr(cli, "plan", lambda args: [
        (template, PROVIDERS["anthropic"], "test") for template in TEMPLATES.values()
    ])
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt:
                        "Required EC2 and S3. Python or Java. Docker and Kafka are a plus.")
    analysis = {
        **RAW["analysis"],
        "must_have": ["AWS infrastructure", "Backend language", "Experience"],
        "requirement_signals": [
            {"requirement": "AWS infrastructure", "groups": [["EC2"], ["S3"]]},
            {"requirement": "Backend language", "groups": [["Python", "Java"]]},
            {"requirement": "Experience", "groups": [["MongoDB"]]},
        ],
    }
    responses = {
        "corporate": ["EC2", "S3", "Python", "MongoDB"],
        "engineering": ["s3", "Java", "Docker", "Kafka"],
        "academic": ["Unrelated"],
    }

    def tailor_posting(profile_text, job, template, *args, **kwargs):
        resume = RAW["resume"]
        if template.name == "corporate":
            resume = {**resume, "sections": [*resume["sections"],
                      {"heading": "Projects", "paragraphs": ["Deployed EC2 and S3 with Python."]}]}
        return normalize({**RAW, "resume": resume, "analysis": {**analysis, "keywords": responses[template.name]}})

    def build_pdf(resume, template, target, *args):
        if template.name == "academic":
            raise RuntimeError("compile failed")
        target.write_bytes(b"PDF")
        text = "EC2 S3 Python Docker" if template.name == "corporate" else "S3 Java Docker Kafka"
        return render.Built(1, "", True, 4, text)

    monkeypatch.setattr(cli, "tailor", tailor_posting)
    monkeypatch.setattr(render, "build_pdf", build_pdf)
    args = parser().parse_args(["build", "--company", "Acme", "--out", str(tmp_path / "out")])
    args.run(args)

    captured = capsys.readouterr()
    assert len(captured.out.splitlines()) == 2
    summary = captured.err.split("CV comparison", 1)[1]
    assert "Backend Engineer at Acme" in summary
    assert "Profile evidence · 2/2 tracked requirements complete" in summary
    assert "Recommended · corporate · 88/100 · Shows AWS infrastructure, Backend language" in summary
    assert "Lowest match · engineering · 24/100 · Incomplete: AWS infrastructure, Backend language" in summary
    assert "3/6 backed terms in examples (EC2, S3, Python)" in summary
    assert "4/6 (67%)" in summary and "2/6 (33%)" in summary
    assert "academic" not in summary and "MongoDB" not in summary
    assert "ATS-pass and interview probabilities are unavailable" in summary


def test_comparison_handles_ties_and_missing_posting_terms(tmp_path):
    result = normalize(RAW)
    entries = [
        report.ComparisonResume(name, tmp_path / name / "resume.pdf", "Go", result)
        for name in ("corporate", "engineering")
    ]
    summary = report.comparison(entries, "Go developer", PROFILE, "Developer", synthetic=True)
    assert "(role brief)" in summary
    assert "Tie on the measured criteria." in summary
    assert "Recommended" not in summary
    assert "No comparable keywords or requirements" in report.comparison(entries, "Developer", PROFILE, "Developer")


@pytest.mark.integration
def test_publish_pdf_restores_original_if_publication_fails(tmp_path):
    target = tmp_path / "resume.pdf"
    target.write_bytes(b"original PDF")
    with pytest.raises(FileNotFoundError):
        render.publish_pdf(tmp_path / "missing.pdf", target)
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"original PDF"


@pytest.mark.integration
def test_concurrent_publications_preserve_every_pdf(tmp_path):
    target = tmp_path / "resume.pdf"
    staged = [tmp_path / f"staged-{i}.pdf" for i in range(3)]
    for pdf in staged:
        pdf.write_text(pdf.stem, encoding="utf-8")

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda pdf: render.publish_pdf(pdf, target), staged))

    assert {pdf.read_text(encoding="utf-8") for pdf in tmp_path.rglob("resume.pdf")} == {
        pdf.stem for pdf in staged
    }
    assert not target.exists()


@pytest.mark.integration
def test_publish_migrates_matching_dated_filenames(tmp_path):
    target = tmp_path / "resume.pdf"
    today = date.today().isoformat()
    (tmp_path / f"resume--{today}.pdf").write_bytes(b"first")
    (tmp_path / f"resume--{today}-2.pdf").write_bytes(b"second")
    unrelated = tmp_path / f"another-role--{today}.pdf"
    unrelated.write_bytes(b"other role")
    staged = tmp_path / "staged.pdf"
    staged.write_bytes(b"third")

    assert render.publish_pdf(staged, target) == tmp_path / f"{today}-3" / target.name
    assert set(tmp_path.rglob("*.pdf")) == {
        unrelated,
        *(tmp_path / folder / target.name for folder in (today, f"{today}-2", f"{today}-3")),
    }
    assert (tmp_path / today / target.name).read_bytes() == b"first"
    assert (tmp_path / f"{today}-2" / target.name).read_bytes() == b"second"


@pytest.mark.skipif(not shutil.which("tectonic"), reason="Tectonic is not installed")
@pytest.mark.integration
def test_render_and_publish_keeps_original_pdf_bytes(tmp_path):
    target = tmp_path / "resume.pdf"
    staged = tmp_path / "staged.pdf"
    resume = normalize(RAW)["resume"]
    template = TEMPLATES["corporate"]
    render.build_pdf(resume, template, staged)
    original = staged.read_bytes()
    assert original.startswith(b"%PDF")
    assert render.publish_pdf(staged, target) == target

    render.build_pdf({**resume, "headline": "Cloud Integration Engineer"}, template, staged)
    updated = staged.read_bytes()
    assert updated.startswith(b"%PDF") and updated != original
    published = render.publish_pdf(staged, target)
    assert published.read_bytes() == updated
    assert {pdf.read_bytes() for pdf in tmp_path.glob("*/resume.pdf")} == {original, updated}


def test_normalize_drops_empty_parts_and_fixes_statuses():
    result = normalize(RAW)
    sections = result["resume"]["sections"]
    assert [s["heading"] for s in sections] == ["Summary", "Experience", "Skills"]
    assert sections[1]["entries"] == [
        {"title": "Tech Lead", "subtitle": "Rutalia", "dates": "2022 – Present", "bullets": ["Shipped x_y with CI/CD."]}
    ]
    assert [s["label"] for s in sections[2]["skills"]] == ["Languages"]
    assert [c["status"] for c in result["coverage"]] == ["strong", "partial"]


def test_normalize_rejects_an_empty_resume():
    with pytest.raises(LLMError):
        normalize({"resume": {"name": "Ana", "sections": []}})


def test_tex_escapes_everything_latex_could_run():
    assert render.tex("50% of C# & $5 {x} a_b ~ ^ \\input") == (
        r"50\% of C\# \& \$5 \{x\} a\_b \textasciitilde{} \textasciicircum{} \textbackslash{}input"
    )


def test_contains_matches_whole_terms_only():
    assert report.contains("Built APIs in Go.", "go")
    assert not report.contains("Worked at Google.", "Go")
    assert report.contains("Wrote CI/CD pipelines", "CI/CD pipeline")
    assert report.contains("C++ and Node.js", "node.js")
    assert not report.contains("anything", "  ")


def test_check_reports_coverage_and_unverified_terms():
    checks = report.check(normalize(RAW), PROFILE)
    assert checks["covered"] == ["Go", "REST", "CI/CD"]
    assert checks["missing"] == ["Kafka"]
    assert checks["unverified"] == ["Rust"]  # in the resume, never in the profile
    assert checks["keyword_coverage"] == 0.75
    assert "Rust" in report.markdown(normalize(RAW), checks, {"template": "t", "provider": "p", "model": "m", "pages": 1})


def test_keyword_report_flags_terms_matching_declared_additions():
    result = normalize(RAW)
    result["analysis"]["keywords"] += ["RDS"]
    result["resume"]["sections"][-1]["skills"].append({"label": "Familiar with", "items": ["Amazon RDS"]})
    result["added"] = [{"claim": "Amazon RDS", "basis": "Relational database experience"}]
    checks = report.check(result, PROFILE)
    assert "RDS" in checks["covered"]
    assert checks["covered_added"] == ["RDS"]


@pytest.mark.integration
def test_build_sends_redacted_profile_and_renders_local_identity(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    for var in ("ROLE", "COMPANY", "MARKET"):
        monkeypatch.delenv(var, raising=False)
    path = tmp_path / "profile.yaml"
    data = {
        **yaml.safe_load(SAMPLE_PROFILE),
        "contact": {"email": "ana@example.com", "phone": "+52 123 456 7890",
                    "location": "Villa Norte", "links": ["linkedin.com/in/ana-example"]},
        "private_values": ["Internal Project North"],
        "notes": ["Built a service for Internal Project North."],
    }
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "sample.yaml").write_text(
        yaml.safe_dump({"summary": "Ana Torres built Go APIs. "
                        "https://linkedin.com/in/ana-example/; ana-example/repo; "
                        "ANA@example.com; 52(123)456-7890; evidence@example.com"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(cli, "plan", lambda args: [(TEMPLATES["corporate"], PROVIDERS["anthropic"], "test")])
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt: "Go Engineer at Acme")
    requests = []

    def complete_json(system, user, provider, model):
        requests.append(user)
        for value in ("ana torres", "ana@example.com", "ana-example", "villa norte", "123 456 7890",
                      "52(123)456-7890", "internal project north", "evidence@example.com"):
            assert value not in user.lower()
        resume = {**RAW["resume"], "contact": ["invented@example.com"]}
        del resume["name"]
        return {**RAW, "resume": resume} if len(requests) == 1 else resume

    builds = []

    def build_pdf(resume, template, target, *args):
        builds.append(resume)
        assert resume["name"] == "Ana Torres"
        assert resume["contact"] == ["Villa Norte", "ana@example.com", "+52 123 456 7890",
                                     "linkedin.com/in/ana-example"]
        target.write_bytes(b"PDF")
        return render.Built(1, "", len(builds) == 2, 300)

    monkeypatch.setattr("cvelio.tailor.complete_json", complete_json)
    monkeypatch.setattr(render, "build_pdf", build_pdf)
    args = parser().parse_args(["build", "--profile", str(path), "--company", "Acme",
                                "--out", str(tmp_path / "out")])
    args.run(args)
    assert "built go apis" in requests[0].lower()
    assert len(builds) == len(requests) == 2
    assert "invented@example.com" not in requests[1]
    assert (tmp_path / "out/acme/corporate/ana-torres-backend-engineer.pdf").exists()


def test_sample_profile_is_valid(tmp_path):
    path = tmp_path / "profile.yaml"
    path.write_text(SAMPLE_PROFILE, encoding="utf-8")
    data, text = profile.load(path)
    assert data["name"] == "Ana Torres" and "#" not in text.splitlines()[0]
    assert yaml.safe_load(text) == data  # no evidence folder: the profile alone


def test_skeleton_is_valid_yaml():
    data = yaml.safe_load(profile.skeleton())
    assert isinstance(data, dict) and "experience" in data


@pytest.mark.parametrize("content", ["", "name: ''", "name: Ana", "- just\n- a list", "name: [unclosed"])
def test_bad_profiles_are_rejected(tmp_path, content):
    path = tmp_path / "profile.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(profile.ProfileError):
        profile.load(path)


def test_slug():
    assert slug("Lumen Health Señor Frontend Engineer!") == "lumen-health-senor-frontend-engineer"
    assert slug(" ", fallback="job") == "job"


@pytest.mark.parametrize("name", list(TEMPLATES))
def test_document_fills_every_placeholder(name):
    source = render.document(normalize(RAW)["resume"], TEMPLATES[name], "a4")
    assert "%%" not in source and "a4paper" in source
    assert r"\href{mailto:ana\_t@example.com}" in source and r"\mbox{+52 55 5555 0101}" in source


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic not installed")
@pytest.mark.parametrize("name", list(TEMPLATES))
@pytest.mark.integration
def test_templates_compile_and_leave_no_intermediate_files(tmp_path, name):
    built = render.build_pdf(normalize(RAW)["resume"], TEMPLATES[name], tmp_path / "out" / "resume.pdf")
    assert built.pages == 1 and built.fits
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["resume.pdf"]


def test_watermark_only_when_asked():
    resume = normalize(RAW)["resume"]
    assert "draftwatermark" not in render.document(resume, TEMPLATES["corporate"])
    assert "UNVERIFIED CLAIMS" in render.document(resume, TEMPLATES["corporate"], watermark=True)


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic not installed")
@pytest.mark.integration
def test_watermarked_pdf_compiles(tmp_path):
    built = render.build_pdf(normalize(RAW)["resume"], TEMPLATES["engineering"], tmp_path / "w.pdf", watermark=True)
    assert built.pages == 1


def test_gap_policy_levels():
    assert [gap_policy(x) for x in (0, 0.2, 0.5, 0.8, 0.81, 1)] == ["strict", "strict", "adjacent", "adjacent", "free", "free"]
    with pytest.raises(LLMError):
        gap_policy(1.5)


def test_added_claims_reach_the_report():
    result = normalize({**RAW, "added": [{"claim": "Angular", "basis": "uses React and Vue"}, {"claim": ""}]})
    assert result["added"] == [{"claim": "Angular", "basis": "uses React and Vue"}]
    text = report.markdown(result, report.check(result, PROFILE), {"template": "t", "provider": "p", "model": "m", "pages": 1, "policy": "adjacent"})
    assert "Added beyond your profile" in text and "**Angular**: uses React and Vue" in text


def test_secret_prefers_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("CVELIO_SSM_PREFIX", raising=False)
    config.load.cache_clear(), config.secret.cache_clear()
    monkeypatch.setenv("SOME_KEY", " abc ")
    assert config.secret("SOME_KEY", "some") == "abc"
    assert config.secret("ABSENT_KEY", "absent") == ""  # no Parameter Store configured: no AWS call
    config.load.cache_clear(), config.secret.cache_clear()


def test_watermark_fill_defaults_and_reads_config(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config.load.cache_clear()
    assert config.watermark_fill() == 0.8
    config.save({"watermark_fill": 0.3})
    assert config.watermark_fill() == 0.3
    config.save({"watermark_fill": "oops"})
    assert config.watermark_fill() == 0.8  # invalid value falls back to the default
    config.load.cache_clear()


@pytest.mark.integration
def test_evidence_is_read_with_the_profile(tmp_path):
    path = tmp_path / "profile.yaml"
    path.write_text(SAMPLE_PROFILE, encoding="utf-8")
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "github.yaml").write_text("projects:\n- name: tarifa\n  visibility: private\n", encoding="utf-8")
    _, text = profile.load(path)
    assert "evidence_from_github" in text and "visibility: private" in text


def test_merge_evidence_preserves_distinct_and_archived_projects():
    merged = enrich._merge_evidence([
        {"projects": [{"name": "mirna", "archived": False}], "skills": ["Go", "Svelte"]},
        {"projects": [{"name": "mirna-sockets", "archived": True}, {"name": "mirna", "archived": False}], "skills": ["go", "Rust"]},
    ])
    assert [p["name"] for p in merged["projects"]] == ["mirna", "mirna-sockets"]
    assert merged["skills"] == ["Go", "Svelte", "Rust"]


@pytest.mark.integration
def test_show_lists_profile_and_evidence_paths(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    p = tmp_path / "cvelio" / "profile.yaml"
    p.parent.mkdir(parents=True)
    p.write_text(SAMPLE_PROFILE, encoding="utf-8")
    (p.parent / "evidence").mkdir()
    (p.parent / "evidence" / "github.yaml").write_text("skills: [Rust]\n", encoding="utf-8")
    args = parser().parse_args(["show", "--profile", str(p)])
    cmd_show(args)
    out = capsys.readouterr().out
    assert str(p) in out and "github.yaml" in out and "history.jsonl" in out and "less " not in out


@pytest.mark.integration
def test_history_record_load_and_match(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    history.record({
        "role": "Senior Backend Engineer", "company": "Acme", "seniority": "Senior",
        "must_have": ["Go microservices", "PostgreSQL"], "nice_to_have": ["Terraform"],
        "keywords": ["Go", "PostgreSQL", "Kafka"],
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
    assert matched["top_keywords"][0] == ("Go", 2)
    assert matched["top_requirements"][0] == ("Go microservices", 2)
    assert history.match("Scrum Master", loaded)["matched_count"] == 0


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


def test_format_synthesized_job_without_market():
    text = format_synthesized_job({"role": "QA Engineer", "must_have": ["Playwright"], "keywords": ["Playwright"]}, "QA Engineer")
    assert text.startswith("QA Engineer\n") and "- Playwright" in text


def test_default_tailoring_and_shortening_keep_only_demonstrated_skills(monkeypatch):
    resume = {**RAW["resume"], "sections": [*RAW["resume"]["sections"], {
        "heading": "Technical Skills", "skills": [{"label": "Familiaridad con", "items": ["Kafka"]}],
    }]}
    responses = iter([{**RAW, "resume": resume, "added": [{"claim": "Rust", "basis": "Uses Go"}]}, resume])

    def complete_json(system, user, provider, model):
        assert 'Never use "Familiar with"' in system + user
        return next(responses)

    monkeypatch.setattr("cvelio.tailor.complete_json", complete_json)
    provider = PROVIDERS["anthropic"]
    result = tailor(PROFILE, "Backend Engineer", TEMPLATES["corporate"], provider, "test")
    assert result["policy"] == "adjacent"
    for revision in (result, shorten(result, 400, provider, "test")):
        assert revision["resume"]["sections"][-1]["skills"] == [{"label": "Languages", "items": ["Go"]}]
        assert "Kafka" not in report.resume_text(revision["resume"])
        assert revision["added"] == [{"claim": "Rust", "basis": "Uses Go"}]
        checks = report.check(revision, PROFILE)
        assert "## Excluded claims" in report.markdown(
            revision, checks, {"template": "corporate", "provider": "anthropic", "model": "test", "pages": 1}
        )


def test_tailoring_rejects_weak_claims_in_prose(monkeypatch):
    resume = {**RAW["resume"], "headline": "Engineer familiar with Rust"}
    monkeypatch.setattr("cvelio.tailor.complete_json", lambda *args: {**RAW, "resume": resume})
    with pytest.raises(LLMError, match="weak skills wording"):
        tailor(PROFILE, "Backend Engineer", TEMPLATES["corporate"], PROVIDERS["anthropic"], "test")


def test_model_precedence(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config.load.cache_clear()
    for name in ("CVELIO_MODEL", "OPENROUTER_MODEL", "OPENAI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert pick_model(PROVIDERS["openrouter"]) == "~openai/gpt-terra-latest"
    monkeypatch.setenv("CVELIO_MODEL", "global")
    monkeypatch.setenv("OPENROUTER_MODEL", "mine")
    assert pick_model(PROVIDERS["openrouter"]) == "mine"
    assert pick_model(PROVIDERS["anthropic"]) == "global"
    assert pick_model(PROVIDERS["openrouter"], "explicit") == "explicit"
    monkeypatch.delenv("CVELIO_MODEL")
    with pytest.raises(LLMError):
        pick_model(PROVIDERS["openai"])
    config.load.cache_clear()
