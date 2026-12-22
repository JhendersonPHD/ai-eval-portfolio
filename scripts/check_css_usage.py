#!/usr/bin/env python3
"""check_css_usage.py — inline-style & unused-class spotter for the portfolio site.

Scans non-hidden ``site/**/*.html`` files (w290 hidden-skip law; repeatable
``--include``/``--exclude`` fnmatch globs over root-relative POSIX paths, w288
law) plus the CSS corpus (every non-hidden ``**/*.css`` under ``--root`` +
``<style>`` blocks inside the scanned HTML) and reports:

- **inline-style census** — every ``style="..."`` attribute counted per file
  (``style_attributes`` total + ``style_by_file`` map); a whitespace-only
  style value is a dead attribute → ``style_empty`` violation.
- **orphan_class** — a class used in HTML but defined NOWHERE in the CSS
  corpus: typo / missing-rule candidate. The violation's file/line is the
  FIRST occurrence; the detail lists up to 5 files (``+N more`` beyond).
- **unused_class** — a class defined in the CSS corpus but never used in any
  scanned HTML: dead-CSS candidate (css-tricks.com/detect-unused-classes-in-html
  law). The documented false-positive hedge: classes added by JS or consumed
  by pages outside the corpus. file/line = definition site.

CSS class extraction law: ``/* comments */``, ``url(...)`` tokens and quoted
strings are blanked first (so ``.5em``, ``@import url("x.css")`` and
``content: ".foo"`` do not leak), then ``\\.[A-Za-z_][A-Za-z0-9_-]*`` —
``.foo:hover`` defines ``foo``; a class counts as defined at its FIRST
definition line (1-based; ``<style>`` blocks get absolute HTML line numbers).

A class defined in an UNLINKED css file still counts as defined (corpus law —
the checker does not trace ``<link>`` graphs).

Violation kinds: ``style_empty`` / ``orphan_class`` / ``unused_class``
(+ ``read_error``) as ``{file, line, kind, detail}`` sorted by
``(file, line, kind, detail)``. Exit code: 0 clean, 2 any violation,
1 operational error. ``--json`` emits
``{root, includes, excludes, html_files, css_files, style_attributes,
style_by_file, used_classes, defined_classes, orphan_classes, unused_classes,
violations, by_kind}``.

Importable API: ``extract_css_classes(text)``, ``extract_css_classes_with_lines(text)``,
``check_styles(styles)``, ``scan(root, includes, excludes)``.
Stdlib-only, read-only, deterministic, CWD-independent. No git, no network.
"""
from __future__ import annotations

import argparse
import fnmatch
import html.parser
import json
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

_CSS_CLASS_RE = re.compile(r"\.[A-Za-z_][A-Za-z0-9_-]*")
_STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_URL_RE = re.compile(r"url\(\s*[^)]*?\s*\)", re.IGNORECASE)
_STRING_RE = re.compile(r'"[^"]*"|\'[^\']*\'')

_MAX_DETAIL_FILES = 5


def _strip_css(css_text: str) -> str:
    """Blank comments (newline-preserving), url(...) tokens and quoted strings."""

    def _blank(m: "re.Match[str]") -> str:
        return "\n" * m.group(0).count("\n")

    text = _COMMENT_RE.sub(_blank, css_text)
    text = _URL_RE.sub("url()", text)
    text = _STRING_RE.sub('""', text)
    return text


def extract_css_classes(text: str) -> Set[str]:
    """Class names defined in CSS ``text`` (comments/urls/strings stripped)."""
    return {m.group(0)[1:] for m in _CSS_CLASS_RE.finditer(_strip_css(text))}


def extract_css_classes_with_lines(text: str) -> Dict[str, int]:
    """``{class: first-definition-line}`` (1-based) over CSS ``text``.

    Prefix the text with ``"\\n" * (start_line - 1)`` to get absolute line
    numbers (the ``<style>``-block law).
    """
    out: Dict[str, int] = {}
    for i, line in enumerate(_strip_css(text).splitlines(), 1):
        for m in _CSS_CLASS_RE.finditer(line):
            out.setdefault(m.group(0)[1:], i)
    return out


def style_blocks_with_lines(raw: str) -> Iterable[Tuple[int, str]]:
    """``(start_line, css_text)`` per ``<style>`` block in raw HTML."""
    for m in _STYLE_BLOCK_RE.finditer(raw):
        yield raw.count("\n", 0, m.start()) + 1, m.group(1)


class _HtmlScan(html.parser.HTMLParser):
    """Collects ``(line, value)`` per ``style`` attribute and ``(line, class)``
    per class token of every ``class`` attribute (HTMLParser lowercases names)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.styles: List[Tuple[int, str]] = []
        self.classes: List[Tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        line = self.getpos()[0]
        for name, value in attrs:
            if name == "style":
                self.styles.append((line, value if value is not None else ""))
            elif name == "class" and value:
                for cls in value.split():
                    self.classes.append((line, cls))


def check_styles(styles: List[Tuple[int, str]], fname: str) -> List[dict]:
    """Violations for one file's style attributes (whitespace-only = dead)."""
    return [
        {"file": fname, "line": line, "kind": "style_empty",
         "detail": "whitespace-only style attribute (dead attribute)"}
        for line, value in styles
        if not value.strip()
    ]


