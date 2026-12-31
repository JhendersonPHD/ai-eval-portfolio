#!/usr/bin/env python3
"""Wave 255 (2026-12-24) — Markdown relative-link + heading-depth auditor.

Read-only stdlib CLI for the portfolio docs/case-study tree. Two laws:

  L1 broken_relative_link  a CommonMark inline link whose target is a
     relative path (no scheme, not a bare #anchor, not mailto/tel) that
     does not resolve on disk. Resolution mirrors the repo convention in
     check_internal_links.py: page-relative first, then root-relative
     against --root. A resolved target
     outside the root is reported as L2 escapes_root instead of silently
     failing.
  L3 heading_jump          an ATX heading whose level increases by more
     than 1 over the previous heading (h1 -> h3). Setext headings are
     skipped (fence-safe detection is not worth it here); a document
     whose first heading is not h1 gets advisory A1.

Fenced code blocks (``` and ~~~) are skipped so example links and fake
headings inside code never count. Link reference definitions and image
links (leading !) are excluded. Query strings and #fragments are stripped
before the disk check (?case=cs25 -> playground.html), so an existing
page with parameters is not reported as broken.

Exit codes (repo convention): 0 clean, 1 findings (broken/escape/jump),
2 usage/IO error. Schema: l3-portfolio/docs-link-heading-audit/v1.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_TARGETS = ("docs", "case-studies")

SCHEMA = "l3-portfolio/docs-link-heading-audit/v1"

# scheme:// or mailto:/tel: -> external, never file-checked
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
# inline link: [text](dest) with optional <...> and "title"; images (![]) pre-filtered
_LINK_RE = re.compile(r"\[[^\]]*\]\(\s*(<[^>\n]*>|[^)\s]+)(?:\s+[\"'][^)]*[\"'])?\s*\)")
# ATX heading, capped at level 6 by the grammar
_ATX_RE = re.compile(r"^(#{1,6})(\s+\S.*)?\s*$")
_FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})")
# reference-definition line: [label]: dest — not a clickable link
_REFDEF_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*\S")
# trailing empty path component: dir/ or dir/#frag -> directory, not a file
_TRAILING_EMPTY_RE = re.compile(r"/(?:#|$)")


def _strip_fence_marker(line: str) -> Optional[str]:
    m = _FENCE_RE.match(line)
    if not m:
        return None
    return m.group(2)[0]  # backtick or tilde


def scan_markdown(text: str) -> Tuple[List[Tuple[int, str]], List[Tuple[int, int]]]:
    """Return (links, headings) as (line_no, dest) and (line_no, level),
    with fenced-code content excluded."""
    links: List[Tuple[int, str]] = []
    headings: List[Tuple[int, int]] = []
    fence: Optional[str] = None
    for n, raw in enumerate(text.splitlines(), 1):
        marker = _strip_fence_marker(raw)
        if fence is not None:
            if marker == fence:
                fence = None
            continue
        if marker is not None:
            fence = marker
            continue
        hm = _ATX_RE.match(raw)
        if hm:
            headings.append((n, len(hm.group(1))))
        if _REFDEF_RE.match(raw):
            continue
        # walk link candidates, dropping images: a '[' preceded by '!' is
        # an image, not a link
        for m in _LINK_RE.finditer(raw):
            if m.start() > 0 and raw[m.start() - 1] == "!":
                continue
            dest = m.group(1)
            if dest.startswith("<") and dest.endswith(">"):
                dest = dest[1:-1]
            links.append((n, dest))
    return links, headings


def classify_dest(dest: str) -> str:
    """external | anchor | file | empty."""
    d = dest.strip()
    if not d:
        return "empty"
    if d.startswith("#"):
        return "anchor"
    if _SCHEME_RE.match(d):
        return "external"
    return "file"


def check_file(path: Path, root: Path) -> List[Dict[str, Any]]:
    """All L1/L2 findings in one markdown file. Raises OSError upward."""
    text = path.read_text(encoding="utf-8", errors="replace")
    links, _ = scan_markdown(text)
    findings: List[Dict[str, Any]] = []
    page_dir = path.parent
    rel = str(path.relative_to(root)) if _under(path, root) else str(path)
    for line_no, dest in links:
        kind = classify_dest(dest)
        if kind != "file":
            continue
        target = re.split(r"[#?]", dest, 1)[0]
        if not target or _TRAILING_EMPTY_RE.search(target):
            continue  # bare anchor after strip, or directory target
        candidates = [(page_dir / target).resolve()]
        candidates.append((root / target).resolve())
        hit = next((c for c in candidates if c.exists()), None)
        if hit is None:
            findings.append({"code": "L1_broken_relative_link",
                             "file": rel, "line": line_no, "dest": dest})
        elif not _under(hit, root):
            findings.append({"code": "L2_escapes_root",
                             "file": rel, "line": line_no, "dest": dest})
    return findings


def check_headings(path: Path, root: Path) -> List[Dict[str, Any]]:
    """L3 heading-jump findings (and A1 first-heading advisory) for one file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    _, headings = scan_markdown(text)
    rel = str(path.relative_to(root)) if _under(path, root) else str(path)
    out: List[Dict[str, Any]] = [{"_advisory": True, "code": "A1_no_h1",
                                  "file": rel, "line": headings[0][0],
                                  "level": headings[0][1]}] \
        if headings and headings[0][1] != 1 else []
    prev = 0
    for line_no, level in headings:
        if prev and level > prev + 1:
            out.append({"code": "L3_heading_jump", "file": rel, "line": line_no,
                        "from": prev, "to": level})
        prev = level
    return out


