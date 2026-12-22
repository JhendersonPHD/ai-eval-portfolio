#!/usr/bin/env python3
"""check_svg_a11y.py — SVG accessibility attribute auditor (HTML/SVG -> MD).

Scans a local corpus (*.html / *.htm / *.svg, recursive, sorted, root-relative
posix pages) for <svg> elements missing accessibility attributes and emits ONE
prioritized Markdown fix table. Pure stdlib: argparse / html.parser / json /
sys. ZERO deps. NO CLOCK -> determinism exact.

KINDS:
  P1 page_unreadable            OSError / UnicodeDecodeError on a page
  P1 svg_missing_role_img       non-decorative <svg> without role="img"
  P1 svg_missing_viewbox        <svg> without a viewBox attribute (ALL svgs)
  P1 svg_missing_accessible_name non-decorative <svg> with no non-blank
                                <title> child and no non-blank aria-label
  P2 svg_blank_aria_label       aria-label present but blank/whitespace-only
  P2 svg_missing_xmlns          ROOT svg of a standalone .svg page w/o xmlns
  P3 svg_decorative_with_name   decorative (aria-hidden="true" or role in
                                {presentation, none}) yet carries a non-blank
                                <title> or aria-label (contradiction)

LAWS:
  - DECORATIVE EXEMPTION: aria-hidden="true" (value stripped+lowercased) or
    role in {presentation, none} exempts the svg from the role-img and
    accessible-name laws. The viewBox law is universal.
  - A <title> counts ONLY when its text is non-blank; <title> outside any
    <svg> (e.g. the document head) is ignored.
  - Nested <svg> elements are independent frames (each checked on its own);
    the xmlns law applies ONLY to the root frame of a standalone .svg page.
  - Tag and attribute names are matched case-insensitively (html.parser
    lowercases both): <SVG VIEWBOX=...> satisfies the viewBox law.
  - found cell = deterministic attribute summary:
    role=<v|-> aria-label=<v|-> title=<yes|no> viewBox=<v|->  (clipped 100).
  - ORDER: rows sort (priority, page, line, kind, found) — byte-identical
    re-renders; line = the <svg> start-tag line.

RC: 0 clean / 2 findings-or-no-pages / 1 root missing-or-not-a-dir.
FLAGS: --root (default <repo>/site), --json {schema l3-portfolio/check-svg-a11y/v1},
--out byte parity (file = stdout minus the print newline).
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEMA = "l3-portfolio/check-svg-a11y/v1"
HEADER = "| Pri | Page | Line | Kind | Found | Fix |"
SEPARATOR = "|-----|------|------|------|-------|-----|"
PRIORITY = {
    "page_unreadable": 1,
    "svg_missing_role_img": 1,
    "svg_missing_viewbox": 1,
    "svg_missing_accessible_name": 1,
    "svg_blank_aria_label": 2,
    "svg_missing_xmlns": 2,
    "svg_decorative_with_name": 3,
}
DECORATIVE_ROLES = {"presentation", "none"}
PAGE_SUFFIXES = {".html", ".htm", ".svg"}
FIX = {
    "page_unreadable": "check the page encoding / permissions",
    "svg_missing_role_img": 'add role="img" to the <svg> (or aria-hidden="true" if decorative)',
    "svg_missing_viewbox": 'add a viewBox="min-x min-y width height" to the <svg>',
    "svg_missing_accessible_name": 'add a <title> child or a non-blank aria-label to the <svg>',
    "svg_blank_aria_label": "give aria-label non-blank text, or drop the attribute",
    "svg_missing_xmlns": 'add xmlns="http://www.w3.org/2000/svg" to the root <svg>',
    "svg_decorative_with_name": "drop the <title>/aria-label or the decorative role (contradiction)",
}


class _SvgParser(HTMLParser):
    """Collects one frame per <svg> start tag (a stack: nested svgs are
    independent frames). <title> text is collected only while the innermost
    open frame is collecting."""

    def __init__(self, page: str):
        super().__init__(convert_charrefs=True)
        self.page = page
        self.frames: list[dict] = []
        self._stack: list[dict] = []
        self._collecting: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag == "svg":
            self._stack.append({
                "page": self.page,
                "line": self.getpos()[0],
                "attrs": a,
                "root": not self._stack,
                "has_title": False,
                "title_text": "",
                "_title_open": False,
            })
        elif tag == "title" and self._stack:
            self._collecting = self._stack[-1]
            self._collecting["title_text"] = ""
            self._collecting["_title_open"] = True

    def handle_data(self, data):
        if self._collecting is not None and self._collecting["_title_open"]:
            self._collecting["title_text"] += data

    def handle_endtag(self, tag):
        if (tag == "title" and self._collecting is not None
                and self._collecting["_title_open"]):
            self._collecting["has_title"] = True
            self._collecting["_title_open"] = False
            self._collecting = None
        elif tag == "svg" and self._stack:
            self.frames.append(self._stack.pop())


def _decorative(frame: dict) -> bool:
    a = frame["attrs"]
    if (a.get("aria-hidden") or "").strip().lower() == "true":
        return True
    return (a.get("role") or "").strip().lower() in DECORATIVE_ROLES


def _title_nonblank(frame: dict) -> bool:
    return frame["has_title"] and bool(frame["title_text"].strip())


def _label_nonblank(frame: dict) -> bool:
    al = frame["attrs"].get("aria-label")
    return al is not None and bool(al.strip())


def _has_name(frame: dict) -> bool:
    return _title_nonblank(frame) or _label_nonblank(frame)


def _summary(frame: dict) -> str:
    a = frame["attrs"]
    role = (a.get("role") or "").strip() or "-"
    al = a.get("aria-label")
    al_s = "-" if al is None else ((al.strip() if al.strip() else "(blank)"))
    title = "yes" if _title_nonblank(frame) else "no"
    vb = (a.get("viewbox") or "").strip() or "-"
    s = f"role={role} aria-label={al_s} title={title} viewBox={vb}"
    return s if len(s) <= 100 else s[:97] + "..."


def frame_findings(frame: dict, standalone_root: bool) -> list[str]:
    """Kinds for one svg frame. standalone_root = the page is a .svg file
    AND this frame is the page's root svg."""
    a = frame["attrs"]
    out: list[str] = []
    if _decorative(frame):
        if _has_name(frame):
            out.append("svg_decorative_with_name")
    else:
        if not (a.get("role") or "").strip():
            out.append("svg_missing_role_img")
        if not _has_name(frame):
            out.append("svg_missing_accessible_name")
    if not (a.get("viewbox") or "").strip():
        out.append("svg_missing_viewbox")
    al = a.get("aria-label")
    if al is not None and not al.strip():
        out.append("svg_blank_aria_label")
    if standalone_root and not (a.get("xmlns") or "").strip():
        out.append("svg_missing_xmlns")
    return out


