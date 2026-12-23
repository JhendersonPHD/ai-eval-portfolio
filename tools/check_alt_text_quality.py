#!/usr/bin/env python3
"""FT5 W364 — portfolio image alt-text quality linter CLI (HTML -> MD).

Flags missing, generic, or overly verbose alt attributes on <img>
elements in synthetic HTML pages, for portfolio case-study markup.

Laws (schema l3-portfolio/alt-text-quality/v1):
  M1 alt_missing           <img> carries no alt attribute (major, rc 1)
  M2 alt_whitespace_only   alt present but whitespace-only (major, rc 1)
  G1 alt_generic           normalized alt is a generic word ("photo",
                           "image.", "icon") (major, rc 1)
  G2 alt_filename          alt ends with an image extension
                           (hero-banner.png) (major, rc 1)
  V1 alt_oversized         alt longer than 125 chars (major, rc 1)
  R1 alt_redundant_prefix  alt starts with "image of"/"photo of"/... —
                           screen readers already announce the element
                           (major, rc 1)
  A1 alt_no_descriptive    advisory (rc-neutral): the page has <img>
                           elements but zero descriptive alts.

Number/classification law:
  - alt absent (or bare <img alt>) -> M1.
  - alt == "" -> decorative marker: census only, never a finding.
  - alt collapses (whitespace-fold) to "" -> M2.
  - otherwise the alt is DESCRIPTIVE (census) and each violation law
    is checked orthogonally; one <img> may carry several findings.
  - G1 normalization: whitespace-collapse, lowercase, strip surrounding
    punctuation/space, then exact-match against the generic set.
  - V1 threshold: len(collapsed) > 125 (the common platform ceiling).
  - the stat snippet is the whitespace-collapsed alt, truncated to 40
    chars + ellipsis when longer; empty for M1/M2.
  - parsing: html.parser.HTMLParser; script/style content is CDATA, so
    markup inside <script> never counts (no false <img> hits).

Citations (live, 2026-12-23):
  - w3.org/WAI/tutorials/images/tips/ — describe each image's purpose;
    decorative images get an empty alt; keep alt concise.
  - webaim.org/techniques/alt-text/ + webaim.org discussion threads —
    avoid generic "photo/image" alts and the redundant "image of"
    prefix (assistive tech already announces the element type).
  - forum.ghost.org/t/feature-image-alt-text-cannot-be-longer-than-
    125-characters-why/30853 — 125 chars is the common platform ceiling
    for alt text.
  - pressbooks.ulib.csuohio.edu/accessibilitytoolkit/chapter/
    decorative-images/ — alt="" marks an image decorative.
  - ets.osu.edu/digital-accessibility/alternative-alt-text-guide —
    alt-text quality guidance for site authors.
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

SCHEMA = "l3-portfolio/alt-text-quality/v1"

GENERIC_ALTS = {
    "image", "img", "photo", "photos", "picture", "pictures",
    "graphic", "graphics", "icon", "icons", "screenshot",
    "screenshots", "figure", "asset", "assets", "placeholder",
    "spacer", "blank", "unnamed", "untitled", "alt",
}

_EXT_RE = re.compile(r"\.(png|jpe?g|gif|webp|svg|avif|bmp)$", re.IGNORECASE)
_PREFIX_RE = re.compile(
    r"^(image|picture|photo|graphic|graphics|illustration|screenshot"
    r"|drawing)\s+of\b",
    re.IGNORECASE,
)

_MAX_ALT_LEN = 125
_SNIPPET_MAX = 40


class _ImgCollector(HTMLParser):
    """Collect (lineno, attrs) for every <img> start tag."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.imgs = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.imgs.append((self.getpos()[0], dict(attrs)))


