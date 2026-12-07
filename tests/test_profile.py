import shutil

import pytest
import yaml

from cvelio import profile, render
from cvelio.llm import PROVIDERS
from cvelio.tailor import normalize
from cvelio.templates import TEMPLATES


def test_default_path_uses_env_override_or_config_home(isolated_env, monkeypatch, tmp_path):
    assert profile.default_path() == isolated_env / "cvelio" / "profile.yaml"
    custom = tmp_path / "alt-profile.yaml"
    monkeypatch.setenv("CVELIO_PROFILE", str(custom))
    assert profile.default_path() == custom


def test_sample_profile_is_valid(tmp_path, sample_profile_yaml):
    path = tmp_path / "profile.yaml"
    path.write_text(sample_profile_yaml, encoding="utf-8")
    data, text = profile.load(path)
    assert data["name"] == "Ana Torres" and "#" not in text.splitlines()[0]
    assert yaml.safe_load(text) == data


def test_education_only_profile_is_valid(tmp_path):
    path = tmp_path / "profile.yaml"
    path.write_text("name: Ana Torres\neducation:\n  - school: UNAM\n    degree: B.Sc.\n", encoding="utf-8")
    data, _ = profile.load(path)
    assert data["education"][0]["school"] == "UNAM"


def test_skeleton_is_valid_yaml():
    data = yaml.safe_load(profile.skeleton())
    assert isinstance(data, dict) and "experience" in data


def test_missing_profile_is_rejected(tmp_path):
    with pytest.raises(profile.ProfileError, match="No profile at"):
        profile.load(tmp_path / "missing.yaml")


@pytest.mark.parametrize("content", ["", "name: ''", "name: Ana", "- just\n- a list", "name: [unclosed"])
def test_bad_profiles_are_rejected(tmp_path, content):
    path = tmp_path / "profile.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(profile.ProfileError):
        profile.load(path)


@pytest.mark.integration
def test_evidence_is_read_with_the_profile(tmp_path, sample_profile_yaml):
    path = tmp_path / "profile.yaml"
    path.write_text(sample_profile_yaml, encoding="utf-8")
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "github.yaml").write_text("projects:\n- name: tarifa\n  visibility: private\n", encoding="utf-8")
    _, text = profile.load(path)
    assert "evidence_from_github" in text and "visibility: private" in text


@pytest.mark.parametrize(("overrides", "message"), [
    ({"contact": "ana@example.com"}, "contact must be a mapping"),
    ({"private_values": "secret"}, "private_values must be a list"),
    ({"private_values": [123]}, "private_values must be a list"),
    ({"contact": {"links": [123]}}, "contact links must be a list"),
    ({"contact": {"links": {"url": "x"}}}, "contact links must be a list"),
])
def test_for_tailoring_validates_schema(overrides, message):
    base = {"name": "Ana Torres", "experience": [{"company": "Rutalia"}], **overrides}
    with pytest.raises(profile.ProfileError, match=message):
        profile.for_tailoring(base, "")


def test_for_tailoring_redacts_github_linkedin_phones_emails_and_private_values():
    data = {
        "name": "Ana   Torres",
        "contact": {
            "location": "Villa Norte",
            "email": "ana@example.com",
            "phone": "+52 123 456 7890",
            "links": [
                "https://github.com/anadev/",
                "https://www.linkedin.com/in/ana-handle/",
                "https://linkedin.com/company/acme",
                "   ",
            ],
        },
        "private_values": ["Secret Project", "   "],
        "notes": [
            "Maintained github.com/anadev and anadev/repo.",
            "Posted on linkedin.com/in/ana-handle and worked with Acme.",
            "Mentioned Secret   Project, Ana\nTorres, 52(123)456-7890, other@corp.io.",
        ],
    }
    combined = profile._dump(data)
    header, text = profile.for_tailoring(data, combined)
    assert header["name"] == "Ana Torres"
    assert "https://github.com/anadev/" in header["contact"]
    assert "https://www.linkedin.com/in/ana-handle/" in header["contact"]
    for leaked in ("anadev", "ana-handle", "secret project", "ana torres", "52(123)456-7890", "other@corp.io", "villa norte"):
        assert leaked not in text.lower()
    # Non-profile company path shouldn't extract "acme" as a personal handle
    assert "acme" in text.lower()


