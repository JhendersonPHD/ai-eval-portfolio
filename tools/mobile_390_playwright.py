#!/usr/bin/env python3
"""Wave 55 (2026-12-21) — live Chromium mobile-390px overflow & tap-target
check for the portfolio site.

Static sibling: ``scripts/check_mobile_390.py`` (offline cascade model; the
commit gate). This tool is the browser ground truth: it drives headless
Chromium at 390x844 over the landing page and every case study and, per
page, records:

* ``page_overflow`` — ``documentElement.scrollWidth >
  documentElement.clientWidth`` (the page scrolls sideways: real defect).
* ``uncontained`` — elements extending past the 390px viewport with NO
  non-body ancestor whose ``overflow-x`` is ``auto|scroll|hidden|clip``.
  ``body{overflow-x:hidden}`` is NOT a containment (hides, not fixes).
  An element inside a scroll container is listed as ``scrollable``
  INFORMATION, not a defect.
* ``tap_targets`` — every interactive element (``a[href]``, ``button``,
  enabled non-hidden ``input``/``select``/``textarea``, ``summary``,
  ``[role=button|link|menuitem|tab|switch|checkbox|radio]``, ``[onclick]``,
  ``[tabindex>=0]``) with a rendered box smaller than 44 x 44 CSS px
  (WCAG 2.2 SC 2.5.5 floor). Hidden / zero-rect elements are skipped.

CLI::

    python3 tools/mobile_390_playwright.py --out runs/mobile-390-playwright
    python3 tools/mobile_390_playwright.py --out DIR --shots-dir DIR --json
    python3 tools/mobile_390_playwright.py --site DIR --files index.html

Exit codes: ``0`` clean, ``1`` defects found, ``2`` usage/environment
(including Playwright/Chromium missing).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_OUT = REPO / "runs" / "mobile-390-playwright"
VIEWPORT = (390, 844)
MIN_TAP = 44.0
SCHEMA = "mm2.mobile_390_playwright/1"

# Raw measurements only; classification happens in Python.
PROBE_JS = r"""
(minTap) => {
  const vw = document.documentElement.clientWidth;
  const docW = document.documentElement.scrollWidth;
  const docH = document.documentElement.scrollHeight;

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
  // Nearest NON-BODY scroll/clip ancestor. Body/html overflow is not a
  // containment: it hides the symptom instead of fixing the layout.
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
  const all = document.querySelectorAll('body *');
  for (const el of all) {
    if (!visible(el)) continue;
    const tag = el.tagName.toLowerCase();
    if (tag === 'script' || tag === 'style' || tag === 'template'
        || tag === 'noscript') continue;
    const r = el.getBoundingClientRect();
    const right = r.left + window.scrollX + r.width;
    const left = r.left + window.scrollX;
    if (right > vw + 1 || left < -1) {
      const cs = getComputedStyle(el);
      elements.push({
        tag: tag, cls: el.getAttribute('class') || '', desc: desc(el),
        left: Math.round(left), right: Math.round(right),
        width: Math.round(r.width), pos: cs.position,
        ctx: ctxOf(el),
        in_svg: !!el.closest('svg') && tag !== 'svg',
      });
    }
  }

  const SEL = [
    'a[href]', 'button', 'select', 'textarea', 'summary',
    'input:not([type="hidden"])', '[role="button"]', '[role="link"]',
    '[role="menuitem"]', '[role="tab"]', '[role="switch"]',
    '[role="checkbox"]', '[role="radio"]', '[onclick]',
    '[tabindex]:not([tabindex="-1"])'
  ].join(',');
  const seen = new Set();
  const taps = [];
  let checked = 0, passed = 0;
  for (const el of document.querySelectorAll(SEL)) {
    if (seen.has(el)) continue;
    seen.add(el);
    if (el.disabled) continue;
    if (el.closest('[aria-hidden="true"]')) continue;
    if (!visible(el)) continue;
    if (el.closest('template, noscript')) continue;
    // SVG chart internals (focusable role="img" hit rects on data marks)
    // are focus targets, not pointer controls; only real controls inside
    // an <svg> count as tap targets.
    if (el.closest('svg') && !el.matches(
        'a[href], button, summary, select, textarea, [onclick], '
        + '[role="button"], [role="link"], [role="menuitem"], [role="tab"], '
        + '[role="switch"], [role="checkbox"], [role="radio"]')) continue;
    const r = el.getBoundingClientRect();
    const w = Math.round(r.width * 10) / 10;
    const h = Math.round(r.height * 10) / 10;
    checked += 1;
    if (w >= minTap && h >= minTap) { passed += 1; continue; }
    const cs = getComputedStyle(el);
    taps.push({
      desc: desc(el),
      width: w, height: h,
      text: (el.innerText || el.value || el.getAttribute('aria-label') || '')
        .trim().replace(/\s+/g, ' ').slice(0, 60),
      display: cs.display,
      line_display: cs.display,
      rect_left: Math.round(r.left * 10) / 10,
      rect_top: Math.round(r.top + window.scrollY),
    });
  }
  return {vw: vw, docW: docW, docH: docH, elements: elements,
          taps: taps, tap_checked: checked, tap_passed: passed};
}
"""


def page_list(site: Path) -> List[str]:
    pages = ["index.html"]
    cs = site / "case-studies"
    if cs.is_dir():
        pages += sorted(str(p.relative_to(site)) for p in cs.glob("*.html"))
    return pages


def resolve_pages(site: Path, files: Optional[Sequence[str]]) -> List[str]:
    if files:
        return [str(Path(f).as_posix()) for f in files]
    return page_list(site)


def classify(raw: Dict[str, Any], min_tap: float = MIN_TAP) -> Dict[str, Any]:
    uncontained: List[Dict[str, Any]] = []
    scrollable: List[Dict[str, Any]] = []
    seen: set = set()
    for e in raw["elements"]:
        if e.get("in_svg"):
            continue  # svg root clips its own descendants
        if e.get("pos") == "fixed":
            continue
        key = (e["desc"], (e.get("ctx") or {}).get("tag"),
               (e.get("ctx") or {}).get("cls"))
        if key in seen:
            continue
        seen.add(key)
        if e.get("ctx") is None:
            uncontained.append(e)
        else:
            scrollable.append(e)

    taps = [t for t in raw["taps"]
            if t["width"] < min_tap - 0.5 or t["height"] < min_tap - 0.5]
    page_overflow = raw["docW"] > raw["vw"] + 1
    return {
        "viewport_width": raw["vw"],
        "document_width": raw["docW"],
        "document_height": raw["docH"],
        "page_overflow": page_overflow,
        "uncontained": uncontained,
        "scrollable": scrollable,
        "tap_targets_checked": raw.get("tap_checked", 0),
        "tap_targets_passed": raw.get("tap_passed", 0),
        "tap_violations": taps,
        "clean": not (page_overflow or uncontained or taps),
    }


def audit(site: Path = DEFAULT_SITE, shots_dir: Optional[Path] = None,
          files: Optional[Sequence[str]] = None,
          min_tap: float = MIN_TAP) -> Dict[str, Any]:
    from playwright.sync_api import sync_playwright

    site = site.resolve()
    pages = resolve_pages(site, files)
    results: Dict[str, Dict[str, Any]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": VIEWPORT[0], "height": VIEWPORT[1]},
            device_scale_factor=2, is_mobile=True, has_touch=True)
        for rel in pages:
            page_path = (site / rel).resolve()
            if not page_path.is_file():
                raise FileNotFoundError(f"page not found: {page_path}")
            pg = ctx.new_page()
            console_errors: List[str] = []
            pg.on("console", lambda m, sink=console_errors:
                  sink.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda ex, sink=console_errors:
                  sink.append(str(ex)))
            pg.goto(page_path.as_uri(), wait_until="load")
            pg.wait_for_timeout(300)
            pg.evaluate("""() => {
                document.querySelectorAll('img[loading="lazy"]')
                  .forEach(i => { i.loading = 'eager'; });
            }""")
            pg.wait_for_timeout(150)
            rec = classify(pg.evaluate(PROBE_JS, min_tap), min_tap)
            rec["console_errors"] = console_errors
            if shots_dir is not None:
                shots_dir.mkdir(parents=True, exist_ok=True)
                shot = shots_dir / (
                    rel.replace("/", "_").replace(".html", "") + ".png")
                pg.screenshot(path=str(shot), full_page=True)
                rec["screenshot"] = shot.name
            results[rel] = rec
            pg.close()
        ctx.close()
        browser.close()

    per: Dict[str, Dict[str, Any]] = {}
    for rel, rec in results.items():
        per[rel] = {
            "page_overflow": rec["page_overflow"],
            "document_width": rec["document_width"],
            "uncontained": len(rec["uncontained"]),
            "scrollable": len(rec["scrollable"]),
            "tap_targets_checked": rec["tap_targets_checked"],
            "tap_targets_passed": rec["tap_targets_passed"],
            "tap_violations": len(rec["tap_violations"]),
            "console_errors": len(rec["console_errors"]),
            "clean": rec["clean"],
        }
    summary = {
        "pages": len(results),
        "page_overflow": sum(1 for r in results.values() if r["page_overflow"]),
        "uncontained": sum(len(r["uncontained"]) for r in results.values()),
        "tap_violations": sum(len(r["tap_violations"]) for r in results.values()),
        "tap_targets_checked": sum(r["tap_targets_checked"] for r in results.values()),
        "tap_targets_passed": sum(r["tap_targets_passed"] for r in results.values()),
        "console_errors": sum(len(r["console_errors"]) for r in results.values()),
        "clean": all(r["clean"] for r in results.values()),
    }
    return {
        "schema": SCHEMA,
        "site": "site",
        "viewport": list(VIEWPORT),
        "min_tap_px": min_tap,
        "pages": pages,
        "results": results,
        "summary": summary,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", default=None,
                    help=f"output directory for results.json (default {DEFAULT_OUT})")
    ap.add_argument("--shots-dir", default=None,
                    help="directory for full-page PNG screenshots")
    ap.add_argument("--site", default=str(DEFAULT_SITE),
                    help="site root (default: repo site/)")
    ap.add_argument("--files", nargs="*", default=None,
                    help="page paths relative to --site (default: landing + case-studies)")
    ap.add_argument("--json", action="store_true", help="print full JSON report")
    args = ap.parse_args(argv)

    site = Path(args.site).resolve()
    shots = Path(args.shots_dir).resolve() if args.shots_dir else None
    try:
        report = audit(site, shots, args.files)
    except ImportError as exc:
        print(f"ERROR: playwright not available: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - missing browser binary etc.
        msg = str(exc)
        if "Executable doesn't exist" in msg or "playwright" in msg.lower():
            print(f"ERROR: Chromium/Playwright unavailable: {msg}",
                  file=sys.stderr)
            return 2
        raise

    out_dir = Path(args.out).resolve() if args.out else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "results.json"
    report["seed"] = SEED
    report["seed_policy"] = SEED_POLICY
    report["config"] = benchmark_config()
    report["config_sha256"] = config_sha256()
    out_file.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
    else:
        s = report["summary"]
        print(f"pages={s['pages']} overflow={s['page_overflow']} "
              f"uncontained={s['uncontained']} tap_violations={s['tap_violations']} "
              f"tap_checked={s['tap_targets_checked']} "
              f"tap_passed={s['tap_targets_passed']} clean={s['clean']}")
        for rel, rec in report["results"].items():
            for v in rec["uncontained"]:
                print(f"  {rel}: [uncontained] {v['desc']} "
                      f"right={v['right']} width={v['width']}")
            for t in rec["tap_violations"]:
                print(f"  {rel}: [tap_target] {t['desc']} "
                      f"{t['width']}x{t['height']} text={t['text']!r}")
        print(f"wrote {out_file}")
    return 0 if report["summary"]["clean"] else 1


# --- prompt-cache gate provenance API (verify_prompt_cache_repro.py) -----
# HARNESS_API: SEED, SEED_POLICY, ARTIFACT_METADATA_FIELDS,
# benchmark_config(), config_sha256().

SEED = None  # unseeded deterministic tool - no RNG

SEED_POLICY = (
    "unseeded deterministic audit - fixed 390x844 viewport and fixed page list rendered by Chromium; no RNG; timestamp-free results.json"
)

ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def _canonical_order(value):
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _canonical_json(value):
    return json.dumps(_canonical_order(value), sort_keys=False,
                      separators=(",", ":"), ensure_ascii=False)


def benchmark_config() -> dict:
    """Public module constants are this tool's benchmark configuration.

    Presentation-only constants (CSS/JS/palette) are excluded: the config
    is the provenance of the numbers, not of the rendering.
    """
    raw = {k: v for k, v in sorted(globals().items())
           if k.isupper() and not k.startswith("_")
           and k not in ("HTML_CSS", "HTML_JS", "PAL")
           and isinstance(v, (str, int, float, bool, type(None), list, tuple, dict))}
    return json.loads(json.dumps(raw, sort_keys=True))


def config_sha256() -> str:
    import hashlib
    return hashlib.sha256(
        _canonical_json(benchmark_config()).encode("utf-8")).hexdigest()

if __name__ == "__main__":
    raise SystemExit(main())


