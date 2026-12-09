"""Turn tailored resume data into LaTeX and compile it to a PDF with Tectonic."""
import fcntl
import os
import re
import shutil
import subprocess
import tempfile
from contextlib import suppress
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .templates import Template

_VERSION_DIR = re.compile(r"(\d{4}-\d{2}-\d{2})(?:-\d+)?")

_ESCAPES = {c: "\\" + c for c in "#$%&_{}"}
_ESCAPES.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})
_EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
_URL = re.compile(r"^(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$")
_BACKTICKS = re.compile(r"`([^`]+)`")
_STRAY_WITHHELD = re.compile(r"(?:\s*[,;–—-]\s*\[withheld\]|\[withheld\]\s*[,;–—-]\s*|\s*\[withheld\]\s*)", re.I)


def tex(value) -> str:
    """Clean model text and escape special characters so it can never run as LaTeX."""
    text = _BACKTICKS.sub(r"\1", str(value))
    text = _STRAY_WITHHELD.sub(" ", text)
    return "".join(_ESCAPES.get(c, c) for c in " ".join(text.split()))


def _contact(item: str) -> str:
    """Make e-mails and web addresses clickable; everything else stays plain."""
    item = item.strip()
    if _EMAIL.match(item):
        return rf"\href{{mailto:{tex(item)}}}{{\mbox{{{tex(item)}}}}}"
    if _URL.match(item):
        url = item if item.startswith("http") else "https://" + item
        return rf"\href{{{tex(url)}}}{{\mbox{{{tex(item)}}}}}"
    return rf"\mbox{{{tex(item)}}}"


def body(resume: dict) -> str:
    out = [
        r"\cvheader{%s}{%s}{%s}"
        % (tex(resume["name"]), tex(resume["headline"]), r"\cvsep ".join(map(_contact, resume["contact"])))
    ]
    for section in resume["sections"]:
        out.append(r"\cvsection{%s}" % tex(section["heading"]))
        out += [r"\cvpara{%s}" % tex(p) for p in section["paragraphs"]]
        for entry in section["entries"]:
            out.append(r"\cventry{%s}{%s}{%s}" % (tex(entry["title"]), tex(entry["subtitle"]), tex(entry["dates"])))
            if entry["bullets"]:
                out.append(r"\begin{cvbullets}")
                out += [r"\item " + tex(b) for b in entry["bullets"]]
                out.append(r"\end{cvbullets}")
        out += [r"\cvskill{%s}{%s}" % (tex(s["label"]), tex(", ".join(s["items"]))) for s in section["skills"]]
    return "\n".join(out)


# Each step is (font size reduction in pt, tighter margins?). Tried in order when fitting.
FIT_STEPS = ((0, False), (0.5, False), (1, False), (1, True))
TIGHT = r"\geometry{left=.65in,right=.65in,top=.55in,bottom=.55in}"
WATERMARK = (r"\usepackage{draftwatermark}"
             r"\DraftwatermarkOptions{text={DRAFT\\UNVERIFIED CLAIMS},fontsize=44pt,color={[gray]{0.86}},angle=50}")


def document(resume: dict, template: Template, paper: str = "letter", shrink: float = 0,
             tight: bool = False, watermark: bool = False) -> str:
    replacements = {
        "%%PAPER%%": {"letter": "letterpaper", "a4": "a4paper"}[paper],
        "%%FONTSIZE%%": f"{template.fontsize - shrink:g}",
        "%%FIT%%": TIGHT if tight else "",
        "%%WATERMARK%%": WATERMARK if watermark else "",
        "%%PDFTITLE%%": tex(f"{resume['name']} - Resume"),
        "%%PDFAUTHOR%%": tex(resume["name"]),
        "%%BODY%%": body(resume),
    }
    source = template.tex()
    for placeholder, value in replacements.items():
        source = source.replace(placeholder, value)
    return source


@dataclass
class Built:
    pages: int
    source: str
    fits: bool  # within the page target, with no near-empty last page
    room: int   # words that fit on the pages the resume should occupy
    text: str = ""  # text extracted from the final compiled pages


def _dated_path(target: Path, day: str) -> Path:
    candidate = target.parent / day / target.name
    version = 2
    while candidate.exists():
        candidate = target.parent / f"{day}-{version}" / target.name
        version += 1
    return candidate