def scan(root: Path):
    """Returns (pages, findings, svg_count). pages = sorted root-relative
    posix paths of every scanned page (unreadable ones included)."""
    paths = sorted(
        (p for p in root.rglob("*")
         if p.is_file() and p.suffix.lower() in PAGE_SUFFIXES),
        key=lambda p: p.relative_to(root).as_posix())
    findings: list[dict] = []
    svg_count = 0
    pages: list[str] = []
    for p in paths:
        rel = p.relative_to(root).as_posix()
        pages.append(rel)
        try:
            text = p.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append({
                "priority": PRIORITY["page_unreadable"],
                "kind": "page_unreadable",
                "page": rel,
                "line": 0,
                "found": f"{type(exc).__name__}: {exc}"[:80],
                "fix": FIX["page_unreadable"],
            })
            continue
        parser = _SvgParser(rel)
        parser.feed(text)
        parser.close()
        standalone = p.suffix.lower() == ".svg"
        for frame in parser.frames:
            svg_count += 1
            for kind in frame_findings(frame, standalone and frame["root"]):
                findings.append({
                    "priority": PRIORITY[kind],
                    "kind": kind,
                    "page": rel,
                    "line": frame["line"],
                    "found": _summary(frame),
                    "fix": FIX[kind],
                })
    findings.sort(key=lambda f: (f["priority"], f["page"], f["line"],
                                 f["kind"], f["found"]))
    return pages, findings, svg_count


def _cell(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def counts_of(findings: list[dict]) -> tuple[dict, dict]:
    by_kind: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        key = f"P{f['priority']}"
        by_priority[key] = by_priority.get(key, 0) + 1
    return by_kind, by_priority


def render_markdown(payload: dict) -> str:
    lines = [f"# SVG accessibility audit — `{payload['root']}`", ""]
    if not payload["pages"]:
        lines += [f"NO PAGES — no .html/.htm/.svg under `{payload['root']}`.", ""]
        return "\n".join(lines)
    lines += [
        f"{len(payload['pages'])} page(s); {payload['svgs']} svg element(s); "
        f"{len(payload['findings'])} finding(s).",
        "",
    ]
    if not payload["findings"]:
        lines += [
            'CLEAN — every <svg> carries role="img" (or is decorative), a '
            "non-blank accessible name, and a viewBox.",
            "",
        ]
        return "\n".join(lines)
    by_kind, _ = counts_of(payload["findings"])
    lines += [
        "Summary: " + ", ".join(f"{k} x{by_kind[k]}" for k in sorted(by_kind)),
        "",
        HEADER,
        SEPARATOR,
    ]
    for f in payload["findings"]:
        lines.append(
            f"| P{f['priority']} | {_cell(f['page'])} | {f['line']} | "
            f"{f['kind']} | {_cell(f['found'])} | {_cell(f['fix'])} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit <svg> elements for missing accessibility "
                    "attributes (role=img, accessible name, viewBox) and "
                    "emit a prioritized Markdown fix table.")
    ap.add_argument("--root", default=str(REPO / "site"),
                    help="corpus directory (default: <repo>/site)")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON payload instead of Markdown")
    ap.add_argument("--out", metavar="PATH",
                    help="write the rendered table to PATH (byte parity: "
                         "file = stdout minus the print newline)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.exists() or not root.is_dir():
        print(f"root not a directory: {root}", file=sys.stderr)
        return 1
    pages, findings, svg_count = scan(root)
    by_kind, by_priority = counts_of(findings)
    payload = {
        "schema": SCHEMA,
        "root": root.as_posix(),
        "pages": pages,
        "svgs": svg_count,
        "findings": findings,
        "counts_by_kind": by_kind,
        "counts_by_priority": by_priority,
    }
    text = (json.dumps(payload, indent=2) if args.json
            else render_markdown(payload))
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    if not pages or findings:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
