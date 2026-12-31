#!/usr/bin/env python3
"""Case-study citation counter (pure Python, stdlib only).

Per ``case-studies/*.md``: count grounded artifact paths (repo-relative
``runs/``, ``docs/``, ``site/``, ``notes/``, ``state/``, ``case-studies/``
paths that exist on disk, anchors and ``:line-range`` suffixes stripped)
and external HTTPS references (unique URLs, trailing punctuation
stripped). Linter: every case study needs >= --min-grounded grounded
artifacts (default 1); dangling paths and HTTPS counts are reported.

Usage: python3 scripts/count_citations.py [--root case-studies]
        [--min-grounded 1] [--json]
Exit 0 clean, 1 drift, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_PATH = re.compile(r"(?:\.\./)?((?:runs|docs|site|notes|state|"
                   r"case-studies)/[^\s`\)\]\}]+)")
_HTTPS = re.compile(r"https://[^\s`\)\]\}]+")
_LINE_RANGE = re.compile(r":\d+(?:-\d+)?$")


def normalize_path(raw):
    """Strip trailing punctuation, #anchor, and :line-range suffixes."""
    path = raw.rstrip(".,;:")
    path = path.split("#", 1)[0]
    return _LINE_RANGE.sub("", path)


def count_file(path, repo):
    """Citation counts for one case-study file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    artifacts = {normalize_path(p) for p in _PATH.findall(text)}
    grounded = sorted(a for a in artifacts if (repo / a).exists())
    dangling = sorted(a for a in artifacts if a not in grounded)
    https = sorted({u.rstrip(".,;:") for u in _HTTPS.findall(text)})
    return {
        "file": path.name,
        "artifact_paths": len(artifacts),
        "grounded_artifacts": len(grounded),
        "dangling_artifacts": dangling,
        "external_https": len(https),
        "external_urls": https,
    }


def count_tree(root, repo, min_grounded=1):
    """Return (rows, issues) for root/*.md sorted by filename."""
    rows, issues = [], []
    for path in sorted(root.glob("*.md")):
        row = count_file(path, repo)
        rows.append(row)
        if row["grounded_artifacts"] < min_grounded:
            issues.append(f"{path.name}: {row['grounded_artifacts']} grounded "
                          f"artifacts < {min_grounded}")
    return rows, issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None,
                    help="case-studies dir (default: repo/case-studies)")
    ap.add_argument("--min-grounded", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    root = (args.root or repo / "case-studies").resolve()
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 2
    rows, issues = count_tree(root, repo, args.min_grounded)
    if args.json:
        print(json.dumps({
            "files": len(rows),
            "total_grounded": sum(r["grounded_artifacts"] for r in rows),
            "total_external_https": sum(r["external_https"] for r in rows),
            "issues": issues, "rows": rows}, indent=2))
    elif issues:
        for issue in issues:
            print(issue)
        print(f"checked {len(rows)} case studies, {len(issues)} issues")
    else:
        print(f"checked {len(rows)} case studies, "
              f"{sum(r['grounded_artifacts'] for r in rows)} grounded "
              f"artifacts, {sum(r['external_https'] for r in rows)} "
              f"external HTTPS refs, 0 issues")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
