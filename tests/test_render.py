import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from types import SimpleNamespace

import pytest

from cvelio import render
from cvelio.tailor import normalize
from cvelio.templates import TEMPLATES


def test_tex_escapes_everything_latex_could_run():
    assert render.tex("50% of C# & $5 {x} a_b ~ ^ \\input") == (
        r"50\% of C\# \& \$5 \{x\} a\_b \textasciitilde{} \textasciicircum{} \textbackslash{}input"
    )
    assert render.tex("Run `make test` at IPN, [withheld]") == "Run make test at IPN"
    assert render.tex("[withheld] - Secret") == "Secret"


def test_contact_formats_emails_urls_and_plain_text():
    assert render._contact("ana_t@example.com") == r"\href{mailto:ana\_t@example.com}{\mbox{ana\_t@example.com}}"
    assert render._contact("github.com/ana") == r"\href{https://github.com/ana}{\mbox{github.com/ana}}"
    assert render._contact("https://example.org/a_b") == r"\href{https://example.org/a\_b}{\mbox{https://example.org/a\_b}}"
    assert render._contact("+52 55 5555 0101") == r"\mbox{+52 55 5555 0101}"


def test_body_handles_entries_without_bullets(raw_result):
    resume = normalize(raw_result)["resume"]
    resume["sections"].append({
        "heading": "Education", "paragraphs": [],
        "entries": [{"title": "B.Sc. Computer Science", "subtitle": "UNAM", "dates": "2018", "bullets": []}],
        "skills": [],
    })
    latex = render.body(resume)
    assert r"\cventry{B.Sc. Computer Science}{UNAM}{2018}" in latex
    assert latex.count(r"\begin{cvbullets}") == 1


@pytest.mark.parametrize("name", list(TEMPLATES))
def test_document_fills_every_placeholder(name, raw_result):
    source = render.document(normalize(raw_result)["resume"], TEMPLATES[name], "a4", shrink=0.5, tight=True)
    assert "%%" not in source and "a4paper" in source and render.TIGHT in source
    assert r"\href{mailto:ana\_t@example.com}" in source and r"\mbox{+52 55 5555 0101}" in source


def test_watermark_only_when_asked(raw_result):
    resume = normalize(raw_result)["resume"]
    assert "draftwatermark" not in render.document(resume, TEMPLATES["corporate"])
    assert "UNVERIFIED CLAIMS" in render.document(resume, TEMPLATES["corporate"], watermark=True)


def test_compile_reports_missing_tectonic_latex_errors_and_blank_pdf(monkeypatch, tmp_path):
    monkeypatch.setattr(render.shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="Tectonic is not installed"):
        render._compile("tex", tmp_path / "out.pdf")

    monkeypatch.setattr(render.shutil, "which", lambda _name: "/usr/bin/tectonic")
    monkeypatch.setattr(render.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=1, stderr="bad tex"))
    with pytest.raises(RuntimeError, match="LaTeX compilation failed:\nbad tex"):
        render._compile("tex", tmp_path / "out.pdf")

    import pypdf

    def fake_tectonic(cmd, **kwargs):
        from pathlib import Path
        Path(cmd[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(render.subprocess, "run", fake_tectonic)
    monkeypatch.setattr(pypdf, "PdfReader", lambda _p: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: "  ")]))
    with pytest.raises(RuntimeError, match="no extractable text"):
        render._compile("tex", tmp_path / "out.pdf")


def test_build_pdf_shrinks_to_fit_target_pages(monkeypatch, tmp_path, raw_result):
    resume = normalize(raw_result)["resume"]
    target = tmp_path / "resume.pdf"
    calls = []

    def fake_compile(source, dest):
        calls.append((source, dest))
        dest.write_text(f"build-{len(calls)}", encoding="utf-8")
        if len(calls) == 1:
            return ["word " * 100, "extra " * 50]  # 2 pages when goal is 1
        return ["word " * 120]  # fits on 1 page at shrink=0.5

    monkeypatch.setattr(render, "_compile", fake_compile)
    built = render.build_pdf(resume, TEMPLATES["corporate"], target, pages=1)
    assert built.pages == 1 and built.fits is True and built.room == 120
    assert target.read_text(encoding="utf-8") == "build-2"
    assert not target.with_name(target.name + ".fit").exists()


def test_build_pdf_returns_unfit_when_all_fit_steps_exceed_goal(monkeypatch, tmp_path, raw_result):
    resume = normalize(raw_result)["resume"]
    target = tmp_path / "resume.pdf"
    calls = 0

    def fake_compile(source, dest):
        nonlocal calls
        calls += 1
        dest.write_text(f"build-{calls}", encoding="utf-8")
        return ["w " * 100, "w " * 80]  # always 2 pages for goal=1

    monkeypatch.setattr(render, "_compile", fake_compile)
    built = render.build_pdf(resume, TEMPLATES["corporate"], target, pages=1)
    assert calls == len(render.FIT_STEPS)
    assert built.pages == 2 and built.fits is False and built.room == 100
    assert target.read_text(encoding="utf-8") == "build-1"
    assert not target.with_name(target.name + ".fit").exists()


