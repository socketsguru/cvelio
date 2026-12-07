import base64
import io
import json
import urllib.error

import pytest
import yaml

from cvelio import enrich, llm, profile
from cvelio.llm import PROVIDERS, LLMError


def _http_error(code, url="https://api.github.com/test"):
    return urllib.error.HTTPError(url, code, "err", {}, io.BytesIO(b"fail"))


def test_get_sends_github_headers_and_decodes_json(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["timeout"] = timeout
        return io.BytesIO(b'{"login": "ana"}')

    monkeypatch.setattr(enrich.urllib.request, "urlopen", fake_urlopen)
    assert enrich._get("https://api.github.com/user", "tok123") == {"login": "ana"}
    assert captured["headers"]["Authorization"] == "Bearer tok123"
    assert captured["headers"]["Accept"] == "application/vnd.github+json"
    assert captured["headers"]["User-agent"] == "cvelio"


def test_paginate_handles_separators_multipage_cap_and_non_list(monkeypatch):
    # With MAX_REPOS high enough to need a second page, pagination advances to page=2
    monkeypatch.setattr(enrich, "MAX_REPOS", 60)
    calls = []

    def fake_get(url, token):
        calls.append(url)
        if url.endswith("&page=1"):
            return [{"id": i} for i in range(100)]
        return [{"id": 100}]

    monkeypatch.setattr(enrich, "_get", fake_get)
    items = enrich._paginate("https://api.github.com/user/repos?sort=pushed", "tok")
    assert len(items) == 101
    assert calls[0].endswith("?sort=pushed&per_page=100&page=1")
    assert calls[1].endswith("?sort=pushed&per_page=100&page=2")

    # Plain URL without '?' uses '?' separator, and non-list breaks cleanly
    plain_calls = []
    monkeypatch.setattr(enrich, "_get", lambda url, tok: plain_calls.append(url) or {"error": "nope"})
    assert enrich._paginate("https://api.github.com/items", "tok") == []
    assert plain_calls == ["https://api.github.com/items?per_page=100&page=1"]

    # Default MAX_REPOS=40 stops once len(items) >= MAX_REPOS * 2 (80)
    monkeypatch.setattr(enrich, "MAX_REPOS", 40)
    monkeypatch.setattr(enrich, "_get", lambda url, tok: [{"id": i} for i in range(100)])
    assert len(enrich._paginate("https://api.github.com/many", "tok")) == 100


def test_github_requires_token_and_reports_auth_errors(isolated_env, monkeypatch):
    monkeypatch.setattr(enrich.config, "github_token", lambda: "")
    with pytest.raises(LLMError, match="No GitHub token"):
        enrich.github()

    monkeypatch.setattr(enrich.config, "github_token", lambda: "bad-tok")
    monkeypatch.setattr(enrich, "_get", lambda url, tok: (_ for _ in ()).throw(_http_error(401, url)))
    with pytest.raises(LLMError, match="GitHub answered HTTP 401"):
        enrich.github()


def test_github_merges_user_and_org_repos_skips_forks_and_handles_partial_errors(monkeypatch):
    monkeypatch.setattr(enrich.config, "github_token", lambda: "gh-tok")
    readme_b64 = base64.b64encode(b"# Tarifa\nPayment gateway in Go.").decode()
    bad_readme_b64 = "!!!not-base64!!!"

    repo_a = {
        "full_name": "ana/tarifa", "url": "https://api.github.com/repos/ana/tarifa",
        "private": True, "archived": False, "fork": False, "stargazers_count": 3,
        "pushed_at": "2026-02-10T00:00:00Z", "description": "Billing API",
        "language": "Go", "topics": ["payments", "go"],
    }
    repo_fork = {
        "full_name": "ana/some-fork", "url": "https://api.github.com/repos/ana/some-fork",
        "private": False, "archived": False, "fork": True, "stargazers_count": 0,
        "pushed_at": "2026-03-01T00:00:00Z",
    }
    repo_org = {
        "full_name": "acme/mirna", "url": "https://api.github.com/repos/acme/mirna",
        "private": False, "archived": True, "fork": False, "stargazers_count": 12,
        "pushed_at": None, "description": None, "language": "Rust", "topics": [],
    }

    def fake_get(url, token):
        if url == "https://api.github.com/user":
            return {"login": "ana", "html_url": "https://github.com/ana"}
        if "user/repos" in url:
            return [repo_a, repo_fork]
        if "user/orgs" in url:
            return [{"login": ""}, {"login": "acme"}, {"login": "locked-org"}]
        if "orgs/acme/repos" in url:
            return [repo_org, repo_a]  # duplicate repo_a should deduplicate
        if "orgs/locked-org/repos" in url:
            raise _http_error(403, url)
        if url.endswith("/tarifa/languages"):
            return {"Go": 1000, "Shell": 200}
        if url.endswith("/tarifa/readme"):
            return {"content": readme_b64}
        if url.endswith("/mirna/languages"):
            raise _http_error(404, url)
        if url.endswith("/mirna/readme"):
            return {"content": bad_readme_b64}
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(enrich, "_get", fake_get)
    material = enrich.github()
    assert '<GITHUB_ACCOUNT login="ana" url="https://github.com/ana" organizations="acme, locked-org" />' in material
    assert "some-fork" not in material
    assert material.count('name="ana/tarifa"') == 1
    assert material.index('name="ana/tarifa"') < material.index('name="acme/mirna"')
    assert "visibility=\"private\"" in material and "Languages: Go, Shell" in material
    assert "# Tarifa\nPayment gateway in Go." in material
    assert 'archived="true"' in material and "Languages: Rust" in material


def test_github_tolerates_orgs_failure_and_rejects_empty_repo_list(monkeypatch):
    monkeypatch.setattr(enrich.config, "github_token", lambda: "gh-tok")

    def fake_get(url, token):
        if url == "https://api.github.com/user":
            return {"login": "ana", "html_url": "https://github.com/ana"}
        if "user/repos" in url:
            return [{"full_name": "ana/only-fork", "fork": True}]
        if "user/orgs" in url:
            raise _http_error(403, url)
        return []

    monkeypatch.setattr(enrich, "_get", fake_get)
    with pytest.raises(LLMError, match="no repositories"):
        enrich.github()


def test_prune_removes_noise_keys_and_empty_values_recursively():
    raw = {
        "name": "Ana",
        "profileImageUrl": "https://img",
        "trackingId": "123",
        "entityUrn": "urn:li:1",
        "logo": "x.png",
        "reactions": 5,
        "emptyStr": "",
        "emptyList": [],
        "emptyDict": {"photoUrl": "drop"},
        "count": 0,
        "active": False,
        "items": [{"title": "Lead", "picture": "a.jpg", "extra": None}, {}, ""],
    }
    assert enrich._prune(raw) == {
        "name": "Ana",
        "count": 0,
        "active": False,
        "items": [{"title": "Lead"}],
    }


def test_linkedin_requires_token_and_handles_empty_profile(isolated_env, monkeypatch):
    with pytest.raises(LLMError, match="No Apify token"):
        enrich.linkedin("https://www.linkedin.com/in/ana")

    enrich.config.secret.cache_clear()
    monkeypatch.setenv("APIFY_TOKEN", "apify-tok")
    responses = iter([io.BytesIO(b"[]"), io.BytesIO(b"[]")])
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: next(responses))
    with pytest.raises(LLMError, match="found no LinkedIn profile"):
        enrich.linkedin("https://www.linkedin.com/in/ana")


