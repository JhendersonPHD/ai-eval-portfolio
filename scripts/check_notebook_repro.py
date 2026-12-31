#!/usr/bin/env python3
"""check_notebook_repro — eval-notebook reproducibility lint (IPYNB-JSON -> MD).

Wave 380 (et6_l7_repo_hygiene_and_tests, l3-portfolio/ai-eval-portfolio).
Pure-stdlib CLI auditing a synthetic Jupyter notebook JSON (nbformat 4.x)
for three reproducibility defects.

Laws
----
L1 cell law: cell_type "code"/"markdown" are audited; anything else
   (raw cells, missing cell_type, non-dict entries) counts as skipped,
   never code. Source is str or list[str] (joined); anything else -> "".
L2 monotonic law: the sequence of non-null execution_count values across
   code cells (in notebook order) must be strictly increasing and every
   first executed count must be >= 1. Violations: pairwise
   "prev=P cur=C" when cur <= prev, or "first_exec=N < 1". Gaps are fine
   (1,3,7 passes). Non-int / bool execution_count -> ValueError (rc 2).
L3 rng law: an RNG call is ``random.*`` other than ``random.seed`` or
   ``torch.rand*`` (dotted calls only — ``from random import x`` is NOT
   detected, documented limitation). A seed setter is
   ``random.seed(`` / ``np.random.seed(`` / ``torch.manual_seed(`` /
   ``default_rng(``. If any code cell has an RNG call and NO cell has a
   seed setter -> ONE notebook-level finding at the first RNG cell,
   detail "rng_cells=N no_seed".
L4 header law: code cells exist but NO markdown cell precedes the first
   code cell -> ONE finding at the first code cell, detail
   "no markdown header before first code cell".
L5 ordering law: findings sorted by cell index ASC; ties broken by kind
   order nonmonotonic -> unseeded_rng -> missing_header; ranks 1-based.
L6 gate law: --fail-on-findings -> exit 1 iff findings > 0.
L7 synth law: --synth --synth-mode violations returns a FIXED notebook
   with exactly 3 findings (missing_header@0, nonmonotonic@3,
   unseeded_rng@3) INVARIANT to --synth-seed; --synth-mode clean returns
   a well-formed notebook whose seed literal embeds --synth-seed
   (zero findings).
L8 render law: byte-deterministic clockless Markdown digest — title +
   3 stat bullets + findings table (rank|kind|cell|detail, GFM
   pipe-escaped) + _truncated note iff findings > --max-rows + _none_
   row iff zero findings + Stats line. No timestamp, no LAN IPs.

Corpora (mutex): --notebook PATH (single nbformat JSON) |
--synth [--synth-mode {violations,clean} --synth-seed N].
Flags: --fail-on-findings, --max-rows N (default 50), --json,
--out-md PATH, --quiet.
Exit codes: 0 clean (or ungated), 1 findings with --fail-on-findings,
2 usage/IO error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOL = "check_notebook_repro"
KINDS = ("nonmonotonic", "unseeded_rng", "missing_header")
KIND_ORDER = {kind: i for i, kind in enumerate(KINDS)}

RNG_RE = re.compile(r"\b(?:np\.)?random\.(?!seed\b)|torch\.rand")
SEED_RE = re.compile(
    r"\b(?:random|np\.random)\.seed\(|torch\.manual_seed\(|default_rng\("
)


def _norm_source(cell: dict) -> str:
    src = cell.get("source")
    if isinstance(src, str):
        return src
    if isinstance(src, list):
        return "".join(part for part in src if isinstance(part, str))
    return ""


def audit_notebook(nb: dict) -> dict:
    """Audit one nbformat-4 notebook dict. Returns the result payload."""
    if not isinstance(nb, dict) or not isinstance(nb.get("cells"), list):
        raise ValueError("notebook must be a dict with a 'cells' list")
    cells = nb["cells"]
    total = len(cells)
    code = markdown = skipped = 0
    first_code: int | None = None
    first_markdown: int | None = None
    executed: list[tuple[int, int]] = []
    rng_cells: list[int] = []
    seeded = False

    for idx, cell in enumerate(cells):
        if not isinstance(cell, dict):
            skipped += 1
            continue
        ctype = cell.get("cell_type")
        if ctype == "code":
            code += 1
            if first_code is None:
                first_code = idx
            src = _norm_source(cell)
            if RNG_RE.search(src):
                rng_cells.append(idx)
            if SEED_RE.search(src):
                seeded = True
            ec = cell.get("execution_count")
            if ec is not None:
                if isinstance(ec, bool) or not isinstance(ec, int):
                    raise ValueError(
                        f"cell {idx}: execution_count must be int or null"
                    )
                executed.append((idx, ec))
        elif ctype == "markdown":
            markdown += 1
            if first_markdown is None:
                first_markdown = idx
        else:
            skipped += 1

    findings: list[dict] = []

    # L2 monotonicity: first executed >= 1, then strictly increasing.
    prev: int | None = None
    for idx, ec in executed:
        if prev is None:
            if ec < 1:
                findings.append(
                    {
                        "kind": "nonmonotonic",
                        "cell": idx,
                        "detail": f"first_exec={ec} < 1",
                    }
                )
        elif ec <= prev:
            findings.append(
                {
                    "kind": "nonmonotonic",
                    "cell": idx,
                    "detail": f"prev={prev} cur={ec}",
                }
            )
        prev = ec

    # L3 unseeded RNG (notebook-level, once, at the first RNG cell).
    if rng_cells and not seeded:
        findings.append(
            {
                "kind": "unseeded_rng",
                "cell": rng_cells[0],
                "detail": f"rng_cells={len(rng_cells)} no_seed",
            }
        )

    # L4 missing markdown header before the first code cell.
    if first_code is not None and (
        first_markdown is None or first_markdown > first_code
    ):
        findings.append(
            {
                "kind": "missing_header",
                "cell": first_code,
                "detail": "no markdown header before first code cell",
            }
        )

    # L5 ordering: cell ASC, kind-order tiebreak; 1-based ranks.
    findings.sort(key=lambda fnd: (fnd["cell"], KIND_ORDER[fnd["kind"]]))
    for rank, fnd in enumerate(findings, start=1):
        fnd["rank"] = rank

    return {
        "stats": {
            "total": total,
            "code": code,
            "markdown": markdown,
            "skipped": skipped,
        },
        "nbformat": nb.get("nbformat"),
        "nbformat_minor": nb.get("nbformat_minor"),
        "findings": findings,
    }


def synth_violations() -> dict:
    """FIXED violations notebook: exactly 3 findings, seed-invariant."""
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {"cell_type": "code", "execution_count": None, "source": "x = 1\n"},
            {"cell_type": "code", "execution_count": 1, "source": "y = 2\n"},
            {"cell_type": "code", "execution_count": 3, "source": "z = 3\n"},
            {
                "cell_type": "code",
                "execution_count": 2,
                "source": "w = random.shuffle([1, 2, 3])\n",
            },
        ],
    }


def synth_clean(seed: int = 42) -> dict:
    """Well-formed seeded notebook: zero findings; seed literal varies."""
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {"cell_type": "markdown", "source": "# Eval notebook\n"},
            {
                "cell_type": "code",
                "execution_count": 1,
                "source": f"import random\nrandom.seed({seed})\n",
            },
            {
                "cell_type": "code",
                "execution_count": 2,
                "source": "xs = list(range(3))\nrandom.shuffle(xs)\n",
            },
            {"cell_type": "code", "execution_count": 3, "source": "print(xs)\n"},
        ],
    }


def _esc(text: object) -> str:
    return str(text).replace("|", "\\|")


def render_md(result: dict, max_rows: int = 50) -> str:
    """L8 render law: byte-deterministic clockless Markdown digest."""
    st = result["stats"]
    fnd = result["findings"]
    counts = {
        kind: sum(1 for f in fnd if f["kind"] == kind) for kind in KINDS
    }
    nb, nmi = result.get("nbformat"), result.get("nbformat_minor")
    nb_s = (
        f"{nb}.{nmi}"
        if isinstance(nb, int) and isinstance(nmi, int)
        else "unknown"
    )
    lines = [
        "# check_notebook_repro — eval-notebook reproducibility lint digest",
        "",
        f"- cells: total {st['total']} (code {st['code']} · markdown "
        f"{st['markdown']} · skipped {st['skipped']})",
        f"- findings: {len(fnd)} total (nonmonotonic "
        f"{counts['nonmonotonic']} · unseeded_rng {counts['unseeded_rng']} · "
        f"missing_header {counts['missing_header']})",
        f"- notebook: nbformat {nb_s} · code cells: {st['code']}",
        "",
        "## Findings",
        "",
        "| rank | kind | cell | detail |",
        "|---:|---|---:|---|",
    ]
    shown = fnd[:max_rows]
    for f in shown:
        lines.append(
            f"| {f['rank']} | {f['kind']} | {f['cell']} | {_esc(f['detail'])} |"
        )
    if not shown:
        lines.append("| _none_ | _none_ | _none_ | _none_ |")
    if len(fnd) > max_rows:
        lines.append("")
        lines.append(
            f"_truncated {len(fnd) - max_rows} of {len(fnd)} findings "
            f"(--max-rows {max_rows})_"
        )
    lines.append("")
    lines.append(
        f"Stats: {TOOL} total={st['total']} code={st['code']} "
        f"markdown={st['markdown']} skipped={st['skipped']} "
        f"findings={len(fnd)}"
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description=(
            "Eval-notebook reproducibility lint: non-monotonic execution "
            "counts, unseeded RNG calls, missing markdown headers."
        ),
    )
    corpora = ap.add_mutually_exclusive_group()
    corpora.add_argument("--notebook", help="path to one nbformat JSON file")
    corpora.add_argument(
        "--synth", action="store_true", help="synthetic notebook instead of a file"
    )
    ap.add_argument(
        "--synth-mode",
        choices=("violations", "clean"),
        default="violations",
        help="synth mode (default violations)",
    )
    ap.add_argument(
        "--synth-seed", type=int, default=42, help="clean-mode seed literal"
    )
    ap.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="exit 1 iff findings > 0",
    )
    ap.add_argument(
        "--max-rows", type=int, default=50, help="max findings rows in digest"
    )
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--out-md", help="write the Markdown digest to PATH")
    ap.add_argument("--quiet", action="store_true", help="suppress digest output")
    args = ap.parse_args(argv)

    if not args.notebook and not args.synth:
        print(f"{TOOL}: need --notebook PATH or --synth", file=sys.stderr)
        return 2
    if args.synth_seed < 0 or args.max_rows < 0:
        print(f"{TOOL}: --synth-seed and --max-rows must be >= 0", file=sys.stderr)
        return 2

    if args.synth:
        nb = (
            synth_clean(args.synth_seed)
            if args.synth_mode == "clean"
            else synth_violations()
        )
    else:
        path = Path(args.notebook)
        if not path.is_file():
            print(f"{TOOL}: notebook not found: {path}", file=sys.stderr)
            return 2
        try:
            nb = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"{TOOL}: invalid JSON: {path}", file=sys.stderr)
            return 2

    try:
        result = audit_notebook(nb)
    except ValueError as exc:
        print(f"{TOOL}: {exc}", file=sys.stderr)
        return 2

    md = render_md(result, args.max_rows)
    if args.out_md:
        Path(args.out_md).write_text(md, encoding="utf-8")
    if args.json:
        print(json.dumps(result))
    elif not args.quiet:
        print(md, end="")

    return 1 if (args.fail_on_findings and result["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
