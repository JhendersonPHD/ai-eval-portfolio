"""W330 pins: mocked OpenAI-compatible streaming SSE -> TTFT/TPOT accuracy.

Audits the endpoint adapter (``parse_sse_line`` / ``stream_chat`` /
``rows_from_endpoint`` in ``kv_slo_bench.trace``) against the local Toad
pool's OpenAI-compatible schema (vLLM-style ``chat.completion.chunk``
deltas + ``stream_options.include_usage`` final chunk), fully offline:
fake monotonic clock + fake ``urlopen``, zero network, zero RFC1918
(hostname-only endpoints).

Stream timing law pinned here: TTFT = first NON-EMPTY content delta
(the Toad/vLLM role-first chunk carries ``content: ""`` and must NOT
capture TTFT); latency = full stream duration; TPOT =
``(latency - ttft) / (output_tokens - 1)`` rounded to 2 decimals.
"""

import json
import time
import urllib.request

import fixtures  # noqa: F401  (sys.path bootstrap for src/)

from kv_slo_bench.metrics import tpot_ms
from kv_slo_bench.trace import (
    DEMO_PROMPTS,
    build_payload,
    parse_sse_line,
    rows_from_endpoint,
    stream_chat,
)

MODEL = "qwen4-35b-a3b"
ENDPOINT = "http://windtoad:18220/v1"
_CHUNK_ID = "chatcmpl-w330mock"

_USAGE = {
    "prompt_tokens": 24,
    "completion_tokens": 8,
    "total_tokens": 32,
    "prompt_tokens_details": {"cached_tokens": 16},
}


