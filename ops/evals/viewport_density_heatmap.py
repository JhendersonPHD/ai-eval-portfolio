#!/usr/bin/env python3
"""viewport_density_heatmap.py — CUA grounding viewport-density error heatmap card (CSV -> HTML).

Pure stdlib. Reads a synthetic click-miss census

    size_bucket,viewport_bucket,clicks,misses

(one row per element-size x viewport cell; header columns may appear in
any order) and renders a printable single-file dark-theme HTML card
(zero external CDN -- ZERO-HTTP LAW: the literal substring ``http``
never appears, so the inline ``<svg>`` carries no ``xmlns``):

* a totals strip (cells present, clicks, misses, overall rate) plus a
  verdict banner;
* an SVG heatmap: rows = SIZE_ORDER, columns = VIEWPORT_ORDER, one rect
  per cell coloured by BAND; every rect carries an ``aria-label`` and
  two text lines (rate % over misses/clicks) -- colour is never the
  sole carrier;
* a findings table (all 12 cells incl. n/a) with scoped headers, so the
  summary survives without the graphic;
* a laws section and provenance with citations (scheme-less URLs, so
  ZERO-HTTP holds).

ORDER LAW: heatmap rows/columns render in fixed SIZE_ORDER x
VIEWPORT_ORDER, independent of CSV row order; findings rows and
envelope cells use the same canonical order; ``order`` is 1-based.

RATE LAW: ``miss_rate = round(misses / clicks, 3)``; ``clicks == 0``
(or the cell is absent from the CSV) -> ``None`` (n/a cell, grey,
text "n/a"). ``misses > clicks`` is a validation failure.

BAND LAW (applied to the rounded rate; colour is never the sole
carrier): ``green`` < 0.10; ``amber`` < 0.25; ``orange`` < 0.40;
``red`` >= 0.40; ``na`` when the rate is None. Boundary values fall in
the HIGHER band (0.10 -> amber, 0.25 -> orange, 0.40 -> red).

VERDICT LAW: ``PASS`` iff the worst non-n/a cell rate <= 0.25 (every
present cell green or amber); otherwise ``FAIL``. All-n/a censuses
PASS (no evidence against).

CSV LAW (``vdhc:`` codes, rc 3): ``bad_header`` (column set must be
exactly size_bucket/viewport_bucket/clicks/misses) / ``bad_size_bucket_N``
/ ``bad_viewport_bucket_N`` / ``bad_clicks_N`` / ``bad_misses_N``
(non-negative ints; bools rejected) / ``misses_gt_clicks_N`` /
``dup_cell_N`` / ``bad_row_N`` (wrong field count) / ``empty``
(header-only or no rows).

GATE LAW: ``--fail-on-worst-rate N`` exits rc 4 when the worst
non-n/a cell rate > N; N < 0 is rc 3 (validation precedes the gate);
an all-n/a census never fires the gate.

DETERMINISM LAW: same input -> byte-identical HTML (no timestamps, no
randomness; the fixture path is recorded cwd-relative); the envelope
reports ``html_sha256``.

CLI:

    python3 viewport_density_heatmap.py census.csv \
        [--title TITLE] [--out FILE] [--json FILE] [--quiet] \
        [--fail-on-worst-rate N]

Exit codes: 0 PASS verdict, 3 FAIL verdict (default) or validation
failure, 4 gate fired.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/viewport-density-heatmap/v1"
GENERATOR = "viewport_density_heatmap.py (wave 279, wt4_cua_grounding_v2)"
DEFAULT_TITLE = "CUA grounding viewport-density error heatmap"
DEFAULT_OUT = Path("runs/viewport-density-heatmap/card.html")

SIZE_ORDER = ("micro", "small", "target", "large")
SIZE_LABELS = {
    "micro": "micro (<16px)",
    "small": "small (16-24px)",
    "target": "target (24-44px)",
    "large": "large (>44px)",
}
VIEWPORT_ORDER = ("mobile", "tablet", "desktop")
VIEWPORT_LABELS = {
    "mobile": "mobile (360-414px)",
    "tablet": "tablet (600-834px)",
    "desktop": "desktop (1024-1440px)",
}
# BAND LAW: (name, upper bound exclusive, colour). Boundaries fall in
# the higher band.
BANDS = (("green", 0.10, "#3fb96a"),
         ("amber", 0.25, "#d29922"),
         ("orange", 0.40, "#f0883e"),
         ("red", None, "#f85149"))
NA_COLOR = "#30363d"
NA_TEXT = "#8b949e"
CELL_TEXT = "#0d1117"
VERDICT_MAX = 0.25
HEADER = ("size_bucket", "viewport_bucket", "clicks", "misses")

# SVG geometry (fixed -> deterministic).
CELL_W = 120
CELL_H = 56
LABEL_W = 170
HEAD_H = 30
PAD = 10


def _fail(code: str):
    print(f"vdhc: {code}", file=sys.stderr)
    return None


def band(rate):
    """BAND LAW: name+colour for a rate (None -> na). Boundaries in the
    higher band. Pure function."""
    if rate is None:
        return ("na", NA_COLOR)
    for name, upper, color in BANDS:
        if upper is None or rate < upper:
            return (name, color)
    return ("red", "#f85149")


def parse_csv(text: str):
    """CSV LAW: header exact set; per-row 1-based codes. Returns
    {(size, viewport): (clicks, misses)} or None."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return _fail("empty")
    header = [h.strip() for h in lines[0].split(",")]
    if len(header) != 4 or set(header) != set(HEADER):
        return _fail("bad_header")
    idx = {h: header.index(h) for h in HEADER}
    grid = {}
    for n, ln in enumerate(lines[1:], 1):
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) != 4:
            return _fail(f"bad_row_{n}")
        s = parts[idx["size_bucket"]]
        v = parts[idx["viewport_bucket"]]
        if s not in SIZE_ORDER:
            return _fail(f"bad_size_bucket_{n}")
        if v not in VIEWPORT_ORDER:
            return _fail(f"bad_viewport_bucket_{n}")
        try:
            clicks = int(parts[idx["clicks"]])
        except ValueError:
            return _fail(f"bad_clicks_{n}")
        try:
            misses = int(parts[idx["misses"]])
        except ValueError:
            return _fail(f"bad_misses_{n}")
        if clicks < 0 or misses < 0:
            return _fail(f"bad_clicks_{n}" if clicks < 0 else f"bad_misses_{n}")
        if misses > clicks:
            return _fail(f"misses_gt_clicks_{n}")
        if (s, v) in grid:
            return _fail(f"dup_cell_{n}")
        grid[(s, v)] = (clicks, misses)
    if not grid:
        return _fail("empty")
    return grid


