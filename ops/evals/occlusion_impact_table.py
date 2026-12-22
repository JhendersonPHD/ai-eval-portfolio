#!/usr/bin/env python3
"""Occlusion impact table CLI (CSV -> Markdown), schema l3-portfolio/occlusion-impact-table/v1.

Pure stdlib. Reads a synthetic grounding-accuracy CSV with columns

    element,occlusion_state,attempts,grounded

where occlusion_state is one of ``visible``, ``partially_occluded``,
``behind_modal``, and renders a Markdown report that breaks grounding accuracy
down by occlusion state:

* pooled accuracy per state (sum(grounded)/sum(attempts) over elements --
  POOLED, never the mean of per-element means) with the signed delta in
  percentage points against the visible baseline (visible delta is 0.0);
* a per-element table: accuracy % per state, or an em dash when the element
  has no reading for that state, plus the element's occlusion delta
  (visible accuracy minus the mean accuracy of its non-visible states).

Deterministic: fixed state order (visible, partially_occluded, behind_modal)
and first-appearance element order; the same input always renders byte-identical
Markdown. The Markdown carries no external references by construction.

CLI:

    python3 occlusion_impact_table.py readings.csv \
        [--title TITLE] [--out FILE] [--json] [--quiet]

Exit codes: 0 success, 3 validation failure (messages prefixed ``oit:``).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/occlusion-impact-table/v1"
HEADER = "element,occlusion_state,attempts,grounded"
STATES = ("visible", "partially_occluded", "behind_modal")
DASH = "\u2014"  # em dash: element missing that state's reading


def _fail(code: str) -> None:
    print(f"oit: {code}", file=sys.stderr)
    raise SystemExit(3)


def _pct(grounded: int, attempts: int) -> float:
    """Percent accuracy, 1-decimal display via the callers' format specs."""
    return 100.0 * grounded / attempts


def _fmt(v: float) -> str:
    """Signed-or-plain 1-decimal percent; 0.0 renders as '0.0'."""
    return f"{v:.1f}"


def _fmt_signed(v: float) -> str:
    """Delta in pp: explicit sign for nonzero values ('-13.8', '+3.2', '0.0')."""
    if v == 0:
        return "0.0"
    return f"{v:+.1f}"


def parse(text: str) -> list[dict]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for i, raw in enumerate(lines[1:], start=2):
        if not raw.strip():
            _fail("empty")
        fields = [f.strip() for f in raw.split(",")]
        if len(fields) != 4:
            _fail(f"bad_field_count_line_{i}")
        element, state, attempts_s, grounded_s = fields
        if not element:
            _fail(f"bad_row_line_{i}")
        if state not in STATES:
            _fail(f"bad_state_line_{i}")
        key = (element, state)
        if key in seen:
            _fail(f"dup_row_line_{i}")
        seen.add(key)
        for name, value in (("attempts", attempts_s), ("grounded", grounded_s)):
            if not value.lstrip("-").isdigit():
                _fail(f"bad_count_line_{i}")
        attempts = int(attempts_s)
        grounded = int(grounded_s)
        if attempts < 0 or grounded < 0 or grounded > attempts:
            _fail(f"bad_count_line_{i}")
        rows.append(
            {"element": element, "state": state, "attempts": attempts, "grounded": grounded}
        )
    if not rows:
        _fail("empty")
    return rows


