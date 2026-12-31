#!/usr/bin/env python3
"""Ground numeric benchmark claims in case studies (stdlib only).

A case study is *grounded* when its numeric claims have a source a reader
can open: a header ``**Artifact path:**`` / ``**Repo path:**`` /
``**Interactive HTML companion:**`` link that resolves on disk, plus at
least one markdown table carrying numeric cells in the body. This is
document-level grounding; per-paragraph citation presence is the sibling
``pf_metric_ground_cli.py`` (W83).

Usage: python3 scripts/check_metric_sources.py [dir] [--json]
Exit 0 when every case study is grounded, 1 otherwise.
"""
import argparse
import json
import re
import sys
from pathlib import Path

METRIC_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:%|percent|×|ms\b|GB|MB|TB|tokens?|requests?|"
    r"users?|hours?|days?|minutes?|seconds?|\$|€|£)"
    r"|(?<![\w.])\d{1,3}(?:[.,]\d{3})+|(?<![\w.])\d+\.\d+|(?<![\w.])[1-9]\d{3,}",
    re.I)
FIELD_RE = re.compile(r"^\*\*([^*]+):\*\*\s*(.+)$", re.M)
LINK_RE = re.compile(r"\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def _strip_fences(text):
    out, in_fence = [], None
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if m:
            in_fence = None if in_fence else m.group(1)[0]
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def _header(text):
    """Text before the first ## section."""
    m = re.search(r"^## .+$", text, re.M)
    return text[: m.start()] if m else text

def _resolves(path, value):
    """True when a header path/link value points at an existing file/dir.

    Header paths are repo-root-relative (``runs/...``); companion links
    are relative to the case study's own directory (``../site/...``).
    """
    target = value.strip("`").split()[0]
    if not target or target.startswith(("http:", "https:", "#", "mailto:")):
        return False
    return (path.parent / target).exists() or \
        (path.parent.parent / target).exists()


def _numeric_tables(text):
    """Count markdown tables (header + separator + >=1 row) with a numeric cell."""
    lines = text.splitlines()
    tables, i = 0, 0
    while i < len(lines) - 2:
        if lines[i].lstrip().startswith("|") and \
                re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]) and \
                lines[i + 2].lstrip().startswith("|"):
            if re.search(r"\d", lines[i + 2]):
                tables += 1
            i += 3
        else:
            i += 1
    return tables


def check_case_study(path):
    """Return (failures, stats) for one case study."""
    text = _strip_fences(path.read_text(encoding="utf-8", errors="replace"))
    header = _header(text)
    fields = {m.group(1).lower(): m.group(2).strip()
              for m in FIELD_RE.finditer(header)}
    stats = {"metric_claims": len(METRIC_RE.findall(text)),
             "numeric_tables": _numeric_tables(text)}
    failures = []
    if stats["metric_claims"] == 0:
        failures.append(("claims", "no metric-like numeric claims found"))
    linked = any(_resolves(path, fields[k])
                 for k in ("artifact path", "repo path") if k in fields)
    if not linked:
        linked = any(_resolves(path, href)
                     for href in LINK_RE.findall(header))
    if not linked:
        failures.append(("artifact",
                         "no Artifact/Repo path or companion link resolves"))
    if stats["numeric_tables"] == 0:
        failures.append(("table", "no markdown table with numeric cells"))
    return failures, stats


def check_dir(directory):
    results = {}
    for path in sorted(Path(directory).glob("*.md")):
        results[str(path)] = check_case_study(path)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("directory", nargs="?", default="case-studies")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    results = check_dir(args.directory)
    bad = {k: v for k, v in results.items() if v[0]}
    if args.json:
        print(json.dumps({"checked": len(results),
                          "broken": {k: {"failures": v[0], "stats": v[1]}
                                     for k, v in bad.items()}},
                         indent=2))
    else:
        print(f"case studies checked: {len(results)}")
        for path, (failures, stats) in sorted(bad.items()):
            for field, problem in failures:
                print(f"  {path}: {field}: {problem} "
                      f"(claims={stats['metric_claims']}, "
                      f"numeric_tables={stats['numeric_tables']})")
        print(f"BROKEN ({len(bad)}): "
              + ("all numeric claims cite an artifact path or table"
                 if not bad else "see failures above"))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
