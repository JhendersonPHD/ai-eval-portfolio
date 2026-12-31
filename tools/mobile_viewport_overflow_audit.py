#!/usr/bin/env python3
"""Wave 443 (mm2) — live Chromium horizontal-overflow audit at 375px and 768px.

Incumbent coverage today:
  tools/mobile_390_playwright.py  fixed 390x844, overflow + tap targets,
                                  roster = index + case-studies (+hub in
                                  visual_qa),
  tools/visual_qa_playwright.py   desktop 1440 + mobile 390 only.
Neither audits the two canonical breakpoints the brief names: 375 CSS px
(iPhone SE / smallest common phone) and 768 CSS px (tablet portrait — the
width where `@media (min-width: 768px)` desktop rules switch ON and multi-
column grids first have to fit). A layout can be clean at 390 and broken at
768 (grid column sum crosses the breakpoint) — so this tool is the 375+768
gate over the FULL built-page census (every site/**/*.html), not a roster.

Per page per viewport it records:
  page_overflow  documentElement.scrollWidth > clientWidth + 1 (the page
                 itself scrolls sideways: defect)
  uncontained    elements past the viewport edge with NO non-body ancestor
                 whose overflow-x is auto|scroll|hidden|clip (defect;
                 body{overflow-x:hidden} hides, does not fix — incumbent rule)
  scrollable     same extent but inside a scroll/clip container
                 (INFORMATION: intentional horizontal scroller)
Fixed-position offenders are excluded (viewport geometry, not layout).
SVG internals are excluded (svg root clips its descendants).

CLI::
    python3 tools/mobile_viewport_overflow_audit.py --out runs/mobile-overflow-375-768
    python3 tools/mobile_viewport_overflow_audit.py --files index.html site/foo.html
    python3 tools/mobile_viewport_overflow_audit.py --viewports 375,768 --site DIR

Exit codes: 0 clean, 1 overflow defects found, 2 usage/environment
(Playwright/Chromium missing, no pages, page not found, bad --viewports).
results.json is deterministic: sorted keys, stable order, no timestamps.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_OUT = REPO / "runs" / "mobile-overflow-375-768"
VIEWPORTS: Dict[str, tuple] = {"w375": (375, 667), "w768": (768, 1024)}
SCHEMA = "mm2.mobile_viewport_overflow_audit/1"

PROBE_JS = r"""
() => {
  const vw = document.documentElement.clientWidth;
  const docW = document.documentElement.scrollWidth;
  const desc = el => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    const cls = (el.getAttribute('class') || '').trim().split(/\s+/)
      .filter(Boolean).slice(0, 3);
    if (cls.length) s += '.' + cls.join('.');
    return s;
  };
  const visible = el => {
    if (!el.isConnected) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden'
        || cs.visibility === 'collapse') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 || r.height > 0;
  };
  const ctxOf = el => {
    let p = el.parentElement;
    while (p && p !== document.body && p !== document.documentElement) {
      const ox = getComputedStyle(p).overflowX;
      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip')
        return {tag: p.tagName.toLowerCase(), cls: p.getAttribute('class') || '',
                ox: ox};
      p = p.parentElement;
    }
    return null;
  };
  const elements = [];
  for (const el of document.querySelectorAll('body *')) {
    const tag = el.tagName.toLowerCase();
    if (tag === 'script' || tag === 'style' || tag === 'template'
        || tag === 'noscript') continue;
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    const right = r.left + window.scrollX + r.width;
    const left = r.left + window.scrollX;
    if (right > vw + 1 || left < -1) {
      const cs = getComputedStyle(el);
      elements.push({
        desc: desc(el),
        left: Math.round(left), right: Math.round(right),
        width: Math.round(r.width), pos: cs.position,
        ctx: ctxOf(el),
        in_svg: !!el.closest('svg') && tag !== 'svg',
      });
    }
  }
  return {vw: vw, docW: docW, docH: document.documentElement.scrollHeight,
          elements: elements};
}
"""


def classify(raw: Dict[str, Any], requested: int) -> Dict[str, Any]:
    uncontained: List[Dict[str, Any]] = []
    scrollable: List[Dict[str, Any]] = []
    hidden_offscreen: List[Dict[str, Any]] = []
    seen: set = set()
    for e in raw["elements"]:
        if e.get("in_svg"):
            continue
        if e.get("pos") == "fixed":
            continue
        if e["right"] <= 0:
            # left:-9999px skip-link pattern: fully off-screen LEFT can never
            # extend doc scrollWidth and is the standard a11y hide (3 sites
            # use it). INFORMATIONAL, like scrollable; an element STRADDLING
            # the left edge (right > 0) still counts as a defect.
            hidden_offscreen.append(e)
            continue
        key = (e["desc"], (e.get("ctx") or {}).get("tag"),
               (e.get("ctx") or {}).get("cls"))
        if key in seen:
            continue
        seen.add(key)
        (scrollable if e.get("ctx") else uncontained).append(e)
    page_overflow = raw["docW"] > raw["vw"] + 1
    # is_mobile emulation: a page WITHOUT width=device-width meta lays out at
    # ~980 instead of the requested width — mobile users get sideways scroll
    # even when the probe reports the page "internally clean".
    layout_break = abs(raw["vw"] - requested) > 1
    worst = max((x["right"] for x in raw["elements"]), default=raw["docW"])
    return {
        "viewport_width": raw["vw"],
        "requested_width": requested,
        "document_width": raw["docW"],
        "document_height": raw["docH"],
        "page_overflow": page_overflow,
        "viewport_meta_mismatch": layout_break,
        "uncontained": uncontained,
        "scrollable": scrollable,
        "hidden_offscreen": hidden_offscreen,
        "worst_right": worst,
        "clean": not (page_overflow or uncontained or layout_break),
    }


def page_census(site: Path) -> List[str]:
    """EVERY built page — the whole site/**/*.html census, sorted."""
    return sorted(str(p.relative_to(site)).replace("\\", "/")
                  for p in site.rglob("*.html"))


def resolve_pages(site: Path, files: Optional[Sequence[str]]) -> List[str]:
    if files:
        out = []
        for f in files:
            p = Path(f)
            out.append(str(p.relative_to(site)) if p.is_absolute()
                       and site in p.parents else f)
        return out
    return page_census(site)


def audit(site: Path = DEFAULT_SITE,
          files: Optional[Sequence[str]] = None,
          viewports: Optional[Dict[str, tuple]] = None,
          wait_ms: int = 250) -> Dict[str, Any]:
    from playwright.sync_api import sync_playwright

    site = site.resolve()
    vps = viewports or VIEWPORTS
    pages = resolve_pages(site, files)
    if not pages:
        raise FileNotFoundError(f"no html pages under {site}")
    results: Dict[str, Dict[str, Dict[str, Any]]] = {v: {} for v in vps}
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
                pg.wait_for_timeout(wait_ms)
                pg.evaluate("""() => {
                    document.querySelectorAll('img[loading=\\"lazy\\"]')
                      .forEach(i => { i.loading = 'eager'; });
                }""")
                pg.wait_for_timeout(80)
                results[vname][rel] = classify(pg.evaluate(PROBE_JS), w)
                pg.close()
            ctx.close()
        browser.close()

    per_viewport: Dict[str, Any] = {}
    for vname, recs in results.items():
        dirty = {r: v for r, v in recs.items() if not v["clean"]}
        per_viewport[vname] = {
            "viewport": list(vps[vname]),
            "pages": len(recs),
            "overflow_pages": sum(1 for v in recs.values() if v["page_overflow"]),
            "meta_mismatch_pages": sum(1 for v in recs.values()
                                       if v["viewport_meta_mismatch"]),
            "uncontained_total": sum(len(v["uncontained"]) for v in recs.values()),
            "scrollable_total": sum(len(v["scrollable"]) for v in recs.values()),
            "dirty_pages": sorted(dirty),
            "worst_right": max((v["worst_right"] for v in recs.values()), default=0),
        }
    clean = all(v["clean"] for recs in results.values() for v in recs.values())
    return {
        "schema": SCHEMA,
        "site": "site",
        "viewports": {k: list(v) for k, v in vps.items()},
        "pages": pages,
        "results": results,
        "per_viewport": per_viewport,
        "summary": {
            "page_checks": sum(len(r) for r in results.values()),
            "overflow_pages": sum(s["overflow_pages"] for s in per_viewport.values()),
            "meta_mismatch_pages": sum(s["meta_mismatch_pages"] for s in per_viewport.values()),
            "uncontained": sum(s["uncontained_total"] for s in per_viewport.values()),
            "scrollable": sum(s["scrollable_total"] for s in per_viewport.values()),
            "clean": clean,
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", default=None, help=f"dir for results.json (default {DEFAULT_OUT})")
    ap.add_argument("--site", default=str(DEFAULT_SITE))
    ap.add_argument("--files", nargs="*", default=None, help="explicit page list (site-relative)")
    ap.add_argument("--viewports", default=None, help="override widths, e.g. 375,768")
    ap.add_argument("--wait-ms", type=int, default=250)
    ap.add_argument("--json", action="store_true", help="print summary JSON to stdout")
    args = ap.parse_args(argv)

    vps = VIEWPORTS
    if args.viewports:
        try:
            widths = [int(x) for x in args.viewports.split(",")]
            if not widths or any(w < 240 or w > 3840 for w in widths):
                raise ValueError(args.viewports)
        except ValueError:
            print(f"USAGE: bad --viewports {args.viewports!r} (comma-separated ints 240..3840)")
            return 2
        vps = {f"w{w}": (w, 900) for w in widths}

    site = Path(args.site)
    if not site.is_dir():
        print(f"USAGE: site dir not found: {site}")
        return 2
    try:
        rep = audit(site, files=args.files, viewports=vps, wait_ms=args.wait_ms)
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
    s = rep["summary"]
    print(f"OVERFLOW {'CLEAN' if s['clean'] else 'DIRTY'} "
          f"pages={len(rep['pages'])} checks={s['page_checks']} "
          f"overflow_pages={s['overflow_pages']} uncontained={s['uncontained']} "
          f"scrollable={s['scrollable']}")
    if args.json:
        print(json.dumps(rep["per_viewport"], indent=1, sort_keys=True))
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