def _move_pdf(source: Path, destination: Path) -> Path:
    new_folder = not destination.parent.exists()
    destination.parent.mkdir(exist_ok=True)
    try:
        return source.rename(destination)
    except OSError:
        if new_folder:
            with suppress(OSError):
                destination.parent.rmdir()
        raise


def _migrate_legacy_pdfs(target: Path) -> None:
    prefix = f"{target.stem}--"
    for pdf in sorted(target.parent.glob(f"{prefix}*.pdf")):
        version = _VERSION_DIR.fullmatch(pdf.stem.removeprefix(prefix))
        if version:
            destination = target.parent / version[0] / target.name
            if destination.exists():
                destination = _dated_path(target, version[1])
            _move_pdf(pdf, destination)


def publish_pdf(staged: Path, target: Path, *, overwrite: bool = False) -> Path:
    """Publish a finished PDF, replacing in place when overwrite=True or versioning into dated folders."""
    # Serialize the short publication step without leaving a lock file in the output.
    directory = os.open(target.parent, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        if overwrite:
            return staged.replace(target)
        _migrate_legacy_pdfs(target)
        today = date.today().isoformat()
        if target.exists():
            original_day = date.fromtimestamp(target.stat().st_mtime).isoformat()
            archive = _move_pdf(target, _dated_path(target, original_day))
            try:
                return _move_pdf(staged, _dated_path(target, today))
            except OSError:
                archive.rename(target)
                with suppress(OSError):
                    archive.parent.rmdir()
                raise
        if any(_VERSION_DIR.fullmatch(pdf.parent.name) for pdf in target.parent.glob(f"*/{target.name}")):
            target = _dated_path(target, today)
        return _move_pdf(staged, target)
    finally:
        os.close(directory)


def _compile(source: str, target: Path) -> list[str]:
    """Compile in a throwaway directory so no .aux/.log files are left behind.

    Returns the extracted text of each page written to `target`.
    """
    from pypdf import PdfReader

    if not shutil.which("tectonic"):
        raise RuntimeError("Tectonic is not installed. See https://tectonic-typesetting.github.io (macOS: brew install tectonic).")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "resume.tex"
        path.write_text(source, encoding="utf-8")
        run = subprocess.run(["tectonic", "--untrusted", str(path)], capture_output=True, text=True)
        if run.returncode:
            raise RuntimeError("LaTeX compilation failed:\n" + run.stderr.strip()[-1500:])
        pdf = path.with_suffix(".pdf")
        text = [page.extract_text() or "" for page in PdfReader(pdf).pages]
        if not any(page.strip() for page in text):
            raise RuntimeError("The generated PDF has no extractable text.")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdf, target)
        return text


def build_pdf(resume: dict, template: Template, target: Path, paper: str = "letter",
              pages: int | None = None, watermark: bool = False) -> Built:
    """Write the PDF, nudging type size and margins so the text fits its pages.

    If the resume runs past the target page count, or its last page holds only a few stray
    lines, smaller type and margins are tried. Content is never cut here. `fits` is False
    only when the resume is still over the target, and `room` says how many words would fit.
    """
    goal = pages or template.pages
    source = document(resume, template, paper, watermark=watermark)
    text = _compile(source, target)
    words = [len(page.split()) for page in text]
    over = len(words) > goal
    leftover = len(words) > 1 and words[-1] < 0.15 * (sum(words[:-1]) / len(words[:-1]))
    if not over and not leftover:
        return Built(len(words), source, True, sum(words), "\n".join(text))
    wanted = goal if over else len(words) - 1
    scratch = target.with_name(target.name + ".fit")
    try:
        for shrink, tight in FIT_STEPS[1:]:
            candidate = document(resume, template, paper, shrink, tight, watermark)
            fitted = _compile(candidate, scratch)
            if len(fitted) <= wanted:
                scratch.replace(target)
                return Built(len(fitted), candidate, True, sum(len(page.split()) for page in fitted), "\n".join(fitted))
    finally:
        scratch.unlink(missing_ok=True)
    # A few stray lines on the last page are left alone: only running past the target
    # is worth asking the model to cut content for.
    return Built(len(words), source, not over, sum(words[:wanted]), "\n".join(text))
