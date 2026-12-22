#!/usr/bin/env python3
"""selector_stability_decay.py -- pure-stdlib CSV->MD selector decay report.

Synthetic agent-browser eval: one CSV row per locator per simulated DOM
revision with a case-strict status (alive/broken). Locators carry a kind
(css/aria/role). The tool scores survival across revisions: per-locator
first-break revision (first revision where status is broken; null when the
locator survives every revision), a per-revision decay census
(alive/broken counts + survival rate), per-kind survival rollups, and a
pooled survival_rate gate. Markdown report: verdict banner, per-kind
table, decay census table, locator detail table. JSON envelope sidecar
(schema l3-portfolio/selector-stability-decay/v1, md_sha256, NO
timestamps) lands next to it.

Laws (pinned):
- CSV: header EXACTLY "locator_id,kind,revision,status" (bad_header);
  blank lines skipped; every data row exactly 4 comma-separated fields,
  each stripped (bad_row); locator_id non-empty (bad_locator_id); kind in
  {css, aria, role} (bad_kind); revision a non-negative int (bad_revision);
  status case-strict alive|broken (bad_status); (locator_id, revision)
  unique (bad_duplicate); >= 1 data row (bad_rows); file readable
  (bad_name).
- Balanced panel: EVERY locator is observed at EXACTLY the same revision
  set (bad_revisions).
- first_break = first (sorted) revision where the locator is broken;
  survived = never broken.
- Census: per revision, alive/broken counts + rate over locators.
- Pooled: survival_rate = alive cells / total cells; mean_first_break =
  mean over BROKEN locators (null when none broken); n_stable; n_broken;
  per_kind rollups (kinds present, sorted).
- Gate: PASS iff survival_rate >= --min-survival (default 0.60,
  inclusive 1e-12); rc 0 PASS / 2 input / 3 gate FAIL / 4 FAIL +
  --fail-on-verdict.
- Determinism: NO timestamps in md or envelope; record order invariant
  (tables sorted by locator id / revision / kind).
- 11 rc-2 codes: bad_name, bad_header, bad_row, bad_locator_id, bad_kind,
  bad_revision, bad_status, bad_duplicate, bad_rows, bad_revisions,
  bad_min_survival.

Adjacency + search grounding (2026-12-22):
- a11y_locator_resilience.py (locator survival per mutation, wave 267/268
  family), selector_repair_diff.py (repair proposals), cua_retry_funnel.py
  (stage funnel), eval_failure_cluster_browser.py (JSON)
- dl.acm.org/doi/full/10.1145/3794763.3798173 COLOR replication: locator
  breakage + visibility are the dominant CI instability causes
- arxiv.org/html/2605.12158v2 ReproBreak: dataset of reproducible locator
  breaks (Cypress/Playwright)
- neko-note.org/en/playwright-getbyrole-vs-css-en: getByRole vs CSS
  breakage comparison
- garyparker.dev/blog/aria-snapshots-assertion-layer: ARIA snapshots
  across three rounds of UI drift
- frontendtester.com + bugbench.com: selector-resilience benchmark plans
  (track which locator kind survives the mutation)

Usage:
  python3 tools/selector_stability_decay.py INPUT.csv \
      [--out OUT_MD] [--json OUT_JSON] [--min-survival F] \
      [--fail-on-verdict] [--quiet]

Exit codes: 0 PASS / 2 input error / 3 gate FAIL / 4 gate FAIL + flag.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/selector-stability-decay/v1"
TOOL = "selector_stability_decay"
TOL = 1e-12
DEFAULT_MIN_SURVIVAL = 0.60
KINDS = ("aria", "css", "role")
HEADER = "locator_id,kind,revision,status"
STATUSES = ("alive", "broken")
REVISION_RE = re.compile(r"^\d+$")


class ToolError(Exception):
    """Input error carrying an rc-2 code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ------------------------------------------------------------------- parsing
def load_rows(path) -> list[dict]:
    p = Path(path)
    if not p.is_file():
        raise ToolError("bad_name")
    try:
        raw = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        raise ToolError("bad_name") from None
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    if not lines or lines[0].strip() != HEADER:
        raise ToolError("bad_header")
    rows: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for ln in lines[1:]:
        fields = ln.split(",")
        if len(fields) != 4:
            raise ToolError("bad_row")
        locator_id, kind, revision_s, status = (f.strip() for f in fields)
        if not locator_id:
            raise ToolError("bad_locator_id")
        if kind not in KINDS:
            raise ToolError("bad_kind")
        if not REVISION_RE.match(revision_s):
            raise ToolError("bad_revision")
        if status not in STATUSES:
            raise ToolError("bad_status")
        revision = int(revision_s)
        if (locator_id, revision) in seen:
            raise ToolError("bad_duplicate")
        seen.add((locator_id, revision))
        rows.append({"locator_id": locator_id, "kind": kind,
                     "revision": revision, "status": status})
    if not rows:
        raise ToolError("bad_rows")
    # Balanced panel law: every locator observed at the SAME revision set.
    per_locator: dict[str, set[int]] = {}
    for r in rows:
        per_locator.setdefault(r["locator_id"], set()).add(r["revision"])
    sets = {frozenset(v) for v in per_locator.values()}
    if len(sets) != 1:
        raise ToolError("bad_revisions")
    return rows


