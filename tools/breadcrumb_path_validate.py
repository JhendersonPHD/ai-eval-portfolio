#!/usr/bin/env python3
"""Breadcrumb path validator: hierarchical nav crumbs vs canonical page slugs.

Pure Python, stdlib only. Accepts a JSON list, or an object with
``routes`` / ``breadcrumbs`` / ``entries`` / ``items`` (an optional
top-level ``home`` object is used as the expected first crumb). Each
route is either ``{label, items: [{name, url}]}`` or
``{slug, breadcrumbs: [...]}``. Checks: first crumb is home (url "/"),
every subsequent url is a direct child of the previous crumb's url,
no duplicate urls, no empty name/url, and the last crumb's url slug
matches the route's canonical slug (from ``slug``/``url``/``path``/
``id``/``label``). --json emits schema l3-portfolio/breadcrumb-path/v1.
Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/breadcrumb-path/v1"
_LIST_KEYS = ("routes", "breadcrumbs", "entries", "items")
_EXTENSIONS = (".html", ".htm", ".md", ".json")


def _norm_url(url):
    """Normalize a crumb url to a path with trailing slash (root stays '/')."""
    if not isinstance(url, str) or not url.strip():
        return ""
    path = urlparse(url.strip()).path or "/"
    if not path.startswith("/"):
        path = "/" + path
    if path != "/" and not path.endswith("/"):
        path += "/"
    return path


def _slug_of_url(url):
    base = _norm_url(url).rstrip("/").rsplit("/", 1)[-1]
    for ext in _EXTENSIONS:
        if base.lower().endswith(ext):
            base = base[: -len(ext)]
    return base.lower() or None
def _route_slug(route):
    value = route.get("slug")
    if isinstance(value, str) and value.strip():
        return value.strip().lower()
    for key in ("url", "path"):
        value = route.get(key)
        if isinstance(value, str) and value.strip():
            slug = _slug_of_url(value)
            if slug:
                return slug
    value = route.get("id")
    if isinstance(value, str) and value.strip():
        return value.strip().lower()
    return None


def _route_items(route):
    for key in ("items", "breadcrumbs", "crumbs", "path"):
        value = route.get(key)
        if isinstance(value, list):
            return value
    return None


def check_route(route, home=None):
    label = route.get("label") or route.get("slug") or route.get("id") or "route"
    items = _route_items(route)
    if items is None:
        return [f"{label}: missing items/breadcrumbs list"]
    if not items:
        return [f"{label}: empty breadcrumb trail"]
    issues, seen = [], set()
    normalized = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            issues.append(f"{label}: crumb[{index}] is not an object")
            continue
        name = item.get("name") or item.get("label") or item.get("title")
        url = _norm_url(item.get("url") or item.get("href") or item.get("path"))
        if not isinstance(name, str) or not name.strip():
            issues.append(f"{label}: crumb[{index}] missing name")
        if not url:
            issues.append(f"{label}: crumb[{index}] ({name or '?'}) missing url")
            continue
        if url in seen:
            issues.append(f"{label}: duplicate crumb url {url!r}")
        seen.add(url)
        normalized.append((name, url))
    if normalized:
        first_name, first_url = normalized[0]
        if first_url != "/":
            issues.append(f"{label}: first crumb must be home '/', got {first_url!r}")
        elif home and isinstance(home, dict):
            expected = (home.get("name") or home.get("label") or "").strip()
            if expected and first_name and first_name.strip().lower() != expected.lower():
                issues.append(f"{label}: first crumb name {first_name!r} != home {expected!r}")
        for (prev_name, prev_url), (name, url) in zip(normalized, normalized[1:]):
            if not url.startswith(prev_url) or url == prev_url or "/" in url[len(prev_url):].rstrip("/"):
                issues.append(f"{label}: crumb {url!r} is not a child of {prev_url!r}")
        slug = _route_slug(route)
        last_slug = _slug_of_url(normalized[-1][1])
        if slug and last_slug and slug != last_slug:
            issues.append(f"{label}: last crumb slug {last_slug!r} != canonical slug {slug!r}")
    return issues


def check_routes(routes, home=None):
    issues = []
    for route in routes:
        if not isinstance(route, dict):
            issues.append(f"route is not an object: {route!r}")
        else:
            issues.extend(check_route(route, home))
    return issues


def extract_routes(data):
    if isinstance(data, list):
        return data, None, None
    if isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                home = data.get("home") if isinstance(data.get("home"), dict) else None
                return data[key], home, None
        return None, None, "expected a JSON list or an object with routes/breadcrumbs/entries/items"
    return None, None, "expected a JSON list or object"


def build_report(routes, home=None):
    issues = check_routes(routes, home)
    return {"schema": SCHEMA, "route_count": len(routes),
            "issue_count": len(issues), "issues": issues}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="breadcrumb routes JSON file")
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    routes, home, error = extract_routes(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if not routes:
        print("error: no routes", file=sys.stderr)
        return 2
    report = build_report(routes, home)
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
        print(f"{report['route_count']} route(s): {report['issue_count']} issue(s)")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
