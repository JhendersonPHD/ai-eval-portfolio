#!/usr/bin/env python3
"""Tag filter index: project metadata JSON -> inverted tag-to-slug index.

Pure Python, stdlib only. Accepts a JSON list, or an object with
``entries`` / ``projects`` / ``cards`` / ``items``. Slugs resolve
``slug`` > ``url`` > ``path`` > ``id`` (extension stripped, lowercased).
Tags come from ``tags`` / ``keywords`` / ``labels`` (list or
comma-separated string), normalized to lowercase, stripped, deduped per
entry, empties dropped -- so the output has zero empty or duplicate
tags. Emits schema l3-portfolio/tag-filter-index/v1 with a sorted
``index`` mapping tag -> sorted slugs, plus per-entry slug/tags and
issues for missing slugs or tag-less entries. --out writes the JSON
(stdout default). Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/tag-filter-index/v1"
_LIST_KEYS = ("entries", "projects", "cards", "items")
_TAG_KEYS = ("tags", "keywords", "labels")
_EXTENSIONS = (".html", ".htm", ".md", ".json")


def _strip_extension(name):
    lowered = name.lower()
    for ext in _EXTENSIONS:
        if lowered.endswith(ext):
            return name[: -len(ext)]
    return name


def resolve_slug(entry):
    value = entry.get("slug")
    if isinstance(value, str) and value.strip():
        return value.strip().lower()
    for key in ("url", "path"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            base = urlparse(value).path.rstrip("/").rsplit("/", 1)[-1]
            if base:
                return _strip_extension(base).lower()
    value = entry.get("id")
    if isinstance(value, str) and value.strip():
        return value.strip().lower()
    return None


def normalize_tags(entry):
    """Return sorted, deduped, non-empty lowercase tags for one entry."""
    raw = None
    for key in _TAG_KEYS:
        if key in entry:
            raw = entry[key]
            break
    if isinstance(raw, str):
        parts = raw.split(",")
    elif isinstance(raw, list):
        parts = [str(p) for p in raw]
    else:
        return []
    return sorted({p.strip().lower() for p in parts if p.strip()})


def build_index(entries):
    index, entry_rows, issues = {}, [], []
    for index_no, entry in enumerate(entries):
        slug = resolve_slug(entry)
        tags = normalize_tags(entry)
        if slug is None:
            issues.append(f"entry[{index_no}]: missing slug locator (slug/url/path/id)")
        if not tags:
            issues.append(f"{slug or f'entry[{index_no}]'}: no tags")
        if slug is not None:
            entry_rows.append({"slug": slug, "tags": tags})
            for tag in tags:
                index.setdefault(tag, set()).add(slug)
    return {
        "schema": SCHEMA,
        "entry_count": len(entries),
        "tag_count": len(index),
        "index": {tag: sorted(slugs) for tag, slugs in sorted(index.items())},
        "entries": sorted(entry_rows, key=lambda row: row["slug"]),
        "issues": issues,
    }


def extract_entries(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            return None, "expected a JSON list or an object with entries/projects/cards/items"
    else:
        return None, "expected a JSON list or object"
    if not rows:
        return None, "no entries"
    if not all(isinstance(r, dict) for r in rows):
        return None, "every entry must be a JSON object"
    return rows, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="project metadata JSON file")
    ap.add_argument("--out", help="write the index JSON here (default: stdout)")
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    entries, error = extract_entries(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    report = build_index(entries)
    payload = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
