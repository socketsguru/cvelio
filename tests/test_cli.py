import argparse
import builtins
import hashlib
import io
import json
import os
from datetime import date, datetime

import pytest
import yaml

from cvelio import cli, config, enrich, history, profile, render
from cvelio.cli import cmd_doctor, cmd_enrich, cmd_init, cmd_show, cmd_templates, fill_level, main, parser, slug
from cvelio.llm import PROVIDERS, LLMError
from cvelio.tailor import normalize
from cvelio.templates import TEMPLATES


class _FakeTTY(io.StringIO):
    def isatty(self):
        return True


def test_load_dotenv_parses_formats_and_preserves_existing_env(monkeypatch, tmp_path):
    cli.load_dotenv(tmp_path / "missing.env")

    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment line\n"
        "INVALID_LINE\n"
        "PLAIN=hello\n"
        "export QUOTED=\"with=equals\"\n"
        "SINGLE='abc'\n"
        "EXISTING=from-file\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EXISTING", "from-shell")
    for k in ("PLAIN", "QUOTED", "SINGLE"):
        monkeypatch.delenv(k, raising=False)

    cli.load_dotenv(env_file)
    assert os.environ["PLAIN"] == "hello"
    assert os.environ["QUOTED"] == "with=equals"
    assert os.environ["SINGLE"] == "abc"
    assert os.environ["EXISTING"] == "from-shell"
    for k in ("PLAIN", "QUOTED", "SINGLE"):
        monkeypatch.delenv(k, raising=False)


def test_slug_handles_accents_long_strings_and_non_latin_fallback():
    assert slug("Lumen Health Señor Frontend Engineer!") == "lumen-health-senor-frontend-engineer"
    assert slug(" ", fallback="job") == "job"
    assert slug("🚀 日本語", fallback="fallback") == "fallback"
    long_slug = slug("a" * 59 + " extra words beyond sixty chars")
    assert len(long_slug) <= 60 and not long_slug.endswith("-")


def test_fill_level_validates_bounds_and_nan():
    assert fill_level("0") == 0.0
    assert fill_level("0.8") == 0.8
    assert fill_level("1") == 1.0
    for bad in ("-0.1", "1.1", "nan"):
        with pytest.raises(argparse.ArgumentTypeError):
            fill_level(bad)
    with pytest.raises(ValueError):
        fill_level("abc")


def test_ask_handles_non_tty_defaults_validation_and_skip(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(""))
    assert cli.ask("Voice", "implied", config.VOICES) == "implied"

    monkeypatch.setattr(cli.sys, "stdin", _FakeTTY())
    answers = iter(["", "bad", "skip", "first"])
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(answers))
    assert cli.ask("Voice", "implied", config.VOICES) == "implied"
    # "skip" is rejected when "" is not a valid choice (e.g., VOICES)
    assert cli.ask("Voice", "implied", config.VOICES) == "first"
    assert "Please answer one of:" in capsys.readouterr().err

    # "skip" is accepted when "" is allowed or choices are open
    answers = iter(["skip", "skip"])
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(answers))
    assert cli.ask("Gender", "neutral", config.GENDERS) == ""
    assert cli.ask("SSM prefix", "/team/keys") == ""


def test_ask_tty_reads_stdin_or_dev_tty_or_falls_back(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", _FakeTTY())
    answers = iter(["Stripe", ""])
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(answers))
    assert cli.ask_tty("Company", "general") == "Stripe"
    assert cli.ask_tty("Company", "general") == "general"

    monkeypatch.setattr(cli.sys, "stdin", io.StringIO("piped"))
    real_open = builtins.open

    def fake_open(path, *args, **kwargs):
        if path == "/dev/tty":
            return io.StringIO("Acme\n")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", fake_open)
    assert cli.ask_tty("Company", "general") == "Acme"
    assert "Company:" in capsys.readouterr().err

    def failing_open(path, *args, **kwargs):
        if path == "/dev/tty":
            raise OSError("no tty")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", failing_open)
    assert cli.ask_tty("Company", "general") == "general"


def test_read_pasted_block_reads_pipe_and_tty_until_standalone_eof(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO("  piped posting\n"))
    assert cli.read_pasted_block("Paste") == "piped posting"

    monkeypatch.setattr(cli.sys, "stdin", _FakeTTY("Line 1\nnot EOF here\nEOF\nignored after\n"))
    assert cli.read_pasted_block("Paste now") == "Line 1\nnot EOF here"
    assert "Paste now" in capsys.readouterr().err


