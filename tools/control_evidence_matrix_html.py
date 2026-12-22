#!/usr/bin/env python3
"""Wave 97 (2026-12-21) — compliance control-to-evidence coverage matrix CLI
(JSON->HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic compliance
census (CONTROL x EVIDENCE ARTIFACT -> evidence STATUS) and renders an
accessible dark-theme HTML matrix table with the status word printed in every
cell (colour is never the only channel), per-control verdicts, per-status
totals, a status legend, and a results.json envelope. Zero external references
in the output.

Divergence from the wave-95 sibling ``tools/attack_surface_heatmap_html.py``:
that tool renders category x DEFENSE-LAYER TEST **counts** into a heatmap with
a continuous navy->amber ramp, because the cell value is a magnitude. This tool
renders control x EVIDENCE ARTIFACT **statuses** into a matrix with four FIXED
categorical colours, because an evidence status is a class, not a quantity:
interpolating "partial" halfway between "present" and "missing" would invent a
magnitude the audit never asserted.

Accepted input schema (``l3-portfolio/control-evidence-matrix/v1``)::

    {
      "title":     "...",                       # optional
      "controls":  ["AC-2"],                    # optional explicit ROW order
      "artifacts": ["ssp.pdf"],                 # optional explicit COLUMN order
      "evidence": [
        {"control": "AC-2", "artifact": "ssp.pdf", "status": "present"},
        ...
      ]
    }

Without an explicit order list, rows/columns keep FIRST-APPEARANCE order
(deterministic, no hash-order dependence — wave-179 law).

Laws (all pinned by tools/test_control_evidence_matrix_html.py):
  - STATUS-ENUM law: ``status`` must be one of present / partial / missing /
    not_applicable. Anything else is a ``bad_status`` violation — the tool
    never guesses a synonym, because a misread status is an audit misstatement.
  - MISSING-CELL law (disclosed divergence from wave-95's COUNT-MATRIX law):
    an absent (control, artifact) pair renders as ``missing``, NOT as
    not_applicable and NOT as a violation. An unmapped pair is the coverage
    gap; ``not_applicable`` is a positive assertion a human must make
    explicitly, so it can never be inferred from silence.
  - duplicate — same (control, artifact) twice; FIRST wins.
  - Violations (deterministically sorted by (kind, control, artifact)):
      bad_json     — root is not an object
      bad_record   — record is not an object or lacks control/artifact/status
      bad_status   — status not in the enum
      bad_axis     — controls/artifacts not a list of non-empty strings
      duplicate    — repeated (control, artifact); first occurrence wins
      empty_input  — zero valid records after parsing
  - N/A-DENOMINATOR law: not_applicable cells are EXCLUDED from every
    completeness denominator. A control whose evidence is all n/a is
    ``not_applicable`` with completeness ``null`` — never 0%, because a
    control that does not apply is not an unmet control.
  - COMPLETENESS law: completeness(control) = present / (present + partial +
    missing) over that control's applicable cells; coverage() is the same
    ratio over the whole matrix.
  - VERDICT law (per control): ``not_applicable`` when applicable == 0;
    ``ready`` when no missing AND no partial; ``at_risk`` when any missing;
    ``incomplete`` otherwise (partials only). The verdict is printed in the
    row header's ``title`` and in the summary, so it is never colour-only.
  - GAP law: the envelope and the HTML summary name the worst control
    (argmin completeness over controls with applicable > 0, first wins ties)
    and the weakest artifact (argmax missing count across columns, first wins
    ties, only when that count > 0).
  - Totals: per-status counts per row, per column, and matrix-wide; rendered
    as a ``<tfoot>`` band.
  - Accessibility: ``<table>`` with ``<caption>``, ``th scope="col"`` /
    ``th scope="row"``, per-cell ``title`` + ``aria-label`` carrying the
    control, the artifact and the status word, ``role="status"`` summary.
  - Zero-external law: NO http:// or https:// reference anywhere in output
    (inline ``<style>`` only; no script/link/img/src).
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - Determinism: no clock, no hostname, no RNG -> byte-identical re-renders.
  - Leak law: envelope ``input`` spelled repo-root-relative via
    relocatable(); committed artefacts pinned free of the private home root.

Search grounding (search_hub web 2026-12-21): the RMF/SSP/POA&M evidence-mapping
artefacts named in the hits (bebee ISSO/RMF job description listing "evidence
mappings" among RMF artifacts; nhimg.org framework-alignment table mapping
OWASP/NIST CSF 2.0/AI RMF/SP 800-53 Rev 5 controls to operational risks)
support the control x artifact shape and the present/partial/missing scale;
no external source states a matrix law worth adopting over the house laws, and
none was invented beyond the N/A-DENOMINATOR and VERDICT laws this tool needs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/control-evidence-matrix/v1"
HTML_NAME = "matrix.html"
JSON_NAME = "results.json"
DEFAULT_TITLE = "Compliance control-to-evidence coverage matrix"
DEFAULT_INPUT = Path(__file__).resolve().parent / \
    "control_evidence_matrix_example.json"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / \
    "runs" / "control-evidence-matrix"

STATUSES = ("present", "partial", "missing", "not_applicable")
# Fixed categorical colours — no interpolation (see module docstring).
STATUS_COLOR = {
    "present": "#2ea043",
    "partial": "#d29922",
    "missing": "#f85149",
    "not_applicable": "#30363d",
}
STATUS_WORD = {
    "present": "present",
    "partial": "partial",
    "missing": "missing",
    "not_applicable": "n/a",
}
BG = "#0d1b2a"
PANEL = "#161b22"
FG = "#e6e7e3"
MUTED = "#9aa4b2"
BORDER = "#30363d"


def esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        return str(path.resolve().relative_to(DEFAULT_OUT.parent.parent))
    except (ValueError, OSError):
        return None


# -------------------------------------------------------------------- parse


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x != ""


def parse_input(payload: object) -> Tuple[List[dict], List[str], List[str],
                                          List[dict]]:
    """(valid_records, controls_axis, artifacts_axis, violations)."""
    viol: List[dict] = []
    if not isinstance(payload, dict):
        return [], [], [], [{"kind": "bad_json", "control": "",
                             "artifact": "",
                             "detail": "root is not an object"}]
    raw = payload.get("evidence")
    if not isinstance(raw, list):
        raw = []
        viol.append({"kind": "bad_record", "control": "", "artifact": "",
                     "detail": "evidence is not a list"})
    ctl_axis = payload.get("controls")
    art_axis = payload.get("artifacts")
    for axis, name in ((ctl_axis, "controls"), (art_axis, "artifacts")):
        if axis is not None and (not isinstance(axis, list)
                                 or not all(_is_str(x) for x in axis)):
            viol.append({"kind": "bad_axis", "control": "",
                         "artifact": name,
                         "detail": f"{name} must be a list of non-empty "
                                   f"strings"})
    valid: List[dict] = []
    seen: set = set()
    for rec in raw:
        if not isinstance(rec, dict) or not _is_str(rec.get("control")) \
                or not _is_str(rec.get("artifact")) or "status" not in rec:
            viol.append({"kind": "bad_record",
                         "control": rec.get("control", "")
                         if isinstance(rec, dict)
                         and _is_str(rec.get("control")) else "",
                         "artifact": rec.get("artifact", "")
                         if isinstance(rec, dict)
                         and _is_str(rec.get("artifact")) else "",
                         "detail": "record lacks control/artifact/status"})
            continue
        status = rec["status"]
        if not isinstance(status, str) or status not in STATUSES:
            viol.append({"kind": "bad_status", "control": rec["control"],
                         "artifact": rec["artifact"],
                         "detail": f"status {status!r} is not one of "
                                   f"{list(STATUSES)}"})
            continue
        key = (rec["control"], rec["artifact"])
        if key in seen:
            viol.append({"kind": "duplicate", "control": rec["control"],
                         "artifact": rec["artifact"],
                         "detail": "first occurrence wins"})
            continue
        seen.add(key)
        valid.append({"control": rec["control"], "artifact": rec["artifact"],
                      "status": status})
    viol.sort(key=lambda v: (v["kind"], v["control"], v["artifact"]))
    return valid, ctl_axis or [], art_axis or [], viol


def _axis_order(valid: List[dict], axis: List[str], key: str) -> List[str]:
    """Explicit axis first, then first-appearance overflow, deduped."""
    out: List[str] = [x for x in axis if _is_str(x)]
    for r in valid:
        if r[key] not in out:
            out.append(r[key])
    return list(dict.fromkeys(out))


def order_axes(valid: List[dict], ctl_axis: List[str],
               art_axis: List[str]) -> Tuple[List[str], List[str]]:
    return (_axis_order(valid, ctl_axis, "control"),
            _axis_order(valid, art_axis, "artifact"))


# ------------------------------------------------------------------- colour


def rel_luminance(hex_color: str) -> float:
    """WCAG relative luminance of a #rrggbb colour."""
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def text_color_for(hex_fill: str) -> str:
    """Dark text on a light fill, light text on a dark fill (flip law)."""
    return "#0d1b2a" if rel_luminance(hex_fill) > 0.35 else FG


