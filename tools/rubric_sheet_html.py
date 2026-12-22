#!/usr/bin/env python3
"""Wave 104 (2026-12-21) — printable grader rubric sheet CLI (JSON -> HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic rubric
(weighted criteria, each with an ordered score scale) and renders an
accessible, printable dark-theme HTML grader sheet — real radio groups per
criterion, a weighted-totals block with the pass mark in points, a print
stylesheet, and a ``results.json`` envelope. Zero external references.

Divergence from siblings:
  - ``tools/rubric_scorecard_md.py`` (wave 185) SCORES finished rows and ranks
    them into Markdown.
  - ``tools/rubric_diff_html.py`` diffs two rubric versions.
  This tool emits a BLANK sheet a human grader fills in, on screen or on paper,
  so it needs controls, a write-in totals block and a print stylesheet rather
  than a computed ranking.

Accepted input schema (``l3-portfolio/rubric-sheet/v1``)::

    {
      "title": "...",                       # optional
      "threshold": 0.7,                     # optional, normalised [0, 1]
      "criteria": [
        {"id": "accuracy", "label": "Factual accuracy",
         "description": "...",              # optional
         "weight": 2.0,
         "levels": [{"score": 0, "label": "wrong"},
                    {"score": 2, "label": "mostly right"},
                    {"score": 4, "label": "fully correct"}]},
        ...
      ]
    }

Laws (all pinned by tools/test_rubric_sheet_html.py):
  - CRITERION law: ``id`` must match ``^[A-Za-z0-9][A-Za-z0-9_-]*$`` (it
    becomes an HTML ``id``/``name`` fragment) and be unique; ``label`` must be
    a non-empty string. Violations name the criterion id when usable, else the
    1-based index.
  - WEIGHT law: ``weight`` must be a finite number > 0 (``bool`` rejected). A
    zero or negative weight is a ``bad_weight`` violation rather than a
    silently dropped criterion: a criterion that contributes nothing to the
    total looks graded and is not.
  - LEVELS law: ``levels`` must be a non-empty list of ``{score, label}`` with
    finite numeric, STRICTLY INCREASING scores. An out-of-order scale makes a
    higher score read as worse, so it is refused rather than sorted.
  - SPAN law: ``max_total > min_total`` over the whole sheet, else
    ``degenerate_scale`` — a rubric whose every level scores the same grades
    nothing.
  - TOTAL law: ``min_total = sum(w * min_score)``,
    ``max_total = sum(w * max_score)``, and the pass mark is
    ``min_total + threshold * (max_total - min_total)``. The sheet prints the
    pass mark in POINTS (and the normalised threshold beside it) so the grader
    never has to normalise by hand.
  - THRESHOLD law: ``threshold`` (input or default 0.7) must be a finite number
    in [0, 1]; ``bool`` rejected.
  - NO-RENDER-ON-VIOLATION law (house, wave 103): with any violation the tool
    writes the envelope only and NO sheet HTML (rc 2). A rubric sheet that
    silently drops a criterion is worse than no sheet.
  - A11Y law: root ``<section aria-labelledby>``; one ``<fieldset>`` per
    criterion whose ``<legend>`` names the criterion and states its weight and
    point ceiling; every radio has a ``<label for>`` carrying the score AND the
    level word; radios in one criterion share a ``name`` so arrow keys move
    within the group; ids prefixed ``rs-`` and unique; grader notes are a
    labelled ``<textarea>``.
  - NO-JS law: no ``<script>`` at all. The sheet must fill and print with
    scripting disabled — a paper grader has no runtime, and a script-computed
    total would also be the one number a printout cannot reproduce.
  - PRINT law: ``@media print`` forces white background and black text (the
    dark theme is screen-only), keeps every criterion on one page
    (``break-inside: avoid``), draws 0.5pt borders, hides screen-only chrome,
    and reveals a print-only caption stating criteria count, max total and
    pass mark. Colour never carries meaning on paper (WCAG 1.4.1 by analogy).
  - Zero-CDN law: NO http/https/xmlns substring, no script/link/img/@import/
    xlink/src; inline ``<style>`` only.
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - Determinism: no clock, no hostname, no RNG -> byte-identical re-renders.
  - Leak law: envelope ``input`` spelled repo-root-relative via relocatable().

Search grounding (search_hub web + deep, 2026-12-21): fieldset/legend grouping
for related radios (sendform.net fieldset-and-legend guide; coolfields.co.uk
accessible forms; swiss/styleguide issue 142 on missing fieldsets); print
stylesheet practice (flaviocopes.com css-printing; css.dev/learn/print;
accessible-data-interfaces.com print stylesheets for data tables — force
``color: #000`` on paper, ``break-inside: avoid`` on rows, print-only caption,
status as text because browsers drop background colours).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/rubric-sheet/v1"
HTML_NAME = "sheet.html"
JSON_NAME = "results.json"
DEFAULT_TITLE = "Grader rubric sheet"
DEFAULT_THRESHOLD = 0.7
DEFAULT_INPUT = Path(__file__).resolve().parent / "rubric_sheet_example.json"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "runs" / "rubric-sheet"

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")

BG = "#0d1117"
PANEL = "#161b22"
FG = "#e6edf3"
MUTED = "#9aa4b2"
BORDER = "#30363d"
ACCENT = "#58a6ff"


def esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        return str(path.resolve().relative_to(DEFAULT_OUT.parent.parent))
    except (ValueError, OSError):
        return None


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x.strip() != ""


def _is_num(x: object) -> bool:
    return (isinstance(x, (int, float)) and not isinstance(x, bool)
            and math.isfinite(x))


def fmt(x: float) -> str:
    """Two-decimal points spelling, trailing zeros kept (0.00 not 0)."""
    return f"{x:.2f}"


def parse_input(payload: object) -> Tuple[List[dict], float, List[dict]]:
    """Return (criteria, threshold, violations)."""
    viol: List[dict] = []

    def bad(kind: str, crit: str, detail: str) -> None:
        viol.append({"kind": kind, "criterion": crit, "detail": detail})

    if not isinstance(payload, dict):
        return [], DEFAULT_THRESHOLD, [{"kind": "bad_root", "criterion": "",
                                        "detail": "input is not an object"}]
    threshold = payload.get("threshold", DEFAULT_THRESHOLD)
    if not _is_num(threshold) or not 0.0 <= float(threshold) <= 1.0:
        bad("bad_threshold", "", "threshold must be a finite number in [0, 1]")
        threshold = DEFAULT_THRESHOLD
    threshold = float(threshold)
    raw_criteria = payload.get("criteria")
    if not isinstance(raw_criteria, list):
        bad("bad_criteria", "", "criteria must be a list")
        return [], threshold, viol
    if not raw_criteria:
        bad("empty_criteria", "", "no criteria")
        return [], threshold, viol
    out: List[dict] = []
    seen: set = set()
    for idx, raw in enumerate(raw_criteria, 1):
        cid = raw.get("id") if isinstance(raw, dict) else None
        name = cid if _is_str(cid) else f"#{idx}"
        if not isinstance(raw, dict):
            bad("bad_criterion", name, "criterion is not an object")
            continue
        if not _is_str(cid) or not ID_RE.match(cid):
            bad("bad_id", name, "id must match ^[A-Za-z0-9][A-Za-z0-9_-]*$")
            continue
        if cid in seen:
            bad("duplicate_id", name, "id appears more than once")
            continue
        seen.add(cid)
        label = raw.get("label")
        if not _is_str(label):
            bad("bad_criterion", name, "label must be a non-empty string")
            continue
        desc = raw.get("description", "")
        if desc is not None and not isinstance(desc, str):
            bad("bad_criterion", name, "description must be a string")
            continue
        weight = raw.get("weight", 1.0)
        if not _is_num(weight) or float(weight) <= 0.0:
            bad("bad_weight", name,
                "weight must be a finite number > 0 (a zero-weight criterion "
                "would be graded but never counted)")
            continue
        weight = float(weight)
        raw_levels = raw.get("levels")
        if not isinstance(raw_levels, list) or not raw_levels:
            bad("bad_levels", name, "levels must be a non-empty list")
            continue
        levels: List[dict] = []
        ok = True
        prev: Optional[float] = None
        for lv in raw_levels:
            if not isinstance(lv, dict):
                bad("bad_levels", name, "level is not an object")
                ok = False
                break
            score = lv.get("score")
            llabel = lv.get("label")
            if not _is_num(score) or not _is_str(llabel):
                bad("bad_levels", name,
                    "level needs a finite numeric score and a non-empty label")
                ok = False
                break
            score = float(score)
            if prev is not None and score == prev:
                bad("duplicate_score", name,
                    f"score {fmt(score)} appears twice")
                ok = False
                break
            if prev is not None and score < prev:
                bad("non_increasing_scores", name,
                    "scores must strictly increase (a descending scale would "
                    "read a higher score as worse)")
                ok = False
                break
            prev = score
            levels.append({"score": score, "label": llabel.strip()})
        if not ok:
            continue
        out.append({"id": cid, "label": label.strip(),
                    "description": (desc or "").strip(), "weight": weight,
                    "levels": levels, "min_score": levels[0]["score"],
                    "max_score": levels[-1]["score"],
                    "points_min": weight * levels[0]["score"],
                    "points_max": weight * levels[-1]["score"]})
    viol.sort(key=lambda v: (v["kind"], v["criterion"], v["detail"]))
    return out, threshold, viol


def build_report(doc: object, title: Optional[str] = None,
                 source_path: Optional[Path] = None
                 ) -> Tuple[Optional[str], Dict[str, Any], int]:
    criteria, threshold, viol = parse_input(doc)
    resolved = title or (doc.get("title") if isinstance(doc, dict) else None) \
        or DEFAULT_TITLE
    min_total = sum(c["points_min"] for c in criteria)
    max_total = sum(c["points_max"] for c in criteria)
    span = max_total - min_total
    if not viol and criteria and span <= 0.0:
        viol.append({"kind": "degenerate_scale", "criterion": "",
                     "detail": "max_total == min_total: the scale grades "
                               "nothing"})
        viol.sort(key=lambda v: (v["kind"], v["criterion"], v["detail"]))
    threshold_points = min_total + threshold * span
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "input": relocatable(source_path) if source_path else None,
        "title": resolved,
        "threshold": threshold,
        "n_criteria": len(criteria),
        "n_levels": sum(len(c["levels"]) for c in criteria),
        "min_total": min_total,
        "max_total": max_total,
        "threshold_points": threshold_points,
        "criteria": criteria,
        "violations": viol,
        "rendered": not viol,
    }
    if viol:
        return None, env, 2
    return render_html(env), env, 0


def render_html(env: Dict[str, Any]) -> str:
    criteria = env["criteria"]
    out: List[str] = []
    a = out.append
    a('<section class="rs-sheet" aria-labelledby="rs-title">')
    a(f'<h2 class="rs-title" id="rs-title">{esc(env["title"])}</h2>')
    a(f'<p class="rs-sum" role="status">{env["n_criteria"]} criteria · '
      f'{env["n_levels"]} levels · {fmt(env["min_total"])}–'
      f'{fmt(env["max_total"])} points · pass ≥ '
      f'{fmt(env["threshold_points"])} points '
      f'(threshold {env["threshold"]:.2f} of the span)</p>')
    a('<style>'
      f'.rs-sheet{{margin:0;background:{BG};color:{FG};font:14px/1.55 '
      f'sans-serif;border:1px solid {BORDER};border-radius:6px;padding:16px '
      '20px}}'
      f'.rs-title{{margin:0 0 4px;font-size:18px;color:{FG}}}'
      f'.rs-sum{{margin:0 0 12px;font-size:12px;color:{MUTED}}}'
      f'.rs-crit{{margin:0 0 12px;border:1px solid {BORDER};border-radius:6px;'
      f'padding:10px 12px;background:{PANEL}}}'
      f'.rs-legend{{padding:0 6px;font-size:14px;color:{FG}}}'
      f'.rs-w{{font-size:12px;color:{MUTED}}}'
      f'.rs-desc{{margin:4px 0 8px;font-size:12px;color:{MUTED}}}'
      '.rs-levels{display:flex;flex-wrap:wrap;gap:6px 14px;margin:0;padding:0}'
      '.rs-opt{display:inline-flex;align-items:baseline;gap:5px}'
      f'.rs-opt label{{font-size:13px;color:{FG}}}'
      f'.rs-opt input{{accent-color:{ACCENT}}}'
      '.rs-totals{margin:14px 0 0;border-collapse:collapse;width:100%}'
      f'.rs-totals th,.rs-totals td{{border:1px solid {BORDER};padding:6px '
      f'8px;font-size:13px;text-align:left;color:{FG}}}'
      f'.rs-totals th{{background:{PANEL};font-weight:600}}'
      f'.rs-blank{{color:{MUTED};letter-spacing:.1em}}'
      '.rs-notes{margin:12px 0 0}'
      f'.rs-notes label{{display:block;font-size:12px;color:{MUTED};'
      'margin:0 0 4px}'
      f'.rs-notes textarea{{width:100%;box-sizing:border-box;background:'
      f'{BG};color:{FG};border:1px solid {BORDER};border-radius:4px;'
      'padding:6px;font:13px/1.5 sans-serif}'
      '.rs-printcap{display:none}'
      '@media print{'
      '.rs-sheet{background:#fff;color:#000;border:0;padding:0}'
      '.rs-sheet *{background:none!important;color:#000!important}'
      '.rs-crit{break-inside:avoid;border:0.5pt solid #000;margin:0 0 6pt}'
      '.rs-totals th,.rs-totals td{border:0.5pt solid #000;padding:3pt 5pt}'
      '.rs-opt input{accent-color:auto}'
      '.rs-printcap{display:block;font-size:9pt;margin:0 0 6pt}'
      '.rs-sum{display:none}'
      '}'
      '</style>')
    a(f'<p class="rs-printcap">{esc(env["title"])} — {env["n_criteria"]} '
      f'criteria, {fmt(env["min_total"])}–{fmt(env["max_total"])} points, '
      f'pass at {fmt(env["threshold_points"])} points.</p>')
    for c in criteria:
        a('<fieldset class="rs-crit">')
        a(f'<legend class="rs-legend">{esc(c["label"])} '
          f'<span class="rs-w">· weight {fmt(c["weight"])} · up to '
          f'{fmt(c["points_max"])} points</span></legend>')
        if c["description"]:
            a(f'<p class="rs-desc">{esc(c["description"])}</p>')
        a('<div class="rs-levels">')
        for i, lv in enumerate(c["levels"]):
            rid = f'rs-{c["id"]}-{i}'
            a(f'<span class="rs-opt"><input type="radio" id="{rid}" '
              f'name="rs-{c["id"]}" value="{fmt(lv["score"])}">'
              f'<label for="{rid}">{fmt(lv["score"])} — '
              f'{esc(lv["label"])}</label></span>')
        a('</div></fieldset>')
    a('<table class="rs-totals"><caption class="rs-w">Weighted scoring '
      'totals</caption><tbody>')
    a(f'<tr><th scope="row">Weighted total (Σ weight × score)</th>'
      f'<td><span class="rs-blank">________</span> / '
      f'{fmt(env["max_total"])} points</td></tr>')
    a(f'<tr><th scope="row">Pass mark</th><td>≥ '
      f'{fmt(env["threshold_points"])} points '
      f'(threshold {env["threshold"]:.2f} of the '
      f'{fmt(env["min_total"])}–{fmt(env["max_total"])} span)</td></tr>')
    a('<tr><th scope="row">Verdict</th><td>circle one: '
      '<strong>PASS</strong> / <strong>FAIL</strong></td></tr>')
    a('</tbody></table>')
    a('<p class="rs-notes"><label for="rs-notes">Grader notes</label>'
      '<textarea id="rs-notes" name="rs-notes" rows="4"></textarea></p>')
    a('</section>')
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="rubric_sheet_html",
        description="Weighted criteria JSON -> printable, accessible "
                    "dark-theme HTML grader rubric sheet. rc 0 clean / "
                    "1 unreadable / 2 violations (no HTML written).")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"rubric JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory")
    ap.add_argument("--title", default=None, help="heading override")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text, env, rc = build_report(doc, args.title, source_path=args.input)
    rendered = {JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n"}
    if text is not None:
        rendered[HTML_NAME] = text
    if args.json:
        print(rendered[JSON_NAME], end="")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, body in rendered.items():
        (args.out / name).write_text(body, encoding="utf-8")
    print(f"wrote {len(rendered)} artefact(s) to {args.out}: "
          + ", ".join(sorted(rendered)), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
