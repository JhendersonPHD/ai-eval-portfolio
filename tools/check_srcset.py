#!/usr/bin/env python3
"""W355 (ft5, 2026-12-23) — responsive srcset breakpoint audit CLI (HTML->MD).

Checks synthetic hero images for ascending srcset width descriptors and
valid sizes declarations.

Laws (schema ``l3-portfolio/srcset-audit/v1``; verified against live
sources 2026-12-23 via ops/research/search_hub.py --mode web):

  S1 srcset_widths_not_ascending  the NNw width descriptors of one srcset
                                  must be STRICTLY ascending — the browser
                                  walks the candidate list and picks the
                                  first candidate whose width covers the
                                  computed layout size, so a descending or
                                  duplicated width list breaks the choice
                                  (cloudfour.com/thinks/responsive-images-
                                  101-part-4-srcset-width-descriptors/)
  S2 sizes_invalid                sizes must parse as the source-size-list
                                  grammar: comma-separated items, each a
                                  parenthesized media feature query
                                  "(cond: value)" plus a length with a CSS
                                  unit, or a bare length (polytraffic.com/
                                  articles/responsive-images-srcset-sizes-
                                  guide); unitless numbers, colon-less
                                  conditions, and condition-without-length
                                  items all fire
  S3 srcset_without_sizes         <img srcset> with no sizes: the browser
                                  cannot compute the layout width and can
                                  only use the FIRST candidate, defeating
                                  the breakpoint list (kdwebhostingdesign.
                                  com/html5/tutorials/images/
                                  responsive-images.html)

Advisories (rc-neutral):

  A1 sizes_without_srcset         sizes declared but no srcset — a dead
                                  declaration (nothing to select from)

Counters: images_seen = every <img> start tag; srcset_images = the subset
carrying a srcset attribute. Density-only srcsets (1x/2x, no w
descriptors) are S1-silent by design — widths only order width
descriptors. Candidates are split on "," (URL-internal commas must be
percent-encoded, as in the HTML spec).

Exit codes: 0 = clean, 1 = findings, 2 = read error (read errors win).

Verification (W355):
  python3 tools/check_srcset.py tools/check_srcset_example.html \\
      --json --quiet; echo $?        # 1 — fixture has 3 findings
  python3 -m pytest test_check_srcset.py -q   # 16 passed
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/srcset-audit/v1"

LAW_KINDS = {
    "S1": "srcset_widths_not_ascending",
    "S2": "sizes_invalid",
    "S3": "srcset_without_sizes",
}
ADVISORY_KINDS = {"A1": "sizes_without_srcset"}

WIDTH_RE = re.compile(r"^(\d+(?:\.\d+)?)w$")
LENGTH_RE = re.compile(
    r"^\d+(?:\.\d+)?(?:vw|vh|vmin|vmax|em|rem|px|ch|ex|cm|mm|in|pt|pc|q)$")
COND_RE = re.compile(r"^\(.+\)$")


class _SrcsetParser(HTMLParser):
    """Collect <img> start tags with their srcset/sizes attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.images_total = 0
        self.imgs: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple]) -> None:
        if tag != "img":
            return
        m = dict(attrs)
        self.images_total += 1
        self.imgs.append({"line": self.getpos()[0],
                          "srcset": m.get("srcset"),
                          "sizes": m.get("sizes")})

    def handle_startendtag(self, tag: str, attrs: list[tuple]) -> None:
        self.handle_starttag(tag, attrs)


def _srcset_widths(srcset: str) -> list[int]:
    widths: list[int] = []
    for cand in srcset.split(","):
        toks = cand.split()
        if not toks:
            continue
        m = WIDTH_RE.match(toks[-1])
        if m:
            widths.append(int(float(m.group(1))))
    return widths


def _sizes_error(sizes: str) -> str | None:
    items = [it.strip() for it in sizes.split(",") if it.strip()]
    if not items:
        return "sizes attribute is empty"
    for it in items:
        toks = it.split()
        if len(toks) == 1:
            if not LENGTH_RE.match(toks[0]):
                return "length '%s' has no valid CSS unit" % toks[0]
        else:
            cond = " ".join(toks[:-1])
            if not COND_RE.match(cond) or ":" not in cond:
                return ("media condition '%s' is not a parenthesized "
                        "(feature: value) query" % cond)
            if not LENGTH_RE.match(toks[-1]):
                return "length '%s' has no valid CSS unit" % toks[-1]
    return None