def _under(p: Path, root: Path) -> bool:
    try:
        p.relative_to(root)
        return True
    except ValueError:
        return False


def iter_files(paths: List[Path], root: Path) -> List[Path]:
    """Expand dirs to sorted *.md/*.markdown; drop this script's own tree noise."""
    out: List[Path] = []
    for p in paths:
        if p.is_dir():
            out.extend(sorted(x for x in p.rglob("*")
                              if x.suffix.lower() in (".md", ".markdown")
                              and x.is_file()))
        elif p.is_file():
            out.append(p)
    return out


def audit(files: List[Path], root: Path) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    n_files = 0
    n_links = 0
    n_headings = 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        links, headings = scan_markdown(text)
        n_files += 1
        n_links += sum(1 for _, d in links if classify_dest(d) == "file")
        n_headings += len(headings)
        for item in check_file(f, root) + check_headings(f, root):
            (advisories if item.pop("_advisory", False) else findings).append(item)
    return {
        "schema_version": SCHEMA,
        "root": str(root),
        "files": n_files,
        "file_relative_links": n_links,
        "headings": n_headings,
        "findings": findings,
        "advisories": advisories,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", default=None,
                    help="files/dirs to audit (default: docs/ case-studies/ under --root)")
    ap.add_argument("--root", default=str(REPO),
                    help="root for root-relative resolution + escape boundary")
    ap.add_argument("--json", action="store_true", help="emit schema JSON on stdout")
    ap.add_argument("--out-json", default=None, help="write schema JSON to this path")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="A1_no_h1 counts as a finding (rc 1)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"root not a directory: {root}", file=sys.stderr)
        return 2
    raw_paths = [Path(p) for p in args.paths] if args.paths else \
        [root / d for d in DEFAULT_TARGETS]
    missing = [str(p) for p in raw_paths if not p.exists()]
    if missing:
        for m in missing:
            print(f"input not found: {m}", file=sys.stderr)
        return 2
    files = iter_files(raw_paths, root)
    try:
        result = audit(files, root)
    except OSError as exc:
        print(f"read error: {exc}", file=sys.stderr)
        return 2

    findings = result["findings"]
    advisories = result["advisories"]
    if args.strict_advisories:
        findings.extend(advisories)
        advisories = []

    payload = {**result, "findings": findings, "advisories": advisories}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item['code']} {item['file']}:{item['line']}"
                  + (f" -> {item['dest']}" if "dest" in item else
                     f" (h{item.get('from', item.get('level'))} -> h{item.get('to', '-')})"))
        for item in advisories:
            print(f"ADVISORY {item['code']} {item['file']}:{item['line']} "
                  f"first heading is h{item['level']}")
        print(f"files={payload['files']} links={payload['file_relative_links']} "
              f"headings={payload['headings']} findings={len(findings)} "
              f"advisories={len(advisories)}")
    if args.out_json:
        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2)
                            + "\n", encoding="utf-8")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
