"""Command-line entry point: ``judge-drift-check``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from . import __version__
from .fixtures import load_fixture_parsed
from .metrics import JudgmentSetError, evaluate, parse_judgment_set
from .model import BOOTSTRAP_SEED
from .report import render_html, render_json, render_summary_html

EXIT_CODES = {"pass": 0, "warn": 1, "block": 2}
EXIT_USAGE = 64


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # pragma: no cover - argparse internal hook
        raise _UsageError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="judge-drift-check",
        description=(
            "Measure LLM-judge drift: A/B position-swap flips, verbosity bias, and "
            "Krippendorff alpha, with a zero-CDN interactive HTML report."
        ),
    )
    parser.add_argument(
        "source",
        nargs="?",
        help='path to a judgments JSON file, or "-" for stdin',
    )
    parser.add_argument("--fixture", action="store_true", help="use the bundled demo fixture instead of a source file")
    parser.add_argument("--out", metavar="PATH", help="write the interactive HTML report to PATH")
    parser.add_argument("--json-out", metavar="PATH", help="write the JSON summary to PATH")
    parser.add_argument(
        "--summary-out",
        metavar="PATH",
        help="write the zero-CDN agreement summary chart (forest plot + pair table) to PATH",
    )
    parser.add_argument(
        "--bootstrap",
        type=int,
        default=0,
        metavar="N",
        help="item-level bootstrap resamples for the alpha confidence interval (0 disables)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=BOOTSTRAP_SEED,
        metavar="N",
        help=f"RNG seed for --bootstrap (default {BOOTSTRAP_SEED})",
    )
    parser.add_argument("--version", action="version", version=f"judge-drift-check {__version__}")
    return parser


def _load_source(source: Optional[str], use_fixture: bool):
    if use_fixture:
        return load_fixture_parsed()
    if source is None:
        raise _UsageError("provide a JSON source path, '-' for stdin, or --fixture")
    if source == "-":
        data = json.load(sys.stdin)
    else:
        with open(source, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    return parse_judgment_set(data)


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def run(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI. Returns the process exit code (0 pass, 1 warn, 2 block, 64 usage)."""
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except _UsageError as error:
        print(f"judge-drift-check: error: {error}", file=sys.stderr)
        return EXIT_USAGE

    if args.bootstrap < 0:
        print("judge-drift-check: error: --bootstrap must be >= 0", file=sys.stderr)
        return EXIT_USAGE

    try:
        items, judgments = _load_source(args.source, args.fixture)
        report = evaluate(items, judgments, bootstraps=args.bootstrap, seed=args.seed)
    except (_UsageError, JudgmentSetError) as error:
        print(f"judge-drift-check: error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except (OSError, json.JSONDecodeError) as error:
        print(f"judge-drift-check: error: {error}", file=sys.stderr)
        return EXIT_USAGE

    if args.out:
        _write(args.out, render_html(report))
    if args.json_out:
        _write(args.json_out, render_json(report))
    if args.summary_out:
        _write(args.summary_out, render_summary_html(report))

    position = report.position
    alpha = report.reliability.alpha
    alpha_text = f"{alpha:.3f} {report.reliability.band}" if alpha is not None else report.reliability.band
    rate_text = f"{position.flip_rate:.1%}" if position.flip_rate is not None else "n/a"
    verb_signals = sum(1 for s in report.signals if s.code.startswith("VERB"))
    extras = ""
    if report.bootstrap is not None and report.bootstrap.low is not None and report.bootstrap.high is not None:
        extras += (
            f", alpha {report.bootstrap.level:.0%} CI "
            f"[{report.bootstrap.low:.3f}, {report.bootstrap.high:.3f}]"
        )
    kappas = [pair.kappa for pair in report.agreement if pair.kappa is not None]
    if kappas:
        extras += f", mean kappa {sum(kappas) / len(kappas):.3f}"
    deltas = [abs(row.alpha_delta) for row in report.rubrics if row.alpha_delta is not None]
    if deltas:
        extras += f", rubric max-delta {max(deltas):.3f}"
    print(
        f"{report.decision.upper()}: {position.pairs} swap pairs, {position.flips} flips ({rate_text}), "
        f"alpha {alpha_text}{extras}, verbosity signals {verb_signals} | score {report.score}"
        + (f" | report {args.out}" if args.out else "")
        + (f" | summary {args.summary_out}" if args.summary_out else "")
    )
    return EXIT_CODES[report.decision]


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