# ------------------------------------------------------------------ rollup


def completeness(present: int, partial: int, missing: int) -> Optional[float]:
    """present / applicable, or None when nothing applies (N/A law)."""
    applicable = present + partial + missing
    return (present / applicable) if applicable else None


def verdict(present: int, partial: int, missing: int) -> str:
    applicable = present + partial + missing
    if applicable == 0:
        return "not_applicable"
    if missing:
        return "at_risk"
    if partial:
        return "incomplete"
    return "ready"


def build_rows(valid: List[dict], controls: List[str],
               artifacts: List[str]) -> List[dict]:
    table = {(r["control"], r["artifact"]): r["status"] for r in valid}
    rows: List[dict] = []
    for c in controls:
        # MISSING-CELL law: silence is a gap, never an n/a assertion.
        statuses = [table.get((c, a), "missing") for a in artifacts]
        counts = {s: statuses.count(s) for s in STATUSES}
        comp = completeness(counts["present"], counts["partial"],
                            counts["missing"])
        rows.append({"control": c, "statuses": statuses, "counts": counts,
                     "completeness": comp,
                     "verdict": verdict(counts["present"], counts["partial"],
                                        counts["missing"])})
    return rows


def _first_argmin(values: List[Tuple[str, float]]) -> Optional[str]:
    """Name of the smallest value; first wins ties; None when empty."""
    if not values:
        return None
    best = values[0]
    for cand in values[1:]:
        if cand[1] < best[1]:
            best = cand
    return best[0]


