#!/usr/bin/env python3
"""Glossary cross-link validator (stdlib only).

Checks that every glossary anchor referenced from Markdown files —
``[text](target.md#anchor)`` or ``[text](#anchor)`` — resolves to a
heading in the target file whose GitHub-style slug equals the anchor.
The glossary term set comes from ``notes/plain-english-glossary.json``
(``term`` + ``aliases``); anchors matching a term/alias slug are
``glossary`` links, other anchors are ``other`` (still checked, but
reported separately). Missing target files and missing headings are
failures; fenced code blocks are skipped.

Usage:
    python3 tools/glossary_cross_link_validator.py FILE.md [...] | DIR
        [--glossary PATH] [--json]
Exit 0 all anchors resolve, 1 any missing, 2 bad input.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

_LINK = re.compile(r"\[([^\]]*)\]\(\s*([^\s)]+?)\s*\)")
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^(```+|~~~+)")
_NAME_ANCHOR = re.compile(r"<a\s+name=\"([^\"]+)\"", re.I)


def slugify(text):
    """GitHub-style heading anchor slug."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"\s", "-", text)


def load_glossary(path):
    """Return (term_slugs, alias_slugs) sets from the glossary JSON."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    terms = doc.get("terms")
    if not isinstance(terms, list) or not terms:
        raise ValueError(f"{path}: no non-empty 'terms' list")
    term_slugs, alias_slugs = set(), set()
    for entry in terms:
        if not isinstance(entry, dict) or not entry.get("term"):
            raise ValueError(f"{path}: term entry missing 'term': {entry!r}")
        term_slugs.add(slugify(entry["term"]))
        for alias in entry.get("aliases") or []:
            alias_slugs.add(slugify(alias))
    return term_slugs, alias_slugs


def _visible_lines(text):
    fence = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = _FENCE.match(line.strip())
        if m:
            fence = None if fence and m.group(1)[0] == fence[0] else m.group(1)
            continue
        if fence is None:
            yield lineno, line


def heading_slugs(text):
    """Slugs of all Markdown headings plus explicit <a name> anchors."""
    slugs = set()
    for _, line in _visible_lines(text):
        m = _HEADING.match(line)
        if m:
            slugs.add(slugify(m.group(1)))
    slugs.update(_NAME_ANCHOR.findall(text))
    return slugs


def extract_anchor_links(text):
    """Return [{line, text, target, anchor}] for links carrying a fragment."""
    found = []
    for lineno, line in _visible_lines(text):
        for m in _LINK.finditer(line):
            target, sep, anchor = m.group(2).partition("#")
            if sep and anchor:
                found.append({"line": lineno, "text": m.group(1),
                              "target": target, "anchor": anchor})
    return found


def validate_file(path, term_slugs, alias_slugs):
    """Return link rows for one Markdown file."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    rows = []
    for link in extract_anchor_links(text):
        slug = slugify(link["anchor"])
        row = {"file": str(path), "line": link["line"], "text": link["text"],
               "target": link["target"] or "(same file)", "anchor": link["anchor"],
               "kind": "glossary" if slug in term_slugs or slug in alias_slugs else "other",
               "status": "ok"}
        if link["target"]:
            target = (path.parent / link["target"]).resolve()
            if not target.is_file():
                row["status"] = "missing_file"
            elif slug not in heading_slugs(target.read_text(encoding="utf-8", errors="replace")):
                row["status"] = "missing_anchor"
        elif slug not in heading_slugs(text):
            row["status"] = "missing_anchor"
        rows.append(row)
    return rows


def summarize(rows):
    return {"links": len(rows), "glossary": sum(r["kind"] == "glossary" for r in rows),
            "missing_file": sum(r["status"] == "missing_file" for r in rows),
            "missing_anchor": sum(r["status"] == "missing_anchor" for r in rows)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown file(s) or directory (recursive *.md)")
    ap.add_argument("--glossary", default="notes/plain-english-glossary.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    paths = []
    for target in args.targets:
        p = Path(target)
        if p.is_dir():
            paths.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            paths.append(p)
        else:
            print(f"glossary_cross_link_validator: no such path: {target}", file=sys.stderr)
            return 2
    if not paths:
        print("glossary_cross_link_validator: no Markdown files found", file=sys.stderr)
        return 2
    try:
        term_slugs, alias_slugs = load_glossary(args.glossary)
        rows = [row for p in paths for row in validate_file(p, term_slugs, alias_slugs)]
    except ValueError as exc:
        print(f"glossary_cross_link_validator: {exc}", file=sys.stderr)
        return 2
    summary = summarize(rows)
    if args.json:
        print(json.dumps({"links": rows, "summary": summary}, indent=2))
    else:
        for row in rows:
            print(f"{row['file']}:{row['line']} [{row['text']}]({row['target']}#{row['anchor']}) "
                  f"{row['kind']} {row['status']}")
        print(f"summary: {summary}")
    return 1 if summary["missing_file"] or summary["missing_anchor"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