def test_linkedin_parses_apify_list_responses_and_string_or_dict_dates(isolated_env, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "apify-tok")
    profile_payload = [{"fullName": "Ana Torres", "headline": "Tech Lead", "profilePictureUrl": "https://img",
                        "contact": {"address": "44 River Path"}}]
    posts_payload = [
        {"postedAt": {"date": "2026-01-15T10:00:00Z"}, "content": "Shipped Go services. Ana Torres, 44 River Path, ana@example.test."},
        {"postedAt": "2026-01-10T08:30:00Z", "text": "Migrated Postgres cluster."},
        {"postedAt": None, "content": "   "},
        "not-a-dict",
    ]
    responses = iter([
        io.BytesIO(json.dumps(profile_payload).encode()),
        io.BytesIO(json.dumps(posts_payload).encode()),
    ])
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: next(responses))

    result = enrich.linkedin("https://www.linkedin.com/in/ana")
    assert "<LINKEDIN_PROFILE>" in result and "<LINKEDIN_POSTS>" in result
    assert "profilePictureUrl" not in result
    assert all(value not in result for value in ("Ana Torres", "44 River Path", "ana@example.test"))
    assert '"date": "2026-01-15"' in result and "Shipped Go services." in result
    assert '"date": "2026-01-10"' in result and "Migrated Postgres cluster." in result


def test_merge_evidence_preserves_distinct_archived_and_skips_junk():
    merged = enrich._merge_evidence([
        {
            "projects": [{"name": "mirna", "archived": False}, "not-a-dict", {"name": "   "}],
            "skills": ["Go", "Svelte", "  "],
            "facts": ["Led backend team"],
        },
        {
            "projects": [{"name": "mirna-sockets", "archived": True}, {"name": "MIRNA", "archived": False}],
            "skills": ["go", "Rust"],
            "facts": ["led backend team", "Spoke at GoConf"],
            "topics": ["Distributed systems"],
        },
    ])
    assert [p["name"] for p in merged["projects"]] == ["mirna", "mirna-sockets"]
    assert merged["skills"] == ["Go", "Svelte", "Rust"]
    assert merged["facts"] == ["Led backend team", "Spoke at GoConf"]
    assert merged["topics"] == ["Distributed systems"]


