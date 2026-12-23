#!/usr/bin/env python3
"""FT5 W358 — portfolio webfont preload & swap-hint auditor CLI (HTML -> MD).

Audits the <head> font hints of an HTML document and reports findings as
Markdown (or JSON).  Pure stdlib (html.parser), deterministic: no clock, no
network, no dogfood paths — the example fixture uses fonts.example.com only.

Laws (findings; each bumps the exit code to 1):
  W1 font_preload_missing_crossorigin
     <link rel=preload as=font> without a crossorigin attribute.  The preload
     fetch runs in no-cors mode while the CSS @font-face fetch runs in cors
     mode; different CORS modes mean different resources, so the font is
     downloaded twice and the preload is wasted.
     Sources: https://fontcompressor.com/blog/preload-woff2-fonts/ and
     https://web-font-optimization.com/font-loading-delivery-strategies/preloading-resource-hints/crossorigin-attribute-for-font-preload/
  W2 fontface_missing_font_display
     @font-face block without a font-display descriptor.  The UA default
     (auto) behaves like block: FOIT — invisible text for up to ~3s while the
     font loads.
     Sources: https://mironsoft.de/en/blog/css-font-loading-strategies-foit-fout
     and https://pagespeedplus.com/blog/font-display-swap
  W3 fontface_display_non_swap
     @font-face declaring font-display: block or auto — the FOIT policies.
     swap / optional / fallback show fallback text immediately and pass.
     Same sources as W2.

Advisory (rc-neutral):
  A1 font_preload_missing_type
     Font preload without a type attribute; the browser must guess the media
     type.  Add type="font/woff2" for modern browsers.

Schema: l3-portfolio/webfont-hints/v1.
Exit codes: 0 = clean, 1 = findings present, 2 = usage / IO error.

Searches (tier-1 cached router, 2026-12-23T05:11:52Z):
  1. fontcompressor.com/blog/preload-woff2-fonts — double-fetch trap; fix = crossorigin.
  2. web-font-optimization.com/.../crossorigin-attribute-for-font-preload/ — outcome table: no crossorigin => double fetch (same-origin AND CDN w/ ACAO).
  3. mironsoft.de/en/blog/css-font-loading-strategies-foit-fout — 5 font-display values; block = classic FOIT up to 3s.
  4. pagespeedplus.com/blog/font-display-swap — swap fixes FOIT; fallback visible immediately.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/webfont-hints/v1"

_FONTFACE_RE = re.compile(r"@font-face\s*\{([^{}]*)\}", re.DOTALL)
_FONT_DISPLAY_RE = re.compile(r"font-display\s*:\s*([A-Za-z-]+)")
_FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*([^;}]+)")

_NON_SWAP_DISPLAYS = frozenset({"block", "auto"})


class _HeadParser(HTMLParser):
    """Collect <link> start tags (attrs + source line) and inline <style>
    blocks (css text + the line of the <style> start tag)."""

    def __init__(self) -> None:
        super().__init__()
        self.links = []
        self.styles = []
        self._in_style = False
        self._style_line = 0
        self._style_parts = []

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        if tag == "link":
            self.links.append((line, dict(attrs)))
        elif tag == "style":
            self._in_style = True
            self._style_line = line
            self._style_parts = []

    def handle_data(self, data):
        if self._in_style:
            self._style_parts.append(data)

    def handle_endtag(self, tag):
        if tag == "style" and self._in_style:
            self._in_style = False
            self.styles.append((self._style_line, "".join(self._style_parts)))


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in items:
        k = (it["law"], it["line"], it["detail"])
        if k not in seen:
            seen.add(k)
            out.append(it)
    out.sort(key=lambda it: (it["law"], it["line"], it["detail"]))
    return out


def check(html: str) -> dict:
    parser = _HeadParser()
    parser.feed(html)
    parser.close()

    findings = []
    advisories = []
    font_preloads_seen = 0
    fontface_blocks_seen = 0
    fontface_display_declared = 0

    for line, attrs in parser.links:
        rel = (attrs.get("rel") or "").lower()
        if "preload" not in rel.split():
            continue
        if (attrs.get("as") or "").lower() != "font":
            continue
        font_preloads_seen += 1
        href = attrs.get("href") or "?"
        if "crossorigin" not in attrs:
            findings.append({
                "law": "font_preload_missing_crossorigin",
                "line": line,
                "detail": (
                    '<link rel=preload as=font href="%s"> has no crossorigin '
                    "attribute; the preload (no-cors) and the CSS fetch (cors) "
                    "are different CORS modes, so the font downloads twice"
                ) % href,
            })
        if "type" not in attrs:
            advisories.append({
                "law": "font_preload_missing_type",
                "line": line,
                "detail": (
                    '<link rel=preload as=font href="%s"> has no type '
                    'attribute; add type="font/woff2" so the browser does not '
                    "have to guess the media type"
                ) % href,
            })

    for style_line, css in parser.styles:
        for m in _FONTFACE_RE.finditer(css):
            fontface_blocks_seen += 1
            block = m.group(1)
            block_start = style_line + css[:m.start()].count("\n")
            fam = _FONT_FAMILY_RE.search(block)
            family = fam.group(1).strip() if fam else "?"
            dm = _FONT_DISPLAY_RE.search(block)
            if dm is None:
                findings.append({
                    "law": "fontface_missing_font_display",
                    "line": block_start,
                    "detail": (
                        "@font-face for %s declares no font-display; the UA "
                        "default (auto) gives FOIT - invisible text until the "
                        "font loads (up to ~3s)" % family
                    ),
                })
                continue
            fontface_display_declared += 1
            value = dm.group(1).lower()
            if value in _NON_SWAP_DISPLAYS:
                decl_line = (style_line
                             + css[:m.start()].count("\n")
                             + block[:dm.start()].count("\n"))
                findings.append({
                    "law": "fontface_display_non_swap",
                    "line": decl_line,
                    "detail": (
                        "@font-face for %s declares font-display: %s; "
                        "swap / optional / fallback show fallback text "
                        "immediately instead of FOIT" % (family, value)
                    ),
                })

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": {
            "font_preloads_seen": font_preloads_seen,
            "fontface_blocks_seen": fontface_blocks_seen,
            "fontface_display_declared": fontface_display_declared,
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# Webfont hints audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: font_preloads_seen=%d, fontface_blocks_seen=%d, "
        "fontface_display_declared=%d" % (c["font_preloads_seen"],
                                          c["fontface_blocks_seen"],
                                          c["fontface_display_declared"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        out.extend("- %s @ L%d: %s" % (f["law"], f["line"], f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.extend(["", "## Advisories (rc-neutral)", ""])
    if result["advisories"]:
        out.extend("- %s @ L%d: %s" % (a["law"], a["line"], a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_webfont_hints.py",
        description="Audit <head> font preload crossorigin hints and "
                    "@font-face font-display swap policies (HTML -> MD).")
    ap.add_argument("html", help="HTML document to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/webfont-hints-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        html = Path(args.html).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_webfont_hints: %s" % exc, file=sys.stderr)
        return 2

    result = check(html)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "webfont-hints-audit.md").write_text(
            render_md(result, args.html), encoding="utf-8")
        (REPORTS_DIR / "webfont-hints-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("preloads=%d font_faces=%d displays=%d findings=%d advisories=%d"
              % (c["font_preloads_seen"], c["fontface_blocks_seen"],
                 c["fontface_display_declared"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d: %s" % (f["law"], f["line"], f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d: %s" % (a["law"], a["line"],
                                                 a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
