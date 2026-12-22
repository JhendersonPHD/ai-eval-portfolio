#!/usr/bin/env python3
"""check_xml_feeds.py — sitemap.xml + feed.xml well-formedness & URL-law
validator for ai-eval-portfolio (et6 wave 294).

Contract (stdlib-only, read-only, deterministic):
  Two fixed targets under ``--root`` (default: portfolio ``site/``):
    * ``sitemap.xml`` — a ``urlset`` (sitemaps.org protocol) whose ``<url>``
      entries each carry a non-empty ``<loc>`` that is an ABSOLUTE ``https://``
      URL (sitemaps.org/protocol.html), unique across the file.
    * ``feed.xml`` — an Atom ``feed`` (RFC 4287) whose ``<entry>`` elements
      each carry a non-empty unique ``<id>`` (the entry's canonical URL,
      https scheme) and whose ``<link href>`` values (when present) are
      https.

Violation kinds (each ``{file, line, kind, detail}``, sorted by
``(file, line, kind)``; ``line`` = 1-based element line via raw-text lookup,
0 when the surface itself is missing):
    target_missing  (target file absent; line 0)
    parse_error     (XML not well-formed; line/col from the parser)
    wrong_root      (root element is not urlset/feed as the target demands)
    no_entries      (zero <url>/<entry> elements — empty corpus is a violation)
    url_missing     (<url> without <loc>; <entry> without <id>)
    url_empty       (loc/id present but whitespace-only)
    url_not_https   (loc/id value lacks the https:// scheme — canonical-URL law)
    duplicate_url   (second occurrence of the same decoded loc/id value;
                     line = the SECOND occurrence; entity-decoded comparison,
                     so ``a&amp;b`` and ``a&b`` collide)
    link_empty      (Atom entry <link> without href or with blank href)
    link_not_https  (Atom entry <link href> lacks https://)

Exit codes: 0 = clean, 2 = violations, 1 = bad --root.

CLI:
    --root PATH     XML root (default: portfolio ``site/``)
    --json          print the JSON payload
                    {root, includes, excludes, files, entries, violations,
                     by_kind}
    --include GLOB  repeatable; scan only root-relative paths matching this
                    fnmatch glob (``*`` crosses ``/``)
    --exclude GLOB  repeatable; drop root-relative paths matching this glob

Importable API: ``check_xml(text, fname)``, ``scan(root, includes, excludes)``.
No git, no network, no writes.
"""
from __future__ import annotations

import argparse
import fnmatch
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]  # portfolio root
DEFAULT_ROOT = REPO / "site"

# target file -> (expected root local name, entries local name)
TARGETS: Dict[str, Tuple[str, str]] = {
    "sitemap.xml": ("urlset", "url"),
    "feed.xml": ("feed", "entry"),
}

_TAG_LINE_RE_CACHE: Dict[str, "re.Pattern[str]"] = {}


def _tag_re(tag: str) -> re.Pattern:
    """Regex matching ``<tag ...>value</tag>`` (capture = raw value)."""
    rx = _TAG_LINE_RE_CACHE.get(tag)
    if rx is None:
        rx = re.compile(
            rf"<{tag}\b[^>]*>([^<]*)</{tag}>", re.I)
        _TAG_LINE_RE_CACHE[tag] = rx
    return rx


def _value_lines(raw_text: str, tag: str, value: str) -> List[int]:
    """1-based lines of every ``<tag>`` whose ENTITY-DECODED text == value."""
    out: List[int] = []
    for m in _tag_re(tag).finditer(raw_text):
        if html.unescape(m.group(1)) == value:
            out.append(raw_text.count("\n", 0, m.start()) + 1)
    return out


def _local(tag: str) -> str:
    return tag.rpartition("}")[2]


def check_xml(text: str, fname: str) -> Tuple[List[Dict[str, Any]], int]:
    """Return (violations, entries) for one target file's XML text.

    ``entries`` counts the target's entry elements (``<url>``/``<entry>``)
    found by the ET walk; ``-1`` when the file did not parse.
    """
    root_kind, entry_kind = TARGETS.get(fname, ("urlset", "url"))
    violations: List[Dict[str, Any]] = []

    def viol(line: int, kind: str, detail: str) -> None:
        violations.append({"file": fname, "line": line, "kind": kind,
                           "detail": detail})

    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        viol(e.position[0] if e.position else 0, "parse_error",
             f"{e.msg} (line {e.position[0]}, column {e.position[1]})")
        return violations, -1

    if _local(root.tag) != root_kind:
        viol(1, "wrong_root", f"root element is <{_local(root.tag)}>, "
                              f"expected <{root_kind}>")
        return violations, 0

    entries = 0
    seen: Dict[str, int] = {}
    for el in root.iter():
        if _local(el.tag) != entry_kind:
            continue
        entries += 1
        if entry_kind == "url":
            _check_url_el(el, text, seen, viol)
        else:
            _check_entry_el(el, text, seen, viol)
    if entries == 0:
        viol(1, "no_entries", f"zero <{entry_kind}> elements in file")
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    return violations, entries