def _first_argmax(values: List[Tuple[str, int]]) -> Optional[str]:
    if not values:
        return None
    best = values[0]
    for cand in values[1:]:
        if cand[1] > best[1]:
            best = cand
    return best[0] if best[1] > 0 else None


def build_report(doc: object, title: Optional[str] = None,
                 source_path: Optional[Path] = None
                 ) -> Tuple[str, Dict[str, Any], int]:
    valid, ctl_axis, art_axis, viol = parse_input(doc)
    heading = title or (doc.get("title") if isinstance(doc, dict)
                        and isinstance(doc.get("title"), str)
                        and doc.get("title") else DEFAULT_TITLE)
    inp = relocatable(source_path) if source_path else "inline"
    if not valid:
        viol = sorted(viol + [{"kind": "empty_input", "control": "",
                               "artifact": "", "detail": "no valid evidence"}],
                      key=lambda v: (v["kind"], v["control"], v["artifact"]))
        env = {"schema": SCHEMA, "title": heading, "input": inp,
               "n_controls": 0, "n_artifacts": 0, "n_records": 0,
               "statuses": list(STATUSES), "controls": [], "artifacts": [],
               "rows": [], "column_totals": [], "status_totals":
               {s: 0 for s in STATUSES}, "cells": 0, "coverage": None,
               "worst_control": None, "weakest_artifact": None,
               "verdict_counts": {}, "violations": viol}
        return render_html(env), env, 2
    controls, artifacts = order_axes(valid, ctl_axis, art_axis)
    rows = build_rows(valid, controls, artifacts)
    col_totals = []
    for i, a in enumerate(artifacts):
        col = {s: sum(r["counts"][s] for r in rows
                      if r["statuses"][i] == s) for s in STATUSES}
        col_totals.append({"artifact": a, **col})
    status_totals = {s: sum(r["counts"][s] for r in rows) for s in STATUSES}
    coverage = completeness(status_totals["present"], status_totals["partial"],
                            status_totals["missing"])
    scored = [(r["control"], r["completeness"]) for r in rows
              if r["completeness"] is not None]
    worst = _first_argmin(scored)
    weakest = _first_argmax([(c["artifact"], c["missing"]) for c in col_totals])
    verdict_counts: Dict[str, int] = {}
    for r in rows:
        verdict_counts[r["verdict"]] = verdict_counts.get(r["verdict"], 0) + 1
    env: Dict[str, Any] = {
        "schema": SCHEMA, "title": heading, "input": inp,
        "n_controls": len(controls), "n_artifacts": len(artifacts),
        "n_records": len(valid), "statuses": list(STATUSES),
        "controls": controls, "artifacts": artifacts, "rows": rows,
        "column_totals": col_totals, "status_totals": status_totals,
        "cells": len(controls) * len(artifacts), "coverage": coverage,
        "worst_control": worst, "weakest_artifact": weakest,
        "verdict_counts": verdict_counts, "violations": viol,
    }
    rc = 2 if viol else 0
    return render_html(env), env, rc


