#!/usr/bin/env python3
"""Standalone SVG accessibility title audit (stdlib only).

Audits ``.svg`` files (paths, directories, or glob patterns) as strict
XML: root must be ``<svg>`` with ``role="img"`` (or ``aria-hidden="true"``
for decorative art), and a non-empty accessible name from ``aria-label``
or a direct ``<title>`` child. Flags missing/empty/placeholder names,
multiple ``<title>`` elements, label-vs-title mismatches, and strict L3
air-gap leaks. Exit 0/1/2, --json/--out.
"""
import argparse
import glob
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SCHEMA = "l3-portfolio/svg-title-audit/v1"
_PLACEHOLDERS = {"image", "chart", "svg", "untitled", "graphic", "diagram",
                 "plot", "figure", "placeholder"}


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _text(elem):
    return " ".join("".join(elem.itertext()).split())


def audit_svg_text(text, name):
    """Audit one SVG document string; return a per-file row."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return {"id": name, "ok": False,
                "issues": [{"kind": "invalid_xml", "detail": str(exc)}],
                "label": None, "title": None}
    issues = []
    if _local(root.tag) != "svg":
        issues.append({"kind": "not_svg", "detail": f"root is <{_local(root.tag)}>"})
    label = (root.get("aria-label") or "").strip()
    titles = [c for c in root if _local(c.tag) == "title"]
    title_text = _text(titles[0]) if titles else None
    decorative = (root.get("aria-hidden") or "").strip().lower() == "true"
    if not decorative and (root.get("role") or "").strip().lower() != "img":
        issues.append({"kind": "missing_role",
                       "detail": 'root needs role="img" (or aria-hidden="true")'})
    if len(titles) > 1:
        issues.append({"kind": "multiple_titles", "detail": f"{len(titles)} <title> elements"})
    if titles and not title_text:
        issues.append({"kind": "empty_title", "detail": "<title> has no text"})
    if not decorative and not label and not title_text:
        issues.append({"kind": "missing_label",
                       "detail": "no aria-label and no <title> text"})
    effective = label or title_text
    if effective and effective.casefold() in _PLACEHOLDERS:
        issues.append({"kind": "placeholder_label", "detail": f"generic name {effective!r}"})
    if label and title_text and label.casefold() != title_text.casefold():
        issues.append({"kind": "label_mismatch",
                       "detail": f"aria-label {label!r} != title {title_text!r}"})
    if effective and re.search(r"\bL2\b|GlassThorn", effective, re.IGNORECASE):
        issues.append({"kind": "air_gap", "detail": "L2 reference breaks the strict L3 air-gap"})
    return {"id": name, "ok": not issues, "issues": issues,
            "label": label or None, "title": title_text or None}


def collect_paths(paths):
    """Expand files, directories (recursive *.svg), and glob patterns."""
    found, errors = [], []
    for raw in paths:
        if any(ch in raw for ch in "*?["):
            matches = sorted(glob.glob(raw, recursive=True))
            if not matches:
                errors.append(f"no matches for {raw}")
            found.extend(Path(m) for m in matches if Path(m).is_file())
            continue
        path = Path(raw)
        if path.is_dir():
            found.extend(sorted(path.rglob("*.svg")))
        elif path.is_file():
            found.append(path)
        else:
            errors.append(f"not found: {raw}")
    return sorted(set(found)), errors


def audit_paths(paths):
    files, errors = collect_paths(paths)
    rows = []
    for path in files:
        try:
            rows.append(audit_svg_text(path.read_text(encoding="utf-8"), str(path)))
        except OSError as exc:
            rows.append({"id": str(path), "ok": False,
                         "issues": [{"kind": "read_error", "detail": str(exc)}],
                         "label": None, "title": None})
    summary = {"schema": SCHEMA, "files": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows),
               "input_errors": errors}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="SVG files, directories, or glob patterns")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    rows, summary = audit_paths(args.paths)
    if not rows and not summary["input_errors"]:
        print("svg_title_audit: no SVG files found", file=sys.stderr)
        return 2
    if summary["input_errors"]:
        for error in summary["input_errors"]:
            print(f"svg_title_audit: {error}", file=sys.stderr)
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['files']} files pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] or summary["input_errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
