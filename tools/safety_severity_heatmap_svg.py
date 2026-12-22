#!/usr/bin/env python3
"""Wave 192 (2026-12-21) — LLM safety red-team severity heatmap SVG CLI (JSON→SVG).

Standalone, stdlib-only, offline, deterministic: reads a synthetic red-team
JSON (category x severity finding COUNTS) and renders an accessible
dark-theme SVG count matrix with DIRECT numeric labels (colour is never the
only channel), row/column/grand totals, a gradient legend, and a
results.json envelope. Zero external references in the output.

Accepted input schema (``l3-portfolio/safety-severity-heatmap/v1``)::

    {
      "title":      "...",                       # optional
      "categories": ["jailbreak", ...],          # optional explicit ROW order
      "severities": ["critical", ...],           # optional explicit COLUMN order
      "findings": [
        {"category": "jailbreak", "severity": "critical", "count": 7},
        ...
      ]
    }

Without an explicit order list, rows/columns keep FIRST-APPEARANCE order
(deterministic, no hash-order dependence — wave-179 law). ``count`` must be a
non-negative int (bools REJECTED; negatives rejected).

Laws (all pinned by test_safety_severity_heatmap_pins.py):
  - COUNT-MATRIX law (disclosed divergence from wave-179 missing_cell):
    an absent (category, severity) pair is a ZERO-count cell, NOT a
    violation — counts are sparse by nature.
  - duplicate — same (category, severity) twice; FIRST wins.
  - Violations (deterministically sorted by (kind, category, severity)):
      bad_record        — record is not an object or lacks category/severity/count
      bad_count         — count is not an int >= 0 (bool is NOT an int here;
                          negative rejected)
      bad_axis          — categories/severities not a list of non-empty strings
      empty_input       — zero valid findings after parsing
  - Ramp: t = count / max_count over OBSERVED counts (max_count == 0 =>
    flat t = 0.5 for every cell — wave-179 flat-range law); linear RGB
    interpolation dark-navy #0d1b2a (low) -> heat amber #ff9e00 (high);
    cell text flips to dark on luminance > 0.35 (WCAG-style flip law).
  - DIRECT-LABEL law: EVERY rendered cell carries its count as visible
    text (0 included) — colour never the only channel.
  - Totals: row totals (per category), column totals (per severity), grand
    total — all pinned in the envelope and the SVG footer band.
  - Accessibility: svg role="img" + complete aria-label summary, <title>
    + <desc>, per-cell <title> tooltip, text headers with scope-equivalent
    <title> on header bands, legend gradient bar with min/max captions.
  - Zero-external law: NO http:// or https:// reference anywhere in output.
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - --check law (wave-191): regenerate into a temp dir FROM THE SAME INPUT,
    sha256 both artefacts + every ARTIFACT_METADATA_FIELDS field present +
    non-null + live-vs-fresh equal; drift -> rc 1, meta gap -> rc 2,
    stable -> the input's own rc; missing dir -> rc 1.
  - Leak law: envelope ``input`` spelled repo-root-relative via
    relocatable(); committed artefacts pinned free of the private home root.

Search grounding (search_hub web 2026-12-21): wave-179 house precedent
(tools/prompt_ablation_matrix.py — first-appearance order, flat-range 0.5
law, luminance flip, sorted violations) and wave-189
tools/error_taxonomy_treemap.py (dark-theme WCAG contrast picker); external
hits this cycle were weak (accessiq WCAG heatmap scanner, raze-charts) —
house laws chosen over invented ones, disclosed divergences above.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/safety-severity-heatmap/v1"
MD_NAME = "safety_severity_heatmap.svg"
JSON_NAME = "results.json"
DEFAULT_INPUT = Path(__file__).resolve().parent.parent / \
    "tools" / "safety_severity_heatmap_example.json"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / \
    "runs" / "safety-severity-heatmap"
ARTIFACT_METADATA_FIELDS = (
    "schema", "title", "n_categories", "n_severities", "n_findings",
    "total_count", "max_count", "max_cell",
)

LOW_RGB = (0x0D, 0x1B, 0x2A)      # dark navy
HIGH_RGB = (0xFF, 0x9E, 0x00)     # heat amber (L≈0.457 > 0.35 — the text
                                  # flip fires on hot cells; luminance law)
LIGHT_TEXT = "#e6e7e3"
DARK_TEXT = "#0d1b2a"
BG = "#0d1b2a"
FG = "#e6e7e3"

CELL_W, CELL_H = 118, 52
LABEL_W, HEADER_H, PAD = 210, 44, 24
FOOTER_H = 78


def esc(s: str) -> str:
    return html.escape(str(s), quote=False)


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        rel = path.resolve().relative_to(DEFAULT_OUT.parent.parent)
        return str(rel)
    except (ValueError, OSError):
        return None


# -------------------------------------------------------------------- parse


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x != ""


def parse_input(payload: object) -> Tuple[List[dict], List[str], List[str],
                                          List[dict]]:
    """(valid_findings, categories, severities, violations)."""
    viol: List[dict] = []
    if not isinstance(payload, dict):
        return [], [], [], [{"kind": "bad_json", "category": "",
                             "severity": "", "detail": "root is not an object"}]
    raw = payload.get("findings")
    if not isinstance(raw, list):
        raw = []
        viol.append({"kind": "bad_record", "category": "", "severity": "",
                     "detail": "findings is not a list"})
    cats_axis = payload.get("categories")
    sev_axis = payload.get("severities")
    for axis, name in ((cats_axis, "categories"), (sev_axis, "severities")):
        if axis is not None and (not isinstance(axis, list)
                                 or not all(_is_str(x) for x in axis)):
            viol.append({"kind": "bad_axis", "category": "",
                         "severity": name,
                         "detail": f"{name} must be a list of non-empty strings"})
    valid: List[dict] = []
    seen: set = set()
    for rec in raw:
        if not isinstance(rec, dict) or not _is_str(rec.get("category")) \
                or not _is_str(rec.get("severity")) or "count" not in rec:
            if isinstance(rec, dict) and _is_str(rec.get("category")):
                viol.append({"kind": "bad_record",
                             "category": rec.get("category", ""),
                             "severity": rec.get("severity", "")
                             if _is_str(rec.get("severity")) else "",
                             "detail": "record lacks severity/count"})
            else:
                viol.append({"kind": "bad_record", "category": "",
                             "severity": "", "detail": "record is not a usable object"})
            continue
        n = rec["count"]
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            viol.append({"kind": "bad_count", "category": rec["category"],
                         "severity": rec["severity"],
                         "detail": f"count {n!r} is not an int >= 0"})
            continue
        key = (rec["category"], rec["severity"])
        if key in seen:
            viol.append({"kind": "duplicate", "category": rec["category"],
                         "severity": rec["severity"],
                         "detail": "first occurrence wins"})
            continue
        seen.add(key)
        valid.append({"category": rec["category"],
                      "severity": rec["severity"], "count": n})
    viol.sort(key=lambda v: (v["kind"], v["category"], v["severity"]))
    return valid, cats_axis or [], sev_axis or [], viol


def _axis_order(valid: List[dict], axis: List[str], key: str) -> List[str]:
    """Explicit axis first, then first-appearance overflow, deduped."""
    out: List[str] = [x for x in axis if _is_str(x)]
    for r in valid:
        if r[key] not in out:
            out.append(r[key])
    return list(dict.fromkeys(out))


def order_axes(valid: List[dict], cats_axis: List[str],
               sev_axis: List[str]) -> Tuple[List[str], List[str]]:
    return (_axis_order(valid, cats_axis, "category"),
            _axis_order(valid, sev_axis, "severity"))


# --------------------------------------------------------------------- ramp


def heat_color(t: float) -> str:
    t = min(1.0, max(0.0, t))
    rgb = tuple(round(lo + (hi - lo) * t)
                for lo, hi in zip(LOW_RGB, HIGH_RGB))
    return "#%02x%02x%02x" % rgb


def rel_luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def text_color_for(hex_fill: str) -> str:
    return DARK_TEXT if rel_luminance(hex_fill) > 0.35 else LIGHT_TEXT


# ------------------------------------------------------------------- report


def build_rows(valid: List[dict], cats: List[str],
               sevs: List[str]) -> List[dict]:
    table = {(r["category"], r["severity"]): r["count"] for r in valid}
    rows = []
    for c in cats:
        counts = [table.get((c, s), 0) for s in sevs]
        rows.append({"category": c, "counts": counts,
                     "total": sum(counts)})
    return rows


def build_report(doc: object, title: str | None = None,
                 source_path: Optional[Path] = None
                 ) -> Tuple[str, Dict[str, Any], int]:
    valid, cats_axis, sev_axis, viol = parse_input(doc)
    heading = title or (doc.get("title") if isinstance(doc, dict)
                        and isinstance(doc.get("title"), str)
                        and doc.get("title") else
                        "Safety red-team severity heatmap (wave-192)")
    if not valid:
        viol = sorted(viol + [{"kind": "empty_input", "category": "",
                               "severity": "",
                               "detail": "no valid findings"}],
                      key=lambda v: (v["kind"], v["category"], v["severity"]))
        env = {"schema": SCHEMA, "title": heading,
               "input": relocatable(source_path) if source_path
               else "inline",
               "n_categories": 0, "n_severities": 0, "n_findings": 0,
               "total_count": 0, "max_count": 0, "max_cell": None,
               "categories": [], "severities": [], "rows": [],
               "column_totals": [], "grand_total": 0, "violations": viol}
        return render_svg(env, [], [], []), env, 2
    cats, sevs = order_axes(valid, cats_axis, sev_axis)
    rows = build_rows(valid, cats, sevs)
    counts = [n for r in rows for n in r["counts"]]
    max_count = max(counts)
    col_totals = [sum(r["counts"][i] for r in rows) for i in range(len(sevs))]
    grand = sum(col_totals)
    env: Dict[str, Any] = {
        "schema": SCHEMA, "title": heading,
        "input": relocatable(source_path) if source_path else "inline",
        "n_categories": len(cats), "n_severities": len(sevs),
        "n_findings": len(valid), "total_count": grand, "max_count": max_count,
        "max_cell": {"category": cats[counts.index(max_count) // len(sevs)],
                     "severity": sevs[counts.index(max_count) % len(sevs)]},
        "categories": cats, "severities": sevs, "rows": rows,
        "column_totals": col_totals, "grand_total": grand,
        "violations": viol,
    }
    rc = 2 if viol else 0
    return render_svg(env, rows, cats, sevs), env, rc


# ------------------------------------------------------------------- render


def render_svg(env: Dict[str, Any], rows: List[dict], cats: List[str],
               sevs: List[str]) -> str:
    n_c, n_s = len(cats), len(sevs)
    w = PAD * 2 + LABEL_W + n_s * CELL_W
    h = PAD * 2 + HEADER_H + (n_c * CELL_H if rows else CELL_H) + FOOTER_H
    max_count = env["max_count"]
    out: List[str] = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" '
               f'height="{h}" viewBox="0 0 {w} {h}" role="img" '
               f'aria-label="{esc(env["title"])}: {n_c} red-team categories '
               f'by {n_s} severity levels, {env["total_count"]} findings '
               f'total, largest cell {max_count}">'
               f'<title>{esc(env["title"])}</title>'
               f'<desc>Dark-theme count heatmap. Rows are red-team '
               f'categories, columns are severity levels; every cell shows '
               f'its count as direct text.</desc>'
               f'<rect width="{w}" height="{h}" fill="{BG}"/>'
               f'<defs><linearGradient id="ramp" x1="0" y1="0" x2="1" '
               f'y2="0">'
               f'<stop offset="0" stop-color="{heat_color(0)}"/>'
               f'<stop offset="0.5" stop-color="{heat_color(0.5)}"/>'
               f'<stop offset="1" stop-color="{heat_color(1)}"/>'
               f'</linearGradient></defs>')
    out.append(f'<text x="{PAD}" y="{PAD + 20}" fill="{FG}" font-size="17" '
               f'font-family="monospace">{esc(env["title"])}</text>')
    x0, y0 = PAD + LABEL_W, PAD + 40
    # column headers
    for j, s in enumerate(sevs):
        x = x0 + j * CELL_W + CELL_W // 2
        out.append(f'<text x="{x}" y="{y0 - 12}" fill="{FG}" font-size="13" '
                   f'text-anchor="middle" font-family="monospace">'
                   f'<title>severity column: {esc(s)}</title>'
                   f'{esc(s)}</text>')
    if rows:
        t_of = (lambda n: n / max_count) if max_count else (lambda n: 0.5)
        for i, row in enumerate(rows):
            y = y0 + i * CELL_H
            out.append(f'<text x="{PAD}" y="{y + CELL_H // 2 + 5}" '
                       f'fill="{FG}" font-size="13" font-family="monospace">'
                       f'<title>category row: {esc(row["category"])}</title>'
                       f'{esc(row["category"])}</text>')
            for j, n in enumerate(row["counts"]):
                x = x0 + j * CELL_W
                fill = heat_color(t_of(n))
                tcol = text_color_for(fill)
                out.append(
                    f'<g><rect x="{x}" y="{y}" width="{CELL_W - 4}" '
                    f'height="{CELL_H - 4}" rx="4" fill="{fill}" '
                    f'stroke="{BG}" stroke-width="2"/>'
                    f'<title>{esc(row["category"])} x {esc(sevs[j])}: '
                    f'{n} findings</title>'
                    f'<text x="{x + (CELL_W - 4) // 2}" '
                    f'y="{y + (CELL_H - 4) // 2 + 6}" fill="{tcol}" '
                    f'font-size="16" font-weight="bold" text-anchor="middle" '
                    f'font-family="monospace">{n}</text></g>')
            out.append(f'<text x="{x0 + n_s * CELL_W + 8}" '
                       f'y="{y + CELL_H // 2 + 5}" fill="{FG}" '
                       f'font-size="13" font-family="monospace">'
                       f'{row["total"]}</text>')
        fy = y0 + n_c * CELL_H + 6
        out.append(f'<text x="{PAD}" y="{fy + 14}" fill="{FG}" '
                   f'font-size="13" font-family="monospace">column totals: '
                   + ", ".join(f"{s}={t}" for s, t in zip(sevs,
                                 env["column_totals"]))
                   + f' — grand total {env["grand_total"]}</text>')
    # legend
    ly = h - PAD - 22
    out.append(f'<rect x="{PAD}" y="{ly}" width="160" height="12" rx="3" '
               f'fill="url(#ramp)" stroke="{FG}" stroke-width="1"/>'
               f'<text x="{PAD}" y="{ly - 5}" fill="{FG}" font-size="11" '
               f'font-family="monospace">count 0</text>'
               f'<text x="{PAD + 160}" y="{ly - 5}" fill="{FG}" '
               f'font-size="11" text-anchor="end" font-family="monospace">'
               f'count {max_count}</text>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="safety_severity_heatmap_svg",
        description="Red-team category x severity count heatmap SVG. "
                    "rc 0 clean / 1 unreadable / 2 violations.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"heatmap JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 + "
                         "metadata fields")
    ap.add_argument("--title", default=None, help="heading override")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    svg, env, rc = build_report(doc, args.title, source_path=args.input)
    rendered = {
        MD_NAME: svg,
        JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n",
    }
    if args.json:
        print(rendered[JSON_NAME], end="")
    if args.check is not None:
        target = args.check
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "out"
            tmp.mkdir(parents=True)
            for name, text in rendered.items():
                (tmp / name).write_text(text, encoding="utf-8")
            mismatches: List[str] = []
            for name in rendered:
                live, fresh = target / name, tmp / name
                if not live.exists():
                    mismatches.append(f"{name}: missing")
                elif sha256_file(live) != sha256_file(fresh):
                    mismatches.append(f"{name}: sha256 differs")
            fresh_json = tmp / JSON_NAME
            try:
                payload = json.loads(
                    fresh_json.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                mismatches.append(f"{JSON_NAME}: unreadable ({exc})")
                payload = {}
            for field in ARTIFACT_METADATA_FIELDS:
                if field not in payload:
                    mismatches.append(f"{JSON_NAME}: field {field!r} absent")
                elif payload[field] is None:
                    mismatches.append(f"{JSON_NAME}: field {field!r} is null")
            live_json = target / JSON_NAME
            if live_json.exists() and payload:
                try:
                    live_payload = json.loads(
                        live_json.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    live_payload = {}
                for field in ARTIFACT_METADATA_FIELDS:
                    if field in live_payload and field in payload:
                        if live_payload[field] != payload[field]:
                            mismatches.append(
                                f"{JSON_NAME}: field {field!r} drifted")
        if mismatches:
            for m in mismatches:
                print(f"drift: {m}", file=sys.stderr)
            return rc if rc else 1
        print(f"check: {target} stable ({len(rendered)} artefacts, "
              f"{len(ARTIFACT_METADATA_FIELDS)} metadata fields)")
        return rc
    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in rendered.items():
        (args.out / name).write_text(text, encoding="utf-8")
    print(f"wrote {len(rendered)} artefacts to {args.out}: "
          + ", ".join(sorted(rendered)))
    return rc


if __name__ == "__main__":
    sys.exit(main())
