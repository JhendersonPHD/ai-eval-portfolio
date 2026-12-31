"""Trace loading plus OpenAI-compatible endpoint streaming."""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .model import ParsedTrace, TraceRow, parse_trace_text

FIXTURES = Path(__file__).resolve().parent / "fixtures"

DEMO_PROMPTS = (
    "Summarize the fleet health report in three bullets.",
    "Explain what a KV cache is to a new engineer.",
    "List the SLO metrics this tool benchmarks.",
    "Write a haiku about prefix caching.",
    "Compare TTFT and TPOT as user-facing metrics.",
    "Draft a release note for a serving-stack upgrade.",
    "Translate 'goodput per dollar' into French.",
    "Propose three ways to cut time-to-first-token.",
)


def load_trace(path: Any) -> ParsedTrace:
    """Read and parse a JSONL trace file."""
    return parse_trace_text(Path(path).read_text(encoding="utf-8"))


def load_fixture() -> ParsedTrace:
    """Parse the bundled demo fixture."""
    return load_trace(FIXTURES / "demo_trace.jsonl")


def build_payload(model: str, prompt: str, max_tokens: int) -> Dict[str, Any]:
    """Chat-completions request body for one prompt (streaming)."""
    return {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "max_tokens": max_tokens,
        "stream_options": {"include_usage": True},
    }


def parse_sse_line(line: str) -> Optional[str]:
    """Extract a content delta from one SSE line; ``None`` for non-content lines."""
    stripped = line.strip()
    if not stripped or stripped.startswith(":"):
        return None
    if not stripped.startswith("data:"):
        return None
    data = stripped[len("data:") :].strip()
    if not data or data == "[DONE]":
        return None
    try:
        obj = json.loads(data)
    except json.JSONDecodeError:
        return None
    choices = obj.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    delta = choices[0].get("delta")
    if not isinstance(delta, dict):
        return None
    content = delta.get("content")
    return content if isinstance(content, str) and content else None


def stream_chat(
    endpoint: str, payload: Dict[str, Any], timeout: float = 120.0
) -> Tuple[float, float, str, Optional[Dict[str, Any]]]:
    """POST one streaming chat completion.

    Returns ``(ttft_ms, latency_ms, text, usage)``. ``time.monotonic`` is the
    only clock in this code path; endpoint mode is the sole non-deterministic
    surface of the package.
    """
    url = endpoint.rstrip("/") + "/chat/completions"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, allow_nan=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = time.monotonic()
    ttft: Optional[float] = None
    chunks: List[str] = []
    usage: Optional[Dict[str, Any]] = None
    with urllib.request.urlopen(request, timeout=timeout) as response:
        for raw in response:
            line = raw.decode("utf-8", "replace")
            delta = parse_sse_line(line)
            if delta is not None and ttft is None:
                ttft = (time.monotonic() - started) * 1000.0
            if delta is not None:
                chunks.append(delta)
            stripped = line.strip()
            if stripped.startswith("data:"):
                data = stripped[len("data:") :].strip()
                if data and data != "[DONE]":
                    try:
                        obj = json.loads(data)
                    except json.JSONDecodeError:
                        obj = None
                    if isinstance(obj, dict) and isinstance(obj.get("usage"), dict):
                        usage = obj["usage"]
    finished = time.monotonic()
    if ttft is None:
        ttft = (finished - started) * 1000.0
    return ttft, (finished - started) * 1000.0, "".join(chunks), usage


def rows_from_endpoint(
    endpoint: str,
    model: str,
    prompts: int,
    max_tokens: int,
    timeout: float = 120.0,
) -> ParsedTrace:
    """Run ``prompts`` demo prompts against an endpoint; build trace rows.

    Token counts come from server-reported ``usage`` when present, otherwise
    word-count estimates. KV pressure is reported as 0 (endpoints rarely
    expose KV residency); the RFC1918 host is scrubbed later by the report.
    """
    host = urllib.parse.urlsplit(endpoint).hostname or "endpoint"
    rows: List[TraceRow] = []
    for index in range(1, max(1, prompts) + 1):
        prompt = DEMO_PROMPTS[(index - 1) % len(DEMO_PROMPTS)]
        ttft, latency, text, usage = stream_chat(
            endpoint, build_payload(model, prompt, max_tokens), timeout=timeout
        )
        usage = usage or {}
        details = usage.get("prompt_tokens_details") or {}
        prompt_tokens = usage.get("prompt_tokens") or max(1, len(prompt.split()))
        cached = details.get("cached_tokens") or 0
        output_tokens = usage.get("completion_tokens") or max(1, len(text.split()))
        rows.append(
            TraceRow(
                request_id="e%03d" % index,
                host=host,
                model=model,
                prompt_tokens=int(prompt_tokens),
                output_tokens=int(output_tokens),
                cached_tokens=int(cached),
                ttft_ms=round(ttft, 1),
                latency_ms=round(latency, 1),
                kv_cache_used=0.0,
                kv_cache_total=1.0,
            )
        )
    return ParsedTrace(rows=tuple(rows), zoo=(), blank_lines=0)