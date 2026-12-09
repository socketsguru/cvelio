from types import SimpleNamespace

import pytest

from cvelio import config


def test_home_and_path_respect_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config.home() == tmp_path / "cvelio"
    assert config.path() == tmp_path / "cvelio" / "config.yaml"


def test_load_handles_missing_corrupt_and_non_mapping_yaml(isolated_env):
    assert config.load() == {}

    config.path().parent.mkdir(parents=True, exist_ok=True)
    config.path().write_text("voice: [unclosed", encoding="utf-8")
    config.load.cache_clear()
    assert config.load() == {}

    config.path().write_text("- not\n- a\n- dict\n", encoding="utf-8")
    config.load.cache_clear()
    assert config.load() == {}

    config.path().write_text("env:\n  - invalid-list\nvoice: first\n", encoding="utf-8")
    config.load.cache_clear()
    assert config.load()["voice"] == "first"


def test_load_applies_env_defaults_without_overriding_shell(isolated_env, monkeypatch):
    monkeypatch.setenv("EXISTING_VAR", "from-shell")
    monkeypatch.delenv("FROM_CONFIG_VAR", raising=False)
    config.save({"env": {"EXISTING_VAR": "from-config", "FROM_CONFIG_VAR": 42}})

    data = config.load()
    assert data["env"]["FROM_CONFIG_VAR"] == 42
    assert config.os.environ["EXISTING_VAR"] == "from-shell"
    assert config.os.environ["FROM_CONFIG_VAR"] == "42"
    monkeypatch.delenv("FROM_CONFIG_VAR", raising=False)


def test_default_output_dir_precedence_and_fallbacks(isolated_env, monkeypatch, tmp_path):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setattr(config.Path, "home", lambda: fake_home)

    # Headless fallback when no Desktop directory exists
    assert config.default_output_dir() == fake_home / "cvelio"

    # Desktop directory exists -> ~/Desktop/cvelio
    desktop = fake_home / "Desktop"
    desktop.mkdir()
    assert config.default_output_dir() == desktop / "cvelio"

    # XDG_DESKTOP_DIR overrides default Desktop when it exists
    xdg_desk = tmp_path / "Escritorio"
    xdg_desk.mkdir()
    monkeypatch.setenv("XDG_DESKTOP_DIR", str(xdg_desk))
    assert config.default_output_dir() == xdg_desk / "cvelio"

    # config.yaml `output_dir` overrides Desktop
    custom_cfg = tmp_path / "from-config"
    config.save({"output_dir": str(custom_cfg)})
    assert config.default_output_dir() == custom_cfg

    # CVELIO_OUT overrides everything
    custom_env = tmp_path / "from-env"
    monkeypatch.setenv("CVELIO_OUT", str(custom_env))
    assert config.default_output_dir() == custom_env


def test_watermark_fill_defaults_and_reads_config(isolated_env):
    assert config.watermark_fill() == 0.8
    config.save({"watermark_fill": 0.3})
    assert config.watermark_fill() == 0.3
    config.save({"watermark_fill": "oops"})
    assert config.watermark_fill() == 0.8
    config.save({"watermark_fill": None})
    assert config.watermark_fill() == 0.8


def test_secret_prefers_the_environment(isolated_env, monkeypatch):
    monkeypatch.setenv("SOME_KEY", " abc ")
    assert config.secret("SOME_KEY", "some") == "abc"
    assert config.secret("ABSENT_KEY", "absent") == ""


def test_secret_reads_aws_ssm_with_custom_name_and_region(isolated_env, monkeypatch):
    config.save({
        "aws_ssm": {
            "prefix": "/team/keys/",
            "region": "us-west-2",
            "names": {"anthropic": "claude-key"},
        }
    })
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="  ssm-secret \n")

    monkeypatch.setattr(config.shutil, "which", lambda bin_name: "/usr/bin/aws" if bin_name == "aws" else None)
    monkeypatch.setattr(config.subprocess, "run", fake_run)

    assert config.secret("ANTHROPIC_API_KEY", "anthropic") == "ssm-secret"
    assert calls == [[
        "aws", "ssm", "get-parameter", "--with-decryption", "--no-cli-pager", "--output", "text",
        "--query", "Parameter.Value", "--name", "/team/keys/claude-key", "--region", "us-west-2",
    ]]


def test_secret_ssm_handles_missing_cli_env_override_and_nonzero_exit(isolated_env, monkeypatch):
    monkeypatch.setenv("CVELIO_SSM_PREFIX", "/env/prefix")
    monkeypatch.setattr(config.shutil, "which", lambda _name: None)
    assert config.secret("GEMINI_API_KEY", "gemini") == ""

    config.secret.cache_clear()
    monkeypatch.setattr(config.shutil, "which", lambda _name: "/usr/bin/aws")
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=1, stdout="ignored")

    monkeypatch.setattr(config.subprocess, "run", fake_run)
    assert config.secret("GEMINI_API_KEY", "gemini") == ""
    assert "--region" not in calls[0]
    assert "/env/prefix/gemini" in calls[0]


@pytest.mark.parametrize(("env_token", "gh_out", "git_out", "expected"), [
    ("env-tok", "gh-tok", "password=git-tok\n", "env-tok"),
    ("", "  gh-tok\n", "password=git-tok\n", "gh-tok"),
    ("", "\n", "protocol=https\nhost=github.com\nusername=ana\npassword=git=tok=1\n", "git=tok=1"),
    ("", "", "username=ana\n", ""),
])
def test_github_token_fallback_order(isolated_env, monkeypatch, env_token, gh_out, git_out, expected):
    if env_token:
        monkeypatch.setenv("GITHUB_TOKEN", env_token)
    monkeypatch.setattr(config.shutil, "which", lambda name: f"/usr/bin/{name}" if name in ("gh", "git") else None)

    def fake_run(cmd, **kwargs):
        if cmd[0] == "gh":
            return SimpleNamespace(returncode=0, stdout=gh_out)
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        return SimpleNamespace(returncode=0, stdout=git_out)

    monkeypatch.setattr(config.subprocess, "run", fake_run)
    assert config.github_token() == expected


def test_github_token_returns_empty_without_gh_or_git(isolated_env, monkeypatch):
    monkeypatch.setattr(config.shutil, "which", lambda _name: None)
    assert config.github_token() == ""
