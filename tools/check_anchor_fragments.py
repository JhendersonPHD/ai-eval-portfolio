#!/usr/bin/env python3
"""check_anchor_fragments.py — broken-anchor & fragment-ID checker for
static HTML (et6 wave 305).

Fills the gap ``scripts/check_internal_links.py`` (w282) leaves: that
checker STRIPS ``#fragment`` suffixes and skips bare ``#fragment`` hrefs by
class, so nothing verified that a fragment actually resolves. This checker
validates every internal anchor target against real ``id`` attributes
(HTML5 law) plus legacy ``<a name="...">`` anchors (browsers honor both —
w3.org HTML401 links / MDN a-element reference).

Contract (stdlib-only, read-only, deterministic):
  * Anchor targets of one page = its ``id="..."`` values UNION its
    ``<a name="...">`` values. Word-boundary regexes so ``xhref=`` /
    ``data-id=`` never match (w282 law). Single- and double-quoted, and
    attribute order inside tags, are both parsed.
  * ``href="#frag"`` (same page) MUST resolve in the same page's target
    set. ``href="file.html#frag"``, ``href="/abs.html#frag"`` (root-relative)
    and ``href="../sub/f.html#frag"`` resolve in the TARGET page's set; a
    missing target file is its own kind. A ``?query`` between path and
    fragment is legal and stripped. Percent-escapes in the fragment are
    decoded before matching (``#a%20b`` matches ``id="a b"``).
  * Skips (not violations): bare ``href="#"`` (scroll-to-top), hrefs with
    no ``#`` at all (file-existence is w282's job), and any href with a
    ``scheme://`` or ``mailto:``/``tel:`` prefix (external classes).

Violation kinds (each ``{file, line, kind, detail}``, sorted by
``(file, line, kind)``; ``line`` is the 1-based tag line, 0 when corpus-level):
    anchor_unresolved      — fragment has no matching id/name in target
    target_file_missing    — cross-file fragment points at a missing file
    duplicate_id           — same id defined twice in one page (line = 2nd+)
    read_error             — page unreadable (line 0)

Exit codes: 0 = clean, 2 = violations found, 1 = usage/IO error.

CLI:
    --root PATH      HTML root (default: portfolio ``site/``)
    --json           print JSON payload
                     {root, includes, excludes, files, anchors,
                      violations, by_kind}
    --include GLOB   repeatable; scan only root-relative fnmatch globs
    --exclude GLOB   repeatable; drop root-relative fnmatch globs

Importable API: ``collect_targets(html_text)``, ``collect_anchors(html_text)``,
``scan(root, includes, excludes)``. No git, no network, no writes.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[1]  # portfolio root
DEFAULT_ROOT = REPO / "site"

_ID_RE = re.compile(r"""(?<![\w-])\bid=["']([^"']*)["']""", re.I)
_NAME_RE = re.compile(r"""(?<![\w-])\bname=["']([^"']*)["']""")
_A_TAG_RE = re.compile(r"<a\b[^>]*>", re.I)
_HREF_RE = re.compile(r"""\bhref=["']([^"']*)["']""", re.I)
_SCHEME_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def collect_targets(html_text: str) -> set:
    """Anchor targets of one page: every ``id`` value UNION every
    ``<a name>`` value (empty strings ignored)."""
    targets = {v for v in _ID_RE.findall(html_text) if v}
    for m in _A_TAG_RE.finditer(html_text):
        nm = _NAME_RE.search(m.group(0))
        if nm and nm.group(1):
            targets.add(nm.group(1))
    return targets


def collect_anchors(html_text: str) -> List[Tuple[int, str]]:
    """(1-based line, raw href) for every href in the page."""
    out: List[Tuple[int, str]] = []
    for m in _HREF_RE.finditer(html_text):
        out.append((_line_of(html_text, m.start()), m.group(1)))
    return out


def _violation(file: str, line: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"file": file, "line": line, "kind": kind, "detail": detail}


def _split_fragment(href: str) -> Optional[Tuple[str, str]]:
    """(path_part, decoded_fragment) or None when the href is not an
    internal anchor link (no ``#``, empty fragment, or external scheme)."""
    if "#" not in href:
        return None
    path, frag = href.split("#", 1)
    if not frag:
        return None  # bare "#" scroll-to-top
    if _SCHEME_RE.match(href):
        return None  # http(s)://, //cdn, mailto:, tel:, data:, ...
    path = path.split("?", 1)[0]  # strip ?query between path and fragment
    return path, unquote(frag)


def _resolve_target_file(href_path: str, source_rel: str, root: Path) -> Path:
    if href_path.startswith("/"):
        return root / href_path.lstrip("/")
    return (root / source_rel).parent / href_path


def _check_page(
    rel: str, text: str, root: Path, cache: Dict[str, set],
    violations: List[Dict[str, Any]],
) -> None:
    targets = collect_targets(text)

    # duplicate-id law: first definition wins, every repeat is a violation
    seen: Dict[str, int] = {}
    for m in _ID_RE.finditer(text):
        v = m.group(1)
        if not v:
            continue
        if v in seen:
            violations.append(_violation(
                rel, _line_of(text, m.start()), "duplicate_id",
                f"id {v!r} first defined at line {seen[v]}"))
        else:
            seen[v] = _line_of(text, m.start())

    for line, href in collect_anchors(text):
        split = _split_fragment(href)
        if split is None:
            continue
        href_path, frag = split
        if not href_path:
            ok = frag in targets  # same-page fragment
            target_rel = rel
        else:
            tf = _resolve_target_file(href_path, rel, root)
            target_rel = tf.relative_to(root).as_posix()
            if not tf.is_file():
                violations.append(_violation(
                    rel, line, "target_file_missing",
                    f"{href!r} points at missing file {target_rel}"))
                continue
            if target_rel not in cache:
                try:
                    cache[target_rel] = collect_targets(
                        tf.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    cache[target_rel] = set()
            ok = frag in cache[target_rel]
        if not ok:
            where = "" if target_rel == rel else f" (in {target_rel})"
            violations.append(_violation(
                rel, line, "anchor_unresolved",
                f"fragment {frag!r} has no matching id/name{where}"))


def iter_html(root: Path, includes: List[str], excludes: List[str]) -> List[Path]:
    files: List[Path] = []
    for p in sorted(root.rglob("*.html")):
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")[:-1]):
            continue
        if includes and not any(fnmatch.fnmatch(rel, g) for g in includes):
            continue
        if any(fnmatch.fnmatch(rel, g) for g in excludes):
            continue
        files.append(p)
    return files


def scan(root: Path,
         includes: Optional[List[str]] = None,
         excludes: Optional[List[str]] = None) -> Dict[str, Any]:
    """Full-corpus anchor scan. Returns the JSON payload dict."""
    includes = includes or []
    excludes = excludes or []
    files = iter_html(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    anchors = 0
    cache: Dict[str, set] = {}
    for p in files:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            violations.append(_violation(rel, 0, "read_error", str(exc)))
            continue
        _check_page(rel, text, root, cache, violations)
        anchors += sum(1 for _, h in collect_anchors(text)
                       if _split_fragment(h) is not None)
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": includes,
        "excludes": excludes,
        "files": len(files),
        "anchors": anchors,
        "violations": violations,
        "by_kind": by_kind,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Broken-anchor & fragment-ID checker: every internal "
                    "#fragment href must resolve to a real id/<a name> target")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--include", action="append", default=[], metavar="GLOB")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"error: --root is not a directory: {args.root}", file=sys.stderr)
        return 1

    payload = scan(args.root, args.include, args.exclude)
    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        for v in payload["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(f"\n{payload['files']} files scanned, "
              f"{payload['anchors']} anchor hrefs checked, "
              f"{len(payload['violations'])} violations "
              f"({json.dumps(payload['by_kind'], sort_keys=True)})")
    return 2 if payload["violations"] else 0
if __name__ == "__main__":
    sys.exit(main())