def test_plan_covers_single_multi_and_missing_keys(isolated_env, monkeypatch):
    args = parser().parse_args(["build"])
    with pytest.raises(LLMError, match="No API key found"):
        cli.plan(args)

    config.secret.cache_clear()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
    monkeypatch.setenv("GEMINI_API_KEY", "gk")
    multi = cli.plan(args)
    assert [t.name for t, _, _ in multi] == list(TEMPLATES)
    assert {p.name for _, p, _ in multi} == {"anthropic", "gemini"}

    single = cli.plan(parser().parse_args(["build", "--template", "engineering", "--provider", "gemini", "--model", "m1"]))
    assert single == [(TEMPLATES["engineering"], PROVIDERS["gemini"], "m1")]


def test_run_enrich_and_cmd_enrich_handle_sources_partial_and_total_failures(isolated_env, monkeypatch, tmp_path, capsys):
    p = tmp_path / "profile.yaml"
    p.write_text(
        "name: Ana Torres\n"
        "contact:\n"
        "  links:\n"
        "    - www.linkedin.com/in/ana-t\n"
        "experience:\n"
        "  - company: Rutalia\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
    fetched = []

    monkeypatch.setattr(enrich, "github", lambda: fetched.append("github") or "gh-raw")
    monkeypatch.setattr(enrich, "linkedin", lambda url: fetched.append(url) or "li-raw")
    monkeypatch.setattr(enrich, "digest", lambda name, *args: (tmp_path / f"{name}.yaml", {"skills": ["Go"]}))

    args = parser().parse_args(["enrich", "--profile", str(p)])
    cmd_enrich(args)
    assert fetched == ["github", "https://www.linkedin.com/in/ana-t"]
    assert "1 skills" in capsys.readouterr().err

    # Partial failure skips one source and succeeds on the other
    monkeypatch.setattr(enrich, "github", lambda: (_ for _ in ()).throw(LLMError("no gh")))
    cmd_enrich(parser().parse_args(["enrich", "--profile", str(p)]))
    assert "skipped: no gh" in capsys.readouterr().err

    # Total failure exits with message
    monkeypatch.setattr(enrich, "linkedin", lambda url: (_ for _ in ()).throw(LLMError("no apify")))
    with pytest.raises(SystemExit, match="Nothing was gathered"):
        cmd_enrich(parser().parse_args(["enrich", "--profile", str(p)]))

    # --only linkedin without URL raises LLMError
    p_no_li = tmp_path / "no_li.yaml"
    p_no_li.write_text("name: Ana Torres\ncontact: null\nexperience:\n  - company: Rutalia\n", encoding="utf-8")
    with pytest.raises(LLMError, match="No LinkedIn address"):
        cmd_enrich(parser().parse_args(["enrich", "--profile", str(p_no_li), "--only", "linkedin"]))


@pytest.mark.integration
def test_cmd_init_non_interactive_skeleton_keep_existing_and_import_from(isolated_env, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(""))
    target = tmp_path / "profile.yaml"

    cmd_init(parser().parse_args(["init", "--profile", str(target)]))
    assert target.is_file() and config.path().is_file()
    assert config.load()["voice"] == "implied"

    # Without --force, existing profile is preserved
    target.write_text("custom: true\n", encoding="utf-8")
    cmd_init(parser().parse_args(["init", "--profile", str(target)]))
    assert target.read_text(encoding="utf-8") == "custom: true\n"
    assert "Profile kept as it is" in capsys.readouterr().err

    # With --force and FROM sources, imports via profile.import_from
    src = tmp_path / "cv.txt"
    src.write_text("Ana Torres", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
    monkeypatch.setattr(profile, "import_from", lambda paths, provider, model, **identity: "name: Ana Torres\nexperience: [{company: X}]\n")
    cmd_init(parser().parse_args(["init", "--profile", str(target), "--force", str(src)]))
    assert "Ana Torres" in target.read_text(encoding="utf-8")


@pytest.mark.integration
def test_cmd_init_interactive_saves_ssm_imports_pasted_notes_and_enriches(isolated_env, monkeypatch, tmp_path, capsys):
    target = tmp_path / "profile.yaml"
    monkeypatch.setattr(cli.sys, "stdin", _FakeTTY())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
    monkeypatch.setenv("APIFY_TOKEN", "apify-tok")
    monkeypatch.setattr(config, "github_token", lambda: "gh-tok")

    prompts = iter(["first", "feminine", "/team/keys", "us-east-1", "yes", "https://linkedin.com/in/ana"])
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(prompts))
    monkeypatch.setattr(cli, "read_pasted_block", lambda _prompt: "My career notes")
    monkeypatch.setattr(profile, "import_text", lambda text, provider, model, **identity: "name: Ana\nexperience: [{company: X}]\n")

    enriched = []
    monkeypatch.setattr(cli, "_run_enrich", lambda path, provider, model, linkedin_url="": enriched.append(linkedin_url))

    cmd_init(parser().parse_args(["init", "--profile", str(target)]))
    saved = config.load()
    assert saved["voice"] == "first" and saved["gender"] == "feminine"
    assert saved["aws_ssm"] == {"prefix": "/team/keys", "region": "us-east-1"}
    assert enriched == ["https://linkedin.com/in/ana"]

    # Second interactive run: skip gender & SSM, enrich fails gracefully, and tip prints when no tokens exist
    prompts = iter(["implied", "skip", "skip", "yes", ""])
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(prompts))
    monkeypatch.setattr(cli, "_run_enrich", lambda *args, **kwargs: (_ for _ in ()).throw(LLMError("enrich fail")))
    cmd_init(parser().parse_args(["init", "--profile", str(target)]))
    assert "gender" not in config.load() and "aws_ssm" not in config.load()
    assert "enrichment skipped: enrich fail" in capsys.readouterr().err

    # Without gh/apify tokens, prints setup tip
    monkeypatch.delenv("APIFY_TOKEN")
    config.secret.cache_clear()
    monkeypatch.setattr(config, "github_token", lambda: "")
    prompts = iter(["", "skip", "skip"])
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(prompts))
    cmd_init(parser().parse_args(["init", "--profile", str(target)]))
    assert "Tip: sign in with `gh auth login`" in capsys.readouterr().err