def test_build_pdf_handles_leftover_last_page_and_cleans_scratch_on_error(monkeypatch, tmp_path, raw_result):
    resume = normalize(raw_result)["resume"]
    target = tmp_path / "resume.pdf"

    # Leftover stray lines on page 2 (<15% of page 1) for goal=2: cannot compress -> still fits=True
    def still_leftover(source, dest):
        dest.write_bytes(b"pdf")
        return ["w " * 200, "stray line"]

    monkeypatch.setattr(render, "_compile", still_leftover)
    built = render.build_pdf(resume, TEMPLATES["corporate"], target, pages=2)
    assert built.pages == 2 and built.fits is True and built.room == 200
    assert not target.with_name(target.name + ".fit").exists()

    # Scratch .fit file is removed even if a fitting step raises
    step = 0

    def fail_on_fit(source, dest):
        nonlocal step
        step += 1
        dest.write_bytes(b"pdf")
        if step == 2:
            raise RuntimeError("boom")
        return ["w " * 200, "w " * 100]

    monkeypatch.setattr(render, "_compile", fail_on_fit)
    with pytest.raises(RuntimeError, match="boom"):
        render.build_pdf(resume, TEMPLATES["corporate"], target, pages=1)
    assert not target.with_name(target.name + ".fit").exists()


@pytest.mark.integration
def test_publish_pdf_overwrite_replaces_in_place_without_dated_folders(tmp_path):
    target = tmp_path / "resume.pdf"
    target.write_bytes(b"old PDF")
    staged = tmp_path / "staged.pdf"
    staged.write_bytes(b"new PDF")

    published = render.publish_pdf(staged, target, overwrite=True)
    assert published == target
    assert target.read_bytes() == b"new PDF"
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.integration
def test_publish_pdf_restores_original_if_publication_fails(tmp_path):
    target = tmp_path / "resume.pdf"
    target.write_bytes(b"original PDF")
    with pytest.raises(FileNotFoundError):
        render.publish_pdf(tmp_path / "missing.pdf", target)
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"original PDF"


@pytest.mark.integration
def test_move_pdf_preserves_existing_parent_dir_on_failure(tmp_path):
    existing_dir = tmp_path / "existing"
    existing_dir.mkdir()
    with pytest.raises(FileNotFoundError):
        render._move_pdf(tmp_path / "missing.pdf", existing_dir / "resume.pdf")
    assert existing_dir.is_dir()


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
def test_publish_migrates_matching_dated_filenames_and_resolves_collisions(tmp_path):
    target = tmp_path / "resume.pdf"
    today = date.today().isoformat()
    # Pre-existing folder creates a destination collision during legacy migration
    (tmp_path / today).mkdir()
    (tmp_path / today / target.name).write_bytes(b"existing-in-folder")
    (tmp_path / f"resume--{today}.pdf").write_bytes(b"first-legacy")
    (tmp_path / f"resume--{today}-2.pdf").write_bytes(b"second-legacy")
    non_dated = tmp_path / "resume--draft.pdf"
    non_dated.write_bytes(b"keep-me")
    unrelated = tmp_path / f"another-role--{today}.pdf"
    unrelated.write_bytes(b"other role")
    staged = tmp_path / "staged.pdf"
    staged.write_bytes(b"new-build")

    published = render.publish_pdf(staged, target)
    assert published == tmp_path / f"{today}-4" / target.name
    assert non_dated.exists() and unrelated.exists()
    assert {
        (tmp_path / folder / target.name).read_bytes()
        for folder in (today, f"{today}-2", f"{today}-3", f"{today}-4")
    } == {b"existing-in-folder", b"first-legacy", b"second-legacy", b"new-build"}


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic not installed")
@pytest.mark.parametrize("name", list(TEMPLATES))
@pytest.mark.integration
def test_templates_compile_and_leave_no_intermediate_files(tmp_path, name, raw_result):
    built = render.build_pdf(normalize(raw_result)["resume"], TEMPLATES[name], tmp_path / "out" / "resume.pdf")
    assert built.pages == 1 and built.fits
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["resume.pdf"]


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic not installed")
@pytest.mark.integration
def test_watermarked_pdf_compiles(tmp_path, raw_result):
    built = render.build_pdf(normalize(raw_result)["resume"], TEMPLATES["engineering"], tmp_path / "w.pdf", watermark=True)
    assert built.pages == 1
