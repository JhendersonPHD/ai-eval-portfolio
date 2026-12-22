#!/usr/bin/env python3
"""check_heading_skip_links.py — W171 heading-hierarchy & skip-link a11y auditor.

Pure-stdlib CLI (html.parser/argparse/json/re/pathlib; read-only, offline,
deterministic). Scans ``site/*.html`` and answers three questions per page:
is there exactly one ``<h1>``, does the heading outline never jump a level,
and does the skip-to-content link actually WORK (present, first focusable
anchor, not hidden, and its fragment resolves to the page's main landmark)?

Scope split (no duplicated ownership):
  * scripts/check_a11y_headings.py (W177) owns heading order + ``<main>``/
    ``<nav>`` landmark COUNTS.
  * this CLI re-derives the two outline laws it needs (single h1, no skipped
    level) so its report is self-contained, and owns the skip-link axis that
    W177 does not judge at all: presence, ordering, visibility and target
    resolution.

Laws (findings; exit 0 clean / 2 findings / 1 bad --root):
  H1 h1_missing            — zero <h1>.
  H2 h1_multiple           — more than one <h1>.
  H3 heading_level_skipped — in document order a heading is >= 2 levels
                             deeper than its predecessor (h1 -> h3). Rises
                             and same-level steps are legal; a page with no
                             <h1> defers to H1 (no double flag).
  S1 skip_link_missing     — no skip-to-content anchor.
  S2 skip_link_not_first   — a skip link exists but is not the first <a> in
                             document order, so keyboard users tab past it.
  S3 skip_link_hidden      — the skip link carries ``hidden``, ``aria-hidden``,
                             ``style="display:none"`` or ``visibility:hidden``
                             (a permanently invisible skip link does not work).
  S4 skip_target_missing   — the href fragment has no matching ``id``.
  S5 skip_target_not_main  — the fragment resolves to an element that is not
                             ``<main>`` / ``role="main"``.

Skip-link claim contract: an ``<a href="#...">`` is a skip link when its
``class`` contains ``skip-link`` OR its text matches ``/skip\\s*(to)?/i``
(``Skip to content``, ``Skip to main content``, ``Skip navigation``).
Content inside ``<script>``/``<style>``/comments never counts (html.parser
CDATA handling).

Schema: l3-portfolio/heading-skip-links/v1
CLI:    --root DIR (default: repo root of this file's parents[1])
        --md PATH    write the MD report
        --json PATH  write the JSON audit
        --quiet      suppress stdout summary
Importable: audit_html, audit_page, audit, render_md, main.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/heading-skip-links/v1"
LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
SKIP_TEXT_RE = re.compile(r"skip\s*(?:to)?\b", re.I)
HIDDEN_STYLE_RE = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)

LAWS = (
    "H1 h1_missing",
    "H2 h1_multiple",
    "H3 heading_level_skipped",
    "S1 skip_link_missing",
    "S2 skip_link_not_first",
    "S3 skip_link_hidden",
    "S4 skip_target_missing",
    "S5 skip_target_not_main",
)


class _Parser(HTMLParser):
    """Headings in document order, anchor order, id->tag map, landmark tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[int, int]] = []
        self.anchors: list[dict] = []
        self.ids: dict[str, dict] = {}
        self._open_anchor: dict | None = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        a = {k.lower(): (v or "") for k, v in attrs}
        line, _ = self.getpos()
        if tag in LEVELS:
            self.headings.append((LEVELS[tag], line))
        if "id" in a and a["id"] and a["id"] not in self.ids:
            self.ids[a["id"]] = {"tag": tag, "role": a.get("role", "").lower(),
                                 "line": line}
        if tag == "a":
            self._open_anchor = {"href": a.get("href", ""),
                                 "class": a.get("class", ""),
                                 "hidden": ("hidden" in a
                                            or a.get("aria-hidden", "").lower() == "true"
                                            or bool(HIDDEN_STYLE_RE.search(a.get("style", "")))),
                                 "text": [], "line": line}
            self.anchors.append(self._open_anchor)

    def handle_data(self, data):
        if self._open_anchor is not None:
            self._open_anchor["text"].append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a":
            self._open_anchor = None


def _is_skip(anchor: dict) -> bool:
    if not anchor["href"].startswith("#"):
        return False
    text = re.sub(r"\s+", " ", "".join(anchor["text"])).strip()
    return ("skip-link" in anchor["class"].split()) or bool(SKIP_TEXT_RE.search(text))