@pytest.mark.integration
def test_build_versions_existing_filename_with_new_posting_title(isolated_env, monkeypatch, tmp_path, sample_profile_yaml, sample_profile_text, raw_result):
    monkeypatch.setattr(profile, "load", lambda path: (yaml.safe_load(sample_profile_yaml), sample_profile_text))
    monkeypatch.setattr(cli, "plan", lambda args: [(TEMPLATES["corporate"], PROVIDERS["anthropic"], "test")])
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt: "Full posting")

    def tailor_posting(profile_text, job, *args, **kwargs):
        assert job == "Full posting"
        return normalize({**raw_result, "analysis": {**raw_result["analysis"], "role": "Cloud Developer"}})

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
    runs = history.list_runs(limit=10)
    assert len(runs) == 3
    third, second, first = (r["builds"][0] for r in runs)
    assert first["published_as"].endswith(target.name)
    assert second["published_as"].endswith(f"/{today}/{target.name}")
    assert third["published_as"].endswith(f"/{today}-2/{target.name}")
    assert third["sha256"] == hashlib.sha256(b"new PDF").hexdigest()
    assert (third["provider"], third["requested_model"], third["source"]) == ("anthropic", "test", "posting")
    assert third["fill"] == 0.8


@pytest.mark.integration
def test_build_compares_final_pdfs_with_one_rubric(isolated_env, monkeypatch, tmp_path, capsys, sample_profile_yaml, raw_result):
    monkeypatch.setattr(profile, "load", lambda path: (
        yaml.safe_load(sample_profile_yaml), "evidence_from_github: { facts: [Used EC2 and S3 with Python and Docker.] }"
    ))
    monkeypatch.setattr(cli, "plan", lambda args: [
        (template, PROVIDERS["anthropic"], "test") for template in TEMPLATES.values()
    ])
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt:
                        "Required EC2 and S3. Python or Java. Docker and Kafka are a plus.")
    analysis = {
        **raw_result["analysis"],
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
        resume = raw_result["resume"]
        if template.name == "corporate":
            resume = {**resume, "sections": [*resume["sections"],
                      {"heading": "Projects", "paragraphs": ["Deployed EC2 and S3 with Python."]}]}
        return normalize({**raw_result, "resume": resume, "analysis": {**analysis, "keywords": responses[template.name]}})

    def build_pdf(resume, template, target, *args):
        if template.name == "academic":
            raise RuntimeError("compile failed")
        target.write_bytes(b"PDF")
        text = "EC2 S3 Python Docker" if template.name == "corporate" else "S3 Java Docker Kafka"
        return render.Built(1, "", True, 4, text)

    monkeypatch.setattr(cli, "tailor", tailor_posting)
    monkeypatch.setattr(render, "build_pdf", build_pdf)
    args = parser().parse_args(["build", "--company", "Acme", "--out", str(tmp_path / "out"), "--fill", "0"])
    args.run(args)

    captured = capsys.readouterr()
    assert len(captured.out.splitlines()) == 2
    summary = captured.err.split("CV comparison", 1)[1]
    assert "Backend Engineer at Acme" in summary
    assert "Profile evidence ceiling 90/100 · 2/2 requirements, 0 partial" in summary
    assert "Recommended · corporate" in summary
    assert "corporate 88/100 98% 2/2 4/6 3/6 anthropic/test" in " ".join(summary.split())
    assert "engineering 24/100 27% 0/2 +1 2/6 0/6 anthropic/test" in " ".join(summary.split())
    assert "AWS infrastructure (engineering)" in summary and "Backend language (engineering)" in summary
    assert "academic" not in summary and "MongoDB" not in summary
    assert "Evidence used compares Match with your profile's ceiling." in summary


@pytest.mark.integration
def test_build_sends_redacted_profile_and_renders_local_identity(isolated_env, monkeypatch, tmp_path, sample_profile_yaml, raw_result):
    path = tmp_path / "profile.yaml"
    data = {
        **yaml.safe_load(sample_profile_yaml),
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
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt:
                        "Go Engineer at Acme. Ana-Torres can contact hiring@example.test.")
    requests = []

    def complete_json(system, user, provider, model):
        requests.append(user)
        for value in ("ana torres", "ana@example.com", "ana-example", "villa norte", "123 456 7890",
                      "52(123)456-7890", "internal project north", "evidence@example.com",
                      "ana-torres", "hiring@example.test", "invented@example.com"):
            assert value not in user.lower()
        resume = {**raw_result["resume"], "contact": ["invented@example.com"],
                  "headline": "Engineer, invented@example.com, Internal Project North"}
        del resume["name"]
        return {**raw_result, "resume": resume} if len(requests) == 1 else resume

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


@pytest.mark.integration
def test_build_role_mode_with_and_without_history_records_synthetic_provenance(
    isolated_env, monkeypatch, tmp_path, capsys, sample_profile_yaml, sample_profile_text, raw_result
):
    monkeypatch.setattr(profile, "load", lambda path: (yaml.safe_load(sample_profile_yaml), sample_profile_text))
    monkeypatch.setattr(cli, "plan", lambda args: [
        (TEMPLATES["corporate"], PROVIDERS["anthropic"], "m-corp"),
        (TEMPLATES["engineering"], PROVIDERS["gemini"], "m-eng"),
    ])
    monkeypatch.setattr(cli, "ask_tty", lambda prompt, default="": default)
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(""))
    def synthesize(role, market, lang, provider, model, prior):
        context = json.dumps([role, market, lang, prior]).lower()
        assert "ana torres" not in context and "old-private@example.test" not in context
        if prior["matched_count"]:
            assert "[withheld]" in context
        return f"{role} Go REST"

    monkeypatch.setattr(cli, "synthesize_job", synthesize)
    jobs = []

    def tailor_variant(profile_text, job, template, *args, **kwargs):
        jobs.append(job)
        role = "Backend Developer (LATAM hybrid)" if template.name == "corporate" else "Developer"
        return normalize({**raw_result, "analysis": {**raw_result["analysis"], "role": role}})

    monkeypatch.setattr(cli, "tailor", tailor_variant)
    monkeypatch.setattr(render, "build_pdf", lambda resume, template, target, *args: (
        target.write_bytes(b"PDF"), render.Built(1, "", True, 300, "Go REST")
    )[1])

    # Run 1: no saved history
    args = parser().parse_args(["build", "--role", "Backend Developer", "--market", "LATAM hybrid",
                                "--out", str(tmp_path / "out")])
    args.run(args)
    err = capsys.readouterr().err
    assert "LATAM hybrid · No saved postings" in err
    assert "CV comparison · Backend Developer at roles (role brief)" in err
    assert history.load() == []  # synthetic runs do not pollute posting history
    runs = history.list_runs(limit=5)
    assert len(runs) == 1
    rows = runs[0]["builds"]
    assert rows[0]["source"] == "synthetic"
    assert rows[0]["published_as"].startswith("roles/")
    assert {row["published_as"].split("/")[-1] for row in rows} == {"ana-torres-backend-developer.pdf"}
    assert (rows[0]["brief_provider"], rows[0]["brief_requested_model"]) == ("anthropic", "m-corp")

    # Run 2: with matching saved history
    history.record({"role": "Backend Developer", "company": "Ana Torres",
                    "keywords": ["Go", "old-private@example.test"]})
    args.run(args)
    assert "from 1 saved posting(s)" in capsys.readouterr().err

    # Run 3: piped posting takes precedence without changing the target filename.
    posting = "We need a backend developer with Go and REST."
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(posting))
    monkeypatch.setattr(cli, "synthesize_job", lambda *args: pytest.fail("posting was ignored"))
    args.run(args)
    captured = capsys.readouterr()
    assert "(job posting)" in captured.err
    assert jobs[-2:] == [posting, posting]
    assert all(line.endswith("/ana-torres-backend-developer.pdf") for line in captured.out.splitlines())
    latest = history.list_runs(limit=1)[0]["builds"]
    assert all(row["source"] == "posting" and row["brief_provider"] is None for row in latest)


