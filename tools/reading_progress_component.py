#!/usr/bin/env python3
"""Wave 61 — zero-dependency accessible reading-progress indicator.

Emits ONE self-contained HTML/CSS/JS snippet (no imports at runtime, no
CDN, no framework): a fixed top progress bar driven by a pure
``readingPercent(scrollTop, scrollHeight, clientHeight)`` function, an
ARIA progressbar host whose ``aria-valuenow`` tracks the fill, and a
``prefers-reduced-motion`` media query that drops the width transition.

Laws (fenced by test_reading_progress_pins.py):
  - PURE-FUNCTION law: percent_for() mirrors the JS readingPercent()
    line-for-line (denom <= 0 -> 100.0, clamp 0..100, 1-decimal round).
  - ARIA law: role="progressbar" + aria-valuemin/max/now + aria-label;
    JS writes aria-valuenow from the same percent.
  - REDUCED-MOTION law: exactly one prefers-reduced-motion query; the
    base sets the width transition, the query sets transition: none.
  - ZERO-EXTERNAL law: no http(s)://, no <script src>, no <link>.
  - SELF-CONTRAST law: bar fill vs track >= 3.0:1 (WCAG 1.4.11
    non-text contrast) and fill vs white page background >= 3.0:1.
  - ESCAPING law: --label round-trips through html.escape.
  - DETERMINISM law: byte-identical snippet across runs.
  - RC law: 0 written, 1 IO/CLI failure.

Usage:
  reading_progress_component.py --out snippet.html [--label STR]
                                [--demo demo.html]
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

# WCAG 1.4.11 non-text contrast: 3.0:1 for UI components.
TRACK_HEX = "#e5e7eb"
FILL_HEX = "#1d4ed8"
PAGE_BG_HEX = "#ffffff"

JS_PERCENT = """\
  function readingPercent(st, sh, ch) {
    var denom = sh - ch;
    if (denom <= 0) return 100;
    var pct = (st / denom) * 100;
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    return Math.round(pct * 10) / 10;
  }"""


def percent_for(scroll_top: float, scroll_height: float,
                client_height: float) -> float:
    """Python mirror of the JS readingPercent(); the pin fences both."""
    denom = scroll_height - client_height
    if denom <= 0:
        return 100.0
    pct = (scroll_top / denom) * 100
    pct = 0.0 if pct < 0 else (100.0 if pct > 100 else pct)
    return round(pct * 10) / 10


def _parse_hex(value: str) -> tuple[int, int, int] | None:
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if len(v) != 6:
        return None
    try:
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore
    except ValueError:
        return None


def _lum(rgb: tuple[int, int, int]) -> float:
    out = []
    for c in rgb:
        c /= 255.0
        out.append(c / 12.92 if c <= 0.04045
                   else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast_ratio(a: str, b: str) -> float:
    ra, rb = _parse_hex(a), _parse_hex(b)
    if ra is None or rb is None:
        return 0.0
    la, lb = _lum(ra), _lum(rb)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


SNIPPET_TEMPLATE = """\
<!-- reading-progress component: zero-dependency, accessible, reduced-motion aware -->
<div class="rp" id="rp" role="progressbar" aria-label="{label}"
     aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">
  <div class="rp__bar" id="rp-bar"></div>
</div>
<style>
.rp {{ position: fixed; top: 0; left: 0; right: 0; height: 4px;
      background: {track}; z-index: 999; }}
.rp__bar {{ height: 100%; width: 0%; background: {fill};
           transition: width 0.12s linear; }}
@media (prefers-reduced-motion: reduce) {{ .rp__bar {{ transition: none; }} }}
</style>
<script>
(function () {{
  "use strict";
{js_percent}
  var host = document.getElementById("rp");
  var bar = document.getElementById("rp-bar");
  function update() {{
    var p = readingPercent(window.scrollY || window.pageYOffset || 0,
                           document.documentElement.scrollHeight,
                           document.documentElement.clientHeight);
    bar.style.width = p + "%";
    host.setAttribute("aria-valuenow", String(Math.round(p)));
  }}
  window.addEventListener("scroll", update, {{ passive: true }});
  window.addEventListener("resize", update, {{ passive: true }});
  window.addEventListener("load", update);
  update();
}})();
</script>
"""

DEMO_TEMPLATE = """\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reading progress — demo</title>
</head>
<body>
<main style="max-width: 46rem; margin: 0 auto; padding: 2rem 1rem;">
{snippet}
<h1>Reading progress component</h1>
{paras}
</main>
</body>
</html>
"""

PARAS = "\n".join(
    f"<p>Paragraph {i}. The bar above tracks how far this page has been "
    f"scrolled, announces the same value through aria-valuenow, and drops "
    f"its width transition when the visitor prefers reduced motion.</p>"
    for i in range(1, 11))


def build_snippet(label: str) -> str:
    return SNIPPET_TEMPLATE.format(label=html.escape(label, quote=True),
                                   track=TRACK_HEX, fill=FILL_HEX,
                                   js_percent=JS_PERCENT)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="Reading progress")
    ap.add_argument("--demo", default=None,
                    help="also write a demo page embedding the snippet")
    args = ap.parse_args(argv)
    snippet = build_snippet(args.label)
    try:
        Path(args.out).write_text(snippet, encoding="utf-8")
        if args.demo:
            Path(args.demo).write_text(
                DEMO_TEMPLATE.format(snippet=snippet, paras=PARAS),
                encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args.out} ({len(snippet)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())