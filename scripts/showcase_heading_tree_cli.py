#!/usr/bin/env python3
"""showcase_heading_tree_cli.py — FT7 Wave 81: Markdown + HTML heading-level hierarchy outline.

One CLI for both formats (auto-detected by extension, --format overrides),
building a heading *tree* (parent = nearest preceding heading of lower
level) and validating outline invariants. Markdown: ATX (#..######) and
setext (===/--- underlines); fenced code blocks and YAML frontmatter ignored.
HTML: h1-h6 text capture; script/style/head content ignored. Laws:
  H1 first heading is not h1, H2 level skip downward (>1, e.g. h1 -> h3),
  H3 multiple h1, H4 empty heading text, H5 duplicate heading text at the
  same level (case-insensitive, whitespace-normalized),
  H6 no headings found, H7 heading text shorter than --min-text (default 3
  non-space chars), H8 heading whose parent level is missing in the tree
  (first heading of a level >1 with no lower-level ancestor — only fires
  when the first heading is not h1, complementing H1 for h2-first docs).
Stdlib only; rc 0 clean / 1 findings / 2 usage-IO. --json includes the
nested outline tree. Air-gap guard.
Ref: https://www.w3.org/WAI/tutorials/page-structure/headings/ (one h1,
never skip levels). Distinct from showcase_hdg_out_cli.py (HTML-only,
section-body duplicate detection) and showcase_heading_outline_tree_cli.py
(HTML-only tree).
"""
from __future__ import annotations
import argparse, json, os, re, sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/showcase-heading-tree/v1"
BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_NEEDLES = ("/mnt/backup",)
ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$")
SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


class InputError(Exception):
    pass


def guard_path(path: str) -> Path:
    norm = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
    if any(norm == p or norm.startswith(p + "/") for p in BANNED_PREFIXES) or any(n in norm for n in BANNED_NEEDLES):
        raise InputError(f"guarded path (L2/L3 air-gap): {path}")
    return Path(norm)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _strip_frontmatter(lines):
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return lines[i + 1:], i + 1
    return lines, 0


def _md_headings(text: str):
    """Return [(level, text, line)] for ATX + setext headings."""
    lines, offset = _strip_frontmatter(text.splitlines())
    out = []
    in_fence = None
    prev_text_line = None  # (text, line) candidate for setext
    for idx, raw in enumerate(lines):
        lineno = idx + 1 + offset
        fm = FENCE_RE.match(raw)
        if fm:
            ch = fm.group(1)[0]
            if in_fence is None:
                in_fence = ch
            elif ch == in_fence:
                in_fence = None
            prev_text_line = None
            continue
        if in_fence:
            prev_text_line = None
            continue
        m = ATX_RE.match(raw)
        if m:
            body = (m.group(2) or "").strip()
            body = re.sub(r"[ \t]+#+[ \t]*$", "", body).strip()  # closing hashes
            out.append((len(m.group(1)), body, lineno))
            prev_text_line = None
            continue
        if SETEXT_RE.match(raw) and prev_text_line is not None:
            level = 1 if raw.lstrip().startswith("=") else 2
            out.append((level, prev_text_line[0], prev_text_line[1]))
            prev_text_line = None
            continue
        if raw.strip() and not raw.startswith("    "):
            prev_text_line = (_clean(raw), lineno)
        else:
            prev_text_line = None
    return out


class _HtmlHeadings(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._tag, self._buf, self._line, self._skip = None, [], 0, 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self._skip += 1
        elif re.fullmatch(r"h[1-6]", tag) and not self._skip:
            self._tag, self._buf, self._line = tag, [], self.getpos()[0]
    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self._skip:
            self._skip -= 1
        elif self._tag == tag:
            self.headings.append((int(tag[1]), _clean("".join(self._buf)), self._line))
            self._tag = None
    def handle_data(self, data):
        if self._tag:
            self._buf.append(data)


def _html_headings(text: str):
    p = _HtmlHeadings(); p.feed(text)
    return p.headings


def _build_tree(headings):
    """Nested outline: parent = nearest preceding heading of lower level."""
    roots, stack = [], []
    for level, text, line in headings:
        node = {"level": level, "text": text, "line": line, "children": []}
        while stack and stack[-1]["level"] >= level:
            stack.pop()
        if stack:
            stack[-1]["children"].append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


def scan_file(path: Path, *, fmt=None, min_text=3) -> dict:
    if min_text < 0:
        raise InputError("--min-text must be >= 0")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"{path}: {e}")
    if fmt is None:
        fmt = "md" if path.suffix.lower() in (".md", ".markdown") else "html"
    if fmt not in ("md", "html"):
        raise InputError("--format must be md or html")
    headings = _md_headings(text) if fmt == "md" else _html_headings(text)
    errors = []
    def add(law, line, msg):
        errors.append({"law": law, "line": line, "message": msg})
    if not headings:
        add("H6", 0, "no headings found")
    seen_h1 = False
    seen_text = {}  # (level, normalized) -> first line
    for i, (level, htext, line) in enumerate(headings):
        if i == 0 and level != 1:
            add("H1", line, f"first heading is h{level}, expected h1")
            add("H8", line, f"h{level} heading has no lower-level ancestor (no h1 above it)")
        if i > 0 and level > headings[i - 1][0] + 1:
            add("H2", line, f"level skip: h{headings[i - 1][0]} -> h{level} ({htext!r})")
        if level == 1:
            if seen_h1:
                add("H3", line, f"multiple h1: {htext!r}")
            seen_h1 = True
        if not htext:
            add("H4", line, f"empty h{level} heading")
        elif len(re.sub(r"\s", "", htext)) < min_text:
            add("H7", line, f"heading text too short (< {min_text} non-space chars): {htext!r}")
        key = (level, _clean(htext).lower())
        if key in seen_text:
            add("H5", line, f"duplicate h{level} heading (first at line {seen_text[key]}): {htext!r}")
        else:
            seen_text[key] = line
    return {"schema": SCHEMA, "file": str(path), "format": fmt,
            "headings": len(headings), "outline": _build_tree(headings),
            "errors": sorted(errors, key=lambda e: (e["line"], e["law"]))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown or HTML files to check")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--format", choices=["md", "html"])
    ap.add_argument("--min-text", type=int, default=3)
    args = ap.parse_args(argv)
    try:
        results = [scan_file(guard_path(t), fmt=args.format, min_text=args.min_text) for t in args.targets]
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            for e in r["errors"]:
                print(f"{r['file']}:{e['line']} {e['law']} {e['message']}")
            print(f"{r['file']}: {r['headings']} headings, {len(r['errors'])} findings")
    return 1 if any(r["errors"] for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
