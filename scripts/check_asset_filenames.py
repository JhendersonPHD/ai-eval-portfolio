#!/usr/bin/env python3
"""check_asset_filenames.py — static-asset filename hygiene checker (spaces / case collisions / non-ASCII).

Wave-300 et6 l7 repo hygiene. Pure stdlib (os/fnmatch/json), zero deps,
read-only: walks every non-hidden FILE under a target directory (a media dir
by convention) and flags filename hygiene problems that break static-URL
routing, Windows/macOS checkouts and case-insensitive filesystems (see
jamessimas.com/posts/2025/git-fixing-filename-case-insensitive-fs).

Laws (pinned by test_check_asset_filenames.py):
  * space law — ANY path segment of the root-relative POSIX path (parents
    included, not just the basename) containing a space → kind ``space``;
    ONE violation per file per kind; detail names the FIRST offending
    segment (a space in a parent dir breaks the URL just as much).
  * non-ASCII law — same per-segment scope; any non-ASCII codepoint →
    kind ``non_ascii``; detail names the segment + counts the offending
    codepoints. No NFC normalization — codepoints count as they are on disk.
  * case-collision law — two or more files in the SAME directory whose
    basenames are equal under ``str.lower()`` (extension case included:
    ``Photo.JPG`` collides with ``photo.jpg``) → kind ``case_collision``
    for EVERY member of the group (all-members law); detail lists the
    siblings and their directory. Exact-identical names cannot collide
    (one directory entry).
  * per-directory collision scope — the same basename in different
    directories never collides.
  * w290 hidden-dir skip; w288 repeatable --include/--exclude fnmatch over
    root-relative POSIX paths.
  * violations {file,kind,token,detail} sorted (file,kind,token); NO line
    concept — these are filenames, not text (payload deviation from the
    w299 line-based linters, documented).
  * rc law — 0 clean / 2 violations / 1 usage-IO.  --json prints the payload.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from collections import Counter
from typing import Any, Dict, List, Tuple

KINDS = ("space", "non_ascii", "case_collision")


def iter_files(root: str, includes: List[str],
               excludes: List[str]) -> List[str]:
    """All non-hidden files under root (w290 skip), include/exclude filtered
    (w288 law) over root-relative POSIX paths; sorted deterministic."""
    out: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for fn in sorted(filenames):
            if fn.startswith("."):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn),
                                  root).replace(os.sep, "/")
            if includes and not any(fnmatch.fnmatch(rel, p)
                                    for p in includes):
                continue
            if any(fnmatch.fnmatch(rel, p) for p in excludes):
                continue
            out.append(rel)
    return sorted(out)


def scan_paths(rels: List[str]) -> List[Dict[str, Any]]:
    """Per-segment space/non-ASCII laws + per-directory case-collision law.
    Returns violations sorted (file, kind, token)."""
    out: List[Dict[str, Any]] = []
    groups: Dict[Tuple[str, str], List[str]] = {}
    for rel in rels:
        parts = rel.split("/")
        for seg in parts:
            if " " in seg:
                out.append({"file": rel, "kind": "space", "token": rel,
                            "detail": "space in path segment %r" % seg})
                break
        for seg in parts:
            bad = [c for c in seg if ord(c) > 127]
            if bad:
                out.append({"file": rel, "kind": "non_ascii", "token": rel,
                            "detail": "non-ASCII %d codepoint(s) in segment "
                                      "%r: %s" % (len(bad), seg,
                                                  "".join(bad))})
                break
        d, _, b = rel.rpartition("/")
        groups.setdefault((d, b.lower()), []).append(rel)
    for (_d, _low), members in groups.items():
        if len(members) > 1:
            for rel in sorted(members):
                sibs = sorted(x for x in members if x != rel)
                out.append({"file": rel, "kind": "case_collision",
                            "token": rel,
                            "detail": "collides with %s in %s"
                                      % (", ".join(sibs), _d or ".")})
    out.sort(key=lambda v: (v["file"], v["kind"], v["token"]))
    return out


def scan(root: str, includes: List[str], excludes: List[str]) -> Dict[str, Any]:
    rels = iter_files(root, includes, excludes)
    violations = scan_paths(rels)
    by_kind = Counter(v["kind"] for v in violations)
    return {
        "root": str(root),
        "includes": list(includes),
        "excludes": list(excludes),
        "files": len(rels),
        "violations": violations,
        "by_kind": dict(sorted(by_kind.items())),
    }


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_asset_filenames",
        description="Static-asset filename hygiene: per-segment spaces / "
                    "non-ASCII + same-directory case-collision law. "
                    "rc 0/2/1.")
    ap.add_argument("root", help="target media directory")
    ap.add_argument("--include", action="append", default=[],
                    metavar="GLOB",
                    help="repeatable fnmatch over root-relative paths "
                         "(default: all non-hidden files)")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="repeatable fnmatch (w288 law)")
    ap.add_argument("--json", action="store_true",
                    help="print the scan payload as JSON")
    args = ap.parse_args(argv)

    root = args.root
    if not os.path.isdir(root):
        print("check_asset_filenames: root not a directory: %s" % root,
              file=sys.stderr)
        return 1
    try:
        res = scan(root, list(args.include), list(args.exclude))
    except OSError as e:
        print("check_asset_filenames: %s" % e, file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        nv = len(res["violations"])
        print("check_asset_filenames: %d files · %d violation%s"
              % (res["files"], nv, "" if nv == 1 else "s"))
        for v in res["violations"]:
            print("%s: %s: %s" % (v["file"], v["kind"], v["detail"]))
        if res["by_kind"]:
            print("by kind: " + ", ".join("%s=%d" % kv
                                          for kv in res["by_kind"].items()))
    return 2 if res["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())