def build_cells(grid: dict) -> list:
    """Canonical-order cell list (ORDER LAW): SIZE_ORDER x VIEWPORT_ORDER,
    every cell present (absent -> n/a with present=False)."""
    cells = []
    order = 0
    for s in SIZE_ORDER:
        for v in VIEWPORT_ORDER:
            order += 1
            present = (s, v) in grid
            if present:
                clicks, misses = grid[(s, v)]
                rate = round(misses / clicks, 3) if clicks else None
            else:
                clicks, misses, rate = 0, 0, None
            name, color = band(rate)
            cells.append({
                "order": order,
                "size_bucket": s,
                "viewport_bucket": v,
                "present": present,
                "clicks": clicks,
                "misses": misses,
                "rate": rate,
                "band": name,
                "color": color,
            })
    return cells


def census_of(cells: list) -> dict:
    """Census + VERDICT LAW over the canonical cell list."""
    present = [c for c in cells if c["present"]]
    clicks = sum(c["clicks"] for c in present)
    misses = sum(c["misses"] for c in present)
    worst = None
    for c in present:
        if c["rate"] is not None and (worst is None or c["rate"] > worst["rate"]):
            worst = c
    verdict = "PASS" if (worst is None or worst["rate"] <= VERDICT_MAX) else "FAIL"
    return {
        "cells": len(cells),
        "cells_present": len(present),
        "clicks_total": clicks,
        "misses_total": misses,
        "overall_rate": round(misses / clicks, 3) if clicks else None,
        "worst_rate": worst["rate"] if worst else None,
        "worst_cell": ({"size_bucket": worst["size_bucket"],
                        "viewport_bucket": worst["viewport_bucket"]}
                       if worst else None),
        "verdict": verdict,
    }


