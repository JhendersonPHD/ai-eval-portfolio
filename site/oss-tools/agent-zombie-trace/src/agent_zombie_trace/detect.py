"""Loop detection: retry runs, zero-delta runs, silent-zombie loops, waste.

Laws (all pinned by tests):
- siblings = spans sharing the same ``parent_span_id`` within one trace
  (``None`` parents are the root sibling group).
- a RUN is a maximal consecutive group of same-name siblings once sorted by
  ``(start_ms, span_id)``; runs of length < RETRY_MIN_SPANS never fire.
- family: SILENT ZOMBIE iff the run is length >= RETRY_MIN_SPANS, every span
  has status OK, and every span has ``output_tokens == 0``; otherwise RETRY.
- wasted tokens: only zero-output spans in a run count (their whole token
  bill); output-producing spans are kept as value.
- trace verdict = worst run family (zombie > retry > clean); overall verdict =
  worst trace verdict.
- deterministic: analyze() never mutates its input; two calls over shuffled
  input order produce identical trace/run content (runs sort by
  trace_id/name/span_ids; traces keep first-appearance order, so the trace
  ORDER may follow the shuffled input — compare canonically).
"""

from __future__ import annotations

from typing import Dict, List, Sequence

from .model import (
    FAMILY_RETRY,
    FAMILY_ZOMBIE,
    RETRY_MIN_SPANS,
    STATUS_OK,
    VERDICT_CLEAN,
    VERDICT_RETRY,
    VERDICT_ZOMBIE,
    _VERDICT_RANK,
    AnalysisReport,
    LoopRun,
    Span,
    TraceSummary,
)


def _classify(trace_id: str, parent: object, group: Sequence[Span]) -> LoopRun:
    all_ok = all(s.status == STATUS_OK for s in group)
    zero_delta = all(s.output_tokens == 0 for s in group)
    wasted = sum(s.tokens for s in group if s.output_tokens == 0)
    family = FAMILY_ZOMBIE if (all_ok and zero_delta) else FAMILY_RETRY
    return LoopRun(
        trace_id=trace_id,
        name=group[0].name,
        parent_span_id=parent if isinstance(parent, str) else None,
        span_ids=tuple(s.span_id for s in group),
        family=family,
        length=len(group),
        wasted_tokens=wasted,
        all_ok=all_ok,
    )


def detect_runs(trace_id: str, spans: Sequence[Span]) -> List[LoopRun]:
    """Maximal same-name sibling runs of length >= RETRY_MIN_SPANS, sorted."""
    groups: Dict[object, List[Span]] = {}
    for span in spans:
        groups.setdefault(span.parent_span_id, []).append(span)
    runs: List[LoopRun] = []
    for parent, group in groups.items():
        ordered = sorted(group, key=lambda s: (s.start_ms, s.span_id))
        current = [ordered[0]]
        for span in ordered[1:]:
            if span.name == current[-1].name:
                current.append(span)
            else:
                if len(current) >= RETRY_MIN_SPANS:
                    runs.append(_classify(trace_id, parent, current))
                current = [span]
        if len(current) >= RETRY_MIN_SPANS:
            runs.append(_classify(trace_id, parent, current))
    runs.sort(key=lambda r: (r.trace_id, r.name, r.span_ids[0]))
    return runs


def _trace_verdict(runs: Sequence[LoopRun]) -> str:
    if any(r.family == FAMILY_ZOMBIE for r in runs):
        return VERDICT_ZOMBIE
    if runs:
        return VERDICT_RETRY
    return VERDICT_CLEAN


def analyze(spans: Sequence[Span]) -> AnalysisReport:
    """Group spans by trace, detect loop runs, roll up totals and verdicts."""
    by_trace: Dict[str, List[Span]] = {}
    order: List[str] = []
    for span in spans:
        if span.trace_id not in by_trace:
            by_trace[span.trace_id] = []
            order.append(span.trace_id)
        by_trace[span.trace_id].append(span)

    traces: List[TraceSummary] = []
    for trace_id in order:
        trace_spans = by_trace[trace_id]
        runs = detect_runs(trace_id, trace_spans)
        traces.append(
            TraceSummary(
                trace_id=trace_id,
                runs=tuple(runs),
                verdict=_trace_verdict(runs),
                tokens_in=sum(s.input_tokens for s in trace_spans),
                tokens_out=sum(s.output_tokens for s in trace_spans),
                wasted_tokens=sum(r.wasted_tokens for r in runs),
            )
        )

    verdict = VERDICT_CLEAN
    for trace in traces:
        if _VERDICT_RANK[trace.verdict] > _VERDICT_RANK[verdict]:
            verdict = trace.verdict

    zombie_runs = sum(1 for t in traces for r in t.runs if r.family == FAMILY_ZOMBIE)
    retry_runs = sum(1 for t in traces for r in t.runs if r.family == FAMILY_RETRY)
    return AnalysisReport(
        traces=tuple(traces),
        verdict=verdict,
        span_count=len(spans),
        tokens_in=sum(s.input_tokens for s in spans),
        tokens_out=sum(s.output_tokens for s in spans),
        wasted_tokens=sum(t.wasted_tokens for t in traces),
        zombie_runs=zombie_runs,
        retry_runs=retry_runs,
    )


def span_families(report: AnalysisReport) -> Dict[str, str]:
    """Map span_id -> family ("zombie"|"retry"|"ok") for report rendering."""
    families: Dict[str, str] = {}
    for trace in report.traces:
        for run in trace.runs:
            for span_id in run.span_ids:
                families[span_id] = run.family
    return families
