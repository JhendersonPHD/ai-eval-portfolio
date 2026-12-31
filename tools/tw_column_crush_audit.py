#!/usr/bin/env python3
"""Wave 446 (mm2) — cell-level column-crush audit for `.tw` tables on phones.

Incumbent coverage today:
  tools/mobile_viewport_overflow_audit.py  page-level: does the DOCUMENT scroll
      sideways, is an over-wide element contained in a scroller. A table whose
      columns have collapsed to 4ch each produces ZERO page overflow (the
      wrapper contains it) while being unreadable — this tool sees that case,
      the incumbent cannot.
  scripts/check_all_tables_scroll.py       static: every table has a scroll
      wrapper + aria affordance. Says nothing about how wide the cells ended up.

So this audit measures the cell box itself, in live Chromium:

  crushed cells   content width (clientWidth minus padding) under 10ch, where
                  ch is the cell's own computed font measured on a canvas.
                  Below ~10ch a word cannot fit and `overflow-wrap:anywhere`
                  starts splitting it.
  mid-token breaks  a whitespace-separated token whose rendered width exceeds
                  the cell content box — i.e. the browser had to break it.
  numeric breaks  the subset of those tokens that are numbers with optional
                  sign/decimal/unit ("2,626.0", "44.17%", "-0.0678"). A split
                  number is the worst case: it changes what the value reads as.
  worst row height  tallest tbody row — the visible symptom of crushed columns.
  artificial scroll  a wrapper that scrolls even though the table's max-content
                  width with every min-width zeroed fits the wrapper. A floor
                  that manufactures a swipe for content that fit is a defect
                  (the W404 forcedWide law, measured at the cell level here).
  page overflow   documentElement.scrollWidth > clientWidth (informational:
                  reported per page, never a gate — the corpus carries a
                  pre-existing offender that is not a table).
  nested table    a table whose nearest `.tw` ancestor is itself inside
                  another `.tw` (doubled wrappers exist on 24 pages, e.g.
                  index.html `.tw.oc-wrap > .tw`). 48 of the 118 wide tables
                  are built this way.
  absorbed wrapper  an OUTER `.tw` in such a pair: its table box is wider
                  than the outer box while the outer's scrollWidth equals its
                  clientWidth, because the inner scrollport swallowed the
                  overflow. Content stays reachable (the inner scrolls), but
                  this is exactly the shape that tests/test_readability_w404.py
                  and tools/mobile_viewport_overflow_audit.py score as
                  `forcedWide`. Reported per viewport, never gated by this
                  tool — its job is to make the interaction visible.

Gating scope is `--min-cols` (default 4) AND non-nested: a gated table must
have zero crushed cells, and no wrapper anywhere may scroll artificially.
2-3 column tables are reported but not gated — they mostly fit a phone, and
flooring them is what creates artificial swipes. Nested tables are reported
separately (`nested_crushed_cells`) and not gated, matching the stylesheet:
widening a table inside a doubled wrapper turns that wrapper's OUTER scrollport
into an `absorbed` one, which takes the W404 forcedWide count from 3 to 17
measured across the corpus. Flattening those wrappers is the real fix and is
queued behind this gate.

`--baseline` cancels the W446 per-cell floor (injects `min-width:0` on the
gated columns after load) so the same binary measures before AND after without
reverting the stylesheet.

CLI::
    python3 tools/tw_column_crush_audit.py --out runs/wave446-tw-column-crush
    python3 tools/tw_column_crush_audit.py --baseline --out runs/wave446-baseline
    python3 tools/tw_column_crush_audit.py --files index.html --viewports 360,375
    python3 tools/tw_column_crush_audit.py --all-pages --min-cols 3

Exit codes: 0 clean, 1 crush/artificial-scroll defects, 2 usage/environment
(Playwright missing, no pages, page not found, bad --viewports/--min-cols).
results.json is deterministic: sorted keys, stable order, no timestamps.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_OUT = REPO / "runs" / "wave446-tw-column-crush"
VIEWPORTS: Dict[str, tuple] = {"w375": (375, 800), "w390": (390, 800)}
SCHEMA = "mm2.tw_column_crush_audit/1"
CRUSH_CH = 10.0

# The W446 floor, cancelled for --baseline measurement. Kept in sync with
# site/style.css by tests/test_tw_column_crush_audit.py. Wave 447 flattened
# every doubled `.tw` wrapper (W416 N1: 62 -> 0), so the floor's original
# `:not(.tw .tw table)` scope now matches nothing and was removed from both
# files together — a cancel whose scope drifted from the live rule would
# silently leave the floor applied and read the before/after delta as zero.
BASELINE_CANCEL = (
    "@media screen and (max-width:640px){"
    ".tw table:has(thead th:nth-child(4)) tbody td{min-width:0}"
    ".tw table:has(thead th:nth-child(4)) tbody th{min-width:0}}"
)

STYLE_LINK = re.compile(r'<link\b[^>]*href="(?:\.\./)?style\.css"')

PROBE_JS = r"""
() => {
  const cv = document.createElement('canvas').getContext('2d');
  const num = /^[+\-−]?[\d.,]+(?:[%×x]|ms|s|GiB|GB|MB|tok\/s|FPS)?$/i;
  const out = {docW: document.documentElement.scrollWidth,
               vw: document.documentElement.clientWidth,
               tables: [], absorbed: []};
  // One record per table, attributed to its NEAREST .tw ancestor. Walking
  // .tw and taking querySelector('table') counts a doubled wrapper's table
  // twice and hides which scrollport is actually responsible.
  for (const t of document.querySelectorAll('.tw table')) {
    const tw = t.closest('.tw');
    if (!tw) continue;
    const rec = {cols: t.querySelectorAll('thead th').length,
                 cells: 0, crushed: 0, mid_token: 0, numeric: 0,
                 worst_row: 0, cw: tw.clientWidth, sw: tw.scrollWidth,
                 natural: 0, scrollable: false, artificial: false,
                 nested: !!t.closest('.tw .tw'),
                 head: ((t.querySelector('thead') || {}).textContent || '')
                        .trim().replace(/\s+/g, ' ').slice(0, 60)};
    const cells = [...t.querySelectorAll('td,th')];
    // true content demand: every floor off, table sized to max-content
    const saved = cells.map(c => c.style.minWidth);
    cells.forEach(c => { c.style.minWidth = '0'; });
    const w = t.style.width;
    t.style.width = 'max-content';
    rec.natural = Math.round(t.getBoundingClientRect().width);
    t.style.width = w;
    cells.forEach((c, i) => { c.style.minWidth = saved[i]; });
    for (const c of cells) {
      const cs = getComputedStyle(c);
      const box = c.clientWidth - parseFloat(cs.paddingLeft)
                  - parseFloat(cs.paddingRight);
      if (box <= 0) continue;
      cv.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      const ch = box / (cv.measureText('0').width || 7.5);
      rec.cells += 1;
      if (ch < 10) rec.crushed += 1;
      for (const tok of c.textContent.trim().split(/\s+/)) {
        if (!tok) continue;
        if (cv.measureText(tok).width > box + 0.5) {
          rec.mid_token += 1;
          if (num.test(tok)) rec.numeric += 1;
        }
      }
    }
    for (const r of t.querySelectorAll('tbody tr')) {
      rec.worst_row = Math.max(rec.worst_row,
                               Math.round(r.getBoundingClientRect().height));
    }
    rec.scrollable = rec.sw > rec.cw + 1;
    rec.artificial = rec.scrollable && rec.natural <= rec.cw + 1;
    out.tables.push(rec);
  }
  // Doubled wrappers: an OUTER .tw whose first table is wider than the outer
  // box, yet the outer reports no scroll because the INNER .tw already
  // swallowed the overflow. This is the shape that reads as `forcedWide` to
  // tools/mobile_viewport_overflow_audit.py and tests/test_readability_w404.py,
  // so the floor deliberately skips it. Informational: never a gate.
  for (const tw of document.querySelectorAll('.tw')) {
    if (!tw.querySelector('.tw')) continue;
    const tb = tw.querySelector('table');
    if (!tb) continue;
    if (tb.getBoundingClientRect().width > tw.clientWidth + 1
        && tw.scrollWidth <= tw.clientWidth + 1) {
      out.absorbed.push({cols: tb.querySelectorAll('thead th').length,
                         cw: tw.clientWidth,
                         tableW: Math.round(tb.getBoundingClientRect().width),
                         cls: tw.getAttribute('class') || ''});
    }
  }
  return out;
}
"""


def census(site: Path, all_pages: bool) -> List[str]:
    """Built pages that link style.css (or every page under --all-pages)."""
    pages = []
    for p in sorted(site.rglob("*.html")):
        if all_pages:
            pages.append(str(p.relative_to(site)).replace("\\", "/"))
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if STYLE_LINK.search(text):
            pages.append(str(p.relative_to(site)).replace("\\", "/"))
    return pages


def resolve_pages(site: Path, files: Optional[Sequence[str]],
                  all_pages: bool) -> List[str]:
    if files:
        out = []
        for f in files:
            p = Path(f)
            out.append(str(p.relative_to(site)) if p.is_absolute()
                       and site in p.parents else f)
        return out
    return census(site, all_pages)


def audit(site: Path = DEFAULT_SITE,
          files: Optional[Sequence[str]] = None,
          viewports: Optional[Dict[str, tuple]] = None,
          min_cols: int = 4,
          baseline: bool = False,
          all_pages: bool = False,
          wait_ms: int = 60) -> Dict[str, Any]:
    from playwright.sync_api import sync_playwright

    site = site.resolve()
    vps = viewports or VIEWPORTS
    pages = resolve_pages(site, files, all_pages)
    if not pages:
        raise FileNotFoundError(f"no html pages under {site}")
    results: Dict[str, Dict[str, Any]] = {v: {} for v in vps}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for vname, (w, h) in vps.items():
            ctx = browser.new_context(
                viewport={"width": w, "height": h},
                device_scale_factor=2, is_mobile=True, has_touch=True)
            for rel in pages:
                page_path = (site / rel).resolve()
                if not page_path.is_file():
                    raise FileNotFoundError(f"page not found: {page_path}")
                pg = ctx.new_page()
                pg.goto(page_path.as_uri(), wait_until="load")
                if baseline:
                    pg.add_style_tag(content=BASELINE_CANCEL)
                pg.wait_for_timeout(wait_ms)
                results[vname][rel] = pg.evaluate(PROBE_JS)
                pg.close()
            ctx.close()
        browser.close()

    per_viewport: Dict[str, Any] = {}
    for vname, recs in results.items():
        tables = [t for r in recs.values() for t in r["tables"]]
        wide = [t for t in tables if t["cols"] >= min_cols]
        # The floor only reaches tables whose nearest scrollport is theirs;
        # doubled wrappers are excluded, so they gate separately.
        gated = [t for t in wide if not t["nested"]]
        nested = [t for t in wide if t["nested"]]
        per_viewport[vname] = {
            "viewport": list(vps[vname]),
            "pages": len(recs),
            "tables": len(tables),
            "wide_tables": len(wide),
            "gated_tables": len(gated),
            "cells": sum(t["cells"] for t in tables),
            "crushed_cells": sum(t["crushed"] for t in tables),
            "gated_cells": sum(t["cells"] for t in gated),
            "gated_crushed_cells": sum(t["crushed"] for t in gated),
            "nested_tables": len(nested),
            "nested_crushed_cells": sum(t["crushed"] for t in nested),
            "absorbed_wrappers": sum(len(r["absorbed"]) for r in recs.values()),
            "mid_token_breaks": sum(t["mid_token"] for t in tables),
            "numeric_breaks": sum(t["numeric"] for t in tables),
            "worst_row": max((t["worst_row"] for t in tables), default=0),
            "scrollable": sum(1 for t in tables if t["scrollable"]),
            "artificial_scroll": sum(1 for t in tables if t["artificial"]),
            "page_overflow_pages": sorted(r for r, v in recs.items()
                                          if v["docW"] > v["vw"] + 1),
        }
    defects = sum(v["gated_crushed_cells"] + v["artificial_scroll"]
                  for v in per_viewport.values())
    return {
        "schema": SCHEMA,
        "min_cols": min_cols,
        "baseline": baseline,
        "all_pages": all_pages,
        "crush_ch": CRUSH_CH,
        "viewports": {k: list(v) for k, v in vps.items()},
        "pages": pages,
        "per_viewport": per_viewport,
        "results": results,
        "summary": {"defects": defects, "clean": defects == 0},
    }


def report_md(rep: Dict[str, Any]) -> str:
    lines = [
        "# `.tw` column-crush audit (wave 446)",
        "",
        f"schema `{rep['schema']}` · min_cols {rep['min_cols']} · "
        f"baseline {str(rep['baseline']).lower()} · "
        f"all_pages {str(rep['all_pages']).lower()}",
        "",
        "| viewport | pages | tables | wide | gated | nested | cells | crushed "
        "| gated crushed | nested crushed | absorbed | mid-token | numeric "
        "| worst row | scroll | artificial |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for vname, v in rep["per_viewport"].items():
        lines.append(
            f"| {vname} ({v['viewport'][0]}) | {v['pages']} | {v['tables']} "
            f"| {v['wide_tables']} | {v['gated_tables']} | {v['nested_tables']} "
            f"| {v['cells']} | {v['crushed_cells']} "
            f"| {v['gated_crushed_cells']} | {v['nested_crushed_cells']} "
            f"| {v['absorbed_wrappers']} | {v['mid_token_breaks']} "
            f"| {v['numeric_breaks']} | {v['worst_row']} | {v['scrollable']} "
            f"| {v['artificial_scroll']} |")
    lines += ["", "Page-level overflow (informational, not a gate): "
              + (", ".join(f"{k}: {v['page_overflow_pages']}"
                           for k, v in rep["per_viewport"].items())
                 or "none"), ""]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", default=None,
                    help=f"dir for results.json + report.md (default {DEFAULT_OUT})")
    ap.add_argument("--site", default=str(DEFAULT_SITE))
    ap.add_argument("--files", nargs="*", default=None,
                    help="explicit page list (site-relative)")
    ap.add_argument("--viewports", default=None,
                    help="override widths, e.g. 360,375,390")
    ap.add_argument("--min-cols", type=int, default=4,
                    help="gate tables with at least this many thead th (default 4)")
    ap.add_argument("--baseline", action="store_true",
                    help="cancel the W446 per-cell floor (before/after)")
    ap.add_argument("--all-pages", action="store_true",
                    help="census every site/**/*.html, not only style.css pages")
    ap.add_argument("--wait-ms", type=int, default=60)
    ap.add_argument("--json", action="store_true",
                    help="print per-viewport JSON to stdout")
    args = ap.parse_args(argv)

    if args.min_cols < 2 or args.min_cols > 40:
        print(f"USAGE: bad --min-cols {args.min_cols} (2..40)")
        return 2
    vps = VIEWPORTS
    if args.viewports:
        try:
            widths = [int(x) for x in args.viewports.split(",")]
            if not widths or any(w < 240 or w > 3840 for w in widths):
                raise ValueError(args.viewports)
        except ValueError:
            print(f"USAGE: bad --viewports {args.viewports!r} "
                  "(comma-separated ints 240..3840)")
            return 2
        vps = {f"w{w}": (w, 800) for w in widths}

    site = Path(args.site)
    if not site.is_dir():
        print(f"USAGE: site dir not found: {site}")
        return 2
    try:
        rep = audit(site, files=args.files, viewports=vps,
                    min_cols=args.min_cols, baseline=args.baseline,
                    all_pages=args.all_pages, wait_ms=args.wait_ms)
    except FileNotFoundError as exc:
        print(f"USAGE: {exc}")
        return 2
    except ImportError:
        print("ENVIRONMENT: playwright not importable")
        return 2
    except Exception as exc:  # browser launch / protocol failure
        if "playwright" in type(exc).__module__.lower() or "browser" in str(exc).lower():
            print(f"ENVIRONMENT: chromium failure: {exc}")
            return 2
        raise

    out = Path(args.out) if args.out else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(
        json.dumps(rep, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    (out / "report.md").write_text(report_md(rep), encoding="utf-8")
    for vname, v in rep["per_viewport"].items():
        print(f"CRUSH {vname} pages={v['pages']} tables={v['tables']} "
              f"gated={v['gated_tables']} crushed={v['crushed_cells']}/{v['cells']} "
              f"gated_crushed={v['gated_crushed_cells']}/{v['gated_cells']} "
              f"mid_token={v['mid_token_breaks']} numeric={v['numeric_breaks']} "
              f"worst_row={v['worst_row']} scroll={v['scrollable']} "
              f"artificial={v['artificial_scroll']}")
    if args.json:
        print(json.dumps(rep["per_viewport"], indent=1, sort_keys=True))
    return 0 if rep["summary"]["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