def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


CSS = """
body { background: #0d1117; color: #e6edf3;
       font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
       margin: 0; padding: 24px; }
.card { max-width: 900px; margin: 0 auto; background: #161b22;
        border: 1px solid #30363d; border-radius: 8px; padding: 20px; }
h1 { font-size: 20px; margin: 0 0 12px; }
h2 { font-size: 15px; margin: 20px 0 8px; color: #7d8590;
     text-transform: uppercase; letter-spacing: 0.06em; }
.strip { display: flex; gap: 12px; flex-wrap: wrap; margin: 10px 0; }
.stat { background: #0d1117; border: 1px solid #30363d; border-radius: 6px;
        padding: 6px 10px; font-size: 13px; }
.banner { padding: 8px 12px; border-radius: 6px; font-weight: 700;
          font-size: 14px; margin: 10px 0; }
.banner.pass { background: #1c2b21; color: #3fb96a; }
.banner.fail { background: #33201f; color: #f85149; }
svg text { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #30363d; padding: 4px 8px; text-align: left;
         font-size: 13px; }
th { background: #0d1117; color: #7d8590; }
.chip { display: inline-block; width: 12px; height: 12px;
        border-radius: 2px; vertical-align: middle; margin-right: 6px; }
.laws li, .prov li { font-size: 13px; margin: 4px 0; }
code { background: #0d1117; border: 1px solid #30363d; border-radius: 4px;
       padding: 0 4px; font-size: 12px; }
@media (max-width: 760px) {
  body { padding: 10px; }
  .card { padding: 12px; }
  .strip { flex-direction: column; }
  th, td { font-size: 12px; padding: 3px 6px; }
}
"""


