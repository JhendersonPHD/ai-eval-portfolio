"""jepa-occlusion-probe command-line entry point."""

import argparse
import json
import sys
from typing import Any, Optional, Sequence

from .fixtures import load_fixture
from .model import (
    DEFAULT_PASS_COS,
    DEFAULT_PASS_RATIO,
    DEFAULT_WARN_COS,
    DEFAULT_WARN_RATIO,
    EXIT_CODES,
    EXIT_USAGE,
    SessionError,
    evaluate,
)
from .report import render_html, render_json

PREFIX = "jepa-occlusion-probe: "


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jepa-occlusion-probe",
        description="Occlusion cosine-drift + RankMe collapse probe with a zero-CDN HTML report.",
    )
    parser.add_argument("session", nargs="?", help="session JSON path, or '-' for stdin")
    parser.add_argument("--fixture", action="store_true", help="use the bundled demo fixture")
    parser.add_argument("--out", metavar="FILE", help="write the HTML report to FILE")
    parser.add_argument("--json-out", metavar="FILE", help="write the JSON summary to FILE")
    parser.add_argument("--pass-cos", type=float, default=DEFAULT_PASS_COS, metavar="F")
    parser.add_argument("--warn-cos", type=float, default=DEFAULT_WARN_COS, metavar="F")
    parser.add_argument("--pass-ratio", type=float, default=DEFAULT_PASS_RATIO, metavar="F")
    parser.add_argument("--warn-ratio", type=float, default=DEFAULT_WARN_RATIO, metavar="F")
    parser.add_argument("--version", action="version", version="jepa-occlusion-probe 0.1.0")
    return parser


def _load_session(args: argparse.Namespace) -> Any:
    if args.fixture and args.session:
        raise SessionError("give either --fixture or a session path, not both")
    if args.fixture:
        return load_fixture()
    if not args.session:
        raise SessionError("give a session JSON path, '-' for stdin, or --fixture")
    if args.session == "-":
        return json.load(sys.stdin)
    with open(args.session, encoding="utf-8") as handle:
        return json.load(handle)


def _summary_line(report: Any) -> str:
    per_model = []
    for m in report.models:
        worst = m.probes[-1].occlusion
        per_model.append(
            f"{m.model_label} cos@{worst}={m.cos_end:.2f} drift={m.drift_worst:.2f} "
            f"rank-ratio={_fmt_ratio(m.rank_ratio)} [{m.decision}]"
        )
    return (
        f"{report.decision.upper()}: {report.suite} | {len(report.models)} models, "
        f"{len(report.probes)} probes | " + "; ".join(per_model)
    )


def _fmt_ratio(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits itself for --version/--help/errors
        return 0 if exc.code == 0 else EXIT_USAGE
    try:
        session = _load_session(args)
        report = evaluate(
            session,
            pass_cos=args.pass_cos,
            warn_cos=args.warn_cos,
            pass_ratio=args.pass_ratio,
            warn_ratio=args.warn_ratio,
        )
    except (SessionError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(PREFIX + str(exc), file=sys.stderr)
        return EXIT_USAGE
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(render_html(report))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            handle.write(render_json(report))
    print(_summary_line(report))
    return next(code for code, name in EXIT_CODES.items() if name == report.decision)


if __name__ == "__main__":
    sys.exit(main())
