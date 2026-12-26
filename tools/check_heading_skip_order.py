#!/usr/bin/env python3
"""check_heading_skip_order.py — HTML heading skip-order + empty-heading
linter (HTML -> MD/JSON).

W368 (mm4). Pure-stdlib (html.parser/argparse/json/re/pathlib; read-only,
offline, deterministic). Lints a CORPUS of local HTML files for the two
document-outline defects an outline consumer (screen reader user, SEO
crawler, Markdown converter) actually trips on.

Sibling delta (mapped before writing, W346/W348/W369/W177/W335):
  ops/qa/check_heading_order.py (W346) — regex OPENING-tag scan (skipped-
    level + duplicate-h1). Never parses heading CONTENT, so it cannot see
    emptiness, aria-label/alt names, script-only headings, or hidden
    headings.
  tools/heading_outline.py (W348) — synthetic single pages (O1 first-h1,
    O2 level-skip, O3 anchor-unique); no corpus, no empty law.
  tools/check_heading_hierarchy.py (W369) — MARKDOWN corpus (MD001 family).
  scripts/check_heading_skip_links.py (W177) /
  scripts/check_heading_jump_report.py (W335) — live-site jump reports.
THIS tool owns the CONTENT layer of the HTML outline: name resolution +
emptiness + hidden-exclusion, over any local corpus.

Laws (finding = file + line + law + kind + detail; per-file sorted
(line, law, kind), cross-file sorted by (file, ...) — deterministic):

  G1 skip        (FAIL) visible chain: a heading whose level jumps MORE
                 than +1 vs the PREVIOUS VISIBLE heading (h1->h3, h2->h4,
                 h1->h4). Descent (h3->h1) and same-level (h2->h2) are
                 ALWAYS legal; the first heading has no predecessor and is
                 never a skip (W346/W348 convention).
                 Kind ``level_skip``; detail names the transition.
  G2 empty       (FAIL) heading with no DISCERNIBLE NAME. Name = aria-label
                 > aria-labelledby -> referenced id text > text content +
                 img[alt] (alt="x" counts as text; alt="" / missing alt is
                 decorative). Whitespace-normalized; zero-width U+200B/C/D,
                 U+FEFF, U+2060 stripped; \\xa0 (&nbsp;) is whitespace.
                 Kinds: ``no_content`` | ``whitespace_only`` |
                 ``zero_width_only`` | ``decorative_only`` (only alt="" /
                 alt-less media inside).
  A1 hidden      (ADVISORY, rc-neutral) ``aria-hidden="true"``, boolean
                 ``hidden`` (value "false" exempt), or inline style
                 ``display:none``. Hidden headings are EXCLUDED from the G1
                 chain — axe excludes a11y-tree-hidden elements from
                 heading-order, so a hidden h3 does NOT bridge an h1->h4
                 skip — and are censused here instead.

Grounding (live 2026-12-26 via search_hub): axe-core ``empty-heading``
("headings must have discernible text: text or an image with alternative
text"; yuktix.in/axe-empty-heading, WCAG 2.4.6) and ``heading-order``
(levels must not skip; wcagdesk.eu/wcag/heading-order, equalweb.com/wiki/
heading-order); W3C accNAME-1.2 for label/labelledby precedence over
content (w3.org/TR/accname-1.2/).

Parse laws: HTMLParser (convert_charrefs=True) event parsing, NOT regex —
tags case-insensitive by parser contract, ``<header>``/``<hgroup>`` can
never match (only h1..h6 STARTTAG events); comments never contribute text;
``<script>``/``<style>`` CDATA is NOT text (a heading wrapping only a
script placeholder is G2 ``no_content`` — the bucket never receives it);
``<hN>`` STARTTAG while another heading is open implicitly CLOSES the open
one (flat-heading law, W348 parity;
browsers do the same); mismatched ``</hN>`` end tags close only their own
level; unclosed heading at EOF is flushed. aria-labelledby targets resolve
via an id -> inner-text map built in the SAME pass (target must carry an
id and live in the same document — documented FN axis).

Exit-code law (fail-closed, W259/W262/W346 convention): ``0`` clean ·
``1`` G1/G2 findings (A1 advisories rc-neutral) · ``2`` usage or IO error
(missing/unreadable path = rc 2, never silently skipped). NO CLOCK ->
--json and Markdown output are byte-deterministic across runs.

Schema: l3-portfolio/check-heading-skip-order/v1. Census (6 keys):
files_total headings_total skips empties hidden advisories.

Usage::

    check_heading_skip_order.py PATH [PATH ...] [--format md|json]
                                [--out PATH] [--quiet]

PATH: file (any extension, read as-is) or directory (rglob *.html + *.htm,
sorted).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-heading-skip-order/v1"

_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_CDATA_TAGS = {"script", "style"}
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
              "link", "meta", "param", "source", "track", "wbr"}
_ZERO_WIDTH = "\u200b\u200c\u200d\ufeff\u2060"
_ZERO_WIDTH_RE = re.compile(f"[{_ZERO_WIDTH}]+")
_DISPLAY_NONE_RE = re.compile(r"display\s*:\s*none", re.IGNORECASE)


def _norm(text: str) -> str:
    """Discernible-name normalization: zero-width out, whitespace collapsed."""
    s = _ZERO_WIDTH_RE.sub("", text or "")
    s = s.replace("\xa0", " ")
    return " ".join(s.split())


def _is_hidden(attrs: dict) -> bool:
    aria = (attrs.get("aria-hidden") or "").strip().lower()
    if aria == "true":
        return True
    if "hidden" in attrs and (attrs["hidden"] or "").strip().lower() != "false":
        return True
    style = attrs.get("style") or ""
    return bool(_DISPLAY_NONE_RE.search(style))


class _HeadingParser(HTMLParser):
    """Event parser collecting headings + an id -> inner-text map.

    Stack entries are ``(tag, bucket)`` where bucket is a list receiving
    every text chunk while the element is open (a labelledby target's name
    is its inner text, descendants included). The open heading holds a
    reference to its own bucket, so ``id_texts[heading_id]`` and the
    heading text are the same string by construction.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[dict] = []
        self.id_texts: dict[str, list] = {}
        self._stack: list[tuple[str, list | None]] = []
        self._open: dict | None = None
        self._cdata = 0

    def _bucket(self, attrs: dict) -> list:
        hid = attrs.get("id")
        bucket: list = []
        if hid and hid not in self.id_texts:
            self.id_texts[hid] = bucket
        return bucket

    def handle_starttag(self, tag: str, attrs: list) -> None:
        tag = tag.lower()
        ad = dict(attrs)
        if tag in _CDATA_TAGS:
            self._cdata += 1
            self._stack.append((tag, None))
            return
        if tag == "img" and self._open is not None:
            self._open["imgs"].append(ad.get("alt"))
        if tag in _HEADING_TAGS:
            if self._open is not None:  # flat-heading law
                self._flush()
            bucket = self._bucket(ad)
            self._open = {
                "line": self.getpos()[0],
                "level": int(tag[1]),
                "hidden": _is_hidden(ad),
                "aria_label": ad.get("aria-label") or "",
                "labelledby": ad.get("aria-labelledby") or "",
                "imgs": [],
                "bucket": bucket,
            }
            self._stack.append((tag, bucket))
            return
        if tag in _VOID_TAGS:
            return
        self._stack.append((tag, self._bucket(ad)))

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _CDATA_TAGS:
            self._cdata = max(0, self._cdata - 1)
        elif tag in _HEADING_TAGS and self._open is not None:
            if int(tag[1]) == self._open["level"]:
                self._flush()
        # Pop the innermost matching open element (unclosed descendants pop
        # with it — tolerant tree, W348 parity).
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                del self._stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._cdata:
            return
        # The open heading's bucket IS on the stack (pushed at its starttag),
        # so one loop feeds both the heading text and every open id bucket.
        for _tag, bucket in self._stack:
            if bucket is not None:
                bucket.append(data)

    def _flush(self) -> None:
        if self._open is not None:
            self.headings.append(self._open)
            self._open = None

    def feed_and_close(self, text: str) -> None:
        self.feed(text)
        self.close()
        self._flush()  # unclosed heading at EOF


