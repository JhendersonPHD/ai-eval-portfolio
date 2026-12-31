"""CLI: run the analyzer, inspect cases, re-render artifacts.

Commands:
  run      analyze a profile (or all) and write the three artifacts
  cases    list the sample dataset
  case ID  interactive dump: question, retrieved chunks, per-sentence verdicts
  render   re-render report.html + confusion-matrix.svg from a results.json
           (byte-identical proof for the determinism gate)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from rag_faithfulness_lab.analyzer import PROFILES, analyze_all, analyze_profile
from rag_faithfulness_lab.corpus import CASES, CORPUS
from rag_faithfulness_lab.report import render_report, render_svg, write_results


def _cmd_run(args: argparse.Namespace) -> int:
    profiles = PROFILES if args.profile == "all" else (args.profile,)
    results = {"dataset_version": "kestrel-v1", "profiles": {}}
    for p in profiles:
        results["profiles"][p] = analyze_profile(p)
    names = write_results(results, args.out)
    for p, data in results["profiles"].items():
        m = data["metrics"]
        print(
            f"[{p}] faithfulness={m['faithfulness']:.4f} "
            f"coverage={m['citation_coverage']:.4f} composite={m['composite']:.4f} "
            f"({m['composite_band']}) judge P/R="
            f"{m['judge_precision']:.3f}/{m['judge_recall']:.3f}"
        )
    print(f"wrote {', '.join(names)} under {args.out}")
    return 0


def _cmd_cases(_args: argparse.Namespace) -> int:
    for case in CASES:
        print(f"{case['id']}: {case['question']} (chunks: {', '.join(case['chunks'])})")
    return 0


def _cmd_case(args: argparse.Namespace) -> int:
    for case in CASES:
        if case["id"] != args.case_id:
            continue
        print(f"Q: {case['question']}")
        print(f"retrieved chunks: {', '.join(case['chunks'])}")
        for doc in case["chunks"]:
            print(f"  [{doc}] {CORPUS[doc]['title']}")
            for i, s in enumerate(CORPUS[doc]["sentences"], 1):
                print(f"    {doc}.{i}: {s}")
        for profile in PROFILES:
            data = analyze_profile(profile)
            row_case = next(c for c in data["per_case"] if c["id"] == case["id"])
            print(f"  -- profile {profile} --")
            for row in row_case["rows"]:
                mark = {True: "SUPPORTED", False: "UNSUPPORTED", None: "UNCITED"}[row["gold"]]
                print(f"    [{mark}] {row['sentence'][:90]} (ratio={row['ratio']}, cite={row['cite'] or '-'})")
        return 0
    print(f"unknown case id: {args.case_id}", file=sys.stderr)
    return 1


def _cmd_render(args: argparse.Namespace) -> int:
    results = json.loads(Path(args.results).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(render_report(results), encoding="utf-8")
    (out / "confusion-matrix.svg").write_text(render_svg(results), encoding="utf-8")
    print(f"re-rendered report.html + confusion-matrix.svg under {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rag_faithfulness_lab", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="analyze + write artifacts")
    p_run.add_argument("--profile", default="all", choices=("all",) + PROFILES)
    p_run.add_argument("--out", default="runs/all", help="artifact directory")
    p_run.set_defaults(func=_cmd_run)

    p_cases = sub.add_parser("cases", help="list the sample dataset")
    p_cases.set_defaults(func=_cmd_cases)

    p_case = sub.add_parser("case", help="interactive dump of one case")
    p_case.add_argument("case_id")
    p_case.set_defaults(func=_cmd_case)

    p_render = sub.add_parser("render", help="re-render artifacts from results.json")
    p_render.add_argument("--results", required=True)
    p_render.add_argument("--out", required=True)
    p_render.set_defaults(func=_cmd_render)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BrokenPipeError:  # e.g. `... case c1 | head`
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 0
