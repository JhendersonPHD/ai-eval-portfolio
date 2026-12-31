#!/usr/bin/env python3
"""Wave 456 — relative-path depth checker (recursive).

Every HTML page under --root (not just top level) has its href/src
references resolved against the page's own directory, so a nested
page's ``../style.css`` is judged from where it actually lives:

  * missing      target file does not exist under the root
  * escapes_root ``../`` climbs above the root (broken at any depth)
  * dir_no_index target is a directory with no index.html

External (http/https), mailto:, tel:, data:, protocol-relative and
bare ``#fragment`` refs are skipped — no network, no clock. Fragments
are stripped before resolution (fragment ids are
check_anchor_fragments.py's job). Percent-escapes are decoded.

Distinct from tools/check_internal_links.py (top-level site/*.html
only) — this one recurses, so case-studies/ and oss-tools/ pages are
covered. Exit 0 clean / 1 findings / 2 read error.

  python3 tools/check_relative_path_depth.py --root site [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKIP_SCHEMES = ("http", "https", "mailto", "tel", "data", "javascript")


class _Refs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag, attrs):
        for key in ("href", "src"):
            value = dict(attrs).get(key)
            if value:
                self.refs.append(value)


def resolve_ref(page: Path, root: Path, ref: str) -> str | None:
    """Return the root-relative target path, or None to skip the ref.

    Raises ValueError when the ref climbs above the root.
    """
    parts = urlsplit(ref)
    if parts.scheme in SKIP_SCHEMES or ref.startswith("//") or not parts.path:
        return None
    target = Path(unquote(parts.path))
    if target.is_absolute():
        return target.relative_to("/").as_posix()
    base = page.parent.relative_to(root)
    joined = (base / target).as_posix()
    # Normalise .. and . segments manually (no filesystem access needed).
    segments: list[str] = []
    for segment in joined.split("/"):
        if segment in ("", "."):
            continue
        if segment == "..":
            if not segments:
                raise ValueError("escapes_root")
            segments.pop()
        else:
            segments.append(segment)
    return "/".join(segments)


def audit_page(page: Path, root: Path) -> list[dict]:
    parser = _Refs()
    parser.feed(page.read_text(encoding="utf-8", errors="ignore"))
    issues = []
    for ref in parser.refs:
        try:
            target = resolve_ref(page, root, ref)
        except ValueError:
            issues.append({"ref": ref, "reason": "escapes_root"})
            continue
        if target is None:
            continue
        full = root / target
        if full.is_dir():
            if not (full / "index.html").is_file():
                issues.append({"ref": ref, "reason": "dir_no_index", "target": target})
        elif not full.is_file():
            issues.append({"ref": ref, "reason": "missing", "target": target})
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"read error: {root} is not a directory", file=sys.stderr)
        return 2
    pages = sorted(root.rglob("*.html"))
    results: dict[str, list[dict]] = {}
    depths: Counter = Counter()
    for page in pages:
        depths[len(page.relative_to(root).parts) - 1] += 1
        issues = audit_page(page, root)
        if issues:
            results[page.relative_to(root).as_posix()] = issues
    if args.json:
        print(json.dumps({"depths": dict(sorted(depths.items())),
                          "pages": len(pages), "issues": results}, indent=1))
    else:
        for name, issues in results.items():
            for issue in issues:
                print(f"{name}: {issue['reason']} {issue['ref']}")
        print(f"checked {len(pages)} page(s) at depths {dict(sorted(depths.items()))}, "
              f"{len(results)} with path issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
