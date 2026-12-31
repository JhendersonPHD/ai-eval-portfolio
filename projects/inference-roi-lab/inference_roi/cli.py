"""CLI: evaluate the scenario suite and export the interactive HTML report.

Usage:
    python3 -m inference_roi --out out/inference_roi.html [--json-out metrics.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .html_report import build_html
from .scenarios import DEFAULT_SEQ_LEN, evaluate_suite


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="inference_roi",
        description="Token-cost and KV-cache ROI calculator (caching / batching / quantization).",
    )
    p.add_argument("--out", default="out/inference_roi.html", help="HTML report path")
    p.add_argument("--json-out", default=None, help="optional metrics JSON dump")
    p.add_argument("--seq-len", type=int, default=DEFAULT_SEQ_LEN, help="sequence length for KV sizing")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    results = evaluate_suite(seq_len=args.seq_len)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_html(results, seq_len=args.seq_len), encoding="utf-8")

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(
                [r.__dict__ for r in results],
                sort_keys=True,
                indent=1,
            )
            + "\n",
            encoding="utf-8",
        )

    width = max(len(r.name) for r in results)
    print(f"{'scenario'.ljust(width)}  {'$/req':>10}  {'$/month':>12}  {'save%':>7}  {'conc':>5}  {'p50 s':>8}")
    for r in results:
        print(
            f"{r.name.ljust(width)}  {r.cost_per_request_usd:>10.5f}  "
            f"{r.monthly_cost_usd:>12.2f}  {r.savings_pct:>6.1f}%  "
            f"{r.max_concurrent:>5d}  {r.p50_latency_s:>8.4f}"
        )
    print(f"\nwrote {out_path}")
    if args.json_out:
        print(f"wrote {args.json_out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