def _check_url_el(el: ET.Element, raw: str, seen: Dict[str, int],
                  viol) -> None:
    loc = next((c for c in el if _local(c.tag) == "loc"), None)
    if loc is None:
        viol(0, "url_missing", "<url> has no <loc> child")
        return
    value = (loc.text or "").strip()
    if not value:
        lines = _value_lines(raw, "loc", html.unescape(loc.text or ""))
        viol(lines[0] if lines else 0, "url_empty", "<loc> is empty")
        return
    lines = _value_lines(raw, "loc", value)
    line = lines[0] if lines else 0
    if not value.startswith("https://"):
        viol(line, "url_not_https", f"loc lacks https:// scheme: {value!r}")
    n = seen.get(value, 0)
    if n:
        dup_lines = _value_lines(raw, "loc", value)
        viol(dup_lines[-1] if len(dup_lines) > 1 else line, "duplicate_url",
             f"duplicate loc (occurrence {n + 1}): {value!r}")
    else:
        seen[value] = 1


def _check_entry_el(el: ET.Element, raw: str, seen: Dict[str, int],
                    viol) -> None:
    ident = next((c for c in el if _local(c.tag) == "id"), None)
    if ident is None:
        viol(0, "url_missing", "<entry> has no <id> child")
    else:
        value = (ident.text or "").strip()
        if not value:
            lines = _value_lines(raw, "id", html.unescape(ident.text or ""))
            viol(lines[0] if lines else 0, "url_empty", "<id> is empty")
        else:
            lines = _value_lines(raw, "id", value)
            line = lines[0] if lines else 0
            if not value.startswith("https://"):
                viol(line, "url_not_https",
                     f"entry id lacks https:// scheme: {value!r}")
            n = seen.get(value, 0)
            if n:
                dup_lines = _value_lines(raw, "id", value)
                viol(dup_lines[-1] if len(dup_lines) > 1 else line,
                     "duplicate_url",
                     f"duplicate id (occurrence {n + 1}): {value!r}")
            else:
                seen[value] = 1
    for link in el:
        if _local(link.tag) != "link":
            continue
        href = (link.get("href") or "").strip()
        if not href:
            viol(0, "link_empty", "<entry> <link> has no href")
        elif not href.startswith("https://"):
            viol(0, "link_not_https", f"link href lacks https://: {href!r}")


def iter_targets(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> List[str]:
    """The two target names under ``root`` surviving include/exclude globs.

    ``includes``/``excludes``: fnmatch globs over root-relative POSIX paths
    (``*`` crosses ``/``); a target survives iff it matches >=1 include (or
    no include given) and no exclude. Deterministic fixed order.
    """
    inc = includes or []
    exc = excludes or []
    out: List[str] = []
    for name in TARGETS:
        if inc and not any(fnmatch.fnmatchcase(name, g) for g in inc):
            continue
        if any(fnmatch.fnmatchcase(name, g) for g in exc):
            continue
        out.append(name)
    return out


def scan(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Scan the two fixed XML targets read-only; return the measurement dict."""
    names = iter_targets(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    entries: Dict[str, int] = {}
    scanned = 0
    for name in names:
        fp = root / name
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            violations.append({"file": name, "line": 0,
                               "kind": "target_missing",
                               "detail": "unreadable or absent"})
            entries[name] = -1
            continue
        vs, n = check_xml(text, name)
        violations.extend(vs)
        entries[name] = n
        scanned += 1
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    vkind: Dict[str, int] = {}
    for v in violations:
        vkind[v["kind"]] = vkind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": list(includes or []),
        "excludes": list(excludes or []),
        "files": scanned,
        "entries": {name: entries.get(name, -1) for name in names},
        "violations": violations,
        "by_kind": dict(sorted(vkind.items())),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="XML root (default: portfolio site/)",
    )
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument(
        "--include", action="append", default=[], metavar="GLOB",
        help="repeatable; scan only root-relative paths matching this "
        "fnmatch glob (* crosses /)",
    )
    ap.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB",
        help="repeatable; drop root-relative paths matching this fnmatch glob",
    )
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"not a directory: {args.root}", file=sys.stderr)
        return 1
    result = scan(args.root, args.include, args.exclude)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for v in result["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(
            f"files={result['files']} entries={result['entries']} "
            f"violations={len(result['violations'])} "
            f"by_kind={result['by_kind']}"
        )
    return 2 if result["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