def _iter_files(root: Path, pattern: str, includes: List[str],
                excludes: List[str], subdir: Optional[str]) -> List[Path]:
    inc, exc = includes or [], excludes or []
    out: List[Path] = []
    for p in sorted(root.rglob(pattern)):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if subdir is not None and not rel.startswith(subdir + "/"):
            continue
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        if inc and not any(fnmatch.fnmatchcase(rel, g) for g in inc):
            continue
        if any(fnmatch.fnmatchcase(rel, g) for g in exc):
            continue
        out.append(p)
    return out


def scan(root, includes: Optional[List[str]] = None,
         excludes: Optional[List[str]] = None) -> dict:
    """Scan ``site/**/*.html`` + the CSS corpus under ``root``. Deterministic."""
    root = Path(root)
    inc = list(includes or [])
    exc = list(excludes or [])
    html_files = _iter_files(root, "*.html", inc, exc, "site")
    css_files = _iter_files(root, "*.css", inc, exc, None)

    violations: List[dict] = []
    style_by_file: Dict[str, int] = {}
    total_styles = 0
    used: Dict[str, List[Tuple[str, int]]] = {}
    defined: Dict[str, Tuple[str, int]] = {}

    for p in css_files:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            violations.append({"file": rel, "line": 1, "kind": "read_error",
                               "detail": str(e)})
            continue
        for cls, line in extract_css_classes_with_lines(text).items():
            defined.setdefault(cls, (rel, line))

    for p in html_files:
        rel = p.relative_to(root).as_posix()
        try:
            raw = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            violations.append({"file": rel, "line": 1, "kind": "read_error",
                               "detail": str(e)})
            continue
        parser = _HtmlScan()
        parser.feed(raw)
        parser.close()

        n_styles = 0
        for line, value in parser.styles:
            n_styles += 1
            total_styles += 1
        style_by_file[rel] = n_styles
        violations.extend(check_styles(parser.styles, rel))

        for line, cls in parser.classes:
            used.setdefault(cls, []).append((rel, line))

        for start_line, block in style_blocks_with_lines(raw):
            padded = "\n" * (start_line - 1) + block
            for cls, line in extract_css_classes_with_lines(padded).items():
                defined.setdefault(cls, (rel, line))

    orphan_classes: List[str] = []
    for cls in sorted(used):
        if cls in defined:
            continue
        occ = used[cls]
        files: List[str] = []
        for r, _l in occ:
            if r not in files:
                files.append(r)
        shown = ", ".join(files[:_MAX_DETAIL_FILES])
        if len(files) > _MAX_DETAIL_FILES:
            shown += f" +{len(files) - _MAX_DETAIL_FILES} more"
        orphan_classes.append(cls)
        violations.append({
            "file": occ[0][0], "line": occ[0][1], "kind": "orphan_class",
            "detail": (f'class "{cls}" used in {len(files)} file(s): {shown}'
                       " — not defined in the CSS corpus")})

    unused_classes: List[str] = []
    for cls in sorted(defined):
        if cls in used:
            continue
        rel, line = defined[cls]
        unused_classes.append(cls)
        violations.append({
            "file": rel, "line": line, "kind": "unused_class",
            "detail": (f'class "{cls}" defined in CSS but never used in any'
                       " scanned HTML (dead-CSS candidate; JS-added or"
                       " externally-consumed classes are the documented hedge)")})

    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"], v["detail"]))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1

    return {
        "root": str(root),
        "includes": inc,
        "excludes": exc,
        "html_files": len(html_files),
        "css_files": len(css_files),
        "style_attributes": total_styles,
        "style_by_file": {k: v for k, v in sorted(style_by_file.items())},
        "used_classes": len(used),
        "defined_classes": len(defined),
        "orphan_classes": orphan_classes,
        "unused_classes": unused_classes,
        "violations": violations,
        "by_kind": by_kind,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="portfolio root (default: repo root)")
    ap.add_argument("--include", action="append", default=[],
                    metavar="GLOB",
                    help="repeatable; scan only root-relative paths matching"
                         " this fnmatch glob (* crosses /)")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="repeatable; drop root-relative paths matching this glob")
    ap.add_argument("--json", action="store_true", help="machine-readable payload")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 1

    try:
        payload = scan(root, args.include, args.exclude)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=False))
    else:
        style_files = sum(1 for v in payload["style_by_file"].values() if v)
        print(f"html files: {payload['html_files']}")
        print(f"css files: {payload['css_files']} (+ <style> blocks in html)")
        print(f"style attributes: {payload['style_attributes']}"
              f" ({style_files} file(s) with inline styles)")
        print(f"used classes: {payload['used_classes']}"
              f", defined classes: {payload['defined_classes']}")
        print(f"orphan_class candidates: {len(payload['orphan_classes'])}"
              f", unused_class candidates: {len(payload['unused_classes'])}")
        for v in payload["violations"][:20]:
            print(f"  [{v['kind']}] {v['file']}:{v['line']} — {v['detail']}")
        if len(payload["violations"]) > 20:
            print(f"  ... +{len(payload['violations']) - 20} more")

    return 2 if payload["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
