"""Command-line entry point: ``agent-zombie-trace``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from . import __version__
from .detect import analyze
from .fixtures import load_fixture_text, parse_jsonl
from .model import EXIT_CODES, EXIT_USAGE, TraceError
from .report import render_html, render_json


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # pragma: no cover - argparse internal hook
        raise _UsageError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="agent-zombie-trace",
        description=(
            "Audit OpenTelemetry agent traces (JSONL) for silent-zombie loops, "
            "retry loops, and zero-delta token burn, with a zero-CDN interactive "
            "span-waterfall HTML report."
        ),
    )
    parser.add_argument(
        "source",
        nargs="?",
        help='path to an OTel spans JSONL file, or "-" for stdin',
    )
    parser.add_argument("--fixture", action="store_true", help="use the bundled demo fixture")
    parser.add_argument("--out", metavar="PATH", help="write the interactive HTML report to PATH")
    parser.add_argument("--json-out", metavar="PATH", help="write the JSON summary twin to PATH")
    parser.add_argument("--version", action="version", version=f"agent-zombie-trace {__version__}")
    return parser


def _load_spans(source: Optional[str], use_fixture: bool):
    if use_fixture and source is not None:
        raise _UsageError("give either --fixture or a source path, not both")
    if use_fixture:
        return parse_jsonl(load_fixture_text())
    if source is None:
        raise _UsageError("provide a JSONL source path, '-' for stdin, or --fixture")
    if source == "-":
        text = sys.stdin.read()
    else:
        with open(source, "r", encoding="utf-8") as handle:
            text = handle.read()
    return parse_jsonl(text)


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def run(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI. Returns the exit code (0 clean, 1 retry, 2 zombie, 64 usage)."""
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except _UsageError as error:
        print(f"agent-zombie-trace: error: {error}", file=sys.stderr)
        return EXIT_USAGE

    try:
        spans = _load_spans(args.source, args.fixture)
        report = analyze(spans)
    except (_UsageError, TraceError, OSError, json.JSONDecodeError) as error:
        print(f"agent-zombie-trace: error: {error}", file=sys.stderr)
        return EXIT_USAGE

    if args.out:
        _write(args.out, render_html(report, spans))
    if args.json_out:
        _write(args.json_out, render_json(report, spans))

    trace_verdicts = ", ".join(f"{t.trace_id}={t.verdict}" for t in report.traces)
    print(
        f"{report.verdict.upper()}: {report.span_count} spans, "
        f"{report.zombie_runs} silent-zombie run(s), {report.retry_runs} retry run(s), "
        f"{report.wasted_tokens} wasted tokens [{trace_verdicts}]"
        + (f" | report {args.out}" if args.out else "")
    )
    return EXIT_CODES[report.verdict]


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
