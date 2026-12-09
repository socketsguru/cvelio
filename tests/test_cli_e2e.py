import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pypdf import PdfReader

from cvelio.llm import PROVIDERS

pytestmark = pytest.mark.e2e
needs_tectonic = pytest.mark.skipif(not shutil.which("tectonic"), reason="Tectonic is not installed")
POSTING = "Example Co needs a Backend Engineer with Python and GitHub Actions."
PROFILE = """\
name: Ana Torres
contact:
  email: private@example.test
experience:
  - company: Demo Studio
    title: Backend Engineer
    highlights:
      - Built Python APIs and deployed through GitHub Actions.
"""


@pytest.fixture
def local_provider():
    servers = []

    def start(reply):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, request))
                status, payload = reply(self.path, request)
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        servers.append((server, worker))
        return f"http://127.0.0.1:{server.server_port}", requests

    yield start
    for server, worker in servers:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def _resume_response(path, request):
    if ":generateContent" in path:
        model = path.rsplit("/", 1)[-1].split(":", 1)[0]
    else:
        model = request["model"]
    result = {
        "analysis": {
            "role": "Backend Engineer",
            "company": "Example Co",
            "keywords": ["Python", "GitHub Actions"],
            "must_have": ["Python"],
            "requirement_signals": [{"requirement": "Python", "groups": [["Python"]]}],
        },
        "resume": {
            "headline": f"Backend Engineer · {model}",
            "sections": [{"heading": "Experience", "paragraphs": ["Built Python APIs using GitHub Actions."]}],
        },
        "coverage": [{"requirement": "Python", "status": "strong", "evidence": "Built Python APIs."}],
    }
    content = json.dumps(result)
    if path == "/messages":
        envelope = {"content": [{"type": "text", "text": content}]}
    elif ":generateContent" in path:
        envelope = {"candidates": [{"content": {"parts": [{"text": content}]}}]}
    else:
        envelope = {"choices": [{"message": {"content": content}}]}
    return 200, envelope


def _build(tmp_path, url, *options, posting=POSTING, profile=PROFILE, providers=("openrouter",), path=None):
    local_profile = tmp_path / "profile.yaml"
    if not local_profile.exists():
        local_profile.write_text(profile, encoding="utf-8")
    provider_vars = {value for provider in PROVIDERS.values() for value in
                     (provider.key_env, provider.base_env, f"{provider.name.upper()}_MODEL")}
    env = {key: value for key, value in os.environ.items()
           if key not in provider_vars | {"ROLE", "COMPANY", "MARKET"} and not key.startswith("CVELIO_")}
    env.update(
        XDG_CONFIG_HOME=str(tmp_path / "config"),
        CVELIO_OUT=str(tmp_path / "output"),
        NO_PROXY="127.0.0.1",
        no_proxy="127.0.0.1",
    )
    for name in providers:
        env[PROVIDERS[name].key_env] = "local-test-key"
        env[PROVIDERS[name].base_env] = url
    if path is not None:
        env["PATH"] = path
    return subprocess.run(
        [sys.executable, "-m", "cvelio", "build", "--profile", str(local_profile), "--company", "Example Co",
         *options],
        input=posting, cwd=tmp_path, env=env, text=True, capture_output=True, timeout=30,
    )


@needs_tectonic
def test_concurrent_cli_builds_preserve_versions_and_both_histories(tmp_path, local_provider):
    barrier = threading.Barrier(3, timeout=10)

    def reply(path, request):
        barrier.wait()
        return _resume_response(path, request)

    url, requests = local_provider(reply)
    (tmp_path / "profile.yaml").write_text(PROFILE, encoding="utf-8")
    models = [f"model-{index}" for index in range(3)]
    with ThreadPoolExecutor(max_workers=3) as workers:
        outcomes = list(workers.map(lambda model: _build(
            tmp_path, url, "--template", "corporate", "--provider", "openrouter", "--model", model
        ), models))

    assert all(run.returncode == 0 for run in outcomes), [run.stderr for run in outcomes]
    for _, request in requests:
        payload = json.dumps(request)
        assert "private@example.test" not in payload and "Ana Torres" not in payload
    assert len(requests) == 3
    output = tmp_path / "output"
    pdfs = list(output.rglob("ana-torres-backend-engineer.pdf"))
    assert len(pdfs) == 3 and len({pdf.parent for pdf in pdfs}) == 3
    extracted = ["".join(page.extract_text() for page in PdfReader(pdf).pages) for pdf in pdfs]
    assert all("Ana Torres" in text and "private@example.test" in text for text in extracted)
    assert all(any(model in text for text in extracted) for model in models)
    assert not list(output.rglob(".cvelio-*/*"))
    db_path = tmp_path / "config/cvelio/cvelio.db"
    assert db_path.is_file()
    with sqlite3.connect(db_path) as conn:
        builds = [row[0] for row in conn.execute("SELECT requested_model FROM builds").fetchall()]
        postings = [row[0] for row in conn.execute("SELECT company FROM postings").fetchall()]
    assert set(builds) == set(models)
    assert postings == ["Example Co"] * 3


