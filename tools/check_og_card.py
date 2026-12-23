#!/usr/bin/env python3
"""FT5 W365 — portfolio open-graph preview card validator CLI (HTML -> MD).

Validates og:title, og:description, og:image dimensions, and canonical
URLs/lengths in synthetic HTML heads, for portfolio social preview cards.

Laws (schema l3-portfolio/og-card/v1):
  T1 og_title_missing        no og:title meta (major, rc 1)
  T2 og_title_oversized      og:title longer than 60 chars (major, rc 1)
  D1 og_description_missing  no og:description meta (major, rc 1)
  D2 og_description_oversized og:description > 160 chars (major, rc 1)
  I1 og_image_missing        no og:image meta (major, rc 1)
  I2 og_image_dims_missing   og:image without og:image:width AND
                             og:image:height (major, rc 1)
  I3 og_image_dims_invalid   a declared width/height is not a positive
                             integer (major, rc 1)
  I4 og_image_ratio_off      width/height ratio outside the 1.5-2.2
                             band (1200x630 = 1.905 recommended)
                             (major, rc 1)
  N1 og_canonical_missing    no link rel=canonical (major, rc 1)
  N2 og_canonical_not_https  canonical href does not start https://
                             (major, rc 1)
  N3 og_canonical_oversized  canonical href > 2000 chars (major, rc 1)
  A1 og_card_thin            advisory (rc-neutral): title AND
                             description present but <= 20 / <= 40 chars
                             — the card undersells the page.

Number/classification law:
  - first-wins: repeated og:* / canonical metas keep the FIRST value.
  - missing-property findings (T1/D1/I1/N1) anchor at the <head> line.
  - I2/I3/I4 are mutually exclusive branches once og:image exists.
  - N2 and N3 are orthogonal (an http canonical > 2000 chars gets both).
  - the stat snippet for N3 is the href truncated to 60 chars + ellipsis;
    T2/D2/I2/I3/I4/N2 stats carry the full value.

Citations (live, 2026-12-23):
  - uiarchives.com/blog/og-image-size-guide — 1200x630 OG image for
    every platform (ratio 1.905).
  - rave-tools.com/tools/og-resizer/og-image-size +
    twittershots.com/blog/open-graph-og-image-size — same 1200x630
    dimension guidance.
  - opengraph.to/articles/missing-image-dimensions — why to specify
    og:image:width / og:image:height (CLS + crawler rendering).
  - miniwebtool.com/meta-tag-generator + utilhive.com/meta-tag-generator
    + shrimangalambuilders.com/quasartool/blog/
    best-meta-title-and-description-length-checkers.html — the 60-char
    title / 160-char description convention enforced by meta-tag
    checkers.
  - docs.python.org/3/library/html.parser.html — HTMLParser CDATA
    handling for script/style and getpos() line reporting.

Exit codes: 0 clean, 1 findings, 2 usage/IO (fail-closed). NO CLOCK.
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

SCHEMA = "l3-portfolio/og-card/v1"

_MAX_TITLE_LEN = 60
_MAX_DESC_LEN = 160
_MAX_CANONICAL_LEN = 2000
_RATIO_LO = 1.5
_RATIO_HI = 2.2
_THIN_TITLE_MAX = 20
_THIN_DESC_MAX = 40

_POS_INT_RE = re.compile(r"^\d+$")


class _OgCollector(HTMLParser):
    """Collect head_line, first-wins og:* metas, and the canonical link."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.head_line = 0
        self.og = {}
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "head":
            if not self.head_line:
                self.head_line = self.getpos()[0]
        elif tag == "meta":
            prop = d.get("property") or ""
            if prop.startswith("og:") and prop not in self.og:
                self.og[prop] = (self.getpos()[0], d.get("content") or "")
        elif tag == "link":
            rel = (d.get("rel") or "").lower()
            if rel == "canonical" and self.canonical is None:
                self.canonical = (self.getpos()[0], d.get("href") or "")


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in sorted(items, key=lambda d: (d["law"], d["line"],
                                           d["stat"], d["detail"])):
        key = (it["law"], it["line"], it["stat"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def check(text: str) -> dict:
    parser = _OgCollector()
    parser.feed(text)
    parser.close()

    head_line = parser.head_line
    title = parser.og.get("og:title")
    desc = parser.og.get("og:description")
    image = parser.og.get("og:image")
    width = parser.og.get("og:image:width")
    height = parser.og.get("og:image:height")
    canonical = parser.canonical

    title_val = title[1] if title else ""
    desc_val = desc[1] if desc else ""
    image_val = image[1] if image else ""
    canon_val = canonical[1] if canonical else ""

    census = {
        "og_title_present": 1 if title else 0,
        "og_title_len": len(title_val),
        "og_description_present": 1 if desc else 0,
        "og_description_len": len(desc_val),
        "og_image_present": 1 if image else 0,
        "og_image_dims_present": 1 if (width and height) else 0,
        "canonical_present": 1 if canonical else 0,
        "canonical_len": len(canon_val),
    }

    findings = []
    advisories = []

    if title is None:
        findings.append({
            "law": "og_title_missing", "line": head_line, "stat": "",
            "detail": "no og:title meta",
        })
    elif len(title_val) > _MAX_TITLE_LEN:
        findings.append({
            "law": "og_title_oversized", "line": title[0], "stat": title_val,
            "detail": "og:title is %d chars (> %d) — trim to the "
                      "essentials" % (len(title_val), _MAX_TITLE_LEN),
        })

    if desc is None:
        findings.append({
            "law": "og_description_missing", "line": head_line, "stat": "",
            "detail": "no og:description meta",
        })
    elif len(desc_val) > _MAX_DESC_LEN:
        findings.append({
            "law": "og_description_oversized", "line": desc[0],
            "stat": desc_val,
            "detail": "og:description is %d chars (> %d) — trim to the "
                      "essentials" % (len(desc_val), _MAX_DESC_LEN),
        })

    if image is None:
        findings.append({
            "law": "og_image_missing", "line": head_line, "stat": "",
            "detail": "no og:image meta",
        })
    elif width is None or height is None:
        findings.append({
            "law": "og_image_dims_missing", "line": image[0],
            "stat": image_val,
            "detail": "og:image has no width/height — specify both "
                      "(CLS + crawler rendering)",
        })
    elif not (_POS_INT_RE.match((width[1] or "").strip())
              and int(width[1]) > 0
              and _POS_INT_RE.match((height[1] or "").strip())
              and int(height[1]) > 0):
        bad = None
        for name, entry in (("width", width), ("height", height)):
            raw = (entry[1] or "").strip()
            if not (_POS_INT_RE.match(raw) and int(raw) > 0):
                bad = (name, entry)
                break
        findings.append({
            "law": "og_image_dims_invalid", "line": image[0],
            "stat": image_val,
            "detail": "og:image:%s=%r is not a positive integer"
                      % (bad[0], bad[1][1]),
        })
    else:
        ratio = int(width[1]) / int(height[1])
        if not (_RATIO_LO <= ratio <= _RATIO_HI):
            findings.append({
                "law": "og_image_ratio_off", "line": image[0],
                "stat": image_val,
                "detail": "og:image ratio %.2f outside %.1f-%.1f band "
                          "(1200x630 recommended)"
                          % (ratio, _RATIO_LO, _RATIO_HI),
            })

    if canonical is None:
        findings.append({
            "law": "og_canonical_missing", "line": head_line, "stat": "",
            "detail": "no link rel=canonical",
        })
    else:
        if not canon_val.startswith("https://"):
            findings.append({
                "law": "og_canonical_not_https", "line": canonical[0],
                "stat": canon_val,
                "detail": "canonical URL is not https",
            })
        if len(canon_val) > _MAX_CANONICAL_LEN:
            stat = canon_val
            if len(stat) > 60:
                stat = stat[:60] + "\u2026"
            findings.append({
                "law": "og_canonical_oversized", "line": canonical[0],
                "stat": stat,
                "detail": "canonical URL is %d chars (> %d)"
                          % (len(canon_val), _MAX_CANONICAL_LEN),
            })

    if (title is not None and desc is not None
            and len(title_val) <= _THIN_TITLE_MAX
            and len(desc_val) <= _THIN_DESC_MAX):
        advisories.append({
            "law": "og_card_thin", "line": title[0], "stat": "",
            "detail": "card is thin — %d-char title and %d-char "
                      "description undersell the preview"
                      % (len(title_val), len(desc_val)),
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
        "census": census,
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# OG preview card audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: og_title_present=%d, og_title_len=%d, "
        "og_description_present=%d, og_description_len=%d, "
        "og_image_present=%d, og_image_dims_present=%d, "
        "canonical_present=%d, canonical_len=%d"
        % (c["og_title_present"], c["og_title_len"],
           c["og_description_present"], c["og_description_len"],
           c["og_image_present"], c["og_image_dims_present"],
           c["canonical_present"], c["canonical_len"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        out.extend("- %s @ L%d%s: %s"
                   % (f["law"], f["line"],
                      (" stat %s" % f["stat"]) if f["stat"] else "",
                      f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.extend(["", "## Advisories (rc-neutral)", ""])
    if result["advisories"]:
        out.extend("- %s @ L%d%s: %s"
                   % (a["law"], a["line"],
                      (" stat %s" % a["stat"]) if a["stat"] else "",
                      a["detail"])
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
        prog="check_og_card.py",
        description="Validate og:title, og:description, og:image "
                    "dimensions, and canonical URLs in HTML heads "
                    "(HTML -> MD).")
    ap.add_argument("html_file", help="HTML page to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/og-card-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        text = Path(args.html_file).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_og_card: %s" % exc, file=sys.stderr)
        return 2

    result = check(text)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "og-card-audit.md").write_text(
            render_md(result, args.html_file), encoding="utf-8")
        (REPORTS_DIR / "og-card-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("og_title=%d (%d chars) og_description=%d (%d chars) "
              "og_image=%d dims=%d canonical=%d (%d chars) "
              "findings=%d advisories=%d"
              % (c["og_title_present"], c["og_title_len"],
                 c["og_description_present"], c["og_description_len"],
                 c["og_image_present"], c["og_image_dims_present"],
                 c["canonical_present"], c["canonical_len"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d%s: %s"
                  % (f["law"], f["line"],
                     (" stat %s" % f["stat"]) if f["stat"] else "",
                     f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d%s: %s"
                  % (a["law"], a["line"],
                     (" stat %s" % a["stat"]) if a["stat"] else "",
                     a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())