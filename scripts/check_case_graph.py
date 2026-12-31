#!/usr/bin/env python3
"""Case-study link-graph verifier (pure Python, stdlib only).

Every ``case-studies/*.md`` must link cleanly:
  * back to the index (``../docs/INDEX.md``, anchor allowed),
  * to at least one neighbor surface: a ``../site/*.html`` page and a
    ``../docs/*.md`` doc other than the index,
  * every relative link resolves to an existing file (anchors stripped),
  * no self-links.
Sibling ``case-study-*.md`` edges are reported in the summary; a dangling
sibling edge is a broken relative link like any other.

Usage: python3 scripts/check_case_graph.py [--root case-studies] [--json]
Exit 0 clean, 1 drift, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_EXTERNAL = ("http://", "https://", "mailto:", "#", "tel:")


def extract_links(text):
    """Markdown link targets, skipping fenced code blocks."""
    links, in_fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            links.extend(_LINK.findall(line))
    return links


def check_file(path, root):
    """Return (issues, sibling_edges) for one case-study file."""
    issues, edges = [], []
    links = extract_links(path.read_text(encoding="utf-8", errors="replace"))
    if not any(l.startswith("../docs/INDEX.md") for l in links):
        issues.append("missing link back to ../docs/INDEX.md")
    if not any(l.startswith("../site/") for l in links):
        issues.append("missing link to a ../site/ neighbor page")
    if not any(l.startswith("../docs/") and not l.startswith("../docs/INDEX.md")
               for l in links):
        issues.append("missing link to a ../docs/ neighbor doc")
    for target in links:
        if target.startswith(_EXTERNAL):
            continue
        rel = target.split("#", 1)[0]
        if not rel:
            continue
        if rel == path.name:
            issues.append(f"self-link: {target}")
        if rel.startswith("case-study-") and rel.endswith(".md"):
            edges.append(rel)
        if not (path.parent / rel).resolve().exists():
            issues.append(f"broken link: {target}")
    return issues, edges


def check_tree(root):
    """Return (issues_by_file, sibling_edge_count) for root/*.md."""
    issues_by_file, edges = {}, 0
    for path in sorted(root.glob("*.md")):
        issues, file_edges = check_file(path, root)
        edges += len(file_edges)
        if issues:
            issues_by_file[path.name] = issues
    return issues_by_file, edges


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None,
                    help="case-studies dir (default: repo/case-studies)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    root = (args.root or repo / "case-studies").resolve()
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 2
    issues_by_file, edges = check_tree(root)
    files = sorted(root.glob("*.md"))
    if args.json:
        print(json.dumps({"files": len(files), "sibling_edges": edges,
                          "issues": issues_by_file}, indent=2))
    elif issues_by_file:
        for name, issues in issues_by_file.items():
            for issue in issues:
                print(f"{name}: {issue}")
        print(f"checked {len(files)} case studies, "
              f"{len(issues_by_file)} with issues, {edges} sibling edges")
    else:
        print(f"checked {len(files)} case studies, 0 issues, "
              f"{edges} sibling edges")
    return 1 if issues_by_file else 0


if __name__ == "__main__":
    raise SystemExit(main())