@pytest.mark.integration
def test_digest_batches_github_repos_and_writes_yaml(monkeypatch, tmp_path):
    profile_path = tmp_path / "profile.yaml"
    repos = "\n\n".join(f'<REPO name="ana/r{i}">desc {i}</REPO>' for i in range(6))
    material = '<GITHUB_ACCOUNT login="ana" />\n\n' + repos
    calls = []

    def fake_complete_json(system, user, provider, model):
        calls.append(user)
        idx = len(calls)
        return {"projects": [{"name": f"proj-{idx}"}], "skills": ["Go", f"Skill{idx}"]}

    monkeypatch.setattr(enrich, "complete_json", fake_complete_json)
    target, data = enrich.digest("github", material, profile.Redaction({"name": "Ana Torres"}),
                                 profile_path, PROVIDERS["anthropic"], "test")
    assert len(calls) == 2  # 5 repos in first batch + 1 in second
    assert 'name="[withheld]/r4"' in calls[0] and 'name="[withheld]/r5"' in calls[1]
    assert all('GITHUB_ACCOUNT' not in call for call in calls)
    assert target == tmp_path / "evidence" / "github.yaml"
    assert [p["name"] for p in data["projects"]] == ["proj-1", "proj-2"]
    assert data["skills"] == ["Go", "Skill1", "Skill2"]
    assert yaml.safe_load(target.read_text(encoding="utf-8")) == data


@pytest.mark.integration
def test_enrich_keeps_private_repo_career_evidence_and_restores_its_name_only_locally(monkeypatch, tmp_path):
    target_profile = tmp_path / "profile.yaml"
    material = (
        '<GITHUB_ACCOUNT login="candidate-handle" />\n'
        '<REPO name="candidate-handle/private-alpha" visibility="private">\n'
        'README: private-alpha uses Go and Redis. Contact: second@example.test.\n</REPO>'
    )
    data = {"name": "Ana Torres", "contact": {"email": "ana@example.test"},
            "summary": "Ana Torres builds Go services.", "private_values": ["Confidential Client"]}
    privacy = profile.Redaction(data)
    calls = []

    def digest(system, user, provider, model):
        calls.append(user)
        assert 'name="[repository-1]" visibility="private"' in user
        assert "uses Go and Redis" in user
        assert not any(value in user for value in
                       ("private-alpha", "candidate-handle", "Ana Torres", "@example.test", "Confidential Client"))
        return {"projects": [{"name": "[repository-1]", "summary": "Built an event-driven API in Go."}]}

    monkeypatch.setattr(enrich, "complete_json", digest)
    target, saved = enrich.digest("github", material, privacy, target_profile, PROVIDERS["anthropic"], "test")
    assert len(calls) == 1 and "candidate-handle/private-alpha" in target.read_text()
    assert saved["projects"][0]["visibility"] == "private"
    target_profile.write_text(yaml.safe_dump({**data, "experience": [{"company": "Rutalia"}]}))
    career, combined = profile.load(target_profile)
    _, shared = profile.for_tailoring(career, combined)
    assert "Built an event-driven API in Go." in shared
    assert "candidate-handle/private-alpha" not in shared


@pytest.mark.integration
def test_digest_single_call_for_linkedin_filters_keys(monkeypatch, tmp_path):
    profile_path = tmp_path / "profile.yaml"
    monkeypatch.setattr(
        enrich, "complete_json",
        lambda *args: {"facts": ["Award winner"], "skills": [], "ignored": ["noise"]},
    )
    target, data = enrich.digest("linkedin", "<LINKEDIN_PROFILE>{}</LINKEDIN_PROFILE>",
                                 profile.Redaction({"name": "Ana Torres"}), profile_path,
                                 PROVIDERS["gemini"], "test")
    assert target == tmp_path / "evidence" / "linkedin.yaml"
    assert data == {"facts": ["Award winner"]}


@pytest.mark.integration
def test_load_skips_corrupt_and_empty_evidence_files(tmp_path):
    profile_path = tmp_path / "profile.yaml"
    ev = tmp_path / "evidence"
    ev.mkdir()
    (ev / "a_bad.yaml").write_text("projects: [unclosed", encoding="utf-8")
    (ev / "b_empty.yaml").write_text("# comment only\n", encoding="utf-8")
    (ev / "c_github.yaml").write_text("skills: [Go]\n", encoding="utf-8")
    (ev / "d_linkedin.yaml").write_text("facts: [Speaker]\n", encoding="utf-8")

    text = enrich.load(profile_path)
    assert "evidence_from_c_github" in text and "evidence_from_d_linkedin" in text
    assert "a_bad" not in text and "b_empty" not in text
    assert text.index("evidence_from_c_github") < text.index("evidence_from_d_linkedin")