def _snippet(raw):
    collapsed = " ".join(raw.split())
    if len(collapsed) > _SNIPPET_MAX:
        return collapsed[:_SNIPPET_MAX] + "\u2026"
    return collapsed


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
    parser = _ImgCollector()
    parser.feed(text)
    parser.close()
    imgs = parser.imgs

    census = {
        "alt_elements": len(imgs),
        "alt_descriptive": 0,
        "alt_decorative": 0,
        "alt_missing": 0,
        "alt_whitespace_only": 0,
        "alt_generic": 0,
        "alt_filename": 0,
        "alt_oversized": 0,
        "alt_redundant_prefix": 0,
    }

    findings = []
    advisories = []

    for (lineno, attrs) in imgs:
        if "alt" not in attrs:
            census["alt_missing"] += 1
            findings.append({
                "law": "alt_missing",
                "line": lineno,
                "stat": "",
                "detail": "no alt attribute on the <img> element",
            })
            continue
        raw = attrs["alt"]
        if raw is None or raw == "":
            census["alt_decorative"] += 1
            continue
        collapsed = " ".join(raw.split())
        if collapsed == "":
            census["alt_whitespace_only"] += 1
            findings.append({
                "law": "alt_whitespace_only",
                "line": lineno,
                "stat": "",
                "detail": "alt attribute is whitespace-only; use "
                          'alt="" for decorative or real text',
            })
            continue

        census["alt_descriptive"] += 1
        stat = _snippet(raw)

        norm = collapsed.lower().strip(" .,!?:;-")
        if norm in GENERIC_ALTS:
            census["alt_generic"] += 1
            findings.append({
                "law": "alt_generic",
                "line": lineno,
                "stat": stat,
                "detail": "generic alt %r — describe the image, not "
                          "the element" % collapsed,
            })
        if _EXT_RE.search(collapsed):
            census["alt_filename"] += 1
            findings.append({
                "law": "alt_filename",
                "line": lineno,
                "stat": stat,
                "detail": "alt looks like a filename (%s)" % collapsed,
            })
        if len(collapsed) > _MAX_ALT_LEN:
            census["alt_oversized"] += 1
            findings.append({
                "law": "alt_oversized",
                "line": lineno,
                "stat": stat,
                "detail": "alt is %d chars (> %d) — trim to the "
                          "essentials" % (len(collapsed), _MAX_ALT_LEN),
            })
        if _PREFIX_RE.match(collapsed):
            census["alt_redundant_prefix"] += 1
            findings.append({
                "law": "alt_redundant_prefix",
                "line": lineno,
                "stat": stat,
                "detail": "redundant %r prefix — assistive tech already "
                          "announces the element"
                          % collapsed.split(" of ")[0],
            })

    if imgs and census["alt_descriptive"] == 0:
        advisories.append({
            "law": "alt_no_descriptive",
            "line": imgs[0][0],
            "stat": "",
            "detail": "every <img> on the page is decorative or missing "
                      "— no descriptive alt text",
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
        "# Alt-text quality audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: alt_elements=%d, alt_descriptive=%d, alt_decorative=%d,"
        " alt_missing=%d, alt_whitespace_only=%d, alt_generic=%d,"
        " alt_filename=%d, alt_oversized=%d, alt_redundant_prefix=%d"
        % (c["alt_elements"], c["alt_descriptive"], c["alt_decorative"],
           c["alt_missing"], c["alt_whitespace_only"], c["alt_generic"],
           c["alt_filename"], c["alt_oversized"],
           c["alt_redundant_prefix"]),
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
        prog="check_alt_text_quality.py",
        description="Flag missing, generic, or overly verbose alt "
                    "attributes in HTML pages (HTML -> MD).")
    ap.add_argument("html_file", help="HTML page to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/alt-text-quality-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        text = Path(args.html_file).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_alt_text_quality: %s" % exc, file=sys.stderr)
        return 2

    result = check(text)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "alt-text-quality-audit.md").write_text(
            render_md(result, args.html_file), encoding="utf-8")
        (REPORTS_DIR / "alt-text-quality-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("alt_elements=%d descriptive=%d decorative=%d missing=%d "
              "whitespace=%d generic=%d filename=%d oversized=%d "
              "prefix=%d findings=%d advisories=%d"
              % (c["alt_elements"], c["alt_descriptive"],
                 c["alt_decorative"], c["alt_missing"],
                 c["alt_whitespace_only"], c["alt_generic"],
                 c["alt_filename"], c["alt_oversized"],
                 c["alt_redundant_prefix"],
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