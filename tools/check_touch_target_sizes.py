#!/usr/bin/env python3
"""check_touch_target_sizes.py — mobile touch-target size audit (JSON -> MD).

Reads a layout/CSS snapshot JSON (computed boxes captured from a rendered
page, e.g. Playwright ``getBoundingClientRect`` + ``getComputedStyle``)
and judges every interactive element against the 44x44 CSS-px touch
target rule (WCAG 2.5.5 Enhanced, Apple HIG / Material touch target):

Findings (move the exit code)
  T1_undersized_target   an interactive element whose border-box width OR
                         height is below ``--min-size`` (default 44). A
                         44x44 box passes; 43.9 fails.
  T2_tight_neighbor_gap  two interactive elements whose closest edge-to-edge
                         gap is below ``--min-gap`` (default 24, the WCAG
                         2.5.8 spacing exception). Overlapping boxes have a
                         negative gap and always fire. Pairs are canonical
                         (selector_a < selector_b lexicographically) and
                         reported once, sorted by gap asc then pair.

Advisories (never move the exit code)
  A1_exempt_non_hit      an interactive element excluded from both laws:
                         ``display: none`` / ``visibility: hidden`` /
                         ``pointer-events: none`` / ``inline`` display.
                         Counted, not flagged — it is not a hit target.

Measurement laws (stated because they are observable)
  * Input is ``{"elements": [...]}`` or a bare JSON list. Each element needs
    a ``rect`` (``{x, y, width, height}`` or flat ``x/y/width/height``) and
    an identity (``selector`` or ``id``). Non-interactive elements (no
    ``interactive: true`` and no interactive selector) are ignored entirely.
  * Interactive selectors: ``a``, ``button``, ``input``, ``select``,
    ``textarea``, ``[role="button"|"link"|"tab"|"menuitem"|"switch"]``,
    ``[tabindex]`` — matched case-insensitively against the selector text.
    ``interactive: true`` overrides any selector.
  * Rects are border-box CSS pixels as captured; no DPR scaling, no
    padding/margin expansion (the snapshot's rect is the hit box).
  * Gap is the Euclidean edge distance: 0 on a shared axis when the boxes
    overlap on that axis, else the axis separation; the pair gap is the
    smaller axis separation (0 when the boxes overlap on both axes, i.e.
    they intersect). Negative gaps are reported as ``-1`` (overlap).
  * Zero-area rects (width or height <= 0) are treated as non-hit (A1).
  * Deterministic: no clock, no randomness; findings sorted as above.

Divergence check (why a new tool)
  tools/cua_click_target_overlap_detector.py reads an accessibility-tree
  JSON (roles + bboxes), defaults to WCAG 2.5.8 24px, and judges overlap
  area + undersize only — no neighbor-gap law, no CSS computed-style
  exemptions, no 44px default. This tool reads layout/CSS snapshots
  (selectors + computed styles) and judges the 44px touch rule plus the
  24px spacing exception. Disjoint input and disjoint laws.

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO/parse error (fail-closed).
Same 0/2/1 family as tools/check_font_family_stacks.py (W314).

Stdlib only: argparse, json, math, os, re, sys.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

SCHEMA = "l3-portfolio/touch-target-size-audit/v1"
TOOL_NAME = "tools/check_touch_target_sizes.py"

FINDING_LAWS = ("T1_undersized_target", "T2_tight_neighbor_gap")
ADVISORY_LAWS = ("A1_exempt_non_hit",)

DEFAULT_MIN_SIZE = 44
DEFAULT_MIN_GAP = 24

_SELECTOR_RE = re.compile(
    r"^(?:a|button|input|select|textarea)(?![\w-])"
    r"|\[role\s*=\s*['\"]?(?:button|link|tab|menuitem|switch)['\"]?\]"
    r"|\[tabindex[^\]]*\]",
    re.I,
)


class AuditError(ValueError):
    pass


def _rect_of(el: dict, ident: str) -> dict:
    rect = el.get("rect") if isinstance(el.get("rect"), dict) else el
    try:
        return {"x": float(rect["x"]), "y": float(rect["y"]),
                "width": float(rect["width"]), "height": float(rect["height"])}
    except (KeyError, TypeError, ValueError) as exc:
        raise AuditError(f"{ident}: rect needs numeric x/y/width/height") from exc


def _is_interactive(el: dict) -> bool:
    if el.get("interactive") is True:
        return True
    sel = str(el.get("selector") or "")
    return bool(_SELECTOR_RE.search(sel))


def _exempt_reason(el: dict, rect: dict):
    styles = el.get("styles") if isinstance(el.get("styles"), dict) else {}
    disp = str(styles.get("display", "")).strip().lower()
    vis = str(styles.get("visibility", "")).strip().lower()
    pe = str(styles.get("pointer-events", "")).strip().lower()
    if disp == "none":
        return "display: none"
    if vis in ("hidden", "collapse"):
        return f"visibility: {vis}"
    if pe == "none":
        return "pointer-events: none"
    if disp == "inline":
        return "display: inline (inline exception)"
    if rect["width"] <= 0 or rect["height"] <= 0:
        return "zero-area rect"
    return None


def _gap(a: dict, b: dict) -> float:
    """Edge-to-edge gap: -1 when the boxes intersect, else axis separation."""
    dx = max(b["x"] - (a["x"] + a["width"]), a["x"] - (b["x"] + b["width"]))
    dy = max(b["y"] - (a["y"] + a["height"]), a["y"] - (b["y"] + b["height"]))
    if dx <= 0 and dy <= 0:
        return -1.0
    if dx > 0 and dy > 0:
        return math.hypot(dx, dy)
    return float(max(dx, dy))


def audit(data, min_size: int = DEFAULT_MIN_SIZE,
         min_gap: int = DEFAULT_MIN_GAP) -> dict:
    if isinstance(data, dict):
        elements = data.get("elements")
    else:
        elements = data
    if not isinstance(elements, list):
        raise AuditError("input must be a JSON list or {'elements': [...]}")
    targets, advisories = [], []
    for i, el in enumerate(elements):
        if not isinstance(el, dict):
            raise AuditError(f"elements[{i}] is not an object")
        ident = str(el.get("selector") or el.get("id") or f"elements[{i}]")
        if not _is_interactive(el):
            continue
        rect = _rect_of(el, ident)
        reason = _exempt_reason(el, rect)
        if reason:
            advisories.append({"law": "A1_exempt_non_hit", "selector": ident,
                               "detail": f"exempt from T1/T2: {reason}"})
            continue
        targets.append({"selector": ident, "rect": rect})
    findings = []
    for t in targets:
        r = t["rect"]
        if r["width"] < min_size or r["height"] < min_size:
            findings.append({
                "law": "T1_undersized_target", "selector": t["selector"],
                "detail": f"{r['width']:g}x{r['height']:g} CSS px < "
                          f"{min_size}x{min_size} minimum"})
    for i, a in enumerate(targets):
        for b in targets[i + 1:]:
            gap = _gap(a["rect"], b["rect"])
            if gap < min_gap:
                lo, hi = sorted((a["selector"], b["selector"]))
                findings.append({
                    "law": "T2_tight_neighbor_gap", "selector": f"{lo} <-> {hi}",
                    "detail": f"edge gap {gap:g}px < {min_gap}px "
                              f"({'overlap' if gap < 0 else 'tight'})"})
    findings.sort(key=lambda f: (f["law"], f["selector"]))
    advisories.sort(key=lambda a: a["selector"])
    return {
        "schema": SCHEMA, "tool": TOOL_NAME,
        "min_size": min_size, "min_gap": min_gap,
        "targets": [{"selector": t["selector"], "rect": t["rect"]}
                    for t in targets],
        "findings": findings, "advisories": advisories,
        "counts": {"elements": len(elements), "targets": len(targets),
                   "findings": len(findings), "advisories": len(advisories)},
    }


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(env: dict, title: str) -> str:
    out = [f"# {title}", "",
           f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
           "0 clean / 2 findings / 1 error", "",
           "## Summary", "",
           f"- Snapshot elements: {env['counts']['elements']}",
           f"- Interactive hit targets judged: {env['counts']['targets']}",
           f"- Laws: min size {env['min_size']}x{env['min_size']} CSS px, "
           f"min neighbor gap {env['min_gap']}px",
           f"- Findings: {env['counts']['findings']} | "
           f"Advisories: {env['counts']['advisories']}",
           f"- Verdict: {'FINDINGS' if env['counts']['findings'] else 'CLEAN'}",
           "", "## Findings", "",
           "| # | Law | Selector | Detail |", "|---:|---|---|---|"]
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {f['law']} | `{_esc(f['selector'])}` | "
                   f"{_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | none |")
    out += ["", "## Advisories", "",
            "| # | Law | Selector | Detail |", "|---:|---|---|---|"]
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {a['law']} | `{_esc(a['selector'])}` | "
                   f"{_esc(a['detail'])} |")
    if not env["advisories"]:
        out.append("| — | — | — | none |")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Mobile touch-target size audit: 44x44 minimum and "
                    "24px neighbor spacing from a layout/CSS snapshot JSON.")
    ap.add_argument("file", help="layout/CSS snapshot JSON")
    ap.add_argument("--min-size", type=int, metavar="N", default=DEFAULT_MIN_SIZE,
                    help="minimum hit-target side in CSS px (default 44)")
    ap.add_argument("--min-gap", type=int, metavar="N", default=DEFAULT_MIN_GAP,
                    help="minimum edge gap between targets in CSS px "
                         "(default 24)")
    ap.add_argument("--json", action="store_true", help="print the envelope")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)
    if args.min_size < 1 or args.min_gap < 0:
        print("error: --min-size must be >= 1 and --min-gap >= 0",
              file=sys.stderr)
        return 1
    if not os.path.isfile(args.file):
        print(f"error: not a file: {args.file}", file=sys.stderr)
        return 1
    try:
        with open(args.file, encoding="utf-8") as fh:
            data = json.load(fh)
        env = audit(data, args.min_size, args.min_gap)
    except (OSError, json.JSONDecodeError, AuditError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    title = args.title or (
        f"Touch Target Size Audit \u2014 {os.path.basename(args.file)}")
    md = render_md(env, title)
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem = args.out[:-3] if args.out.endswith(".md") else args.out
            _write_atomic(stem + ".json", json.dumps(env, indent=2) + "\n")
    if args.json:
        print(json.dumps(env, indent=2))
    elif not args.quiet:
        print(md)
    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