def _parse(text: str) -> tuple[list[dict], dict[str, str]]:
    p = _HeadingParser()
    p.feed_and_close(text)
    id_texts = {k: _norm("".join(v)) for k, v in p.id_texts.items()}
    return p.headings, id_texts


def _name(rec: dict, id_texts: dict[str, str]) -> str:
    """Accessible-name resolution: label > labelledby > content + img alt."""
    label = _norm(rec["aria_label"])
    if label:
        return label
    if rec["labelledby"]:
        parts = [_norm(id_texts.get(i, "")) for i in rec["labelledby"].split()]
        joined = " ".join(p for p in parts if p)
        if joined:
            return joined
    content = _norm("".join(rec["bucket"]))
    alts = [_norm(a) for a in rec["imgs"] if a and _norm(a)]
    return " ".join(x for x in [content] + alts if x)


def _empty_kind(rec: dict, name: str) -> str | None:
    if name:
        return None
    if rec["imgs"]:
        return "decorative_only"
    raw = "".join(rec["bucket"])
    if not raw:
        return "no_content"
    if _ZERO_WIDTH_RE.search(raw):
        return "zero_width_only"
    return "whitespace_only"


def audit_text(text: str) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    headings, id_texts = _parse(text)
    findings: list[dict] = []
    prev_level = None
    for rec in headings:
        if rec["hidden"]:
            findings.append({
                "line": rec["line"], "law": "A1", "kind": "hidden_heading",
                "detail": f"h{rec['level']} hidden (aria-hidden/hidden/"
                          f"display:none) — excluded from the skip chain",
            })
            continue
        name = _name(rec, id_texts)
        kind = _empty_kind(rec, name)
        if kind:
            findings.append({
                "line": rec["line"], "law": "G2", "kind": kind,
                "detail": f"h{rec['level']} has no discernible name",
            })
        if prev_level is not None and rec["level"] > prev_level + 1:
            findings.append({
                "line": rec["line"], "law": "G1", "kind": "level_skip",
                "detail": f"h{prev_level} -> h{rec['level']} skips a level",
            })
        prev_level = rec["level"]
    findings.sort(key=lambda f: (f["line"], f["law"], f["kind"]))
    return findings