def _chunk_line(delta, finish_reason=None):
    obj = {
        "id": _CHUNK_ID,
        "object": "chat.completion.chunk",
        "model": MODEL,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    return "data: " + json.dumps(obj)


def _usage_line():
    obj = {
        "id": _CHUNK_ID,
        "object": "chat.completion.chunk",
        "model": MODEL,
        "choices": [],
        "usage": _USAGE,
    }
    return "data: " + json.dumps(obj)


def _toad_stream():
    """vLLM-shaped stream with per-line arrival delays (seconds).

    Timeline: comment keep-alive +0.010, blank +0.002, role-first chunk
    (content "") +0.030, tokens "Hel"/"lo,"/" world" +0.012/+0.020/
    +0.015, finish chunk +0.005, usage chunk +0.004, [DONE] +0.002.
    Law: ttft 54.0 ms (first NON-EMPTY content), latency 100.0 ms,
    text "Hello, world", usage captured from the empty-choices chunk.
    """
    return [
        (": keep-alive", 0.010),
        ("", 0.002),
        (_chunk_line({"role": "assistant", "content": ""}), 0.030),
        (_chunk_line({"content": "Hel"}), 0.012),
        (_chunk_line({"content": "lo,"}), 0.020),
        (_chunk_line({"content": " world"}), 0.015),
        (_chunk_line({}, finish_reason="stop"), 0.005),
        (_usage_line(), 0.004),
        ("data: [DONE]", 0.002),
    ]


def _no_usage_stream():
    return [e for e in _toad_stream() if '"usage"' not in e[0]]


class _FakeClock:
    """Deterministic monotonic clock; advances only when the stream yields."""

    def __init__(self, start=5000.0):
        self.now = start

    def monotonic(self):
        return self.now


def _install(monkeypatch, events, start=5000.0):
    """Patch ``time.monotonic`` + ``urllib.request.urlopen``; capture request."""
    clock = _FakeClock(start)
    captured = {}

    class _FakeResponse:
        def __iter__(self):
            for line, delay in events:
                clock.now += delay
                yield line.encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def _fake_urlopen(request, timeout=None):
        captured["request"] = request
        captured["timeout"] = timeout
        return _FakeResponse()

    monkeypatch.setattr(time, "monotonic", clock.monotonic)
    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    return clock, captured


# --- E1-E4: stream_chat timing laws -------------------------------------------


def test_e1_ttft_latency_text_usage_from_mocked_stream(monkeypatch):
    _install(monkeypatch, _toad_stream())
    ttft, latency, text, usage = stream_chat(ENDPOINT, build_payload(MODEL, "p", 64))
    assert round(ttft, 1) == 54.0  # first NON-EMPTY content delta, not 42.0
    assert round(latency, 1) == 100.0
    assert text == "Hello, world"
    assert usage == _USAGE


def test_e2_empty_content_delta_is_not_a_token(monkeypatch):
    # Toad/vLLM role-first chunk carries content "" -- must NOT capture TTFT.
    assert parse_sse_line(_chunk_line({"role": "assistant", "content": ""})) is None
    _install(monkeypatch, _toad_stream())
    ttft, _latency, _text, _usage = stream_chat(ENDPOINT, build_payload(MODEL, "p", 64))
    assert round(ttft, 1) == 54.0  # NOT 42.0 (the role-chunk instant)


def test_e3_usage_chunk_captured_without_text(monkeypatch):
    assert parse_sse_line(_usage_line()) is None  # empty choices -> no delta
    _install(monkeypatch, _toad_stream())
    _ttft, _latency, text, usage = stream_chat(ENDPOINT, build_payload(MODEL, "p", 64))
    assert usage == _USAGE
    assert text == "Hello, world"  # usage chunk contributes no text


def test_e4_contentless_stream_ttft_falls_back_to_latency(monkeypatch):
    _install(
        monkeypatch,
        [
            (_chunk_line({"role": "assistant"}), 0.020),
            (_chunk_line({}, finish_reason="stop"), 0.010),
            ("data: [DONE]", 0.005),
        ],
    )
    ttft, latency, text, usage = stream_chat(ENDPOINT, build_payload(MODEL, "p", 64))
    assert round(ttft, 1) == 35.0
    assert round(latency, 1) == 35.0
    assert text == ""
    assert usage is None


def test_e5_rows_from_endpoint_toad_schema_row_law(monkeypatch):
    _install(monkeypatch, _toad_stream())
    parsed = rows_from_endpoint(ENDPOINT, MODEL, 1, 64)
    assert len(parsed.rows) == 1
    row = parsed.rows[0]
    assert row.request_id == "e001"
    assert row.host == "windtoad"  # hostname only, zero RFC1918
    assert row.model == MODEL
    assert row.prompt_tokens == 24  # server-reported usage wins
    assert row.output_tokens == 8
    assert row.cached_tokens == 16  # prompt_tokens_details.cached_tokens
    assert row.ttft_ms == 54.0  # rounded to 1 decimal
    assert row.latency_ms == 100.0
    assert row.kv_cache_used == 0.0
    assert row.kv_cache_total == 1.0


def test_e6_tpot_end_to_end_from_mocked_stream(monkeypatch):
    _install(monkeypatch, _toad_stream())
    row = rows_from_endpoint(ENDPOINT, MODEL, 1, 64).rows[0]
    # (latency - ttft) / (output_tokens - 1) = 46.0 / 7 = 6.57 (2-dp law)
    assert tpot_ms(row) == 6.57


def test_e7_missing_usage_falls_back_to_word_counts(monkeypatch):
    _install(monkeypatch, _no_usage_stream())
    row = rows_from_endpoint(ENDPOINT, MODEL, 1, 64).rows[0]
    assert row.prompt_tokens == len(DEMO_PROMPTS[0].split())  # == 8 words
    assert row.output_tokens == len("Hello, world".split())  # == 2 words
    assert row.cached_tokens == 0


def test_e8_prompt_cycling_law(monkeypatch):
    _install(monkeypatch, _no_usage_stream())
    parsed = rows_from_endpoint(ENDPOINT, MODEL, 9, 64)
    assert len(parsed.rows) == 9
    assert [r.request_id for r in parsed.rows] == ["e%03d" % i for i in range(1, 10)]
    # request 9 cycles back to DEMO_PROMPTS[(9-1) % 8] == DEMO_PROMPTS[0]
    assert parsed.rows[8].prompt_tokens == parsed.rows[0].prompt_tokens


# --- E9-E10: request + line-parsing edge laws -------------------------------------


def test_e9_request_url_payload_and_header_law(monkeypatch):
    _clock, captured = _install(monkeypatch, _toad_stream())
    stream_chat(ENDPOINT + "/", build_payload(MODEL, "p", 64), timeout=7.5)
    req = captured["request"]
    assert req.full_url == "http://windtoad:18220/v1/chat/completions"
    assert "192.168" not in req.full_url  # zero RFC1918 literals
    assert captured["timeout"] == 7.5
    assert req.get_header("Content-type") == "application/json"
    payload = json.loads(req.data.decode("utf-8"))
    assert payload == build_payload(MODEL, "p", 64)
    assert payload["stream"] is True
    assert payload["stream_options"] == {"include_usage": True}


def test_e10_parse_sse_line_toad_edge_laws():
    line = 'data:{"choices":[{"delta":{"content":"x"}}]}'
    assert parse_sse_line(line) == "x"  # no space after data:
    assert parse_sse_line("data:[DONE]") is None
    assert parse_sse_line('data: {"choices":[{"delta":{"content":42}}]}') is None
    assert parse_sse_line('data: {"choices":[{"delta":{"content":null}}]}') is None
    assert parse_sse_line("id: 7") is None  # non-data SSE field
    assert parse_sse_line('data: {"choices":[{"delta":{"content":" "}}]}') == " "