def audit_text(name: str, text: str) -> dict:
    p = _SrcsetParser()
    p.feed(text)
    p.close()
    findings: list[dict] = []
    advisories: list[dict] = []
    by_law = {law: 0 for law in LAW_KINDS}
    adv_by_law = {law: 0 for law in ADVISORY_KINDS}
    srcset_images = 0

    def fire(law: str, line: int, detail: str) -> None:
        findings.append({"file": name, "line": line, "law": law,
                         "kind": LAW_KINDS[law], "detail": detail})
        by_law[law] += 1

    for img in p.imgs:
        srcset = img["srcset"]
        sizes = img["sizes"]
        if srcset is None:
            if sizes is not None and sizes.strip():
                advisories.append({
                    "file": name, "line": img["line"], "law": "A1",
                    "kind": ADVISORY_KINDS["A1"],
                    "detail": 'sizes="%s" declared with no srcset — dead '
                              "declaration" % sizes})
                adv_by_law["A1"] += 1
            continue
        srcset_images += 1
        widths = _srcset_widths(srcset)
        if any(widths[i] >= widths[i + 1]
               for i in range(len(widths) - 1)):
            fire("S1", img["line"],
                 "srcset widths %s not strictly ascending" % widths)
        if sizes is None or not sizes.strip():
            fire("S3", img["line"],
                 "srcset with %d candidate(s) and no sizes — browser can "
                 "only use the first candidate" % len(srcset.split(",")))
        else:
            err = _sizes_error(sizes)
            if err is not None:
                fire("S2", img["line"], "sizes: %s" % err)

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    advisories.sort(key=lambda a: (a["file"], a["line"], a["law"]))
    return {
        "schema": SCHEMA,
        "file": name,
        "images_seen": p.images_total,
        "srcset_images": srcset_images,
        "by_law": by_law,
        "advisory_by_law": adv_by_law,
        "findings": findings,
        "advisories": advisories,
        "error": None,
    }


def _render_md(report: dict) -> str:
    fired = {k: v for k, v in report["by_law"].items() if v}
    lines = [
        "# Responsive srcset breakpoint audit (W355)",
        "",
        f"- schema: `{report['schema']}`",
        f"- file: `{report['file']}`",
        f"- images seen: {report['images_seen']} · srcset images: "
        f"{report['srcset_images']}",
        f"- **findings: {len(report['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in fired.items())})"
           if fired else ""),
        f"- A1 dead-sizes advisories (rc-neutral): "
        f"{sum(report['advisory_by_law'].values())}",
        "",
        "Laws: strictly ascending srcset width descriptors (S1; cloudfour."
        "com/thinks/responsive-images-101-part-4-srcset-width-descriptors/) "
        "· sizes source-size-list grammar with parenthesized media queries "
        "and unit lengths (S2; polytraffic.com/articles/responsive-images-"
        "srcset-sizes-guide) · srcset requires sizes or only the first "
        "candidate can load (S3; kdwebhostingdesign.com/html5/tutorials/"
        "images/responsive-images.html).",
        "",
        "## Findings",
        "",
    ]
    if report["findings"]:
        lines += ["| line | law | kind | detail |", "|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['line']} | {f['law']} | `{f['kind']}` "
                         f"| {f['detail']} |")
    else:
        lines.append("_No findings._")
    if report["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in report["advisories"]:
            lines.append(f"- [{a['law']}] line {a['line']}: {a['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("html",
                    help="path to the synthetic hero-image HTML file")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/srcset-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    hpath = Path(args.html)
    if not hpath.is_file():
        print(f"srcset-audit: file not found: {hpath}", file=sys.stderr)
        return 2
    try:
        text = hpath.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"srcset-audit: bad read: {exc}", file=sys.stderr)
        return 2

    report = audit_text(str(hpath), text)

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "srcset-audit.md").write_text(
            _render_md(report), encoding="utf-8")
        (out / "srcset-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"images={report['images_seen']} "
              f"srcset_images={report['srcset_images']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] line {f['line']} {f['kind']}: {f['detail']}")

    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
