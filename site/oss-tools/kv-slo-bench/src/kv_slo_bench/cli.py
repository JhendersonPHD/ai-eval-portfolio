"""Command-line interface: kv-slo-bench."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .model import ParsedTrace, SloConfig
from .report import build_report, render_html, report_json
from .trace import load_fixture, load_trace, rows_from_endpoint


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kv-slo-bench",
        description=(
            "Benchmark TTFT, TPOT, KV-cache pressure, prefix-hit degradation "
            "and SLO violations from JSONL trace logs or OpenAI-compatible endpoints."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"kv-slo-bench {__version__}",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--trace", metavar="FILE", help="JSONL trace log to analyse")
    source.add_argument("--fixture", action="store_true", help="use the bundled demo fixture")
    source.add_argument("--endpoint", metavar="URL", help="OpenAI-compatible base URL (streaming)")
    parser.add_argument("--model", default="kv-slo-demo", help="model name for endpoint mode")
    parser.add_argument("--prompts", type=int, default=3, help="prompts to run in endpoint mode")
    parser.add_argument("--max-tokens", type=int, default=64, help="max tokens per endpoint prompt")
    parser.add_argument("--ttft-slo-ms", type=float, default=500.0, help="TTFT SLO in ms (strict >)")
    parser.add_argument("--tpot-slo-ms", type=float, default=50.0, help="TPOT SLO in ms (strict >)")
    parser.add_argument(
        "--pressure-warn-pct", type=float, default=80.0, help="KV pressure warning threshold %% (>=)"
    )
    parser.add_argument("--json", dest="json_out", metavar="PATH", help="write JSON report here")
    parser.add_argument("--html", dest="html_out", metavar="PATH", help="write HTML report here")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Returns 0 OK, 2 DEGRADED/VIOLATED, 1 bad document/no source."""
    args = _build_parser().parse_args(argv)
    cfg = SloConfig(
        ttft_slo_ms=args.ttft_slo_ms,
        tpot_slo_ms=args.tpot_slo_ms,
        pressure_warn_pct=args.pressure_warn_pct,
    )

    parsed: Optional[ParsedTrace] = None
    label = ""
    if args.fixture:
        parsed = load_fixture()
        label = "fixture:demo_trace.jsonl"
    elif args.trace:
        path = Path(args.trace)
        if not path.is_file():
            print("kv-slo-bench: trace file not found: %s" % args.trace, file=sys.stderr)
            return 1
        parsed = load_trace(path)
        label = "trace:%s" % args.trace
    elif args.endpoint:
        parsed = rows_from_endpoint(args.endpoint, args.model, args.prompts, args.max_tokens)
        label = "endpoint:%s" % args.endpoint
    else:
        print(
            "kv-slo-bench: no source given (--trace FILE | --fixture | --endpoint URL)",
            file=sys.stderr,
        )
        return 1

    if not parsed.rows:
        print("kv-slo-bench: no usable rows in source", file=sys.stderr)
        return 1

    report = build_report(parsed, cfg, source=label)

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(report_json(report), encoding="utf-8")
        print("kv-slo-bench: wrote %s" % json_path)
    if args.html_out:
        html_path = Path(args.html_out)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(render_html(report), encoding="utf-8")
        print("kv-slo-bench: wrote %s" % html_path)

    summary = report["summary"]
    verdict = report["verdict"]
    print(
        "kv-slo-bench: verdict=%s requests=%d rejected=%d ttft_viol=%d tpot_viol=%d "
        "pressure_warn=%d prefix_degraded=%s"
        % (
            verdict,
            summary["requests"],
            summary["rejected"],
            summary["ttft_violations"],
            summary["tpot_violations"],
            summary["pressure_warnings"],
            "true" if summary["prefix_degraded"] else "false",
        )
    )
    return 0 if verdict == "OK" else 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())