def build(rows: list[dict], title: str) -> dict:
    elements: list[str] = []
    for row in rows:
        if row["element"] not in elements:
            elements.append(row["element"])

    # Pooled state totals (law: pooled, never mean-of-means).
    state_rows = []
    baseline = None
    for state in STATES:
        grounded = sum(r["grounded"] for r in rows if r["state"] == state)
        attempts = sum(r["attempts"] for r in rows if r["state"] == state)
        acc = _pct(grounded, attempts) if attempts else None
        if state == "visible":
            baseline = acc
        state_rows.append(
            {
                "state": state,
                "elements": sum(1 for r in rows if r["state"] == state),
                "grounded": grounded,
                "attempts": attempts,
                "accuracy": acc,
                "delta_vs_visible": None if acc is None or baseline is None else acc - baseline,
            }
        )

    # Per-element accuracies (law: visible minus mean of its non-visible states).
    element_rows = []
    for element in elements:
        per_state: dict[str, float | None] = {}
        for state in STATES:
            match = next((r for r in rows if r["element"] == element and r["state"] == state), None)
            per_state[state] = (
                _pct(match["grounded"], match["attempts"])
                if match and match["attempts"]
                else None
            )
        vis = per_state["visible"]
        occluded = [v for s, v in per_state.items() if s != "visible" and v is not None]
        delta = None if vis is None or not occluded else vis - (sum(occluded) / len(occluded))
        element_rows.append({"element": element, "states": per_state, "occlusion_delta": delta})

    return {
        "schema": SCHEMA,
        "title": title,
        "elements": elements,
        "readings": len(rows),
        "states": state_rows,
        "element_rows": element_rows,
    }


def render(env: dict) -> str:
    vis = next(s for s in env["states"] if s["state"] == "visible")
    behind = next(s for s in env["states"] if s["state"] == "behind_modal")
    vis_acc = _fmt(vis["accuracy"]) if vis["accuracy"] is not None else DASH
    behind_delta = (
        _fmt_signed(behind["delta_vs_visible"])
        if behind["delta_vs_visible"] is not None
        else DASH
    )
    title = f" — {env['title']}" if env["title"] else ""
    out: list[str] = [
        f"# UI-Element Occlusion Impact Table{title}",
        "",
        f"{len(env['elements'])} elements · {env['readings']} readings · "
        f"visible pooled accuracy {vis_acc}% · "
        f"behind_modal delta {behind_delta} pp vs visible",
        "",
        "## Pooled accuracy by occlusion state",
        "",
        "| state | elements | grounded | attempts | accuracy | Δ vs visible (pp) |",
        "|---|---|---|---|---|---|",
    ]
    for s in env["states"]:
        out.append(
            f"| {s['state']} | {s['elements']} | {s['grounded']} | {s['attempts']} | "
            f"{_fmt(s['accuracy']) if s['accuracy'] is not None else DASH}% | "
            f"{_fmt_signed(s['delta_vs_visible']) if s['delta_vs_visible'] is not None else DASH} |"
        )
    out += [
        "",
        "## Per element (accuracy %; Δ = visible minus mean of occluded states)",
        "",
        "| element | visible | partially_occluded | behind_modal | occlusion Δ (pp) |",
        "|---|---|---|---|---|",
    ]
    for e in env["element_rows"]:
        cells = [
            e["element"],
            *[_fmt(e["states"][s]) if e["states"][s] is not None else DASH for s in STATES],
            _fmt_signed(e["occlusion_delta"]) if e["occlusion_delta"] is not None else DASH,
        ]
        out.append("| " + " | ".join(cells) + " |")
    out.append("")
    return "\n".join(out)


def run(text: str, title: str = "") -> tuple[dict, str]:
    env = build(parse(text), title)
    md = render(env)
    env["md_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Occlusion impact table (CSV -> Markdown).")
    ap.add_argument("input", help="CSV path (element,occlusion_state,attempts,grounded).")
    ap.add_argument("--title", default="")
    ap.add_argument("--out", default="", help="Write Markdown here (default: stdout).")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Print envelope JSON.")
    ap.add_argument("--quiet", action="store_true", help="Silence the wrote-line on stderr.")
    args = ap.parse_args(argv)

    text = Path(args.input).read_text(encoding="utf-8")
    env, md = run(text, args.title)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.as_json:
        print(json.dumps(env, indent=2))
    elif not args.out:
        sys.stdout.write(md)
    if not args.quiet:
        target = args.out or "<stdout>"
        print(f"oit: wrote {target} (sha256 {env['md_sha256'][:12]})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())