@pytest.mark.integration
def test_build_reports_watermark_added_claims_overflow_and_provenance_error(
    isolated_env, monkeypatch, tmp_path, capsys, sample_profile_yaml, sample_profile_text, raw_result
):
    monkeypatch.setattr(profile, "load", lambda path: (yaml.safe_load(sample_profile_yaml), sample_profile_text))
    monkeypatch.setattr(cli, "plan", lambda args: [(TEMPLATES["corporate"], PROVIDERS["anthropic"], "test")])
    monkeypatch.setattr(cli, "read_pasted_block", lambda prompt: "Go posting")
    monkeypatch.setattr(cli, "ask_tty", lambda prompt, default="": "")

    with_added = normalize({
        **raw_result,
        "analysis": {**raw_result["analysis"], "role": "", "company": ""},
        "added": [{"claim": "Kafka", "basis": "Messaging experience"}],
    })
    with_added["policy"] = "free"
    monkeypatch.setattr(cli, "tailor", lambda *args, **kwargs: with_added)
    monkeypatch.setattr(cli, "shorten", lambda res, words, prov, mod: res)
    monkeypatch.setattr(render, "build_pdf", lambda resume, template, target, *args: (
        target.write_bytes(b"PDF"), render.Built(2, "", False, 300, "Go")
    )[1])
    monkeypatch.setattr(history, "record_run", lambda run, builds: (_ for _ in ()).throw(OSError("disk full")))

    args = parser().parse_args(["build", "--fill", "1", "--pages", "1", "--out", str(tmp_path / "out")])
    args.run(args)
    captured = capsys.readouterr()
    assert captured.out.strip().endswith("/application/corporate/ana-torres.pdf")
    assert "Could not record build report in SQLite" in captured.err
    assert "Added 1 claim(s) beyond profile: Kafka" in captured.err
    assert "2 pages (target 1)" in captured.err
    assert "Draft watermark applied" in captured.err and "Pass FORCE=1" in captured.err


