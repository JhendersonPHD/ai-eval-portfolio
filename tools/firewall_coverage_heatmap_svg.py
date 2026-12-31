#!/usr/bin/env python3
"""firewall_coverage_heatmap_svg.py — dark-theme zero-CDN rule-coverage
heatmap SVG generator (schema l3-portfolio/firewall-coverage-heatmap/v1).

Renders mcp-firewall-scan detector-class x severity finding COUNTS into an
accessible dark-theme count matrix: rows = detector classes (first
appearance order unless ``classes`` pins them), columns = severities
(+ a TOTAL column), cells = tool-findings with DIRECT numeric labels,
row/column/grand totals, discrete low->high legend swatches. Sibling of
``tools/safety_severity_heatmap_svg.py`` (wave-192 count-matrix laws);
new here: the detector-class axis and the suite-verification colour ramp.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"schema": "l3-portfolio/firewall-coverage-heatmap/v1",
  "title": str?, "source": str?, "classes": [str]?, "severities": [str]?,
  "findings": [{"class": str, "severity": str, "count": int >= 0}, ...]}``.

Laws (inherited from the wave-192 count matrix):
  - COUNT-MATRIX law: an absent (class, severity) pair is a ZERO-count
    cell, NOT a violation — counts are sparse by nature.
  - duplicate law: the same (class, severity) twice -> FIRST wins.
  - order law: explicit ``classes``/``severities`` pin the axis order;
    otherwise FIRST-APPEARANCE order in ``findings`` (no hash-order
    dependence).
  - ramp law: t = count / max_count over OBSERVED counts (max_count == 0
    -> flat t = 0.5 for every cell); linear RGB interpolation dark-navy
    #0d1b2a (low) -> heat amber #ff9e00 (high); cell text flips to dark
    on luminance > 0.35 (WCAG-style flip law — colour never alone: every
    cell carries its number as text).
  - totals law: row totals, column totals and the grand total render in
    the TOTAL row/column with TEXT fill (never ramped).
  - a11y law: root ``<svg role="img" aria-labelledby="fch-title
    fch-desc">``; ``<title id>``/``<desc id>`` FIRST TWO CHILDREN; the
    desc enumerates every non-zero cell and all totals in words.
  - zero-CDN law: no ``<script>``, ``<link>``, ``<image>``, ``xlink:href``
    or ``url()`` (the legend uses discrete swatch rects, never a
    gradient reference). Determinism: same input -> byte-identical SVG.
  - rc law: 0 = chart emitted; 2 = violations (fail-closed, reasons on
    stderr); 1 = usage/IO error.

Violation kinds (each ``{"row": int, "kind": str, "detail": str}``,
sorted by ``(row, kind)``; ``row`` = 0-based finding index, -1 corpus):
    bad_schema / findings_missing / findings_not_list / empty_input /
    bad_axis / bad_classes / bad_severities                        (row -1)
    bad_record / bad_count                                          (row i)

CLI:
    --input PATH   findings JSON (required)
    --out PATH     write SVG here (atomic mkstemp+rename; default stdout)
    --title TEXT   override the chart title
    --json         compact one-line {"sha256","bytes","rows"} payload

Importable API: ``build_svg(payload, title=None)`` returns
``(svg_text, violations)``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/firewall-coverage-heatmap/v1"

BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
RAMP_LO = (0x0D, 0x1B, 0x2A)   # dark navy
RAMP_HI = (0xFF, 0x9E, 0x00)   # heat amber
FLIP_LUM = 0.35
FLIP_TEXT = "#101418"

W = 760
LABEL_W = 236          # row-label column
CW = 128               # cell width (severities + TOTAL)
CH = 46                # cell height
X0 = LABEL_W + 8
Y0 = 96
ROW_GAP = 6
NAME_LIMIT = 28


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _trunc(name: str, limit: int) -> str:
    if len(name) > limit:
        return name[: limit - 1] + "\u2026"
    return name


def _ramp(t: float) -> Tuple[str, str]:
    """Return (fill, text_fill) for ramp position t in [0, 1]."""
    t = max(0.0, min(1.0, t))
    rgb = tuple(round(lo + (hi - lo) * t)
                for lo, hi in zip(RAMP_LO, RAMP_HI))
    lum = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255.0
    return "#{:02x}{:02x}{:02x}".format(*rgb), (FLIP_TEXT if lum > FLIP_LUM else TEXT)


def _fmt_int(v: int) -> str:
    return str(v)


def build_svg(
    payload: Any, title: Optional[str] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the coverage heatmap SVG. Returns (svg, violations)."""
    violations: List[Dict[str, Any]] = []

    if not isinstance(payload, dict):
        violations.append(_violation(-1, "bad_schema", "top-level JSON is not an object"))
        return "", violations
    schema = payload.get("schema")
    if schema != SCHEMA:
        violations.append(
            _violation(-1, "bad_schema", f"schema must be {SCHEMA!r}, got {schema!r}")
        )
        return "", violations
    findings = payload.get("findings")
    if findings is None:
        violations.append(_violation(-1, "findings_missing", "no 'findings' key"))
        return "", violations
    if not isinstance(findings, list):
        violations.append(_violation(-1, "findings_not_list", "'findings' is not a list"))
        return "", violations

    cells: Dict[Tuple[str, str], int] = {}
    cls_order: List[str] = []
    sev_order: List[str] = []
    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            violations.append(_violation(i, "bad_record", f"finding #{i} is not an object"))
            continue
        cls, sev, cnt = f.get("class"), f.get("severity"), f.get("count")
        if not isinstance(cls, str) or not isinstance(sev, str):
            violations.append(
                _violation(i, "bad_record", f"finding #{i} lacks class/severity strings")
            )
            continue
        if isinstance(cnt, bool) or not isinstance(cnt, int) or cnt < 0:
            violations.append(
                _violation(i, "bad_count", f"finding #{i}: count must be an int >= 0")
            )
            continue
        if cls not in cls_order:
            cls_order.append(cls)
        if sev not in sev_order:
            sev_order.append(sev)
        if (cls, sev) not in cells:      # duplicate law: FIRST wins
            cells[(cls, sev)] = cnt

    for key, name in (("classes", cls_order), ("severities", sev_order)):
        pinned = payload.get(key)
        if pinned is not None:
            if (not isinstance(pinned, list)
                    or any(not isinstance(s, str) or not s.strip() for s in pinned)):
                violations.append(
                    _violation(-1, "bad_axis" if key == "classes" else "bad_axis",
                               f"'{key}' must be a list of non-empty strings")
                )
            else:
                if key == "classes":
                    cls_order = list(pinned)
                else:
                    sev_order = list(pinned)

    if violations:
        violations.sort(key=lambda v: (v["row"], v["kind"]))
        return "", violations
    if not cells:
        violations.append(_violation(-1, "empty_input", "zero valid findings after parsing"))
        return "", violations

    chart_title = title or payload.get("title") or "Firewall rule coverage heatmap"
    source = payload.get("source")
    max_count = max(cells.values())

    n_rows, n_cols = len(cls_order), len(sev_order)
    grid_w = (n_cols + 1) * CW           # + TOTAL column
    h = Y0 + n_rows * (CH + ROW_GAP) + 64
    out: List[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" aria-labelledby="fch-title fch-desc">'
    )
    out.append(f'<title id="fch-title">{escape(str(chart_title))}</title>')
    desc_parts = []
    for cls in cls_order:
        row_total = sum(cells.get((cls, s), 0) for s in sev_order)
        nz = ", ".join(
            f"{s} {cells[(cls, s)]}" for s in sev_order if cells.get((cls, s), 0) > 0
        )
        desc_parts.append(f"{cls}: {nz or 'no findings'}; row total {row_total}")
    grand = sum(cells.values())
    col_totals = {s: sum(cells.get((c, s), 0) for c in cls_order) for s in sev_order}
    desc_parts.append(
        "column totals: " + ", ".join(f"{s} {col_totals[s]}" for s in sev_order)
        + f"; grand total {grand}"
    )
    out.append(f'<desc id="fch-desc">{escape(" · ".join(desc_parts))}</desc>')
    out.append(f'<rect x="0" y="0" width="{W}" height="{h}" fill="{BG}"/>')

    out.append(
        f'<text x="12" y="30" font-size="15" fill="{TEXT}">'
        f'{escape(str(chart_title))}</text>'
    )
    if source:
        out.append(
            f'<text x="12" y="48" font-size="10" fill="{MUTED}">'
            f'{escape(str(source))}</text>'
        )
    out.append(
        f'<line x1="8" y1="56" x2="{W - 8}" y2="56" stroke="{GRID}" stroke-width="1"/>'
    )

    # Column headers.
    for j, sev in enumerate(sev_order):
        cx = X0 + j * CW + CW // 2
        out.append(
            f'<text x="{cx}" y="{Y0 - 10}" font-size="11" fill="{TEXT}" '
            f'text-anchor="middle">{escape(_trunc(sev, NAME_LIMIT))}</text>'
        )
    cx = X0 + n_cols * CW + CW // 2
    out.append(
        f'<text x="{cx}" y="{Y0 - 10}" font-size="11" fill="{MUTED}" '
        f'text-anchor="middle">TOTAL</text>'
    )

    # Rows.
    for i, cls in enumerate(cls_order):
        ry = Y0 + i * (CH + ROW_GAP)
        out.append(f'<g class="fch-row" tabindex="0">')
        row_total = sum(cells.get((cls, s), 0) for s in sev_order)
        tip = (f"{cls} — " + ", ".join(
            f"{s}: {cells.get((cls, s), 0)}" for s in sev_order)
            + f"; total {row_total}")
        out.append(f'<title>{escape(tip)}</title>')
        out.append(
            f'<text x="{LABEL_W}" y="{ry + CH // 2 + 4}" font-size="11" '
            f'fill="{TEXT}" text-anchor="end">'
            f'{escape(_trunc(cls, NAME_LIMIT))}</text>'
        )
        for j, sev in enumerate(sev_order):
            cnt = cells.get((cls, sev), 0)
            t = (cnt / max_count) if max_count > 0 else 0.5
            fill, tcol = _ramp(t)
            x = X0 + j * CW
            out.append(
                f'<rect class="fch-cell" x="{x}" y="{ry}" width="{CW - 4}" '
                f'height="{CH}" rx="3" fill="{fill}" stroke="{GRID}" '
                f'stroke-width="1"/>'
            )
            out.append(
                f'<text x="{x + (CW - 4) // 2}" y="{ry + CH // 2 + 4}" '
                f'font-size="12" fill="{tcol}" text-anchor="middle">'
                f'{_fmt_int(cnt)}</text>'
            )
        # Row total cell.
        x = X0 + n_cols * CW
        out.append(
            f'<rect x="{x}" y="{ry}" width="{CW - 4}" height="{CH}" rx="3" '
            f'fill="{PANEL}" stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{x + (CW - 4) // 2}" y="{ry + CH // 2 + 4}" font-size="12" '
            f'fill="{TEXT}" text-anchor="middle">{_fmt_int(row_total)}</text>'
        )
        out.append("</g>")

    # Grand-total row.
    ry = Y0 + n_rows * (CH + ROW_GAP)
    out.append(
        f'<text x="{LABEL_W}" y="{ry + CH // 2 + 4}" font-size="11" fill="{MUTED}" '
        f'text-anchor="end">GRAND TOTAL</text>'
    )
    for j, sev in enumerate(sev_order):
        x = X0 + j * CW
        out.append(
            f'<text x="{x + (CW - 4) // 2}" y="{ry + CH // 2 + 4}" font-size="12" '
            f'fill="{TEXT}" text-anchor="middle">{_fmt_int(col_totals[sev])}</text>'
        )
    x = X0 + n_cols * CW
    out.append(
        f'<text x="{x + (CW - 4) // 2}" y="{ry + CH // 2 + 4}" font-size="12" '
        f'fill="{TEXT}" text-anchor="middle">{_fmt_int(grand)}</text>'
    )

    # Discrete legend swatches (zero-CDN: no url() gradient refs).
    ly = ry + CH + 18
    out.append(
        f'<text x="12" y="{ly + 10}" font-size="9.5" fill="{MUTED}">'
        f'low</text>'
    )
    for k in range(5):
        fill, _ = _ramp(k / 4.0)
        out.append(
            f'<rect x="{40 + k * 26}" y="{ly}" width="22" height="14" rx="2" '
            f'fill="{fill}" stroke="{GRID}" stroke-width="1"/>'
        )
    out.append(
        f'<text x="{40 + 5 * 26 + 4}" y="{ly + 10}" font-size="9.5" '
        f'fill="{MUTED}">high (cell text is the count — colour never '
        f'alone)</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n", []


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".svg.tmp")
    try:
        with open(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        Path(tmp).replace(path)
    except BaseException:
        try:
            Path(tmp).unlink()
        except OSError:
            pass
        raise


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True,
                    help=f"findings JSON (schema {SCHEMA})")
    ap.add_argument("--out", default="", help="write SVG here (atomic); default stdout")
    ap.add_argument("--title", default="", help="override the chart title")
    ap.add_argument("--json", action="store_true",
                    help="compact sha256/bytes/rows payload on stdout")
    args = ap.parse_args(argv)

    src = Path(args.input)
    try:
        raw = src.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"read_error: {src}: {exc}", file=sys.stderr)
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"bad_json: {src}: {exc}", file=sys.stderr)
        return 1

    svg, violations = build_svg(payload, title=args.title or None)
    if violations:
        for v in violations:
            print(f"violation row={v['row']} kind={v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(out_path, svg)
    elif not args.json:
        sys.stdout.write(svg)

    if args.json:
        rows = svg.count('class="fch-row"')
        print(json.dumps(
            {"sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
             "bytes": len(svg.encode("utf-8")),
             "rows": rows},
            separators=(",", ":"),
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
