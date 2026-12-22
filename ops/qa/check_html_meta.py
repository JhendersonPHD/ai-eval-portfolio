#!/usr/bin/env python3
"""check_html_meta.py — HTML meta-tag & OpenGraph completeness auditor (HTML -> MD).

The lane's SIXTH ops/qa/ tool (after w333 audit_html_fixes.py +
w334 check_jsonld_fields.py + w335 check_cli_flag_parity.py +
w336 check_svg_a11y.py + w337 check_css_contrast.py). Scans a corpus of
*.html/*.htm pages (recursive, sorted, root-relative posix page names) and
checks FIVE slots per page — <title>, <meta name="description">,
<link rel="canonical">, <meta property="og:title">,
<meta property="og:description"> — then renders a prioritized Markdown fix
table. Sibling of tools/check_meta_completeness.py (w303, description-length
only); this is the ops/qa/ family's completeness auditor.

Laws (research 2026-12-22: thatdevpro.com/insights/seo-tier-1-foundation —
title 50-60 chars, description 140-160, full OG set required):
  P1 <slot>_missing   — the slot's tag never appears on the page (line 0).
  P1 <slot>_blank     — the tag appears but its text/content/href is blank
                        (a <meta>/<link> WITHOUT the value attribute counts
                        as blank).
  P2 <slot>_too_long  — non-blank value over the limit: title/og:title 60
                        chars, meta description/og:description 160 chars.
                        The STRIPPED value's length is compared. Canonical
                        has NO length law (URLs vary).
  P3 <slot>_duplicate — the slot's tag appears 2+ times. FIRST occurrence
                        wins the value; the finding's line = the SECOND
                        occurrence; found = "slot xN lines a,b".
  P1 page_unreadable  — the page could not be read (line 0).
Tag, attribute and value-key names are case-insensitive (html.parser
lowercases tag/attr names; rel is whitespace-split so rel="canonical next"
counts). Character references are decoded (convert_charrefs=True).
NO CLOCK -> determinism exact.

rc 0 clean / 2 findings-or-no-pages / 1 bad root. --json emits the payload
(schema l3-portfolio/check-html-meta/v1). --out byte parity: the tool ALWAYS
prints, then writes.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEMA = "l3-portfolio/check-html-meta/v1"
HEADER = "| Pri | Page | Line | Kind | Found | Fix |"
SEPARATOR = "|-----|------|------|------|-------|-----|"
PAGE_SUFFIXES = {".html", ".htm"}
TITLE_LIMIT = 60
DESCRIPTION_LIMIT = 160
SLOT_LIMITS = {
    "title": TITLE_LIMIT,
    "meta_description": DESCRIPTION_LIMIT,
    "canonical": None,
    "og_title": TITLE_LIMIT,
    "og_description": DESCRIPTION_LIMIT,
}
PRIORITY = {
    "page_unreadable": 1,
    "title_missing": 1,
    "title_blank": 1,
    "meta_description_missing": 1,
    "meta_description_blank": 1,
    "canonical_missing": 1,
    "canonical_blank": 1,
    "og_title_missing": 1,
    "og_title_blank": 1,
    "og_description_missing": 1,
    "og_description_blank": 1,
    "title_too_long": 2,
    "meta_description_too_long": 2,
    "og_title_too_long": 2,
    "og_description_too_long": 2,
    "title_duplicate": 3,
    "meta_description_duplicate": 3,
    "canonical_duplicate": 3,
    "og_title_duplicate": 3,
    "og_description_duplicate": 3,
}
FIX = {
    "page_unreadable": "check the page encoding / permissions",
    "title_missing": "add a <title> tag with the page's unique title",
    "title_blank": "give <title> non-blank text",
    "meta_description_missing": 'add <meta name="description" content="...">',
    "meta_description_blank": 'give the description meta a non-blank content value',
    "canonical_missing": '<link rel="canonical" href="..."> the page URL',
    "canonical_blank": 'give the canonical link a non-blank href',
    "og_title_missing": '<meta property="og:title" content="...">',
    "og_title_blank": "give og:title non-blank content",
    "og_description_missing": '<meta property="og:description" content="...">',
    "og_description_blank": "give og:description non-blank content",
    "title_too_long": f"shorten <title> to <= {TITLE_LIMIT} characters",
    "meta_description_too_long": "shorten the meta description to "
                                 f"<= {DESCRIPTION_LIMIT} characters",
    "og_title_too_long": f"shorten og:title to <= {TITLE_LIMIT} characters",
    "og_description_too_long": "shorten og:description to "
                               f"<= {DESCRIPTION_LIMIT} characters",
    "title_duplicate": "keep ONE <title> per page (first occurrence wins)",
    "meta_description_duplicate": "keep ONE description meta per page",
    "canonical_duplicate": "keep ONE rel=canonical link per page",
    "og_title_duplicate": "keep ONE og:title meta per page",
    "og_description_duplicate": "keep ONE og:description meta per page",
}


class _MetaParser(HTMLParser):
    """Records one slot record per family of tags. First occurrence wins the
    value; later occurrences increment count and append their line. Title
    text is collected via handle_data while the FIRST <title> is open."""

    SLOTS = ("title", "meta_description", "canonical", "og_title",
             "og_description")

    def __init__(self, page: str):
        super().__init__(convert_charrefs=True)
        self.page = page
        self.slots: dict[str, dict] = {}
        self._title_open = False

    def _record(self, slot: str, value, line: int) -> bool:
        """Register one occurrence. Returns True for the FIRST occurrence
        (whose value/line the laws then use)."""
        rec = self.slots.setdefault(slot, {"value": "", "line": 0,
                                           "count": 0, "lines": []})
        rec["count"] += 1
        rec["lines"].append(line)
        if rec["count"] == 1:
            rec["value"] = value if isinstance(value, str) else ""
            rec["line"] = line
            return True
        return False

    def handle_starttag(self, tag, attrs):
        a = {k: v for k, v in attrs}
        line = self.getpos()[0]
        if tag == "title":
            self._title_open = self._record("title", None, line)
        elif tag == "meta":
            name = (a.get("name") or "").strip().lower()
            prop = (a.get("property") or "").strip().lower()
            if name == "description":
                self._record("meta_description", a.get("content"), line)
            elif prop == "og:title":
                self._record("og_title", a.get("content"), line)
            elif prop == "og:description":
                self._record("og_description", a.get("content"), line)
        elif tag == "link":
            rels = (a.get("rel") or "").lower().split()
            if "canonical" in rels:
                self._record("canonical", a.get("href"), line)

    def handle_data(self, data):
        if self._title_open:
            self.slots["title"]["value"] += data

    def handle_endtag(self, tag):
        if tag == "title":
            self._title_open = False


def _clip(s: str, n: int = 100) -> str:
    return s if len(s) <= n else s[: n - 3] + "..."


def slot_findings(page_slots: dict) -> list[dict]:
    """Findings for one page's five slots. Returns dicts {kind, line,
    found}; priority/fix/page are filled by the caller. Laws per slot:
    missing (absent) -> blank (first value blank) -> too_long (over limit);
    duplicate is independent and may coexist with the others."""
    out: list[dict] = []
    for slot in _MetaParser.SLOTS:
        rec = page_slots.get(slot)
        if rec is None:
            out.append({"kind": f"{slot}_missing", "line": 0,
                        "found": f"{slot}=-"})
            continue
        limit = SLOT_LIMITS[slot]
        value = rec["value"].strip()
        if not value:
            out.append({"kind": f"{slot}_blank", "line": rec["line"],
                        "found": f"{slot}=(blank)"})
        elif limit is not None and len(value) > limit:
            out.append({"kind": f"{slot}_too_long", "line": rec["line"],
                        "found": f"{slot}={len(value)} chars: "
                                 f"{_clip(value)}"})
        if rec["count"] > 1:
            lines = ",".join(str(x) for x in rec["lines"])
            out.append({"kind": f"{slot}_duplicate",
                        "line": rec["lines"][1],
                        "found": f"{slot} x{rec['count']} lines {lines}"})
    return out


def scan(root: Path):
    """Returns (pages, findings, slots_checked). pages = sorted root-relative
    posix paths of every scanned page (unreadable ones included)."""
    paths = sorted(
        (p for p in root.rglob("*")
         if p.is_file() and p.suffix.lower() in PAGE_SUFFIXES),
        key=lambda p: p.relative_to(root).as_posix())
    findings: list[dict] = []
    slots_checked = 0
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
        slots_checked += len(_MetaParser.SLOTS)
        parser = _MetaParser(rel)
        parser.feed(text)
        parser.close()
        for f in slot_findings(parser.slots):
            findings.append({
                "priority": PRIORITY[f["kind"]],
                "kind": f["kind"],
                "page": rel,
                "line": f["line"],
                "found": f["found"],
                "fix": FIX[f["kind"]],
            })
    findings.sort(key=lambda f: (f["priority"], f["page"], f["line"],
                                 f["kind"], f["found"]))
    return pages, findings, slots_checked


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
    lines = [f"# HTML meta & OpenGraph audit — `{payload['root']}`", ""]
    if not payload["pages"]:
        lines += [f"NO PAGES — no .html/.htm under `{payload['root']}`.", ""]
        return "\n".join(lines)
    lines += [
        f"{len(payload['pages'])} page(s); "
        f"{payload['slots_checked']} slot check(s); "
        f"{len(payload['findings'])} finding(s).",
        "",
    ]
    if not payload["findings"]:
        lines += [
            "CLEAN — every page carries a non-blank <title>, meta "
            "description, canonical link, og:title and og:description "
            "within the length limits.",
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
        description="Audit HTML pages for the five completeness slots "
                    "(<title>, meta description, canonical link, og:title, "
                    "og:description) and emit a prioritized Markdown fix "
                    "table.")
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
    pages, findings, slots_checked = scan(root)
    by_kind, by_priority = counts_of(findings)
    payload = {
        "schema": SCHEMA,
        "root": root.as_posix(),
        "pages": pages,
        "slots_checked": slots_checked,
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
