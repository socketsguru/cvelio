import io
import urllib.error

import pytest

from cvelio import llm


def _http_error(status, detail):
    return urllib.error.HTTPError("http://test.invalid", status, "provider error", {}, io.BytesIO(detail))


@pytest.mark.parametrize("status", [429, 503, 529])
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
