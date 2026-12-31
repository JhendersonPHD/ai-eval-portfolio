#!/usr/bin/env python3
"""Static sitemap.xml builder from portfolio project metadata (stdlib only).

Metadata-driven counterpart to ``scripts/gen_sitemap_xml.py`` (which scans
``site/`` HTML files): reads project-bearing JSON indexes (``studies`` /
``entries`` / ``projects`` lists, or a bare list) and emits a
deterministic ``<urlset>`` document. URL resolution, first match wins:
``url`` (must be ``http(s)://``) -> ``path`` (repo-relative, leading
``site/`` stripped, joined to ``--base-url``) -> ``slug``/``id``
(``{base}/case-studies/{slug}.html``). ``lastmod`` comes only from a
``lastmod``/``updated``/``date`` field (valid ``YYYY-MM-DD``); no mtime
or wall clock, so equal inputs give byte-identical output. Entries are
deduplicated by URL and sorted by ``<loc>``.

Usage:
    python3 tools/build_sitemap_from_metadata.py FILE.json [...]
        [--out FILE] [--base-url URL] [--json]

Exit 0 success, 2 bad input.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

DEFAULT_BASE_URL = "https://jonathonhendersonphd.com"
_LIST_KEYS = ("studies", "entries", "projects")
_URL = re.compile(r"^https?://\S+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CHANGEFREQS = {"always", "hourly", "daily", "weekly", "monthly",
                "yearly", "never"}


def _entry_url(entry, base_url):
    url = entry.get("url")
    if isinstance(url, str) and _URL.match(url.strip()):
        return url.strip()
    path = entry.get("path")
    if isinstance(path, str) and path.strip():
        rel = path.strip().lstrip("/")
        if rel.startswith("site/"):
            rel = rel[len("site/"):]
        return f"{base_url.rstrip('/')}/{rel}"
    for key in ("slug", "id"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return f"{base_url.rstrip('/')}/case-studies/{value.strip()}.html"
    return None


def _lastmod(entry):
    for key in ("lastmod", "updated", "date"):
        value = entry.get(key)
        if isinstance(value, str) and _DATE.match(value.strip()):
            try:
                date.fromisoformat(value.strip())
            except ValueError:
                return None, f"invalid {key}: {value!r}"
            return value.strip(), None
    return None, None


def _priority(entry, default_priority):
    raw = entry.get("priority", default_priority)
    if raw is None:
        return None, None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None, f"invalid priority: {raw!r}"
    if not 0.0 <= value <= 1.0:
        return None, f"priority out of range 0.0-1.0: {raw!r}"
    return f"{value:.1f}", None


def extract_entries(data):
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), [])
    else:
        return []
    return [item for item in items if isinstance(item, dict)]


def build_entries(entries, base_url=DEFAULT_BASE_URL, default_priority=None):
    """Return (sorted [{loc, lastmod, changefreq, priority}], error)."""
    by_loc, errors = {}, []
    for entry in extract_entries(entries):
        loc = _entry_url(entry, base_url)
        if not loc:
            errors.append(f"no url/path/slug: {entry.get('id') or entry.get('slug') or entry}")
            continue
        lastmod, err = _lastmod(entry)
        if err:
            errors.append(f"{loc}: {err}")
        priority, err = _priority(entry, default_priority)
        if err:
            errors.append(f"{loc}: {err}")
        changefreq = entry.get("changefreq")
        if isinstance(changefreq, str) and changefreq.strip() in _CHANGEFREQS:
            changefreq = changefreq.strip()
        else:
            changefreq = None
        by_loc.setdefault(loc, {"loc": loc, "lastmod": lastmod,
                                "changefreq": changefreq, "priority": priority})
    if errors:
        return [], "; ".join(errors)
    return [by_loc[loc] for loc in sorted(by_loc)], None


def render_xml(urls):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for entry in urls:
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(entry['loc'])}</loc>")
        if entry["lastmod"]:
            lines.append(f"    <lastmod>{entry['lastmod']}</lastmod>")
        if entry["changefreq"]:
            lines.append(f"    <changefreq>{entry['changefreq']}</changefreq>")
        if entry["priority"]:
            lines.append(f"    <priority>{entry['priority']}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path, help="project metadata JSON files")
    ap.add_argument("--out", type=Path, default=None, help="write sitemap.xml here")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--default-priority", type=float, default=None,
                    help="priority for entries without one (0.0-1.0)")
    ap.add_argument("--json", action="store_true",
                    help="print a {url_count, urls} JSON summary instead of XML")
    args = ap.parse_args(argv)
    if args.default_priority is not None and not 0.0 <= args.default_priority <= 1.0:
        print("default-priority out of range 0.0-1.0", file=sys.stderr)
        return 2
    entries = []
    for path in args.files:
        if not path.is_file():
            print(f"missing file: {path}", file=sys.stderr)
            return 2
        try:
            entries.extend(extract_entries(json.loads(path.read_text(encoding="utf-8"))))
        except json.JSONDecodeError as exc:
            print(f"invalid JSON: {path}: {exc}", file=sys.stderr)
            return 2
    if not entries:
        print("no entries found", file=sys.stderr)
        return 2
    urls, error = build_entries(entries, args.base_url, args.default_priority)
    if error:
        print(error, file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(json.dumps({"url_count": len(urls),
                                     "urls": [u["loc"] for u in urls]},
                                    indent=2, ensure_ascii=False) + "\n")
        return 0
    xml = render_xml(urls)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(xml, encoding="utf-8")
    else:
        sys.stdout.write(xml)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
