#!/usr/bin/env python3
"""Case-study slug collision check: unique canonical slugs + redirects.

Pure Python, stdlib only. Reads metadata JSON (a list, or an object with
``entries`` / ``studies`` / ``projects`` / ``pages`` / ``items``) and
resolves each entry's canonical slug from ``slug`` > ``url`` basename >
``path`` basename > ``id`` (extension stripped, lowercased). Flags:
duplicate slugs, duplicate URLs, invalid slugs (not
``^[a-z0-9]+(?:-[a-z0-9]+)*$``), missing locators, redirect/alias
sources shadowing a canonical slug, aliases colliding with each other
or with their own entry, dangling redirect targets, redirect chains
(a -> b -> c) and redirect loops. Redirect fields: ``redirect`` /
``redirect_to`` (string), ``alias`` / ``aliases`` (string or list).
--json emits schema l3-portfolio/slug-collision/v1. Exit 0 clean,
1 issues, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/slug-collision/v1"
_LIST_KEYS = ("entries", "studies", "projects", "pages", "items")
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_EXTENSIONS = (".html", ".htm", ".md", ".json")


def _strip_extension(name):
    lowered = name.lower()
    for ext in _EXTENSIONS:
        if lowered.endswith(ext):
            return name[: -len(ext)]
    return name


def resolve_slug(entry):
    """Return (slug, source_key) or (None, None)."""
    value = entry.get("slug")
    if isinstance(value, str) and value.strip():
        return value.strip().lower(), "slug"
    for key in ("url", "path"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            base = urlparse(value).path.rstrip("/").rsplit("/", 1)[-1]
            if base:
                return _strip_extension(base).lower(), key
    value = entry.get("id")
    if isinstance(value, str) and value.strip():
        return value.strip().lower(), "id"
    return None, None


def _as_list(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str) and v.strip()]
    return []


def _redirects(entry):
    """Return (targets, aliases): redirect_to values and alias values."""
    targets = _as_list(entry.get("redirect")) + _as_list(entry.get("redirect_to"))
    aliases = _as_list(entry.get("alias")) + _as_list(entry.get("aliases"))
    return targets, aliases


def _normalize_ref(ref):
    """Normalize a redirect/alias reference to a bare slug."""
    base = urlparse(ref.strip()).path.rstrip("/").rsplit("/", 1)[-1]
    return _strip_extension(base).lower() if base else ref.strip().lower()


def check_entries(entries):
    """Return (issues, slug_map) for a list of metadata dicts."""
    issues, slug_map = [], {}
    urls = {}
    for index, entry in enumerate(entries):
        label = entry.get("id") or entry.get("slug") or f"entry[{index}]"
        slug, source = resolve_slug(entry)
        if slug is None:
            issues.append(f"{label}: missing slug locator (no slug/url/path/id)")
            continue
        if not _SLUG_RE.match(slug):
            issues.append(f"{label}: invalid slug {slug!r} from {source}")
        if slug in slug_map:
            issues.append(f"{label}: duplicate slug {slug!r} (also {slug_map[slug]})")
        else:
            slug_map[slug] = label
        url = entry.get("url")
        if isinstance(url, str) and url:
            if url in urls:
                issues.append(f"{label}: duplicate url {url!r} (also {urls[url]})")
            else:
                urls[url] = label
    # Redirects / aliases, checked against the canonical slug set.
    alias_owner = {}
    redirect_map = {}
    for index, entry in enumerate(entries):
        label = entry.get("id") or entry.get("slug") or f"entry[{index}]"
        slug, _ = resolve_slug(entry)
        targets, aliases = _redirects(entry)
        for alias in aliases:
            ref = _normalize_ref(alias)
            if slug and ref == slug:
                issues.append(f"{label}: alias {ref!r} is its own slug")
            if ref in slug_map and slug_map[ref] != label:
                issues.append(f"{label}: alias {ref!r} shadows canonical slug of {slug_map[ref]}")
            if ref in alias_owner and alias_owner[ref] != label:
                issues.append(f"{label}: duplicate alias {ref!r} (also {alias_owner[ref]})")
            alias_owner.setdefault(ref, label)
        for target in targets:
            ref = _normalize_ref(target)
            if slug:
                redirect_map[slug] = ref
            if ref not in slug_map:
                issues.append(f"{label}: redirect target {ref!r} is not a canonical slug")
    for slug, target in redirect_map.items():
        if target in redirect_map:
            issues.append(f"{slug}: redirect chain {slug} -> {target} -> {redirect_map[target]}")
        seen, current = {slug}, target
        while current in redirect_map and current not in seen:
            seen.add(current)
            current = redirect_map[current]
        if current in seen:
            issues.append(f"{slug}: redirect loop through {current!r}")
    return issues, slug_map


def extract_entries(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            return None, "expected a JSON list or an object with entries/studies/projects/pages/items"
    else:
        return None, "expected a JSON list or object"
    if not rows:
        return None, "no entries"
    if not all(isinstance(r, dict) for r in rows):
        return None, "every entry must be a JSON object"
    return rows, None


def build_report(entries):
    issues, slug_map = check_entries(entries)
    return {
        "schema": SCHEMA,
        "entry_count": len(entries),
        "slug_count": len(slug_map),
        "issues": issues,
        "slugs": sorted(slug_map),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="metadata JSON file")
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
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
    report = build_report(entries)
    if args.json or args.out:
        payload = json.dumps(report, indent=2) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    else:
        for issue in report["issues"]:
            print(issue)
        print(f"{report['slug_count']} unique slug(s) across {report['entry_count']} "
              f"entries: {len(report['issues'])} issue(s)")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
