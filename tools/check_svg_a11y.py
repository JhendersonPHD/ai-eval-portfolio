#!/usr/bin/env python3
"""W352 (ft5, 2026-12-23) — inline-SVG title & role accessibility checker.

Flags non-decorative inline <svg> elements that are missing ``role="img"``,
an accessible name (``<title>``, ``aria-label``, or resolvable
``aria-labelledby``), carry an empty ``<title>``, or point
``aria-labelledby`` at ids that do not exist in the document.
Decorative SVGs (``aria-hidden="true"``) are exempt from every law.

Laws (schema ``l3-portfolio/svg-a11y/v1``; verified against live sources
2026-12-23 via ops/research/search_hub.py --mode web and --mode ai):

  S1 svg_missing_role_img         non-decorative <svg> without role="img"
                                  (rocketvalidator.com/accessibility-validation/
                                  accesslint/0.21/text-alternatives/svg-img-alt:
                                  role must be img/graphics-document/
                                  graphics-symbol; this tool pins the plain
                                  ``role="img"`` form the site uses)
  S2 svg_missing_accessible_name  no aria-label, no resolvable
                                  aria-labelledby, no non-empty <title>
                                  (getwcag.com/en/accessibility-guide/
                                  svg-img-alt — WCAG 1.1.1)
  S3 svg_title_empty              <title> present but whitespace-only
  S4 svg_labelledby_dangling      aria-labelledby references an id that is
                                  not present anywhere in the document
                                  (html5accessibility.com/stuff/aria-2.html)

Advisories (rc-neutral):

  A1 svg_double_name              both an ARIA name (aria-label or
                                  resolvable aria-labelledby) AND a
                                  non-empty <title> — keep exactly one
                                  accessible-name source to avoid duplicate
                                  announcements

Decorative rule: ``aria-hidden="true"`` exempts the SVG from S1–S4 and A1;
the element is still counted in ``svgs_total`` and ``decorative_total``.
An ``aria-labelledby`` counts as resolved only when EVERY referenced id
exists in the document; otherwise S4 fires and the name is treated as
absent (S2 may also fire). The document ``<head><title>`` never names an
SVG — only a ``<title>`` inside the ``<svg>`` subtree counts.

Exit codes: 0 = clean, 1 = findings, 2 = read error (read errors win).

Verification (W352):
  python3 tools/check_svg_a11y.py tools/check_svg_a11y_example.html \\
      --json --quiet; echo $?        # 1 — fixture has 6 findings
  python3 -m pytest test_check_svg_a11y.py -q   # 18 passed
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/svg-a11y/v1"

LAW_KINDS = {
    "S1": "svg_missing_role_img",
    "S2": "svg_missing_accessible_name",
    "S3": "svg_title_empty",
    "S4": "svg_labelledby_dangling",
}
ADVISORY_KINDS = {"A1": "svg_double_name"}


class _SvgParser(HTMLParser):
    """Collect inline SVGs and their naming attributes, plus document ids."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.svgs: list[dict] = []
        self.doc_ids: set[str] = set()
        self._stack: list[dict] = []
        self._title_target: dict | None = None
        self._title_parts: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple]) -> None:
        m = dict(attrs)
        ident = m.get("id")
        if ident:
            self.doc_ids.add(ident)
        if tag == "svg":
            rec = {
                "line": self.getpos()[0],
                "role": m.get("role"),
                "aria_label": m.get("aria-label"),
                "aria_labelledby": m.get("aria-labelledby"),
                "title": None,
                "decorative": (m.get("aria-hidden") or "").strip() == "true",
            }
            self.svgs.append(rec)
            self._stack.append(rec)
        elif tag == "title" and self._stack and self._title_target is None:
            self._title_target = self._stack[-1]
            self._title_parts = []

    def handle_startendtag(self, tag: str, attrs: list[tuple]) -> None:
        self.handle_starttag(tag, attrs)
        if tag in ("svg", "title"):
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._title_parts is not None:
            self._title_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._title_parts is not None:
            self._title_target["title"] = "".join(self._title_parts)
            self._title_target = None
            self._title_parts = None
        elif tag == "svg" and self._stack:
            self._stack.pop()

    def close(self) -> None:
        super().close()
        if self._title_parts is not None and self._title_target is not None:
            self._title_target["title"] = "".join(self._title_parts)
        self._title_target = None
        self._title_parts = None


def _zero_counts() -> dict:
    counts = {"svgs_total": 0, "decorative_total": 0}
    for law in LAW_KINDS:
        counts[law] = 0
    counts["A1"] = 0
    return counts


