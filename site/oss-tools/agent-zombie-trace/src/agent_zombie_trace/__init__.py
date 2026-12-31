"""agent-zombie-trace — catch silent-zombie token burn in OTel agent traces.

Zero dependencies, stdlib only, deterministic. Public API::

    from agent_zombie_trace import load_fixture, analyze, render_html, render_json

    spans = load_fixture()
    report = analyze(spans)
    print(report.verdict, report.exit_code, report.wasted_tokens)
    open("report.html", "w").write(render_html(report, spans))
"""

from __future__ import annotations

from .detect import analyze, detect_runs, span_families
from .fixtures import fixture_path, load_fixture, load_fixture_text, parse_jsonl
from .model import (
    ATTR_INPUT_TOKENS,
    ATTR_OUTPUT_TOKENS,
    EXIT_CODES,
    EXIT_USAGE,
    FAMILY_OK,
    FAMILY_RETRY,
    FAMILY_ZOMBIE,
    RETRY_MIN_SPANS,
    SCHEMA,
    STATUS_ERROR,
    STATUS_OK,
    VERDICT_CLEAN,
    VERDICT_RETRY,
    VERDICT_ZOMBIE,
    AnalysisReport,
    LoopRun,
    Span,
    TraceError,
    TraceSummary,
)
from .report import render_html, render_json

__version__ = "0.1.0"

__all__ = [
    "ATTR_INPUT_TOKENS",
    "ATTR_OUTPUT_TOKENS",
    "EXIT_CODES",
    "EXIT_USAGE",
    "FAMILY_OK",
    "FAMILY_RETRY",
    "FAMILY_ZOMBIE",
    "RETRY_MIN_SPANS",
    "SCHEMA",
    "STATUS_ERROR",
    "STATUS_OK",
    "VERDICT_CLEAN",
    "VERDICT_RETRY",
    "VERDICT_ZOMBIE",
    "AnalysisReport",
    "LoopRun",
    "Span",
    "TraceError",
    "TraceSummary",
    "__version__",
    "analyze",
    "detect_runs",
    "fixture_path",
    "load_fixture",
    "load_fixture_text",
    "parse_jsonl",
    "render_html",
    "render_json",
    "span_families",
]