# ------------------------------------------------------------------- render


STYLE = """
body{background:%(bg)s;color:%(fg)s;font-family:ui-monospace,SFMono-Regular,
Menlo,Consolas,monospace;margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}
p.meta{color:%(muted)s;font-size:13px;margin:0 0 16px}
div.wrap{overflow-x:auto}
table{border-collapse:separate;border-spacing:2px;background:%(panel)s}
caption{caption-side:top;text-align:left;color:%(muted)s;font-size:13px;
padding:0 0 8px}
th,td{padding:6px 10px;font-size:14px;text-align:center;white-space:nowrap}
th{color:%(fg)s;font-weight:600}
th[scope=row]{text-align:left}
thead th{border-bottom:1px solid %(border)s}
tfoot th,tfoot td{border-top:1px solid %(border)s;color:%(muted)s}
p.summary{font-size:14px;margin:16px 0 8px}
ul.legend{list-style:none;padding:0;margin:8px 0 0;font-size:13px;
color:%(muted)s}
ul.legend li{display:inline-block;margin-right:18px}
span.sw{display:inline-block;width:14px;height:14px;vertical-align:-2px;
margin-right:6px;border:1px solid %(border)s}
footer{color:%(muted)s;font-size:12px;margin-top:16px}
""" % {"bg": BG, "fg": FG, "panel": PANEL, "muted": MUTED, "border": BORDER}


def _cell(status: str, control: str, artifact: str) -> str:
    fill = STATUS_COLOR[status]
    word = STATUS_WORD[status]
    label = (f"{control} / {artifact}: evidence {status.replace('_', ' ')}")
    return (f'<td style="background:{fill};color:{text_color_for(fill)}" '
            f'title="{esc(label)}" aria-label="{esc(label)}">'
            f'{esc(word)}</td>')


def _pct(v: Optional[float]) -> str:
    return "n/a" if v is None else f"{v * 100:.0f}%"


