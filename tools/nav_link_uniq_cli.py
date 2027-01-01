#!/usr/bin/env python3
"""Showcase navigation label clarity audit (stdlib only).

Header/footer nav JSON configs (``{navs: [...]}`` / bare nav list / a
single ``{links: [...]}`` nav) -> duplicate labels and hrefs, generic
labels ("click here", "read more"), labels equal to their href, empty
labels/hrefs, malformed or dead internal slugs, and a mobile link-count
cap (default 5, overridable per nav via ``mobile_cap`` or globally via
``--mobile-cap``; 0 disables). Dead-slug checking uses a top-level
``pages`` list when present; external, ``mailto:`` and ``#anchor`` hrefs
are exempt. Strict L3 air-gap: L2/GlassThorn in labels is flagged.
Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/nav-link-uniq/v1"
_GENERIC = {"click here", "here", "link", "read more", "more", "go",
            "see more", "learn more", "this", "page", "home page"}
_SLUG_RE = re.compile(r"^/[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9-]+)*/?$")
_BARE_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9-]+)*$")


class InputError(ValueError):
    pass


def _normalize_href(href):
    """Return (kind, slug): kind in external/anchor/internal/malformed."""
    href = href.strip()
    if not href:
        return "malformed", ""
    if href.startswith("#"):
        return ("anchor", href) if len(href) > 1 else ("malformed", href)
    if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
        return "external", href
    slug = href if href.startswith("/") else "/" + href
    return ("internal", slug) if _SLUG_RE.match(slug) or _BARE_SLUG_RE.match(href) else ("malformed", slug)


def _extract(data):
    if isinstance(data, dict):
        navs = next((data[k] for k in ("navs", "menus", "navigation")
                     if isinstance(data.get(k), list)), None)
        if navs is not None:
            return navs, data.get("pages")
        if isinstance(data.get("links"), list):
            return [data], data.get("pages")
        return None, None
    if isinstance(data, list) and data and all(isinstance(n, dict) for n in data):
        return data, None
    return None, None


def audit_navs(data, mobile_cap=5):
    if not isinstance(mobile_cap, int) or isinstance(mobile_cap, bool) or not 0 <= mobile_cap <= 50:
        raise InputError("--mobile-cap must be an integer 0..50")
    navs, pages = _extract(data)
    if not navs:
        raise InputError("input must be {navs: [...]} or a nav with links list")
    known = None
    if isinstance(pages, list) and pages:
        known = set()
        for page in pages:
            if isinstance(page, str) and page.strip():
                known.add("/" + page.strip().lstrip("/"))
            elif isinstance(page, dict) and isinstance(page.get("slug"), str):
                known.add("/" + page["slug"].strip().lstrip("/"))
    rows = []
    for index, nav in enumerate(navs, 1):
        if not isinstance(nav, dict) or not isinstance(nav.get("links"), list):
            raise InputError(f"nav {index}: object with links list required")
        nav_id = nav.get("id") or nav.get("name") or f"nav-{index}"
        if not isinstance(nav_id, str) or not nav_id.strip():
            raise InputError(f"nav {index}: non-empty id/name required")
        cap = nav.get("mobile_cap", mobile_cap)
        if not isinstance(cap, int) or isinstance(cap, bool) or not 0 <= cap <= 50:
            raise InputError(f"nav {nav_id}: mobile_cap must be an integer 0..50")
        links = nav["links"]
        if not links:
            raise InputError(f"nav {nav_id}: links must not be empty")
        issues, seen_labels, seen_hrefs = [], {}, {}
        for l_index, link in enumerate(links, 1):
            if not isinstance(link, dict):
                raise InputError(f"nav {nav_id}: link {l_index}: object required")
            label = link.get("label")
            href = link.get("href") or link.get("slug") or link.get("url")
            if not isinstance(label, str) or not label.strip():
                issues.append({"kind": "missing_label", "link": l_index,
                               "detail": "no non-empty label"})
                continue
            label_key = " ".join(label.strip().lower().split())
            if label_key in seen_labels:
                issues.append({"kind": "duplicate_label", "label": label.strip(),
                               "detail": f"label also used by link {seen_labels[label_key]}"})
            else:
                seen_labels[label_key] = l_index
            if label_key in _GENERIC:
                issues.append({"kind": "generic_label", "label": label.strip(),
                               "detail": f"{label.strip()!r} is not descriptive"})
            if re.search(r"\bL2\b|GlassThorn", label, re.I):
                issues.append({"kind": "air_gap", "label": label.strip(),
                               "detail": "L2 reference breaks the strict L3 air-gap"})
            if not isinstance(href, str) or not href.strip():
                issues.append({"kind": "missing_href", "label": label.strip(),
                               "detail": "no non-empty href/slug/url"})
                continue
            kind, slug = _normalize_href(href)
            if slug in seen_hrefs and kind == "internal":
                issues.append({"kind": "duplicate_href", "label": label.strip(),
                               "detail": f"href {slug} also used by link {seen_hrefs[slug]}"})
            else:
                seen_hrefs.setdefault(slug, l_index)
            if kind == "malformed":
                issues.append({"kind": "malformed_slug", "label": label.strip(),
                               "detail": f"href {href.strip()!r} is not a clean slug"})
            elif kind == "internal" and known is not None and slug.rstrip("/") not in {
                    p.rstrip("/") for p in known}:
                issues.append({"kind": "dead_slug", "label": label.strip(),
                               "detail": f"href {slug} is not in pages"})
            if label.strip().lower() == href.strip().lower().lstrip("/"):
                issues.append({"kind": "label_equals_href", "label": label.strip(),
                               "detail": "label repeats the href"})
        if cap and len(links) > cap:
            issues.append({"kind": "mobile_cap", "detail":
                           f"{len(links)} links exceeds mobile cap {cap}"})
        rows.append({"id": nav_id.strip(), "kind": nav.get("kind", "unknown"),
                     "links": len(links), "ok": not issues, "issues": issues})
    summary = {"schema": SCHEMA, "navs": len(rows),
               "links": sum(r["links"] for r in rows),
               "pass": sum(r["ok"] for r in rows),
               "fail": sum(not r["ok"] for r in rows),
               "findings": sum(len(r["issues"]) for r in rows)}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="nav config JSON file, or - for stdin")
    ap.add_argument("--mobile-cap", type=int, default=5,
                    help="max links for mobile navs (default 5, 0 disables)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_navs(json.loads(text), args.mobile_cap)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"nav_link_uniq: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"results": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'} "
                 f"({r['links']} links, {len(r['issues'])} findings)"
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['navs']} navs pass, "
                     f"{summary['findings']} findings")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