# --------------------------------------------------------------------- model
def build_report(rows: list[dict], min_survival: float) -> tuple[dict, str]:
    if not (min_survival == min_survival and math.isfinite(min_survival)):
        raise ToolError("bad_min_survival")
    revisions = sorted({r["revision"] for r in rows})
    by_locator: dict[str, list[dict]] = {}
    for r in rows:
        by_locator.setdefault(r["locator_id"], []).append(r)

    locators: list[dict] = []
    for locator_id in sorted(by_locator):
        rs = sorted(by_locator[locator_id], key=lambda r: r["revision"])
        kind = rs[0]["kind"]
        first_break = next((r["revision"] for r in rs
                            if r["status"] == "broken"), None)
        locators.append({"locator_id": locator_id, "kind": kind,
                         "first_break": first_break,
                         "survived": first_break is None})

    per_revision: list[dict] = []
    for rev in revisions:
        alive = sum(1 for r in rows
                    if r["revision"] == rev and r["status"] == "alive")
        broken = sum(1 for r in rows
                     if r["revision"] == rev and r["status"] == "broken")
        per_revision.append({"revision": rev, "alive": alive,
                             "broken": broken,
                             "survival_rate": alive / (alive + broken)})

    per_kind: list[dict] = []
    for kind in sorted({r["kind"] for r in rows}):
        krows = [r for r in rows if r["kind"] == kind]
        alive = sum(1 for r in krows if r["status"] == "alive")
        per_kind.append({"kind": kind,
                         "n_locators": len({r["locator_id"] for r in krows}),
                         "alive": alive, "cells": len(krows),
                         "survival_rate": alive / len(krows)})

    n_cells = len(rows)
    alive_cells = sum(1 for r in rows if r["status"] == "alive")
    survival = alive_cells / n_cells
    breaks = [loc["first_break"] for loc in locators if loc["first_break"] is not None]
    mean_break = sum(breaks) / len(breaks) if breaks else None
    n_stable = sum(1 for loc in locators if loc["survived"])
    n_broken = len(locators) - n_stable
    passed = survival >= min_survival - TOL
    verdict = "PASS" if passed else "FAIL"

    envelope = {
        "schema": SCHEMA,
        "tool": TOOL,
        "n_locators": len(locators),
        "n_revisions": len(revisions),
        "n_cells": n_cells,
        "revisions": revisions,
        "locators": locators,
        "per_revision": per_revision,
        "per_kind": per_kind,
        "pooled": {
            "survival_rate": survival,
            "mean_first_break": mean_break,
            "n_stable": n_stable,
            "n_broken": n_broken,
        },
        "gate": {"min_survival": min_survival, "passed": passed},
        "verdict": verdict,
    }
    md = build_md(envelope)
    envelope["md_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return envelope, md


# ------------------------------------------------------------------------ md
def _fmt(x: float | None) -> str:
    return "null" if x is None else f"{x:.3f}"


def build_md(env: dict) -> str:
    p = env["pooled"]
    rel = ">=" if env["verdict"] == "PASS" else "<"
    lines = [
        "# Selector stability decay across DOM revisions",
        "",
        f"**{TOOL}** -- survival of CSS/ARIA/role locators over "
        f"{env['n_revisions']} simulated DOM revisions "
        f"({env['n_locators']} locators, {env['n_cells']} cells).",
        "",
        f"- **verdict: {env['verdict']}** -- survival_rate "
        f"{p['survival_rate']:.3f} {rel} floor {env['gate']['min_survival']:.3f} "
        f"({p['n_stable']} stable, {p['n_broken']} broken; mean first break "
        f"{_fmt(p['mean_first_break'])})",
        "",
        "## Per-kind survival",
        "",
        "| kind | locators | alive | cells | survival_rate |",
        "|---|---|---|---|---|",
    ]
    for k in env["per_kind"]:
        lines.append(f"| {k['kind']} | {k['n_locators']} | {k['alive']} "
                     f"| {k['cells']} | {k['survival_rate']:.3f} |")
    lines += [
        "",
        "## Decay census (per revision)",
        "",
        "| revision | alive | broken | survival_rate |",
        "|---|---|---|---|",
    ]
    for c in env["per_revision"]:
        lines.append(f"| {c['revision']} | {c['alive']} | {c['broken']} "
                     f"| {c['survival_rate']:.3f} |")
    lines += [
        "",
        "## Locator detail",
        "",
        "| locator_id | kind | first_break | survived |",
        "|---|---|---|---|",
    ]
    for loc in env["locators"]:
        fb = "null" if loc["first_break"] is None else str(loc["first_break"])
        lines.append(f"| {loc['locator_id']} | {loc['kind']} | {fb} "
                     f"| {'yes' if loc['survived'] else 'no'} |")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV: locator_id,kind,revision,status")
    ap.add_argument("--out", default=None, help="output Markdown report")
    ap.add_argument("--json", default=None, help="output JSON envelope")
    ap.add_argument("--min-survival", type=float,
                    default=DEFAULT_MIN_SURVIVAL,
                    help="gate: survival_rate >= this (inclusive 1e-12)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of rc 3 on gate FAIL")
    ap.add_argument("--quiet", action="store_true", help="no stdout")
    args = ap.parse_args(argv)

    in_path = Path(args.input)
    out_path = Path(args.out) if args.out else in_path.with_suffix(".report.md")
    json_path = Path(args.json) if args.json else out_path.with_suffix(".json")

    try:
        rows = load_rows(in_path)
        envelope, md = build_report(rows, args.min_survival)
    except ToolError as exc:
        print(f"{TOOL}: {exc.code}: {in_path}", file=sys.stderr)
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(envelope, indent=2) + "\n",
                         encoding="utf-8")

    if not args.quiet:
        print(f"{TOOL}: {envelope['verdict']} survival_rate="
              f"{envelope['pooled']['survival_rate']:.3f} "
              f"floor={args.min_survival:.3f} -> {out_path} + {json_path}")
    if envelope["verdict"] == "PASS":
        return 0
    return 4 if args.fail_on_verdict else 3


if __name__ == "__main__":
    sys.exit(main())