@pytest.mark.integration
def test_show_lists_profile_evidence_history_and_full_dump(isolated_env, tmp_path, capsys, sample_profile_yaml):
    p = tmp_path / "cvelio" / "profile.yaml"
    p.parent.mkdir(parents=True)
    p.write_text(sample_profile_yaml, encoding="utf-8")

    # Without evidence dir or history
    cmd_show(parser().parse_args(["show", "--profile", str(p)]))
    out = capsys.readouterr().out
    assert str(p) in out and "none yet" in out and "evidence/" not in out

    # With evidence, history, and --full
    (p.parent / "evidence").mkdir()
    (p.parent / "evidence" / "github.yaml").write_text("skills: [Rust]\n", encoding="utf-8")
    history.record({"role": "Backend Engineer", "company": "Acme"})
    cmd_show(parser().parse_args(["show", "--profile", str(p), "--full"]))
    out = capsys.readouterr().out
    assert "github.yaml" in out and "1 postings, 0 runs, 0 builds" in out
    assert "Combined profile + evidence sent to models" in out
    assert "evidence_from_github" in out


@pytest.mark.integration
def test_cmd_report_lists_filters_and_resolves_pdf_files(isolated_env, tmp_path, capsys):
    # Empty database message
    cli.cmd_report(parser().parse_args(["report"]))
    assert "No saved CV runs yet." in capsys.readouterr().out

    # No match with filters
    cli.cmd_report(parser().parse_args(["report", "--company", "Stripe"]))
    assert "No matching CV runs found" in capsys.readouterr().out

    # Record a run and verify list, detail, and --file lookup
    pdf = tmp_path / "resume.pdf"
    pdf.write_bytes(b"pdf-data")
    digest = hashlib.sha256(b"pdf-data").hexdigest()
    history.record_run(
        {
            "company": "roles", "company_dir": "roles", "role": "Applied AI Engineer",
            "source": "synthetic", "fill": 0.9, "policy": "free", "baseline": 53,
            "profile_reqs_full": 3, "profile_reqs_partial": 2, "reqs_total": 7, "keywords_total": 20,
            "recommended_templates": ["engineering"], "bridged_claims": ["FastAPI"],
            "report_text": "fallback",
        },
        [{
            "sha256": digest, "pdf_path": str(pdf), "published_as": "roles/engineering/resume.pdf",
            "template": "engineering", "provider": "gemini", "requested_model": "gemini-3.8-flash",
            "pages": 2, "match_score": 92, "grounded_score": 53, "study_gap": 39,
            "reqs_complete": 7, "reqs_partial": 0, "keywords_matched": 18, "examples_matched": 12,
            "bridged_claims": ["FastAPI"], "is_recommended": True,
        }],
    )

    cli.cmd_report(parser().parse_args(["report"]))
    out = capsys.readouterr().out
    assert "Saved CV runs" in out and "Applied AI Engineer" in out and "gemini/gemini-3.8-flash" in out

    cli.cmd_report(parser().parse_args(["report", "--id", "1"]))
    detail = capsys.readouterr().out
    assert "Run #1" in detail and "How to read these scores" in detail and "• FastAPI" in detail

    cli.cmd_report(parser().parse_args(["report", "--file", str(pdf)]))
    by_file = capsys.readouterr().out
    assert "← matched file" in by_file and "gemini/gemini-3.8-flash" in by_file

    with pytest.raises(SystemExit, match="No saved build found"):
        cli.cmd_report(parser().parse_args(["report", "--file", str(tmp_path / "missing.pdf")]))


