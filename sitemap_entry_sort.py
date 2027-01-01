"""Static sitemap entry builder (pure Python, stdlib only).

Normalizes canonical URLs, lastmod dates, and priority weights for
portfolio sitemap JSON, dedupes by URL, sorts by priority then
lastmod, and renders sitemap XML. No CLI wrapper.

Public API: ``normalize_url``, ``normalize_lastmod``,
``normalize_priority``, ``normalize_entry``, ``build_sitemap``,
``to_xml``. Report schema ``l3-portfolio/sitemap/v1``.
"""
import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urlunparse
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/sitemap/v1"
CHANGEFREQS = {"always", "hourly", "daily", "weekly", "monthly",
               "yearly", "never"}
_DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_url(url, base=None):
    """Canonicalize an absolute http(s) URL (or resolve against base)."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url must be a non-empty string")
    url = url.strip()
    if base:
        url = urljoin(base, url)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"url must be absolute http(s): {url!r}")
    host = parsed.hostname.lower()
    try:
        port = parsed.port
    except ValueError:
        raise ValueError(f"invalid port in url: {url!r}") from None
    if port is not None and port != _DEFAULT_PORTS[parsed.scheme]:
        netloc = f"{host}:{port}"
    else:
        netloc = host
    path = re.sub(r"/{2,}", "/", parsed.path or "")
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), netloc, path,
                       "", parsed.query, ""))


def normalize_lastmod(value):
    """Normalize a date/datetime to a ``YYYY-MM-DD`` string (UTC date)."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            raise ValueError(f"lastmod must be ISO-8601: {value!r}") from None
    else:
        raise ValueError(f"lastmod must be a string: {value!r}")
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.date().isoformat()


def normalize_priority(value, default=0.5):
    """Clamp a priority to [0.0, 1.0], rounded to 2 decimals."""
    if value is None or value == "":
        return round(float(default), 2)
    if isinstance(value, bool):
        raise ValueError("priority must be numeric")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"priority must be numeric: {value!r}") from None
    return round(min(1.0, max(0.0, number)), 2)


def _first(mapping, keys):
    for key in keys:
        if isinstance(mapping, dict) and mapping.get(key) not in (None, ""):
            return mapping[key]
    return None


def normalize_entry(entry, base=None, default_priority=0.5):
    """Normalize one entry dict to ``{url, lastmod, priority, changefreq?}``."""
    if not isinstance(entry, dict):
        raise ValueError("entry must be an object")
    url = _first(entry, ("url", "loc"))
    if not url:
        raise ValueError("entry needs a url/loc")
    normalized = {
        "url": normalize_url(url, base=base),
        "lastmod": normalize_lastmod(_first(entry, ("lastmod", "last_modified", "updated"))),
        "priority": normalize_priority(_first(entry, ("priority", "weight")),
                                       default=default_priority),
    }
    changefreq = _first(entry, ("changefreq", "change_freq"))
    if changefreq is not None:
        if str(changefreq).lower() not in CHANGEFREQS:
            raise ValueError(f"invalid changefreq: {changefreq!r}")
        normalized["changefreq"] = str(changefreq).lower()
    return normalized


def _sort_key(entry):
    return (-entry["priority"], entry["lastmod"] is None,
            tuple(-int(part) for part in (entry["lastmod"] or "0000-00-00").split("-")),
            entry["url"])


def build_sitemap(entries, base=None, default_priority=0.5):
    """Normalize, dedupe, and sort entries; return a report."""
    if isinstance(entries, dict):
        for key in ("entries", "urls", "items"):
            if key in entries:
                entries = entries[key]
                break
    if not isinstance(entries, list):
        raise ValueError("entries must be a list")
    by_url, issues, duplicates = {}, [], 0
    for entry in entries:
        try:
            normalized = normalize_entry(entry, base=base,
                                         default_priority=default_priority)
        except ValueError as exc:
            issues.append({"url": _first(entry, ("url", "loc")) if isinstance(entry, dict) else None,
                           "message": str(exc)})
            continue
        existing = by_url.get(normalized["url"])
        if existing is None:
            by_url[normalized["url"]] = normalized
        else:
            duplicates += 1
            if (normalized["priority"], normalized["lastmod"] or "") > \
               (existing["priority"], existing["lastmod"] or ""):
                by_url[normalized["url"]] = normalized
    ordered = sorted(by_url.values(), key=_sort_key)
    return {"schema": SCHEMA, "entries": ordered, "count": len(ordered),
            "duplicates_removed": duplicates, "skipped": len(issues),
            "issues": issues}


def to_xml(sitemap):
    """Render a build_sitemap report (or entry list) as sitemap XML."""
    entries = sitemap["entries"] if isinstance(sitemap, dict) else sitemap
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for entry in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(entry['url'])}</loc>")
        if entry.get("lastmod"):
            lines.append(f"    <lastmod>{escape(entry['lastmod'])}</lastmod>")
        if entry.get("changefreq"):
            lines.append(f"    <changefreq>{escape(entry['changefreq'])}</changefreq>")
        lines.append(f"    <priority>{entry['priority']:.1f}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"