def render_html(env: Dict[str, Any]) -> str:
    artifacts: List[str] = env["artifacts"]
    rows: List[dict] = env["rows"]
    out: List[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, '
               'initial-scale=1">')
    out.append(f"<title>{esc(env['title'])}</title>")
    out.append(f"<style>{STYLE}</style>")
    out.append("</head><body>")
    out.append(f"<h1>{esc(env['title'])}</h1>")
    out.append(f'<p class="meta">schema {esc(env["schema"])} · input '
               f'{esc(env["input"])} · {env["n_controls"]} controls × '
               f'{env["n_artifacts"]} artifacts · {env["cells"]} cells</p>')
    out.append('<div class="wrap">')
    out.append('<table aria-label="control to evidence coverage matrix">')
    out.append('<caption>Each cell is the evidence status for one control '
               '× artifact pair; the status word is printed in every cell, '
               'so colour is never the only channel. An unmapped pair '
               'reads "missing". The artifact-totals row reads '
               'present/partial/missing/n.a. per column.</caption>')
    out.append("<thead><tr><th scope=\"col\">control</th>")
    for a in artifacts:
        out.append(f'<th scope="col">{esc(a)}</th>')
    out.append('<th scope="col">completeness</th>')
    out.append('<th scope="col">verdict</th>')
    out.append("</tr></thead><tbody>")
    for r in rows:
        verdict_txt = r["verdict"].replace("_", " ")
        out.append(f'<tr><th scope="row" title="{esc(r["control"])}: '
                   f'{esc(verdict_txt)} ({_pct(r["completeness"])} '
                   f'complete)">{esc(r["control"])}</th>')
        for status, a in zip(r["statuses"], artifacts):
            out.append(_cell(status, r["control"], a))
        out.append(f'<td>{_pct(r["completeness"])}</td>')
        out.append(f'<td title="{esc(verdict_txt)}">'
                   f'{esc(verdict_txt)}</td>')
        out.append("</tr>")
    out.append("</tbody>")
    out.append("<tfoot><tr><th scope=\"row\" title=\"per-artifact status "
               "counts\">artifact totals</th>")
    for c in env["column_totals"]:
        parts = " ".join(f"{STATUS_WORD[s]}={c[s]}" for s in STATUSES)
        out.append(f'<td title="{esc(c["artifact"])}: {esc(parts)}">'
                   f'{c["present"]}/{c["partial"]}/{c["missing"]}/'
                   f'{c["not_applicable"]}</td>')
    out.append(f'<td>{_pct(env["coverage"])}</td><td>—</td>')
    out.append("</tr></tfoot></table></div>")
    st = env["status_totals"]
    out.append(f'<p class="summary" role="status">Coverage '
               f'{_pct(env["coverage"])} — present {st["present"]}, partial '
               f'{st["partial"]}, missing {st["missing"]}, not applicable '
               f'{st["not_applicable"]} of {env["cells"]} cells.'
               + (f' Worst control: {esc(env["worst_control"])}.'
                  if env["worst_control"] else "")
               + (f' Weakest artifact: {esc(env["weakest_artifact"])}.'
                  if env["weakest_artifact"] else "")
               + (f' Violations: {len(env["violations"])}.'
                  if env["violations"] else "") + "</p>")
    out.append('<ul class="legend">')
    for s in STATUSES:
        out.append(f'<li><span class="sw" style="background:'
                   f'{STATUS_COLOR[s]}"></span>{esc(s.replace("_", " "))}'
                   f' = {st[s]}</li>')
    out.append("</ul>")
    out.append("<footer>Synthetic data. Every cell carries its status word "
               "as text; not-applicable cells are excluded from every "
               "completeness denominator.</footer>")
    out.append("</body></html>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="control_evidence_matrix_html",
        description="Compliance control x evidence artifact status matrix "
                    "HTML. rc 0 clean / 1 unreadable / 2 violations.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"evidence JSON (default {DEFAULT_INPUT.name})")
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
    rendered = {
        HTML_NAME: text,
        JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n",
    }
    if args.json:
        print(rendered[JSON_NAME], end="")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, body in rendered.items():
        (args.out / name).write_text(body, encoding="utf-8")
    print(f"wrote {len(rendered)} artefacts to {args.out}: "
          + ", ".join(sorted(rendered)), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
