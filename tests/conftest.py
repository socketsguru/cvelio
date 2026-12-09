import copy

import pytest

from cvelio import config
from cvelio.llm import PROVIDERS

SAMPLE_PROFILE_YAML = """\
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

SAMPLE_PROFILE_TEXT = "Built Go services and REST APIs. Set up CI/CD pipelines."

RAW_RESULT = {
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


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    for item in items:
        if not any(item.get_closest_marker(kind) for kind in ("unit", "integration", "e2e")):
            item.add_marker(pytest.mark.unit)


@pytest.fixture(autouse=True)
def reset_config_caches():
    """Keep functools.cache entries in config isolated across every test, even on failure."""
    config.load.cache_clear()
    config.secret.cache_clear()
    yield
    config.load.cache_clear()
    config.secret.cache_clear()


@pytest.fixture
def isolated_env(monkeypatch, tmp_path):
    """Isolate XDG_CONFIG_HOME and scrub provider/build env vars from the host shell."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    env_vars = {
        "ROLE", "MARKET", "COMPANY", "CVELIO_PROFILE", "CVELIO_PROVIDER", "CVELIO_MODEL",
        "CVELIO_OUT", "CVELIO_SSM_PREFIX", "CVELIO_SSM_REGION", "XDG_DESKTOP_DIR",
        "GITHUB_TOKEN", "APIFY_TOKEN", "AWS_REGION",
    }
    for provider in PROVIDERS.values():
        env_vars.update((provider.key_env, provider.base_env, f"{provider.name.upper()}_MODEL"))
    for name in env_vars:
        monkeypatch.delenv(name, raising=False)
    return tmp_path / "xdg"


@pytest.fixture
def sample_profile_yaml():
    return SAMPLE_PROFILE_YAML


@pytest.fixture
def sample_profile_text():
    return SAMPLE_PROFILE_TEXT


@pytest.fixture
def raw_result():
    return copy.deepcopy(RAW_RESULT)