def audit_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings = audit_text(text)
    headings, _ = _parse(text)
    return {"file": str(path), "findings": findings,
            "headings": len(headings)}


def collect_files(paths: list[str]) -> tuple[list[Path], list[str]]:
    """Returns (sorted files, problems). Dir = rglob *.html + *.htm."""
    files: list[Path] = []
    problems: list[str] = []
    seen: set[str] = set()
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            key = str(p.resolve())
            if key not in seen:
                seen.add(key)
                files.append(p)
        elif p.is_dir():
            for f in sorted(
                [f for f in p.rglob("*.html")] + [f for f in p.rglob("*.htm")]
            ):
                key = str(f.resolve())
                if key not in seen:
                    seen.add(key)
                    files.append(f)
        else:
            problems.append(f"no such file or directory: {p}")
    return files, problems


def render_md(census: dict, findings: list[dict]) -> str:
    lines = [
        f"# Heading skip-order audit — {census['files_total']} file(s)",
        "",
        f"Schema `{SCHEMA}`",
        "",
        f"**Census:** {census['files_total']} files · "
        f"{census['headings_total']} headings · "
        f"{census['skips']} skip · {census['empties']} empty · "
        f"{census['hidden']} hidden · {census['advisories']} advisory",
        "",
    ]
    if not findings:
        lines.append("No findings — the outline is skip-free and every "
                     "heading carries a discernible name.")
        lines.append("")
        return "\n".join(lines)
    lines.append("| file | line | law | kind | detail |")
    lines.append("|---|---|---|---|---|")
    for f in findings:
        lines.append(f"| {f['file']} | {f['line']} | {f['law']} | "
                     f"{f['kind']} | {f['detail']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="HTML heading skip-order + empty-heading linter "
                    "(G1 skip, G2 empty, A1 hidden advisory)")
    ap.add_argument("paths", nargs="+", help="HTML files or directories")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", help="write the report to PATH instead of "
                                  "stdout (unless --quiet)")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout report")
    args = ap.parse_args(argv)

    files, problems = collect_files(args.paths)
    if problems:
        for prob in problems:
            print(prob, file=sys.stderr)
        return 2
    if not files:
        print("no HTML files found in the given paths", file=sys.stderr)
        return 2

    rows: list[dict] = []
    headings_total = 0
    for f in files:
        try:
            r = audit_file(f)
        except OSError as exc:
            print(f"unreadable: {f}: {exc}", file=sys.stderr)
            return 2
        headings_total += r["headings"]
        for finding in r["findings"]:
            rows.append({"file": r["file"], **finding})

    fails = [r for r in rows if r["law"] in ("G1", "G2")]
    census = {
        "files_total": len(files),
        "headings_total": headings_total,
        "skips": sum(1 for r in rows if r["law"] == "G1"),
        "empties": sum(1 for r in rows if r["law"] == "G2"),
        "hidden": sum(1 for r in rows if r["law"] == "A1"),
        "advisories": sum(1 for r in rows if r["law"] == "A1"),
    }

    if args.format == "json":
        report = {"schema": SCHEMA, "census": census, "findings": rows}
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    else:
        rendered = render_md(census, rows)

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(rendered)

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
