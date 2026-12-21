"""CLI: python3 -m mcp_reliability_bench [--out ...] [--json-out ...] [--seed N]."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .chart import render_html
from .fuzz import DEFAULT_SEED, build_corpus
from .scorer import score_corpus


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="mcp-reliability-bench",
        description="Offline MCP tool-call fuzzer + contract scorer "
                    "with a self-contained HTML pass/fail breakdown chart.",
    )
    ap.add_argument("--out", default="out/mcp_reliability_chart.html",
                    help="chart HTML path (self-contained, no CDN)")
    ap.add_argument("--json-out", default="out/results.json",
                    help="metrics JSON path")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED,
                    help="corpus shuffle seed (default 279)")
    ap.add_argument("--quiet", action="store_true", help="no stdout summary")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    corpus = build_corpus(args.seed)
    result = score_corpus(corpus, seed=args.seed)
    html = render_html(result)

    out_path = Path(args.out)
    json_path = Path(args.json_out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    json_path.write_text(
        json.dumps(result.to_dict(), sort_keys=True, indent=1) + "\n",
        encoding="utf-8",
    )

    if not args.quiet:
        print(f"mcp-reliability-bench — contract fuzz corpus (seed {args.seed})")
        print(f"cases: {result.n_cases} | PASS {result.n_pass} | "
              f"FAIL {result.n_fail} | pass rate {result.pass_rate * 100:.2f}%")
        cats = sorted(result.by_category.items(),
                      key=lambda kv: (-kv[1]["fail"], kv[0]))
        print("failure categories: " + " ".join(
            f"{c}={v['fail']}" for c, v in cats if v["fail"]))
        print("per-tool: " + " ".join(
            f"{t} {v['pass']}/{v['n']}" for t, v in sorted(result.by_tool.items())))
        print(f"wrote {out_path} + {json_path}")
    return 0
