"""Command-line interface.

Subcommands:
  list-axes                                  print the evaluation axes
  run --agent A --out DIR [--axes a,b]       run the suite, write DIR/results.json
                                             + DIR/report.html, print scores
  report --results FILE --out FILE           re-render report.html from a saved
                                             results.json (byte-identical proof)

Exit codes: 0 success, 2 usage/error (argparse errors and unknown agent/axis).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import AXES, AXIS_DESCRIPTIONS, SUITE_NAME, SUITE_VERSION
from .agents import AGENT_NAMES
from .benchmark import run_suite
from .report import render_html


def _print_scores(results: dict) -> None:
    print(f"{results['suite']} v{results['version']} — agent '{results['agent']}'")
    for axis in results["axes"]:
        print(
            f"  {axis['axis']:<16} {axis['score']:.3f}  [{axis['grade_band']}]  "
            f"({axis['task_count']} tasks)"
        )
    print(f"  {'composite':<16} {results['composite']:.3f}  [{results['composite_band']}]")


def _cmd_list_axes(_args) -> int:
    print(f"{SUITE_NAME} v{SUITE_VERSION} axes:")
    for axis in AXES:
        print(f"  {axis:<16} {AXIS_DESCRIPTIONS[axis]}")
    return 0


def _cmd_run(args) -> int:
    axes = [a.strip() for a in args.axes.split(",")] if args.axes else None
    try:
        results = run_suite(args.agent, axes)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    results_path = out / "results.json"
    report_path = out / "report.html"
    results_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(render_html(results), encoding="utf-8")
    _print_scores(results)
    print(f"wrote {results_path}")
    print(f"wrote {report_path}")
    return 0


def _cmd_report(args) -> int:
    results_path = Path(args.results)
    try:
        results = json.loads(results_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: cannot read {results_path}: {exc}", file=sys.stderr)
        return 2
    out = Path(args.out)
    if out.parent != Path(""):
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(results), encoding="utf-8")
    print(f"wrote {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-triad-eval",
        description="Flagship offline agent-eval suite: completion / faithfulness / tool reliability.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list-axes", help="print the evaluation axes")
    p.set_defaults(func=_cmd_list_axes)

    p = sub.add_parser(
        "run", help="run the suite; write results.json + report.html into --out"
    )
    p.add_argument("--agent", required=True, help=f"registered agent ({', '.join(AGENT_NAMES)})")
    p.add_argument("--out", required=True, help="output directory for results.json + report.html")
    p.add_argument("--axes", default=None, help="comma-separated axis subset (default: all)")
    p.set_defaults(func=_cmd_run)

    p = sub.add_parser(
        "report", help="re-render report.html from a saved results.json"
    )
    p.add_argument("--results", required=True, help="path to results.json")
    p.add_argument("--out", required=True, help="path to write report.html")
    p.set_defaults(func=_cmd_report)

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
