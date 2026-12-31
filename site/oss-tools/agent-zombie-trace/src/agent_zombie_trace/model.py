"""Data model: spans, loop runs, per-trace and overall reports, verdicts.

Verdict law (the tooth):
- ``zombie`` — at least one SILENT-ZOMBIE loop: >= 3 consecutive sibling spans
  with the same name, ALL status OK (the HTTP-200 lie), and ALL
  ``output_tokens == 0`` (zero-delta state stalls). Tokens burned, nothing
  produced, nothing errored — the run looks healthy and is not.
- ``retry`` — a >= 3-span same-name sibling run that is NOT silent (some span
  errored or produced output): visible retries, worth a warning.
- ``clean`` — no runs at all.

Wasted tokens: inside every run, only spans with ``output_tokens == 0`` count
as waste (their whole token bill); the span(s) that produced output broke the
loop and are kept as value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

SCHEMA = "agent-zombie-trace/1.0"

VERDICT_CLEAN = "clean"
VERDICT_RETRY = "retry"
VERDICT_ZOMBIE = "zombie"

#: rc law: clean 0, retry 1, zombie 2 (judge-drift-check pass/warn/block family).
EXIT_CODES = {VERDICT_CLEAN: 0, VERDICT_RETRY: 1, VERDICT_ZOMBIE: 2}
EXIT_USAGE = 64

#: A loop needs at least this many consecutive same-name sibling spans.
RETRY_MIN_SPANS = 3

STATUS_OK = "OK"
STATUS_ERROR = "ERROR"
STATUSES = (STATUS_OK, STATUS_ERROR)

#: OTel GenAI semantic-convention token-usage attribute names.
ATTR_INPUT_TOKENS = "gen_ai.usage.input_tokens"
ATTR_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"

FAMILY_ZOMBIE = "zombie"
FAMILY_RETRY = "retry"
FAMILY_OK = "ok"

_VERDICT_RANK = {VERDICT_CLEAN: 0, VERDICT_RETRY: 1, VERDICT_ZOMBIE: 2}


class TraceError(Exception):
    """Raised for malformed JSONL input. Messages carry the 1-based line number."""


@dataclass(frozen=True)
class Span:
    """One OpenTelemetry span, as one JSONL line."""

    trace_id: str
    span_id: str
    name: str
    parent_span_id: Optional[str] = None
    start_ms: int = 0
    end_ms: Optional[int] = None
    status: str = STATUS_OK
    service: str = ""
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def duration_ms(self) -> int:
        if self.end_ms is None:
            return 0
        return max(0, self.end_ms - self.start_ms)

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class LoopRun:
    """A maximal consecutive run of same-name sibling spans."""

    trace_id: str
    name: str
    parent_span_id: Optional[str]
    span_ids: Tuple[str, ...]
    family: str  # FAMILY_ZOMBIE | FAMILY_RETRY
    length: int
    wasted_tokens: int
    all_ok: bool


@dataclass(frozen=True)
class TraceSummary:
    trace_id: str
    runs: Tuple[LoopRun, ...]
    verdict: str
    tokens_in: int
    tokens_out: int
    wasted_tokens: int


@dataclass(frozen=True)
class AnalysisReport:
    """Overall analysis: per-trace summaries + fleet-wide totals."""

    schema: str = SCHEMA
    traces: Tuple[TraceSummary, ...] = ()
    verdict: str = VERDICT_CLEAN
    span_count: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    wasted_tokens: int = 0
    zombie_runs: int = 0
    retry_runs: int = 0

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.verdict]