def test_for_tailoring_accepts_single_string_link_and_ignores_short_phone_variants():
    data = {
        "name": "Ana Torres",
        "contact": {"phone": "12-34", "links": "github.com/anadev"},
        "notes": ["Built 1234 widgets at github.com/anadev"],
    }
    header, text = profile.for_tailoring(data, profile._dump(data))
    assert header["contact"] == ["12-34", "github.com/anadev"]
    assert "1234" in text  # short phone (<7 digits) does not trigger digit-variant redaction
    assert "anadev" not in text.lower()


def test_read_source_reads_plain_text_and_rejects_empty(tmp_path):
    notes = tmp_path / "notes.md"
    notes.write_text("# Career\nBuilt distributed systems.\n", encoding="utf-8")
    assert "distributed systems" in profile.read_source(notes)

    blank = tmp_path / "empty.txt"
    blank.write_text("  \n\t ", encoding="utf-8")
    with pytest.raises(profile.ProfileError, match="no extractable text"):
        profile.read_source(blank)


@pytest.mark.skipif(not shutil.which("tectonic"), reason="Tectonic is not installed")
@pytest.mark.integration
def test_read_source_extracts_text_from_pdf(tmp_path, raw_result):
    pdf = tmp_path / "cv.pdf"
    render.build_pdf(normalize(raw_result)["resume"], TEMPLATES["corporate"], pdf)
    extracted = profile.read_source(pdf)
    assert "Ana Torres" in extracted and "Rutalia" in extracted


def test_read_source_rejects_blank_pdf(monkeypatch, tmp_path):
    from types import SimpleNamespace
    import pypdf

    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(pypdf, "PdfReader", lambda _p: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: "")]))
    with pytest.raises(profile.ProfileError, match="no extractable text"):
        profile.read_source(pdf)


def test_import_from_and_import_text_restore_local_identity(monkeypatch, tmp_path):
    doc1 = tmp_path / "Ana-Torres-CV.txt"
    doc2 = tmp_path / "notes.md"
    doc1.write_text(
        "Ana Torres - Engineer\nana@example.test\n+52 123 456 7890\nLocation: Villa Norte\n"
        "github.com/anadev\nSummary\nBuilt Go services for Rutalia.", encoding="utf-8"
    )
    doc2.write_text(
        "# Ana Rivera\nPrivate Project North used Go. Email: second@example.test", encoding="utf-8"
    )
    captured = []

    def fake_complete_json(system, user, provider, model):
        captured.append(user)
        assert "[withheld]" in user
        for private in ("ana torres", "ana rivera", "ana-torres-cv", "ana@example.test",
                        "123 456 7890", "anadev", "villa norte", "private project north",
                        "second@example.test", "notes.md", "old@example.test"):
            assert private not in user.lower()
        return {"name": "Invented", "contact": {"email": "fake@example.test"},
                "experience": [{"company": "Rutalia"}]}

    monkeypatch.setattr(profile, "complete_json", fake_complete_json)
    out = profile.import_from([doc1, doc2], PROVIDERS["anthropic"], "test",
                              existing={"contact": {"email": "old@example.test"},
                                        "private_values": ["Private Project North"]})
    assert "# Cvelio master profile generated on" in out
    saved = yaml.safe_load(out)
    assert saved["name"] == "Ana Torres"
    assert saved["contact"] == {
        "email": "ana@example.test", "phone": "+52 123 456 7890",
        "location": "Villa Norte", "links": ["github.com/anadev"],
    }
    assert saved["private_values"] == ["Private Project North"]
    assert "<DOCUMENT 1>" in captured[0] and "<DOCUMENT 2>" in captured[0]
    assert "Built Go services for Rutalia." in captured[0]

    pasted = profile.import_text("Built Go services. ana@example.test", PROVIDERS["anthropic"], "test",
                                 name="Ana Torres")
    assert yaml.safe_load(pasted)["name"] == "Ana Torres"
    with pytest.raises(profile.ProfileError, match="Could not identify your name locally"):
        profile.import_text("Built Go services.", PROVIDERS["anthropic"], "test")
    assert len(captured) == 2
