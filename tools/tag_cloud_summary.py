#!/usr/bin/env python3
"""Portfolio tag-cloud summary (stdlib only).

Aggregates topic tags from project-bearing JSON indexes (``studies`` /
``entries`` / ``projects`` lists, or a bare list of project objects) and
from Markdown frontmatter ``tags:`` into one static, deterministic JSON
index: per-tag project counts plus the sorted project ids carrying each
tag. A project counts once per tag, however often the tag repeats.

Usage:
    python3 tools/tag_cloud_summary.py FILE.json [FILE.md ...]
        [--out FILE] [--min-count N] [--top N]

Exit 0 success, 2 bad input (missing/unparsable file, no projects,
duplicate project id). Output carries no timestamp: equal input sets
produce byte-identical output regardless of file order.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/tag-cloud-summary/v1"
_TAG_FIELDS = ("tags", "topics", "keywords")
_LIST_KEYS = ("studies", "entries", "projects")
_WS = re.compile(r"\s+")


def normalize_tag(tag):
    """Lowercase, trim, collapse whitespace to hyphens; '' if empty."""
    if not isinstance(tag, str):
        return ""
    return _WS.sub("-", tag.strip().lower()).strip("-")


def normalize_tags(values):
    """Deduplicated normalized tags, in first-seen order."""
    seen, out = set(), []
    for value in values or []:
        tag = normalize_tag(value)
        if tag and tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out


def project_tags(project):
    """Tags from the first present tag field (list, or comma string)."""
    for field in _TAG_FIELDS:
        if field not in project:
            continue
        raw = project[field]
        if isinstance(raw, str):
            raw = [part for part in raw.split(",")]
        if isinstance(raw, list):
            return normalize_tags(raw)
        return []
    return []


def project_id(project, fallback=""):
    for key in ("slug", "id", "name"):
        value = project.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return fallback


def extract_json_projects(data):
    """Return [(id, tags)] from a decoded JSON document, or []."""
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), [])
    else:
        return []
    out = []
    for index, item in enumerate(items):
        if isinstance(item, dict):
            pid = project_id(item, fallback=f"project-{index}")
            out.append((pid, project_tags(item)))
    return out


def extract_frontmatter_tags(text):
    """Tags from a leading ``---`` frontmatter block, or []."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return []
    block = lines[1:end]
    for i, line in enumerate(block):
        match = re.match(r"tags\s*:\s*(.*)$", line, re.IGNORECASE)
        if not match:
            continue
        inline = match.group(1).strip()
        if inline:
            if inline.startswith("[") and inline.endswith("]"):
                return normalize_tags([p.strip().strip("'\"") for p in inline[1:-1].split(",")])
            return normalize_tags([p for p in inline.split(",")])
        collected = []
        for follow in block[i + 1:]:
            item = re.match(r"\s*-\s+(.+)$", follow)
            if not item:
                break
            collected.append(item.group(1).strip().strip("'\""))
        return normalize_tags(collected)
    return []


def collect(paths):
    """Return ({id: tags}, error) across JSON/Markdown inputs."""
    projects, seen = {}, set()
    for path in paths:
        if not path.is_file():
            return {}, f"missing file: {path}"
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return {}, f"unreadable file: {path}: {exc}"
        if path.suffix.lower() == ".md":
            found = [(path.stem, extract_frontmatter_tags(text))]
        else:
            try:
                found = extract_json_projects(json.loads(text))
            except json.JSONDecodeError as exc:
                return {}, f"invalid JSON: {path}: {exc}"
        for pid, tags in found:
            if pid in seen:
                return {}, f"duplicate project id: {pid}"
            seen.add(pid)
            projects[pid] = tags
    return projects, None


def build_summary(projects, min_count=1, top=None):
    """Aggregate {id: tags} into the sorted tag-cloud document."""
    by_tag = {}
    for pid, tags in projects.items():
        for tag in dict.fromkeys(tags):
            by_tag.setdefault(tag, []).append(pid)
    tags = [
        {"tag": tag, "count": len(ids), "projects": sorted(ids)}
        for tag, ids in by_tag.items() if len(ids) >= min_count
    ]
    tags.sort(key=lambda row: (-row["count"], row["tag"]))
    if top is not None:
        tags = tags[:top]
    return {
        "schema": SCHEMA,
        "project_count": len(projects),
        "tag_count": len(tags),
        "tags": tags,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path, help="JSON indexes or Markdown files")
    ap.add_argument("--out", type=Path, default=None, help="write JSON here (else stdout)")
    ap.add_argument("--min-count", type=int, default=1, help="drop tags below this count")
    ap.add_argument("--top", type=int, default=None, help="keep only the top N tags")
    args = ap.parse_args(argv)
    if args.min_count < 1 or (args.top is not None and args.top < 1):
        print("min-count and top must be >= 1", file=sys.stderr)
        return 2
    projects, error = collect(args.files)
    if error:
        print(error, file=sys.stderr)
        return 2
    if not projects:
        print("no projects found", file=sys.stderr)
        return 2
    payload = json.dumps(build_summary(projects, args.min_count, args.top),
                         indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
