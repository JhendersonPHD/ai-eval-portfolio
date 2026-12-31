"""Strict OTel-JSONL span loader + the bundled demo fixture.

Loader laws (pinned by tests):
- one JSON object per line; blank lines skipped; errors carry the 1-based line.
- required: ``trace_id``, ``span_id``, ``name`` — non-empty strings.
- optional: ``parent_span_id`` (str|null), ``service`` (str), ``start_ms``
  (int >= 0, default 0), ``end_ms`` (int >= start_ms or null), ``status``
  ("OK"|"ERROR", default "OK"), ``attributes`` dict with
  ``gen_ai.usage.input_tokens`` / ``gen_ai.usage.output_tokens`` (int >= 0,
  default 0).
- bools are NOT ints here; numeric strings are NOT coerced (strict law).
- duplicate ``(trace_id, span_id)`` is rejected with the second line number.
- an empty document (zero spans) is a TraceError.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List

from .model import ATTR_INPUT_TOKENS, ATTR_OUTPUT_TOKENS, STATUSES, Span, TraceError

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "otel_demo.jsonl"


def fixture_path() -> Path:
    return _FIXTURE


def load_fixture_text() -> str:
    return _FIXTURE.read_text(encoding="utf-8")


def load_fixture() -> List[Span]:
    return parse_jsonl(load_fixture_text())


def _req_str(obj: Any, key: str, line: int) -> str:
    if not isinstance(obj, dict):
        raise TraceError(f"line {line}: expected a JSON object")
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TraceError(f"line {line}: missing or empty {key!r}")
    return value


def _opt_str(obj: dict, key: str, line: int) -> Any:
    value = obj.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TraceError(f"line {line}: {key!r} must be a string or null")
    return value


def _int(value: Any, line: int, key: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TraceError(f"line {line}: {key!r} must be an int (bools rejected)")
    if value < 0:
        raise TraceError(f"line {line}: {key!r} must be >= 0")
    return value


def parse_jsonl(text: str) -> List[Span]:
    """Parse OTel span JSONL into frozen Span records (input order preserved)."""
    spans: List[Span] = []
    seen = set()
    for line_no, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as error:
            raise TraceError(f"line {line_no}: invalid JSON ({error.msg})") from error
        if not isinstance(obj, dict):
            raise TraceError(f"line {line_no}: expected a JSON object")
        trace_id = _req_str(obj, "trace_id", line_no)
        span_id = _req_str(obj, "span_id", line_no)
        name = _req_str(obj, "name", line_no)
        if (trace_id, span_id) in seen:
            raise TraceError(
                f"line {line_no}: duplicate span_id {span_id!r} in trace {trace_id!r}"
            )
        seen.add((trace_id, span_id))
        parent_span_id = _opt_str(obj, "parent_span_id", line_no)
        service = _opt_str(obj, "service", line_no)
        if service is None:
            service = ""
        start_ms = _int(obj.get("start_ms", 0), line_no, "start_ms")
        end_ms = obj.get("end_ms")
        if end_ms is not None:
            end_ms = _int(end_ms, line_no, "end_ms")
            if end_ms < start_ms:
                raise TraceError(f"line {line_no}: end_ms {end_ms} < start_ms {start_ms}")
        status = obj.get("status", "OK")
        if status not in STATUSES:
            raise TraceError(f"line {line_no}: status must be one of {list(STATUSES)}")
        attributes = obj.get("attributes", {})
        if not isinstance(attributes, dict):
            raise TraceError(f"line {line_no}: attributes must be an object")
        input_tokens = _int(attributes.get(ATTR_INPUT_TOKENS, 0), line_no, ATTR_INPUT_TOKENS)
        output_tokens = _int(attributes.get(ATTR_OUTPUT_TOKENS, 0), line_no, ATTR_OUTPUT_TOKENS)
        spans.append(
            Span(
                trace_id=trace_id,
                span_id=span_id,
                name=name,
                parent_span_id=parent_span_id,
                start_ms=start_ms,
                end_ms=end_ms,
                status=status,
                service=service,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        )
    if not spans:
        raise TraceError("no spans (empty document)")
    return spans