@needs_tectonic
def test_cli_keeps_successful_variants_when_a_provider_is_out_of_credits(tmp_path, local_provider):
    def reply(path, request):
        if path == "/messages":
            return 402, {"error": {"message": "Insufficient credits"}}
        return _resume_response(path, request)

    url, requests = local_provider(reply)
    run = _build(tmp_path, url, providers=("anthropic", "openrouter"))
    assert run.returncode == 0, run.stderr
    pdfs = list((tmp_path / "output").rglob("*.pdf"))
    assert 0 < len(pdfs) < 3
    assert len(pdfs) == len(run.stdout.splitlines())
    assert len(requests) == 3
    assert "HTTP 402" in run.stderr and "CV comparison" in run.stderr


@needs_tectonic
def test_cli_recovers_when_the_provider_is_temporarily_busy(tmp_path, local_provider):
    statuses = iter([503, 200])

    def reply(path, request):
        if next(statuses) == 503:
            return 503, {"error": "Model temporarily busy"}
        return _resume_response(path, request)

    url, requests = local_provider(reply)
    run = _build(tmp_path, url, "--provider", "openrouter")
    assert run.returncode == 0, run.stderr
    assert len(requests) == 2
    assert len(list((tmp_path / "output").rglob("*.pdf"))) == 1


def test_cli_reports_failed_provider_without_writing_a_pdf(tmp_path, local_provider):
    url, requests = local_provider(lambda path, request: (402, {"error": "Insufficient credits"}))
    run = _build(tmp_path, url, "--provider", "openrouter")
    assert run.returncode == 1
    assert "HTTP 402" in run.stderr and "Insufficient credits" in run.stderr
    assert len(requests) == 1
    assert not (tmp_path / "output").exists()


def test_cli_fails_cleanly_when_model_cannot_build_a_resume(tmp_path, local_provider):
    url, requests = local_provider(lambda path, request: (200, {"choices": [{"message": {"content": "{}"}}]}))
    run = _build(tmp_path, url, "--provider", "openrouter")
    assert run.returncode == 1
    assert "incomplete resume" in run.stderr and "Traceback" not in run.stderr
    assert len(requests) == 1
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize(("profile", "posting", "message"), [
    ("name: Ana Torres", POSTING, "has no 'experience' or 'education'"),
    (PROFILE, " \n", "The job posting is empty"),
])
def test_cli_rejects_insufficient_input_before_model_call(tmp_path, local_provider, profile, posting, message):
    url, requests = local_provider(_resume_response)
    run = _build(tmp_path, url, "--provider", "openrouter", profile=profile, posting=posting)
    assert run.returncode == 1
    assert message in run.stderr
    assert not requests
    assert not (tmp_path / "output").exists()


def test_cli_returns_failure_when_no_pdf_can_be_rendered(tmp_path, local_provider):
    url, requests = local_provider(_resume_response)
    run = _build(tmp_path, url, "--provider", "openrouter", path=str(tmp_path))
    assert run.returncode == 1
    assert len(requests) == 1
    assert "Tectonic is not installed" in run.stderr and "No PDF was generated" in run.stderr
    assert not run.stdout and not list(tmp_path.rglob("*.pdf"))


@needs_tectonic
def test_cli_role_mode_with_gemini_synthesizes_brief_and_renders_pdf(tmp_path, local_provider):
    def reply(path, request):
        user_text = request["contents"][0]["parts"][0]["text"]
        if "Role: Backend Developer" in user_text:
            brief = {
                "role": "Backend Developer",
                "summary": "Build Python APIs.",
                "must_have": ["Python"],
                "nice_to_have": ["GitHub Actions"],
                "keywords": ["Python", "GitHub Actions"],
            }
            return 200, {"candidates": [{"content": {"parts": [{"text": json.dumps(brief)}]}}]}
        return _resume_response(path, request)

    url, requests = local_provider(reply)
    run = _build(
        tmp_path, url, "--role", "Backend Developer", "--market", "LATAM hybrid",
        "--template", "corporate", "--provider", "gemini", posting="", providers=("gemini",),
    )
    assert run.returncode == 0, run.stderr
    assert len(requests) == 2
    assert all(":generateContent" in path for path, _ in requests)
    pdf = next((tmp_path / "output").rglob("*.pdf"))
    text = "".join(page.extract_text() for page in PdfReader(pdf).pages)
    assert "Ana Torres" in text and "private@example.test" in text
    db_path = tmp_path / "config/cvelio/cvelio.db"
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM postings").fetchone()[0] == 0
        row = conn.execute("SELECT source, brief_provider FROM builds").fetchone()
    assert row == ("synthetic", "gemini")


def test_cli_init_show_templates_and_doctor_subcommands(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CVELIO_")}
    env["XDG_CONFIG_HOME"] = str(tmp_path / "config")
    for name in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        env.pop(name, None)

    tpl = subprocess.run([sys.executable, "-m", "cvelio", "templates"], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert tpl.returncode == 0 and "corporate" in tpl.stdout and "(default)" in tpl.stdout

    init = subprocess.run([sys.executable, "-m", "cvelio", "init"], input="", cwd=tmp_path, env=env, text=True, capture_output=True)
    assert init.returncode == 0 and (tmp_path / "config/cvelio/profile.yaml").is_file()

    show = subprocess.run([sys.executable, "-m", "cvelio", "show"], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert show.returncode == 0 and "profile.yaml" in show.stdout

    # Skeleton profile + no keys -> doctor reports MISSING and exits 1
    doc = subprocess.run([sys.executable, "-m", "cvelio", "doctor"], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert doc.returncode == 1 and "MISSING" in doc.stdout