def render_html(title: str, src: Path, cells: list, cen: dict) -> str:
    """Dark-theme single-file card: strip + banner, SVG heatmap
    (aria-labelled, text-carried), findings table, laws, provenance."""
    worst = cen["worst_cell"]
    if worst:
        worst_txt = (f"{worst['size_bucket']}/{worst['viewport_bucket']} "
                     f"at {cen['worst_rate'] * 100:.1f}%")
    else:
        worst_txt = "none"
    verdict_cls = "pass" if cen["verdict"] == "PASS" else "fail"
    overall = ("n/a" if cen["overall_rate"] is None
               else f"{cen['overall_rate'] * 100:.1f}%")
    svg_w = LABEL_W + len(VIEWPORT_ORDER) * CELL_W + PAD
    svg_h = HEAD_H + len(SIZE_ORDER) * CELL_H + PAD

    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_esc(title)}</title>",
        f"<style>{CSS}</style>",
        "</head>",
        "<body>",
        '<main class="card">',
        f"<h1>{_esc(title)}</h1>",
        '<div class="strip">',
        f'<div class="stat">cells present: <strong>{cen["cells_present"]}'
        f"/{cen['cells']}</strong></div>",
        f'<div class="stat">clicks: <strong>{cen["clicks_total"]}</strong>'
        f"</div>",
        f'<div class="stat">misses: <strong>{cen["misses_total"]}</strong>'
        f"</div>",
        f'<div class="stat">overall miss rate: <strong>{overall}'
        f"</strong></div>",
        "</div>",
        f'<div class="banner {verdict_cls}">VERDICT: {cen["verdict"]}'
        f" &mdash; worst cell: {_esc(worst_txt)}</div>",
        '<h2>Heatmap (miss rate by element size x viewport)</h2>',
        f'<svg viewBox="0 0 {svg_w} {svg_h}" role="img" '
        f'aria-label="Click-miss rate heatmap: rows are element size '
        f'buckets, columns are viewport buckets, cells are coloured by '
        f'miss-rate band.">',
    ]
    for vi, v in enumerate(VIEWPORT_ORDER):
        x = LABEL_W + vi * CELL_W + CELL_W // 2
        parts.append(
            f'<text x="{x}" y="{HEAD_H - 10}" text-anchor="middle" '
            f'fill="#e6edf3" font-size="12">{_esc(VIEWPORT_LABELS[v])}'
            f"</text>")
    for si, s in enumerate(SIZE_ORDER):
        y = HEAD_H + si * CELL_H
        parts.append(
            f'<text x="{LABEL_W - 10}" y="{y + CELL_H // 2 + 4}" '
            f'text-anchor="end" fill="#e6edf3" font-size="12">'
            f"{_esc(SIZE_LABELS[s])}</text>")
        for vi, v in enumerate(VIEWPORT_ORDER):
            cell = cells[si * len(VIEWPORT_ORDER) + vi]
            x = LABEL_W + vi * CELL_W
            y2 = HEAD_H + si * CELL_H
            if cell["rate"] is None:
                rate_txt, cnt_txt, tcol = "n/a", "\u2014", NA_TEXT
            else:
                rate_txt = f"{cell['rate'] * 100:.1f}%"
                cnt_txt = f"{cell['misses']}/{cell['clicks']}"
                tcol = CELL_TEXT
            aria = (f"{SIZE_LABELS[s]} on {VIEWPORT_LABELS[v]}: "
                    f"{rate_txt} miss rate, {cnt_txt}")
            parts.append(
                f'<rect x="{x}" y="{y2}" width="{CELL_W}" height="{CELL_H}" '
                f'fill="{cell["color"]}" stroke="#0d1117" '
                f'aria-label="{_esc(aria)}"></rect>')
            parts.append(
                f'<text x="{x + CELL_W // 2}" y="{y2 + 24}" '
                f'text-anchor="middle" fill="{tcol}" font-size="13" '
                f'font-weight="700">{rate_txt}</text>')
            parts.append(
                f'<text x="{x + CELL_W // 2}" y="{y2 + 42}" '
                f'text-anchor="middle" fill="{tcol}" '
                f'font-size="10">{cnt_txt}</text>')
    parts += [
        "</svg>",
        "<h2>Findings (every cell, canonical order)</h2>",
        "<table>",
        "<tr><th>order</th><th>size</th><th>viewport</th><th>clicks</th>"
        "<th>misses</th><th>rate</th><th>band</th></tr>",
    ]
    for c in cells:
        rate = "n/a" if c["rate"] is None else f"{c['rate'] * 100:.1f}%"
        parts.append(
            f"<tr><td>{c['order']}</td><td>{c['size_bucket']}</td>"
            f"<td>{c['viewport_bucket']}</td><td>{c['clicks']}</td>"
            f"<td>{c['misses']}</td><td>{rate}</td>"
            f'<td><span class="chip" style="background:{c["color"]}">'
            f"</span>{c['band']}</td></tr>")
    parts += [
        "</table>",
        "<h2>Laws</h2>",
        "<ul class=\"laws\">",
        "<li><strong>ORDER</strong> &mdash; heatmap rows/columns and "
        "findings render in fixed SIZE_ORDER x VIEWPORT_ORDER, "
        "independent of CSV row order; order is 1-based.</li>",
        "<li><strong>RATE</strong> &mdash; miss_rate = "
        "round(misses / clicks, 3); clicks == 0 or an absent cell is "
        "n/a (grey, rate None).</li>",
        "<li><strong>BAND</strong> &mdash; green &lt; 0.10, amber &lt; "
        "0.25, orange &lt; 0.40, red &gt;= 0.40, na when None; "
        "boundaries fall in the higher band (0.10 amber, 0.25 orange, "
        "0.40 red); colour is never the sole carrier (aria-label + "
        "text).</li>",
        "<li><strong>VERDICT</strong> &mdash; PASS iff the worst "
        "non-n/a cell rate &lt;= 0.25; all-n/a censuses PASS.</li>",
        "<li><strong>CSV</strong> &mdash; header must be exactly the "
        "four census columns (any order); unknown buckets, negative or "
        "non-int counts, misses &gt; clicks, duplicate cells and empty "
        "input are rc 3 with a vdhc: code.</li>",
        "<li><strong>GATE</strong> &mdash; --fail-on-worst-rate N exits "
        "rc 4 when the worst non-n/a cell rate &gt; N; N &lt; 0 is "
        "rc 3; an all-n/a census never fires.</li>",
        "<li><strong>ZERO-HTTP</strong> &mdash; no external CDN, no "
        "linked stylesheets, no SVG namespace attribute: the card is "
        "fully self-contained and every citation is scheme-less "
        "text.</li>",
        "<li><strong>DETERMINISM</strong> &mdash; same input bytes "
        "&rarr; byte-identical HTML; the envelope reports "
        "html_sha256.</li>",
        "</ul>",
        "<h2>Provenance</h2>",
        "<ul class=\"prov\">",
        f"<li>fixture: <code>{_esc(str(src))}</code></li>",
        f"<li>schema: <code>{SCHEMA}</code></li>",
        f"<li>generator: <code>{GENERATOR}</code></li>",
        f"<li>cells: {cen['cells_present']} present / {cen['cells']} "
        f"total &middot; clicks {cen['clicks_total']} &middot; misses "
        f"{cen['misses_total']} &middot; overall {overall} &middot; "
        f"verdict {cen['verdict']}</li>",
        "<li>citation: nngroup.com/articles/fitts-law/ &mdash; Fitts's "
        "law: smaller targets and longer distances raise pointing time "
        "and error, so miss rate should climb as size buckets shrink "
        "and viewport width narrows.</li>",
        "<li>citation: w3.org/TR/WCAG22/#target-size-minimum &mdash; "
        "WCAG 2.2 SC 2.5.8 (24px minimum) and SC 2.5.5 (44px AAA) size "
        "the size buckets used here.</li>",
        "</ul>",
        "</main>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", help="click-miss census CSV fixture")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="HTML card path")
    ap.add_argument("--json", type=Path, default=None,
                    help="write the summary envelope here")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--fail-on-worst-rate", type=float, default=None,
                    dest="gate",
                    help="rc 4 when the worst non-n/a cell rate > N")
    args = ap.parse_args(argv)

    path = Path(args.csv)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"vdhc: cannot read {path}: {exc}", file=sys.stderr)
        return 3
    grid = parse_csv(text)
    if grid is None:
        return 3
    if args.gate is not None and args.gate < 0:
        print("vdhc: rc3: --fail-on-worst-rate must be >= 0",
              file=sys.stderr)
        return 3

    cells = build_cells(grid)
    cen = census_of(cells)
    src = Path(args.csv)
    try:
        src_disp = src.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        src_disp = src.resolve()
    html = render_html(args.title, src_disp, cells, cen)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")

    env = {
        "schema": SCHEMA,
        "csv": str(src_disp),
        "title": args.title,
        "census": cen,
        "cells": cells,
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "generator": GENERATOR,
    }
    if args.json is not None:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(env, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")

    if (args.gate is not None and cen["worst_rate"] is not None
            and cen["worst_rate"] > args.gate):
        if not args.quiet:
            print(f"vdhc: rc4: worst cell rate {cen['worst_rate']:.3f} "
                  f"> {args.gate:.3f}", file=sys.stderr)
        return 4
    if not args.quiet:
        print(f"wrote {out} (verdict={cen['verdict']} "
              f"cells={cen['cells_present']}/{cen['cells']} "
              f"worst={cen['worst_rate']})")
    return 0 if cen["verdict"] == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())