#!/usr/bin/env python3
"""cua_click_offset_heatmap.py — CSV rows -> accessible dark-theme HTML
click-offset scatter + 2D density heatmap (single file, zero external CDN).

Wave 209 (wt4_cua_grounding_v2). Synthetic CUA grounding clicks: each CSV
row is one predicted click vs its target point; the tool renders the
SIGNED OFFSET FIELD (dx = pred_x - gt_x, dy = pred_y - gt_y) as an inline
SVG binned-density heatmap + scatter overlay + tolerance ellipse, on the
house obsidian-dark palette.

Input CSV law: header EXACTLY {task_id, gt_x, gt_y, pred_x, pred_y}
(set-equal, order/case/whitespace-insensitive, no duplicate columns).
Row laws (1-based data-row numbers in errors, rc 1): non-empty unique
task_id; all four coords plain finite floats >= 0. Any row error -> rc 1
(every error printed). Header-only file -> rc 1 (no data rows).

Computed laws (never taken from input):
- offset = hypot(dx, dy); every stat round-3 (single source of truth:
  envelope AND every displayed string): mean_dx/mean_dy (signed bias),
  mean_abs_offset, median_abs_offset, p90_abs_offset (nearest rank
  ceil(0.9n)-1), max_abs_offset, rms_offset, within_tol_pct at
  --tolerance (|offset| <= tol counts INCLUSIVE), bias direction words.
- Heatmap: extent E = max(|dx|, |dy|) over rows (0 -> 1.0 degenerate);
  --bins N (3..25, default 9) bins per axis over [-E, +E]; bin index
  floor((v+E)/(2E/N)) clamped to N-1; matrix[dy_bin][dx_bin]
  (dy_bin 0 = bottom / most negative dy); fill = luminance-bounded ramp
  #161b22 -> #f85149 with t = max(count/max_count, 0.15) when count > 0,
  else panel color.
- Mirror-table law (color never sole carrier): per-row table (task_id,
  dx, dy, offset, within-tol YES/NO, INPUT order) + full N x N bin-count
  matrix table + statistics table.
- Crosshairs at dx=0 / dy=0 (dashed #8b949e); tolerance ellipse (rx/ry
  scaled from tol, dashed #3fb950) clipped to the plot; scatter circles
  #58a6ff with per-point <title>.
- A11Y TRIAD (W198 family): <title id="coh-t-0"> + <desc id="coh-d-0">
  + svg role=img aria-labelledby; every user string escaped (esc law).
- Zero-CDN: no <link>, no src=, no @import, no "http"; xmlns removed.
- @media print flips the body to #fff.

Envelope (--json): schema l3-portfolio/cua-click-offset-heatmap/v1 with
n, bins, extent, tolerance_px, stats, bin_matrix, rows (input order),
html_bytes, html_sha256. Deterministic: no clock, no randomness.

CLI rc law: 0 clean; 1 law violations (header/rows/bins/tolerance/no
data); 2 IO (write failure). --out writes the HTML (parents created);
without --out the HTML goes to stdout; --json prints the envelope to
stdout INSTEAD of the HTML (use --out to also land the HTML).

Usage:
  cua_click_offset_heatmap.py clicks.csv --out preview.html
  cua_click_offset_heatmap.py clicks.csv --out p.html --json > results.json
  cua_click_offset_heatmap.py tools/cua_click_offset_heatmap_example.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/cua-click-offset-heatmap/v1"
REQUIRED = ("task_id", "gt_x", "gt_y", "pred_x", "pred_y")
COORDS = ("gt_x", "gt_y", "pred_x", "pred_y")
DEFAULT_TITLE = "CUA click-offset error heatmap"
DEFAULT_BINS = 9
DEFAULT_TOL = 10.0
BINS_LO, BINS_HI = 3, 25
ML, MT, MR, MB = 56, 34, 18, 46          # plot margins
C_BG = "#0d1117"
C_TEXT = "#c9d1d9"
C_PANEL = "#161b22"
C_BORDER = "#30363d"
C_CELL_LINE = "#21262d"
C_MUTED = "#8b949e"
C_FOOT = "#6e7681"
C_POINT = "#58a6ff"
C_TOL = "#3fb950"
RAMP_LO = (0x16, 0x1B, 0x22)
RAMP_HI = (0xF8, 0x51, 0x49)
RAMP_FLOOR = 0.15
FOOTER = "cua-click-offset-heatmap v1 · deterministic · zero-CDN"


def esc(s) -> str:
    """HTML-escape user strings (title/task_id law)."""
    return html.escape(str(s), quote=True)


def fmt3(v: float) -> str:
    return "%.3f" % v


def sfmt3(v: float) -> str:
    return "%+.3f" % v


# ----------------------------------------------------------------- input
def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    """-> (rows, errors). rows keep INPUT order with dx/dy computed."""
    if not path.is_file():
        return [], ["%s: not a file" % path]
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        return [], ["%s: non-UTF-8 (%s)" % (path, exc)]
    rows_iter = iter(csv.reader(io.StringIO(raw)))
    try:
        header = next(rows_iter)
    except StopIteration:
        return [], ["%s: empty CSV (no header row)" % path]
    norm = [h.strip().lower() for h in header]
    if set(norm) != set(REQUIRED) or len(norm) != len(set(norm)):
        return [], ["%s: header must contain exactly %s (got %s)"
                    % (path, sorted(REQUIRED), header)]
    idx = {name: norm.index(name) for name in REQUIRED}
    rows: list[dict] = []
    errors: list[str] = []
    seen: set[str] = set()
    for n, data_row in enumerate(rows_iter, start=1):
        def cell(col: str) -> str:
            i = idx[col]
            return data_row[i].strip() if i < len(data_row) else ""

        task_id = cell("task_id")
        if not task_id:
            errors.append("row %d: empty task_id" % n)
            continue
        if task_id in seen:
            errors.append("row %d: duplicate task_id %r" % (n, task_id))
            continue
        bad: str | None = None
        vals: dict[str, float] = {}
        for col in COORDS:
            try:
                v = float(cell(col))
            except ValueError:
                bad = "row %d: %s %r not a plain float" % (n, col, cell(col))
                break
            if v < 0:
                bad = "row %d: %s %g < 0" % (n, col, v)
                break
            if not math.isfinite(v):
                bad = "row %d: %s %r not finite" % (n, col, cell(col))
                break
            vals[col] = v
        if bad is not None:
            errors.append(bad)
            continue
        seen.add(task_id)
        rows.append({
            "task_id": task_id,
            "gt_x": vals["gt_x"], "gt_y": vals["gt_y"],
            "pred_x": vals["pred_x"], "pred_y": vals["pred_y"],
            "dx": vals["pred_x"] - vals["gt_x"],
            "dy": vals["pred_y"] - vals["gt_y"],
        })
    if not errors and not rows:
        errors.append("%s: no data rows" % path)
    return rows, errors


# ------------------------------------------------------------ stat laws
def compute_stats(rows: list[dict], tol: float):
    """-> (stats round-3 dict, raw offsets, within-count). Nearest-rank
    p90 = sorted[ceil(0.9n)-1]; median = middle or mean of two middles;
    rms over RAW offsets; within-tol INCLUSIVE (offset <= tol)."""
    offs = [math.hypot(r["dx"], r["dy"]) for r in rows]
    n = len(rows)
    s = sorted(offs)
    mean_dx = sum(r["dx"] for r in rows) / n
    mean_dy = sum(r["dy"] for r in rows) / n
    mean_abs = sum(offs) / n
    if n % 2:
        med = s[n // 2]
    else:
        med = (s[n // 2 - 1] + s[n // 2]) / 2.0
    p90 = s[math.ceil(0.90 * n) - 1]
    rms = math.sqrt(sum(o * o for o in offs) / n)
    within = sum(1 for o in offs if o <= tol)
    stats = {
        "mean_dx": round(mean_dx, 3),
        "mean_dy": round(mean_dy, 3),
        "mean_abs_offset": round(mean_abs, 3),
        "median_abs_offset": round(med, 3),
        "p90_abs_offset": round(p90, 3),
        "max_abs_offset": round(s[-1], 3),
        "rms_offset": round(rms, 3),
        "within_tol_pct": round(100.0 * within / n, 3),
    }
    return stats, offs, within


def bias_words(stats: dict) -> str:
    """Signed-bias direction words (text carrier, never color alone)."""
    def word(v: float, pos: str, neg: str) -> str:
        if v > 0:
            return pos
        if v < 0:
            return neg
        return "centered"
    return "%s / %s" % (word(stats["mean_dx"], "right", "left"),
                        word(stats["mean_dy"], "down", "up"))


def summary_text(n: int, stats: dict, tol: float) -> str:
    return ("%d clicks · mean |offset| %s px · median %s px · p90 %s px · "
            "%s%% within %g px." % (
                n, fmt3(stats["mean_abs_offset"]),
                fmt3(stats["median_abs_offset"]),
                fmt3(stats["p90_abs_offset"]),
                fmt3(stats["within_tol_pct"]), tol))


# ---------------------------------------------------------- heatmap laws
def extent_of(rows: list[dict]) -> float:
    e = max((max(abs(r["dx"]), abs(r["dy"])) for r in rows), default=0.0)
    return e if e > 0 else 1.0


def bin_index(v: float, e: float, nb: int) -> int:
    i = int(math.floor((v + e) / (2.0 * e / nb)))
    return min(nb - 1, max(0, i))


def bin_matrix(rows: list[dict], nb: int, e: float) -> list[list[int]]:
    """matrix[dy_bin][dx_bin]; dy_bin 0 = bottom (most negative dy)."""
    m = [[0] * nb for _ in range(nb)]
    for r in rows:
        m[bin_index(r["dy"], e, nb)][bin_index(r["dx"], e, nb)] += 1
    return m


def ramp_fill(count: int, max_count: int) -> str:
    if count <= 0:
        return C_PANEL
    t = max(count / max_count, RAMP_FLOOR)
    rgb = tuple(round(lo + (hi - lo) * t)
                for lo, hi in zip(RAMP_LO, RAMP_HI))
    return "#%02x%02x%02x" % rgb


# ---------------------------------------------------------------- render
def render_svg(rows, stats, matrix, e, nb, tol, title, width, height):
    plot_w = width - ML - MR
    plot_h = height - MT - MB
    cw = plot_w / nb
    ch = plot_h / nb

    def sx(dx):
        return ML + (dx + e) / (2.0 * e) * plot_w

    def sy(dy):
        return MT + plot_h - (dy + e) / (2.0 * e) * plot_h

    max_count = max((max(row) for row in matrix), default=0)
    summary = summary_text(len(rows), stats, tol)
    out: list[str] = []
    a = out.append
    a('<svg class="coh-svg" viewBox="0 0 %d %d" role="img" '
      'aria-labelledby="coh-t-0 coh-d-0">\n' % (width, height))
    a("<title id=\"coh-t-0\">%s</title>\n" % esc(title))
    a("<desc id=\"coh-d-0\">%s Bins: %dx%d over [-%g, %g] px. "
      "Tolerance: %g px.</desc>\n" % (esc(summary), nb, nb, e, e, tol))
    a('<defs><clipPath id="coh-clip"><rect x="%g" y="%d" width="%g" '
      'height="%d"/></clipPath></defs>\n'
      % (ML, MT, plot_w, plot_h))
    # heatmap cells (dy_bin 0 = bottom row on screen)
    for iy in range(nb):
        y = MT + plot_h - (iy + 1) * ch
        for ix in range(nb):
            a('<rect class="coh-cell" x="%.2f" y="%.2f" width="%.2f" '
              'height="%.2f" fill="%s" stroke="%s"/>\n'
              % (ML + ix * cw, y, cw, ch,
                 ramp_fill(matrix[iy][ix], max_count), C_CELL_LINE))
    # frame + zero crosshairs
    a('<rect x="%g" y="%d" width="%g" height="%d" fill="none" '
      'stroke="%s"/>\n' % (ML, MT, plot_w, plot_h, C_BORDER))
    a('<line class="coh-zero" x1="%.2f" y1="%d" x2="%.2f" y2="%d" '
      'stroke="%s" stroke-dasharray="4 3"/>\n'
      % (sx(0.0), MT, sx(0.0), MT + plot_h, C_MUTED))
    a('<line class="coh-zero" x1="%d" y1="%.2f" x2="%d" y2="%.2f" '
      'stroke="%s" stroke-dasharray="4 3"/>\n'
      % (ML, sy(0.0), ML + plot_w, sy(0.0), C_MUTED))
    clipped: list[str] = []
    # tolerance ellipse
    clipped.append(
        '<ellipse class="coh-tol" cx="%.2f" cy="%.2f" rx="%.2f" ry="%.2f" '
        'fill="none" stroke="%s" stroke-dasharray="5 4"/>\n'
        % (sx(0.0), sy(0.0),
           tol / (2.0 * e) * plot_w, tol / (2.0 * e) * plot_h, C_TOL))
    # scatter overlay
    for r in rows:
        off = round(math.hypot(r["dx"], r["dy"]), 3)
        clipped.append(
            '<circle class="coh-pt" cx="%.2f" cy="%.2f" r="3" fill="%s" '
            'fill-opacity="0.9" stroke="%s"><title>%s: dx %s, dy %s, '
            '|offset| %s px</title></circle>\n'
            % (sx(r["dx"]), sy(r["dy"]), C_POINT, C_BG, esc(r["task_id"]),
               sfmt3(r["dx"]), sfmt3(r["dy"]), fmt3(off)))
    a('<g clip-path="url(#coh-clip)">\n%s</g>\n' % "".join(clipped))
    # ticks (5 per axis) + axis labels
    for i in range(5):
        frac = i / 4.0
        v = -e + 2.0 * e * frac
        x = ML + plot_w * frac
        y = MT + plot_h * (1.0 - frac)
        a('<text class="coh-tick" x="%.2f" y="%d" text-anchor="middle" '
          'fill="%s" font-size="10">%g</text>\n'
          % (x, MT + plot_h + 14, C_MUTED, v))
        a('<text class="coh-tick" x="%d" y="%.2f" text-anchor="end" '
          'fill="%s" font-size="10">%g</text>\n'
          % (ML - 6, y + 3, C_MUTED, v))
    a('<text class="coh-axis" x="%.2f" y="%d" text-anchor="middle" '
      'fill="%s" font-size="11">dx = pred_x - gt_x (px)</text>\n'
      % (ML + plot_w / 2.0, height - 8, C_MUTED))
    a('<text class="coh-axis" transform="rotate(-90 14 %.2f)" x="14" '
      'y="%.2f" text-anchor="middle" fill="%s" font-size="11">'
      'dy = pred_y - gt_y (px)</text>\n'
      % (MT + plot_h / 2.0, MT + plot_h / 2.0, C_MUTED))
    a("</svg>\n")
    return "".join(out)


def _stats_table(stats: dict, n: int, within: int, tol: float) -> str:
    rows = [
        ("clicks (n)", "%d" % n),
        ("within tolerance (count)", "%d of %d" % (within, n)),
        ("mean dx (signed bias x)", "%s px" % sfmt3(stats["mean_dx"])),
        ("mean dy (signed bias y)", "%s px" % sfmt3(stats["mean_dy"])),
        ("bias direction", esc(bias_words(stats))),
        ("mean |offset|", "%s px" % fmt3(stats["mean_abs_offset"])),
        ("median |offset|", "%s px" % fmt3(stats["median_abs_offset"])),
        ("p90 |offset| (nearest rank)", "%s px" % fmt3(stats["p90_abs_offset"])),
        ("max |offset|", "%s px" % fmt3(stats["max_abs_offset"])),
        ("RMS offset", "%s px" % fmt3(stats["rms_offset"])),
        ("within-tol pct (<= %g px)" % tol,
         "%s%%" % fmt3(stats["within_tol_pct"])),
    ]
    body = "".join(
        '<tr><th scope="row" class="coh-l">%s</th><td>%s</td></tr>\n'
        % (k, v) for k, v in rows)
    return ('<table class="coh-t coh-stats">\n<caption class="coh-l">'
            "Offset statistics (computed by the tool)</caption>\n"
            "<tbody>\n%s</tbody>\n</table>\n" % body)


def _matrix_table(matrix: list[list[int]], e: float, nb: int) -> str:
    def edge(i: int) -> str:
        return "%g" % (-e + 2.0 * e * i / nb)
    cols = "".join(
        '<th scope="col">[%s,%s%s</th>'
        % (edge(i), edge(i + 1), "]" if i == nb - 1 else ")")
        for i in range(nb))
    body = []
    for iy in range(nb - 1, -1, -1):          # top of table = top bin
        cells = "".join("<td>%d</td>" % matrix[iy][ix] for ix in range(nb))
        body.append('<tr><th scope="row">[%s,%s%s</th>%s</tr>\n'
                    % (edge(iy), edge(iy + 1),
                       "]" if iy == nb - 1 else ")", cells))
    return ('<table class="coh-t coh-matrix">\n<caption class="coh-l">'
            "Bin counts (rows = dy bins bottom-to-top; columns = dx bins "
            "left-to-right; color never sole carrier)</caption>\n"
            "<thead><tr><th class=\"coh-l\">dy \\ dx</th>%s</tr></thead>\n"
            "<tbody>\n%s</tbody>\n</table>\n" % (cols, "".join(body)))


def _row_table(rows: list[dict], tol: float) -> str:
    body = []
    for r in rows:
        off = math.hypot(r["dx"], r["dy"])
        within = off <= tol
        body.append(
            '<tr><td class="coh-l">%s</td><td>%s</td><td>%s</td>'
            '<td>%s</td><td><span class="%s">%s</span></td></tr>\n'
            % (esc(r["task_id"]), sfmt3(r["dx"]), sfmt3(r["dy"]),
               fmt3(round(off, 3)),
               "coh-yes" if within else "coh-no",
               "YES" if within else "NO"))
    return ('<table class="coh-t coh-rows">\n<caption class="coh-l">'
            "Per-click offsets (input order)</caption>\n"
            "<thead><tr><th scope=\"col\" class=\"coh-l\">task_id</th>"
            "<th scope=\"col\">dx</th><th scope=\"col\">dy</th>"
            "<th scope=\"col\">|offset|</th><th scope=\"col\">within "
            "tol</th></tr></thead>\n<tbody>\n%s</tbody>\n</table>\n"
            % "".join(body))


def render_page(rows, stats, matrix, e, nb, tol, title, width, height,
                within):
    summary = summary_text(len(rows), stats, tol)
    parts = [
        "<!doctype html>\n",
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        '<meta name="viewport" '
        'content="width=device-width, initial-scale=1">\n<title>%s</title>\n'
        % esc(title),
        "<style>\n"
        "body{background:%s;color:%s;font:14px/1.5 system-ui,sans-serif;"
        "margin:0;padding:24px}\n"
        "h1{font-size:20px;color:#e6edf3;margin:0 0 6px}\n"
        ".cohs-sum{color:%s;margin:0 0 18px}\n"
        "figure.coh-fig{margin:0 0 18px;background:%s;border:1px solid %s;"
        "border-radius:8px;padding:12px}\n"
        "figcaption{color:%s;font-size:12px;margin-top:8px}\n"
        "svg.coh-svg{display:block;width:100%%;height:auto}\n"
        "ul.coh-legend{list-style:none;display:flex;gap:16px;flex-wrap:"
        "wrap;padding:0;margin:8px 0 0;font-size:12px;color:%s}\n"
        ".coh-sw{display:inline-block;width:10px;height:10px;border-radius:"
        "2px;margin-right:5px;vertical-align:-1px}\n"
        "table.coh-t{border-collapse:collapse;margin:0 0 18px;"
        "font:12px ui-monospace,monospace}\n"
        ".coh-t th,.coh-t td{border:1px solid %s;padding:3px 8px;"
        "text-align:right}\n"
        ".coh-t th{color:%s;font-weight:600}\n"
        ".coh-t td.coh-l,.coh-t th.coh-l{text-align:left}\n"
        ".coh-yes{color:%s}.coh-no{color:#f85149}\n"
        "footer{color:%s;font-size:11px;margin-top:18px}\n"
        "@media print{body{background:#fff;color:#111}"
        "figure.coh-fig{background:#fff;border-color:#999}"
        ".coh-t th{color:#333}.cohs-sum,figcaption,ul.coh-legend{color:#333}"
        "footer{color:#555}.coh-yes{color:#1a7f37}.coh-no{color:#cf222e}}"
        "\n</style>\n</head>\n<body>\n"
        % (C_BG, C_TEXT, C_MUTED, C_PANEL, C_BORDER, C_MUTED, C_MUTED,
           C_BORDER, C_MUTED, C_TOL, C_FOOT),
        "<h1>%s</h1>\n" % esc(title),
        '<p class="cohs-sum">%s</p>\n' % esc(summary),
        '<figure class="coh-fig">\n',
        render_svg(rows, stats, matrix, e, nb, tol, title, width, height),
        '<ul class="coh-legend">\n'
        '<li><span class="coh-sw" style="background:%s"></span>click '
        "(n=%d)</li>\n" % (C_POINT, len(rows)),
        '<li><span class="coh-sw" style="background:none;border:1px dashed '
        '%s"></span>within tolerance (&lt;= %g px)</li>\n' % (C_TOL, tol),
        '<li><span class="coh-sw" style="background:linear-gradient(90deg,'
        '%s,%s)"></span>density 0 → max</li>\n' % (C_PANEL, "#f85149"),
        "</ul>\n",
        "<figcaption>Signed click-offset field: dx = pred_x - gt_x, "
        "dy = pred_y - gt_y. Heat cells = binned click counts; circles = "
        "individual clicks; dashed crosshair = zero offset.</figcaption>\n"
        "</figure>\n",
        _stats_table(stats, len(rows), within, tol),
        _matrix_table(matrix, e, nb),
        _row_table(rows, tol),
        "\n<footer>%s</footer>\n</body>\n</html>\n" % FOOTER,
    ]
    return "".join(parts)


# -------------------------------------------------------------- envelope
def build_envelope(csv_path, rows, stats, matrix, e, nb, tol, within, page):
    enc = page.encode("utf-8")
    return {
        "schema": SCHEMA,
        "csv": str(csv_path),
        "n": len(rows),
        "bins": nb,
        "extent": e,
        "tolerance_px": tol,
        "within_tol_count": within,
        "stats": stats,
        "bin_matrix": matrix,
        "rows": [
            {
                "task_id": r["task_id"],
                "dx": round(r["dx"], 3),
                "dy": round(r["dy"], 3),
                "offset": round(math.hypot(r["dx"], r["dy"]), 3),
                "within_tol": math.hypot(r["dx"], r["dy"]) <= tol,
            }
            for r in rows
        ],
        "html_bytes": len(enc),
        "html_sha256": hashlib.sha256(enc).hexdigest(),
    }


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="CUA click-offset error heatmap (CSV -> HTML).",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_file", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the HTML here (parents created); default "
                         "stdout")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON envelope to stdout instead of the "
                         "HTML")
    ap.add_argument("--title", default=None)
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS,
                    help="bins per axis, %d..%d (default %d)"
                         % (BINS_LO, BINS_HI, DEFAULT_BINS))
    ap.add_argument("--tolerance", type=float, default=DEFAULT_TOL,
                    help="within-tolerance radius in px (default %g)"
                         % DEFAULT_TOL)
    ap.add_argument("--width", type=int, default=760)
    ap.add_argument("--height", type=int, default=460)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rows, errors = read_csv(args.csv_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    if not (BINS_LO <= args.bins <= BINS_HI):
        print("cua_click_offset_heatmap: bins %d outside [%d, %d]"
              % (args.bins, BINS_LO, BINS_HI), file=sys.stderr)
        return 1
    if not math.isfinite(args.tolerance) or args.tolerance <= 0:
        print("cua_click_offset_heatmap: tolerance %g must be a positive "
              "finite px value" % args.tolerance, file=sys.stderr)
        return 1
    tol = args.tolerance
    title = args.title if args.title is not None else DEFAULT_TITLE
    stats, _offs, within = compute_stats(rows, tol)
    e = extent_of(rows)
    matrix = bin_matrix(rows, args.bins, e)
    page = render_page(rows, stats, matrix, e, args.bins, tol, title,
                       args.width, args.height, within)
    if args.json:
        text = json.dumps(
            build_envelope(args.csv_file, rows, stats, matrix, e,
                           args.bins, tol, within, page),
            ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    else:
        text = page
    if args.out is not None:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(page, encoding="utf-8")
        except OSError as exc:
            print("cua_click_offset_heatmap: %s" % exc, file=sys.stderr)
            return 2
        if args.json:
            sys.stdout.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())