def audit_text(name: str, text: str) -> dict:
    p = _SvgParser()
    p.feed(text)
    p.close()
    findings: list[dict] = []
    advisories: list[dict] = []
    svg_records: list[dict] = []
    counts = _zero_counts()

    def fire(law: str, line: int, detail: str) -> None:
        findings.append({
            "file": name, "line": line, "law": law,
            "kind": LAW_KINDS[law], "detail": detail,
        })
        counts[law] += 1

    for rec in p.svgs:
        counts["svgs_total"] += 1
        line = rec["line"]
        svg_records.append({
            "line": line,
            "role": rec["role"],
            "aria_label": rec["aria_label"],
            "aria_labelledby": rec["aria_labelledby"],
            "title": rec["title"],
            "decorative": rec["decorative"],
        })
        if rec["decorative"]:
            counts["decorative_total"] += 1
            continue

        if rec["role"] != "img":
            fire("S1", line, 'inline SVG without role="img"')

        missing: list[str] = []
        if rec["aria_labelledby"]:
            ids = rec["aria_labelledby"].split()
            missing = [i for i in ids if i not in p.doc_ids]
            if missing:
                fire("S4", line,
                     "aria-labelledby references missing id(s): %s"
                     % ", ".join(missing))

        aria_named = bool(rec["aria_label"] and rec["aria_label"].strip()) or (
            bool(rec["aria_labelledby"]) and not missing)
        title_ok = bool(rec["title"] and rec["title"].strip())
        if rec["title"] is not None and not title_ok:
            fire("S3", line, "<title> is present but empty")
        if not (aria_named or title_ok):
            fire("S2", line,
                 "no accessible name (aria-label, resolvable "
                 "aria-labelledby, or non-empty <title>)")
        if aria_named and title_ok:
            advisories.append({
                "file": name, "line": line, "law": "A1",
                "kind": ADVISORY_KINDS["A1"],
                "detail": "ARIA name and <title> both present — keep one "
                          "accessible-name source",
            })
            counts["A1"] += 1

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    advisories.sort(key=lambda a: (a["file"], a["line"], a["law"]))
    return {
        "file": name,
        "counts": counts,
        "svgs": svg_records,
        "findings": findings,
        "advisories": advisories,
        "read_error": None,
    }


def audit_paths(paths: list[str]) -> dict:
    by_law = {law: 0 for law in LAW_KINDS}
    advisories = {law: 0 for law in ADVISORY_KINDS}
    svgs_total = 0
    decorative_total = 0
    files: list[dict] = []
    read_errors: list[dict] = []
    all_findings: list[dict] = []
    all_advisories: list[dict] = []

    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            read_errors.append({"file": path, "error": str(exc)})
            continue
        fr = audit_text(path, text)
        files.append(fr)
        svgs_total += fr["counts"]["svgs_total"]
        decorative_total += fr["counts"]["decorative_total"]
        for law in LAW_KINDS:
            by_law[law] += fr["counts"][law]
        advisories["A1"] += fr["counts"]["A1"]
        all_findings.extend(fr["findings"])
        all_advisories.extend(fr["advisories"])

    all_findings.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    all_advisories.sort(key=lambda a: (a["file"], a["line"], a["law"]))

    return {
        "schema": SCHEMA,
        "files_scanned": len(files),
        "svgs_total": svgs_total,
        "decorative_total": decorative_total,
        "by_law": by_law,
        "advisories": advisories,
        "read_errors": read_errors,
        "findings": all_findings,
        "advisory_list": all_advisories,
        "files": files,
    }

def render_md(res: dict) -> str:
    lines = ["# svg-a11y audit", ""]
    lines.append("- schema: %s" % res["schema"])
    lines.append("- files_scanned: %d" % res["files_scanned"])
    lines.append("- svgs_total: %d" % res["svgs_total"])
    lines.append("- decorative_total: %d" % res["decorative_total"])
    for law in sorted(LAW_KINDS):
        lines.append("- %s %s: %d" % (law, LAW_KINDS[law], res["by_law"][law]))
    for law in sorted(ADVISORY_KINDS):
        lines.append("- %s %s (advisory): %d"
                     % (law, ADVISORY_KINDS[law], res["advisories"][law]))
    lines.append("")
    for fr in res["files"]:
        lines.append("## %s" % fr["file"])
        lines.append("")
        c = fr["counts"]
        lines.append("- svgs: %d (decorative %d) | findings: %d | "
                     "advisories: %d"
                     % (c["svgs_total"], c["decorative_total"],
                        len(fr["findings"]), len(fr["advisories"])))
        if fr["svgs"]:
            lines.append("")
            lines.append("### SVGs")
            lines.append("")
            for s in fr["svgs"]:
                bits = ["line %d" % s["line"], "role=%s" % s["role"],
                        "aria-label=%s" % s["aria_label"],
                        "aria-labelledby=%s" % s["aria_labelledby"],
                        "title=%s" % s["title"]]
                if s["decorative"]:
                    bits.append("decorative")
                lines.append("- %s" % " ".join(bits))
        if fr["findings"]:
            lines.append("")
            lines.append("### Findings")
            lines.append("")
            for f in fr["findings"]:
                lines.append("- %s %s @ line %d: %s"
                             % (f["law"], f["kind"], f["line"], f["detail"]))
        if fr["advisories"]:
            lines.append("")
            lines.append("### Advisories")
            lines.append("")
            for a in fr["advisories"]:
                lines.append("- %s %s @ line %d: %s"
                             % (a["law"], a["kind"], a["line"], a["detail"]))
        lines.append("")
    if res["read_errors"]:
        lines.append("## Read errors")
        lines.append("")
        for re_ in res["read_errors"]:
            lines.append("- %s: %s" % (re_["file"], re_["error"]))
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON report instead of Markdown")
    ap.add_argument("--md", action="store_true", help="emit Markdown")
    ap.add_argument("--quiet", action="store_true", help="no output")
    args = ap.parse_args(argv)

    res = audit_paths(args.paths)
    if not args.quiet:
        if args.json:
            print(json.dumps(res, indent=2, sort_keys=True))
        else:
            print(render_md(res), end="")
    if res["read_errors"]:
        return 2
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