def _is_main(info: dict) -> bool:
    return info["tag"] == "main" or info["role"] == "main"


def audit_html(src: str, page: str) -> dict:
    """Findings for one page source. ``skipped`` True for non-documents."""
    if not re.search(r"<html\b", src, re.I):
        return {"page": page, "skipped": True, "findings": [], "outline": [],
                "skip_link": None}
    p = _Parser()
    p.feed(src)
    p.close()

    levels = [lv for lv, _ in p.headings]
    findings: list[str] = []

    def add(law: str, detail: str = "") -> None:
        findings.append(f"{law}: {detail}" if detail else law)

    h1_count = levels.count(1)
    if h1_count == 0:
        add("H1 h1_missing")
    elif h1_count > 1:
        add("H2 h1_multiple", f"count={h1_count}")
    if h1_count:
        prev = levels[0]
        for lv in levels[1:]:
            if lv - prev >= 2:
                add("H3 heading_level_skipped", f"h{prev}->h{lv}")
            prev = lv

    skip = next((a for a in p.anchors if _is_skip(a)), None)
    skip_info = None
    if skip is None:
        add("S1 skip_link_missing")
    else:
        frag = skip["href"][1:]
        target = p.ids.get(frag)
        skip_info = {
            "href": skip["href"],
            "line": skip["line"],
            "first_anchor": p.anchors[0] is skip,
            "hidden": skip["hidden"],
            "target": target,
        }
        if p.anchors[0] is not skip:
            add("S2 skip_link_not_first")
        if skip["hidden"]:
            add("S3 skip_link_hidden")
        if target is None:
            add("S4 skip_target_missing", f"href={skip['href']}")
        elif not _is_main(target):
            add("S5 skip_target_not_main",
                f"href={skip['href']} resolves to <{target['tag']}>")

    return {
        "page": page,
        "skipped": False,
        "findings": sorted(findings),
        "outline": [f"h{lv}" for lv in levels],
        "skip_link": skip_info,
    }


def audit_page(path: Path) -> dict:
    return audit_html(path.read_text(encoding="utf-8"), path.name)


def audit(root: Path) -> dict:
    pages = [audit_page(p) for p in sorted(root.glob("*.html"))]
    findings = [{"page": p["page"], "finding": f}
                for p in pages if not p["skipped"] for f in p["findings"]]
    findings.sort(key=lambda r: (r["page"], r["finding"]))
    by_law: dict[str, int] = {}
    for row in findings:
        law = row["finding"].split()[0]
        by_law[law] = by_law.get(law, 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages": pages,
        "scanned": sum(1 for p in pages if not p["skipped"]),
        "skipped": [p["page"] for p in pages if p["skipped"]],
        "findings": findings,
        "by_law": by_law,
    }


def render_md(result: dict) -> str:
    lines = [
        "# Heading hierarchy & skip-link audit",
        "",
        f"Schema: `{result['schema']}`",
        f"Root: `{result['root']}`",
        f"Pages scanned: {result['scanned']} | skipped fragments: "
        f"{len(result['skipped'])} | findings: {len(result['findings'])}",
        "",
        "## Laws",
        "",
    ]
    lines += [f"- {law}" for law in LAWS]
    lines += ["", "## Findings by law", ""]
    lines += ([f"- {k}: {v}" for k, v in sorted(result["by_law"].items())]
              or ["- none"])
    lines += ["", "## Findings", ""]
    if result["findings"]:
        lines += ["| page | finding |", "|---|---|"]
        lines += [f"| {r['page']} | {r['finding']} |" for r in result["findings"]]
    else:
        lines.append("Clean: every page has one h1, an unbroken outline and a "
                     "working first-anchor skip link to its main landmark.")
    if result["skipped"]:
        lines += ["", "## Skipped (no `<html>` tag)", ""]
        lines += [f"- {p}" for p in result["skipped"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path,
                    default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--md", type=Path)
    ap.add_argument("--json", dest="json_path", type=Path)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"error: root not a directory: {args.root}", file=sys.stderr)
        return 1
    result = audit(args.root)
    if args.md:
        args.md.write_text(render_md(result), encoding="utf-8")
    if args.json_path:
        args.json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    if not args.quiet:
        print(f"pages={result['scanned']} skipped={len(result['skipped'])} "
              f"findings={len(result['findings'])}")
        for row in result["findings"]:
            print(f"{row['page']}: {row['finding']}")
    return 2 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
