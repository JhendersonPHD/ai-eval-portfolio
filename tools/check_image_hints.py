#!/usr/bin/env python3
"""FT5 W360 — portfolio lazy-load & fetchpriority image auditor CLI (HTML -> MD).

Laws (schema l3-portfolio/image-hints/v1):
  I1 hero_lazy_loaded            — the hero (FIRST <img> in document order)
                                   declares loading="lazy"; the LCP image must
                                   load eagerly (Chrome modern-web-guidance:
                                   never lazy-load the LCP image).
  I2 fold_image_missing_decoding_async
                                 — a below-the-fold <img> (any img after the
                                   hero) has no decoding="async"; decode work
                                   can block the main thread while scrolling.
  I3 hero_fetchpriority_missing  — the hero has no fetchpriority="high";
                                   browsers default every image to Low
                                   priority, so the LCP image starts late.
Advisories (rc-neutral):
  A1 lazy_with_fetchpriority_high
                                 — an <img> declares both loading="lazy" and
                                   fetchpriority="high"; contradictory signal —
                                   keep fetchpriority="high" on at most 1-2
                                   critical (hero) images.
Census: images_seen / fold_images / decoding_async_declared /
        fetchpriority_high_declared.
Exit codes: 0 clean (advisories allowed), 1 findings, 2 unreadable source.
Flags: --json (full result on stdout), --md (write
        reports/image-hints-audit.{md,json}), --quiet (suppress summary).
NO CLOCK — no timestamps in the output.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/image-hints/v1"


class _ImgParser(HTMLParser):
    """Collect <img> start tags (attrs + source line) in document order."""

    def __init__(self) -> None:
        super().__init__()
        self.imgs = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.imgs.append((self.getpos()[0], dict(attrs)))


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
    parser = _ImgParser()
    parser.feed(html)
    parser.close()

    findings = []
    advisories = []
    images_seen = 0
    fold_images = 0
    decoding_async_declared = 0
    fetchpriority_high_declared = 0

    for idx, (line, attrs) in enumerate(parser.imgs):
        images_seen += 1
        is_hero = idx == 0
        if not is_hero:
            fold_images += 1
        src = attrs.get("src") or "?"
        loading = (attrs.get("loading") or "").lower()
        decoding = (attrs.get("decoding") or "").lower()
        fetchpriority = (attrs.get("fetchpriority") or "").lower()
        has_lazy = loading == "lazy"
        has_async = "decoding" in attrs and decoding == "async"
        has_high = "fetchpriority" in attrs and fetchpriority == "high"

        if is_hero:
            if has_lazy:
                findings.append({
                    "law": "hero_lazy_loaded",
                    "line": line,
                    "detail": (
                        '<img src="%s"> is the hero (first <img> in document '
                        'order) but declares loading="lazy"; never lazy-load '
                        "the LCP image" % src
                    ),
                })
            if not has_high:
                findings.append({
                    "law": "hero_fetchpriority_missing",
                    "line": line,
                    "detail": (
                        '<img src="%s"> is the hero (first <img> in document '
                        'order) but has no fetchpriority="high"; browsers '
                        "default every image to Low priority, so the LCP "
                        "image starts late" % src
                    ),
                })
        else:
            if not has_async:
                findings.append({
                    "law": "fold_image_missing_decoding_async",
                    "line": line,
                    "detail": (
                        '<img src="%s"> is below the fold and has no '
                        'decoding="async"; decode work can block the main '
                        "thread while scrolling" % src
                    ),
                })

        if has_async:
            decoding_async_declared += 1
        if has_high:
            fetchpriority_high_declared += 1
        if has_lazy and has_high:
            advisories.append({
                "law": "lazy_with_fetchpriority_high",
                "line": line,
                "detail": (
                    '<img src="%s"> declares both loading="lazy" and '
                    'fetchpriority="high"; contradictory signal - keep '
                    'fetchpriority="high" on at most 1-2 critical (hero) '
                    "images" % src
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
            "images_seen": images_seen,
            "fold_images": fold_images,
            "decoding_async_declared": decoding_async_declared,
            "fetchpriority_high_declared": fetchpriority_high_declared,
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
        "# Image hints audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: images_seen=%d, fold_images=%d, "
        "decoding_async_declared=%d, fetchpriority_high_declared=%d"
        % (c["images_seen"], c["fold_images"],
           c["decoding_async_declared"], c["fetchpriority_high_declared"]),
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
        prog="check_image_hints.py",
        description="Audit hero lazy-loading, below-the-fold decoding=async "
                    "and fetchpriority=high hints (HTML -> MD).")
    ap.add_argument("html", help="HTML document to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/image-hints-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        html = Path(args.html).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_image_hints: %s" % exc, file=sys.stderr)
        return 2

    result = check(html)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "image-hints-audit.md").write_text(
            render_md(result, args.html), encoding="utf-8")
        (REPORTS_DIR / "image-hints-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("images=%d fold=%d decoding_async=%d fetchpriority_high=%d"
              " findings=%d advisories=%d"
              % (c["images_seen"], c["fold_images"],
                 c["decoding_async_declared"],
                 c["fetchpriority_high_declared"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d: %s" % (f["law"], f["line"], f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d: %s" % (a["law"], a["line"],
                                                 a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
