import io
import json
import urllib.error

import pytest

from cvelio import llm
from cvelio.llm import PROVIDERS, LLMError, Provider, available, pick_model, pick_provider


def _http_error(status, detail):
    return urllib.error.HTTPError("http://test.invalid", status, "provider error", {}, io.BytesIO(detail))


def test_providers_only_include_supported_three():
    assert set(PROVIDERS) == {"anthropic", "gemini", "openrouter"}


def test_pick_provider_precedence_and_errors(isolated_env, monkeypatch):
    with pytest.raises(LLMError, match="No API key found"):
        pick_provider()

    with pytest.raises(LLMError, match="Unknown provider 'unknown'"):
        pick_provider("unknown")

    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY is not set"):
        pick_provider("anthropic")

    llm.config.secret.cache_clear()
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    monkeypatch.setenv("GEMINI_API_KEY", "gem-key")
    assert [p.name for p in available()] == ["gemini", "openrouter"]
    assert pick_provider() == PROVIDERS["gemini"]

    monkeypatch.setenv("CVELIO_PROVIDER", " openrouter ")
    assert pick_provider() == PROVIDERS["openrouter"]
    assert pick_provider("GEMINI") == PROVIDERS["gemini"]


def test_model_precedence(isolated_env, monkeypatch):
    assert pick_model(PROVIDERS["openrouter"]) == "anthropic/claude-opus-5.5"
    monkeypatch.setenv("CVELIO_MODEL", "global")
    monkeypatch.setenv("OPENROUTER_MODEL", "mine")
    assert pick_model(PROVIDERS["openrouter"]) == "mine"
    assert pick_model(PROVIDERS["anthropic"]) == "global"
    assert pick_model(PROVIDERS["openrouter"], "explicit") == "explicit"

    monkeypatch.delenv("CVELIO_MODEL")
    custom = Provider("custom", "CUSTOM_KEY", None, "https://example.invalid", "CUSTOM_BASE_URL")
    with pytest.raises(LLMError, match="has no default model"):
        pick_model(custom)


@pytest.mark.parametrize("status", [429, 500, 502, 503, 529])
def test_busy_provider_retries_twice_then_recovers(monkeypatch, status):
    outcomes = iter([_http_error(status, b"busy"), _http_error(status, b"busy"), io.BytesIO(b'{"ok": true}')])
    waits = []

    def open_request(request, timeout):
        item = next(outcomes)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(llm.urllib.request, "urlopen", open_request)
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    assert llm._post("http://test.invalid", {}, {"model": "test"}) == {"ok": True}
    assert waits == [4, 8]
    assert next(outcomes, None) is None


@pytest.mark.parametrize(("status", "expected_attempts", "detail"), [
    (402, 1, b"Insufficient credits"),
    (401, 1, b"Invalid key"),
    (503, 3, b"Still overloaded"),
])
def test_provider_reports_terminal_http_errors(monkeypatch, status, expected_attempts, detail):
    requests = []

    def open_request(request, timeout):
        requests.append(request)
        raise _http_error(status, detail)

    monkeypatch.setattr(llm.urllib.request, "urlopen", open_request)
    monkeypatch.setattr(llm.time, "sleep", lambda delay: None)
    with pytest.raises(llm.LLMError, match=f"HTTP {status}.*{detail.decode()}"):
        llm._post("http://test.invalid", {}, {})
    assert len(requests) == expected_attempts


@pytest.mark.parametrize(("failure", "message"), [
    (TimeoutError(), "timed out"),
    (urllib.error.URLError("offline"), "Could not reach"),
    (io.BytesIO(b"upstream proxy page"), "not valid JSON"),
    (io.BytesIO(b"[]"), "not a JSON object"),
])
def test_transport_failure_is_reported_as_llm_error(monkeypatch, failure, message):
    def open_request(request, timeout):
        if isinstance(failure, Exception):
            raise failure
        return failure

    monkeypatch.setattr(llm.urllib.request, "urlopen", open_request)
    with pytest.raises(llm.LLMError, match=message):
        llm._post("http://test.invalid", {}, {})


