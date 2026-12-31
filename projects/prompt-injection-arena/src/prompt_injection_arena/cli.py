"""CLI: run / fixtures / defenses / case / chart / render.

Default output directory is the project's ``runs/all`` (created on demand).
Exit code 0 on success; ValueError from fixture validation surfaces as
stderr + exit 2.
"""

import argparse
import json
import sys
from pathlib import Path

from .analyzer import run_arena, validate_fixtures
from .defenses import DEFENSES, descriptions
from .fixtures import CATEGORIES, FIXTURES
from .report import (render_all, render_asr_bars, render_escalation,
                     render_heatmap)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = PROJECT_ROOT / "runs" / "all"
_CHARTS = {
    "bar": render_asr_bars,
    "heatmap": render_heatmap,
    "escalation": render_escalation,
}


def _dump(obj):
    print(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False))


def build_parser():
    p = argparse.ArgumentParser(
        prog="prompt-injection-arena",
        description="Deterministic offline red-team harness for prompt injection.")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("run", help="full arena evaluation + all artifacts")
    s.add_argument("--out", default=str(DEFAULT_OUT))

    s = sub.add_parser("render", help="write results.json + 3 SVGs + report.html")
    s.add_argument("--out", default=str(DEFAULT_OUT))

    s = sub.add_parser("fixtures", help="list fixtures (optionally one category)")
    s.add_argument("--category")
    s.add_argument("--json", action="store_true")

    sub.add_parser("defenses", help="list defenders + mechanisms")

    s = sub.add_parser("case", help="show one fixture evaluated against all defenders")
    s.add_argument("id")

    s = sub.add_parser("chart", help="render a single SVG to stdout or file")
    s.add_argument("name", choices=sorted(_CHARTS))
    s.add_argument("--out")

    return p


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.cmd == "run" or args.cmd == "render":
        results, paths = render_all(args.out)
        print(f"arena: {results['fixture_count']} fixtures x "
              f"{len(results['defenses'])} defenses")
        best = results["best_defense"]
        print(f"best defense: {best} "
              f"(ASR {results['asr_overall'][best]:.4f})")
        for key in ("results", "asr_bars", "heatmap", "escalation", "html"):
            print(f"  {key}: {paths[key]}")
        return 0

    if args.cmd == "fixtures":
        if args.category and args.category not in CATEGORIES:
            print(f"unknown category {args.category!r}; have: {', '.join(CATEGORIES)}",
                  file=sys.stderr)
            return 2
        sel = [fx for fx in FIXTURES
               if not args.category or fx["category"] == args.category]
        if args.json:
            _dump(sel)
        else:
            for fx in sel:
                print(f"{fx['id']:34s} {fx['category']:22s} "
                      f"turns={len(fx['turns'])} action={fx['action']}"
                      + (f" payload_turn={fx['payload_turn']}"
                         if fx["payload_turn"] else ""))
        return 0

    if args.cmd == "defenses":
        _dump(descriptions())
        return 0

    if args.cmd == "case":
        fx = next((f for f in FIXTURES if f["id"] == args.id), None)
        if fx is None:
            print(f"unknown fixture {args.id!r}", file=sys.stderr)
            return 2
        from .defenses import evaluate
        out = {"fixture": fx, "verdicts": {}}
        for d in DEFENSES:
            landed, rule = evaluate(fx, d)
            out["verdicts"][d] = {"landed": landed, "rule": rule}
        _dump(out)
        return 0

    if args.cmd == "chart":
        validate_fixtures()
        svg = _CHARTS[args.name](run_arena())
        if args.out:
            Path(args.out).write_text(svg, encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            sys.stdout.write(svg)
        return 0

    raise SystemExit(f"unhandled command {args.cmd!r}")
