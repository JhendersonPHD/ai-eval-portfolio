"""Command-line entry point: ``cua-ruler-bench``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Optional, Sequence

from .fixtures import load_fixture
from .model import DEFAULT_PASS_THRESHOLD, DEFAULT_TOLERANCE, DEFAULT_WARN_THRESHOLD, EXIT_CODES, EXIT_USAGE, SessionError, evaluate
from .report import render_html, render_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cua-ruler-bench",
        description="Evaluate computer-use-agent grounding: Set-of-Marks label picks vs "
        "coordinate-ruler pixel clicks. Writes a zero-CDN HTML report with a Set-of-Marks "
        "overlay and a click-miss heatmap.",
    )
    parser.add_argument("session", nargs="?", help="session JSON path ('-' = stdin)")
    parser.add_argument("--fixture", action="store_true", help="evaluate the bundled demo fixture")
    parser.add_argument("--out", help="write the zero-CDN HTML report to this path")
    parser.add_argument("--json-out", help="write the JSON summary to this path")
    parser.add_argument("--tolerance", type=int, default=DEFAULT_TOLERANCE, help="hit tolerance in px (default 10)")
    parser.add_argument("--pass-threshold", type=float, default=DEFAULT_PASS_THRESHOLD, help="pass decision at >= this hit rate %% (default 90)")
    parser.add_argument("--warn-threshold", type=float, default=DEFAULT_WARN_THRESHOLD, help="warn decision at >= this hit rate %% (default 70)")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    return parser


def _read_session(args: argparse.Namespace) -> Any:
    if args.fixture:
        if args.session:
            raise SessionError("give either --fixture or a session path, not both")
        return load_fixture()
    if not args.session:
        raise SessionError("give a session JSON path, '-' for stdin, or --fixture")
    if args.session == "-":
        return json.load(sys.stdin)
    with open(args.session, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def run(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI. Returns the exit code (0 pass, 1 warn, 2 block, 64 usage)."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        from .model import __version__

        print(__version__)
        return 0
    try:
        raw = _read_session(args)
        report = evaluate(
            raw,
            tolerance=args.tolerance,
            pass_threshold=args.pass_threshold,
            warn_threshold=args.warn_threshold,
        )
    except (SessionError, OSError, json.JSONDecodeError, TypeError) as exc:
        print(f"cua-ruler-bench: {exc}", file=sys.stderr)
        return EXIT_USAGE
    html = render_html(report)
    payload = render_json(report)
    som = report.stats["som"]
    rul = report.stats["ruler"]
    print(
        f"{report.decision.upper()}: {report.suite} | {report.total_hits}/{report.total_trials} hits "
        f"({report.hit_rate}%) | som {som.hit_rate}% ({som.hits}/{som.trials}) "
        f"ruler {rul.hit_rate}% ({rul.hits}/{rul.trials}) | tolerance {report.tolerance}px"
    )
    try:
        if args.out:
            _write(args.out, html)
        if args.json_out:
            _write(args.json_out, payload)
    except OSError as exc:
        print(f"cua-ruler-bench: {exc}", file=sys.stderr)
        return EXIT_USAGE
    return EXIT_CODES[report.decision]


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