def test_templates_lists_every_template_with_default(capsys):
    cmd_templates(parser().parse_args(["templates"]))
    out = capsys.readouterr().out
    assert "corporate" in out and "(default)" in out
    assert "engineering" in out and "academic" in out


@pytest.mark.integration
def test_doctor_reports_ready_and_missing_states(isolated_env, monkeypatch, tmp_path, capsys, sample_profile_yaml):
    p = tmp_path / "profile.yaml"
    p.write_text(sample_profile_yaml, encoding="utf-8")
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "github.yaml").write_text("skills: [Go]\n", encoding="utf-8")
    config.save({"voice": "first", "gender": "neutral", "aws_ssm": {"prefix": "/team/keys"}})
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")
    monkeypatch.setenv("APIFY_TOKEN", "apify")
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/tectonic" if name == "tectonic" else None)
    monkeypatch.setattr(config, "github_token", lambda: "gh-tok")

    cmd_doctor(parser().parse_args(["doctor", "--profile", str(p)]))
    out = capsys.readouterr().out
    assert "Ready to build." in out
    assert "AWS Parameter Store /team/keys" in out
    assert "token found (LinkedIn" in out and "token found (repositories" in out

    # Missing required items exits 1
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.delenv("APIFY_TOKEN")
    config.secret.cache_clear()
    monkeypatch.setattr(cli.shutil, "which", lambda _name: None)
    monkeypatch.setattr(config, "github_token", lambda: "")
    with pytest.raises(SystemExit) as exc:
        cmd_doctor(parser().parse_args(["doctor", "--profile", str(tmp_path / "missing.yaml")]))
    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "MISSING" in out and "Fix the MISSING items" in out


def test_main_handles_interrupt_eof_and_errors(monkeypatch):
    def raise_interrupt(_args):
        raise KeyboardInterrupt()

    monkeypatch.setattr(cli, "cmd_templates", raise_interrupt)
    with pytest.raises(SystemExit, match="Cancelled."):
        main(["templates"])

    def raise_eof(_args):
        raise EOFError()

    monkeypatch.setattr(cli, "cmd_templates", raise_eof)
    with pytest.raises(SystemExit, match="Cancelled."):
        main(["templates"])

    def raise_llm(_args):
        raise LLMError("bad key")

    monkeypatch.setattr(cli, "cmd_templates", raise_llm)
    with pytest.raises(SystemExit, match="cvelio: bad key"):
        main(["templates"])