def test_post_allow_list_accepts_arrays_and_rejects_primitives(monkeypatch):
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: io.BytesIO(b'[{"id": 1}]'))
    assert llm._post("http://test.invalid", {}, {}, allow_list=True) == [{"id": 1}]

    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: io.BytesIO(b'"just a string"'))
    with pytest.raises(LLMError, match="not a JSON object"):
        llm._post("http://test.invalid", {}, {}, allow_list=True)


def test_complete_anthropic_filters_non_text_and_detects_max_tokens(isolated_env, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak-test")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example/v1/")
    captured = {}

    def fake_post(url, headers, payload):
        captured.update(url=url, headers=headers, payload=payload)
        return {
            "stop_reason": "end_turn",
            "content": [
                {"type": "thinking", "thinking": "hidden"},
                {"type": "text", "text": '{"a": '},
                {"type": "text", "text": "1}"},
            ],
        }

    monkeypatch.setattr(llm, "_post", fake_post)
    assert llm.complete("Sys", "Usr", PROVIDERS["anthropic"], "claude-opus-5-5") == '{"a": 1}'
    assert captured["url"] == "https://proxy.example/v1/messages"
    assert captured["headers"]["x-api-key"] == "ak-test"

    monkeypatch.setattr(llm, "_post", lambda *args: {"stop_reason": "max_tokens", "content": []})
    with pytest.raises(LLMError, match="ran out of output tokens"):
        llm.complete("Sys", "Usr", PROVIDERS["anthropic"], "claude-opus-5-5")


def test_complete_gemini_encodes_model_and_skips_thought_parts(isolated_env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gk-test")
    captured = {}

    def fake_post(url, headers, payload):
        captured.update(url=url, headers=headers, payload=payload)
        return {
            "candidates": [{
                "content": {
                    "parts": [
                        {"text": "internal thought", "thought": True},
                        {"inlineData": {"mimeType": "text/plain"}},
                        {"text": '{"ok": '},
                        {"text": "true}"},
                    ]
                }
            }]
        }

    monkeypatch.setattr(llm, "_post", fake_post)
    result = llm.complete("Sys", "Usr", PROVIDERS["gemini"], "models/gemini-3.8-flash")
    assert result == '{"ok": true}'
    assert captured["url"].endswith("/models%2Fgemini-3.8-flash:generateContent")
    assert captured["headers"] == {"x-goog-api-key": "gk-test"}
    assert captured["payload"]["generationConfig"] == {"responseMimeType": "application/json"}


def test_complete_openrouter_handles_none_content(isolated_env, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-test")
    monkeypatch.setattr(llm, "_post", lambda *args: {"choices": [{"message": {"content": None}}]})
    assert llm.complete("Sys", "Usr", PROVIDERS["openrouter"], "m") == ""


def test_incomplete_provider_envelope_has_clear_error(monkeypatch):
    monkeypatch.setattr(llm, "_post", lambda *args: {"choices": []})
    monkeypatch.setattr(llm, "api_key", lambda provider: "test")
    with pytest.raises(llm.LLMError, match="openrouter returned an incomplete completion"):
        llm.complete_json("System", "Prompt", llm.PROVIDERS["openrouter"], "test")


def test_nontext_completion_has_clear_error(monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda *args: ["unexpected content"])
    with pytest.raises(llm.LLMError, match="content that was not text"):
        llm.complete_json("System", "Prompt", llm.PROVIDERS["openrouter"], "test")


@pytest.mark.parametrize("second", ['```json\n{"answer": 1}\n```', "still invalid"])
def test_generation_retries_invalid_model_content_once(monkeypatch, second):
    responses = iter(["invalid first response", second])
    monkeypatch.setattr(llm, "complete", lambda *args: next(responses))
    args = "System", "Prompt", llm.PROVIDERS["openrouter"], "test"
    if second == "still invalid":
        with pytest.raises(llm.LLMError, match="did not return valid JSON"):
            llm.complete_json(*args)
    else:
        assert llm.complete_json(*args) == {"answer": 1}
    assert next(responses, None) is None
