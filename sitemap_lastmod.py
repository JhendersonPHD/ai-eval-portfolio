"""Sitemap lastmod normalizer: ISO-8601 dates, canonical HTTPS URLs, priority.

Pure Python, stdlib only. Normalizes ``lastmod`` values to ISO dates
(``YYYY-MM-DD``; datetimes are converted to UTC first), canonicalizes
``loc`` URLs (HTTPS only, lowercase scheme/host, default port and fragment
dropped, trailing slash trimmed except for the root), validates
``priority`` in ``[0.0, 1.0]`` and ``changefreq`` against the sitemap
vocabulary, then renders/parses a ``urlset`` document. Strict L3 air-gap.
"""
import re
from datetime import date, datetime, timezone
from urllib.parse import urlsplit, urlunsplit
import xml.etree.ElementTree as ET

SCHEMA = "l3-portfolio/sitemap-lastmod/v1"
CHANGEFREQS = ("always", "hourly", "daily", "weekly", "monthly", "yearly", "never")
_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class SitemapError(ValueError):
    pass


def _air_gap(text, field):
    if re.search(r"\bL2\b|GlassThorn", text, re.I):
        raise SitemapError(f"{field} breaks the strict L3 air-gap")


def normalize_lastmod(value, *, today=None):
    """Normalize a date/datetime/ISO string to an ISO date string.

    Datetimes with a timezone offset are converted to UTC before taking
    the date. Future dates (relative to ``today``, default real today)
    are rejected.
    """
    if isinstance(value, datetime):
        parsed = value.astimezone(timezone.utc) if value.tzinfo else value
        result = parsed.date()
    elif isinstance(value, date):
        result = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        try:
            if _DATE_RE.match(text):
                result = date.fromisoformat(text)
            else:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
                if parsed.tzinfo:
                    parsed = parsed.astimezone(timezone.utc)
                result = parsed.date()
        except ValueError:
            raise SitemapError(f"lastmod must be an ISO-8601 date/datetime: {value!r}")
    else:
        raise SitemapError("lastmod must be a date, datetime, or ISO-8601 string")
    today_date = today.date() if isinstance(today, datetime) else today
    if today_date is not None and not isinstance(today_date, date):
        raise SitemapError("today must be a date or datetime")
    if today_date is not None and result > today_date:
        raise SitemapError(f"lastmod is in the future: {result.isoformat()}")
    return result.isoformat()


def normalize_url(url):
    """Canonical HTTPS URL for a sitemap ``loc`` (see module docstring)."""
    if not isinstance(url, str) or not url.strip():
        raise SitemapError("loc must be a non-empty string")
    text = url.strip()
    if any(char.isspace() for char in text):
        raise SitemapError(f"loc must not contain spaces: {url!r}")
    parts = urlsplit(text)
    if parts.scheme.lower() != "https" or not parts.hostname:
        raise SitemapError(f"loc must be an absolute HTTPS URL: {url!r}")
    if parts.username or parts.password:
        raise SitemapError("loc must not contain userinfo")
    try:
        port = parts.port
    except ValueError:
        raise SitemapError(f"loc has an invalid port: {url!r}")
    host = parts.hostname.lower()
    if port is not None and port != 443:
        host = f"{host}:{port}"
    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    canonical = urlunsplit(("https", host, path, parts.query, ""))
    _air_gap(canonical, "loc")
    return canonical


def validate_priority(value):
    """Return ``value`` as a float in ``[0.0, 1.0]`` (int/float/numeric str)."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise SitemapError("priority must be a number in [0.0, 1.0]")
    try:
        number = float(value)
    except ValueError:
        raise SitemapError(f"priority must be a number in [0.0, 1.0]: {value!r}")
    if number != number or number in (float("inf"), float("-inf")) or not 0.0 <= number <= 1.0:
        raise SitemapError(f"priority must be in [0.0, 1.0]: {value!r}")
    return number


def normalize_entry(entry, *, today=None):
    """Normalize one ``{loc, lastmod?, priority?, changefreq?}`` dict."""
    if not isinstance(entry, dict):
        raise SitemapError("entry must be an object")
    if entry.get("loc") is None:
        raise SitemapError("entry loc is required")
    normalized = {"loc": normalize_url(entry["loc"])}
    if entry.get("lastmod") is not None:
        normalized["lastmod"] = normalize_lastmod(entry["lastmod"], today=today)
    if entry.get("priority") is not None:
        normalized["priority"] = validate_priority(entry["priority"])
    if entry.get("changefreq") is not None:
        changefreq = entry["changefreq"]
        if not isinstance(changefreq, str) or changefreq.strip().lower() not in CHANGEFREQS:
            raise SitemapError(f"changefreq must be one of {CHANGEFREQS}: {changefreq!r}")
        normalized["changefreq"] = changefreq.strip().lower()
    return normalized


def build_sitemap(entries, *, today=None):
    """Render normalized entries as a ``urlset`` XML string, sorted by loc.

    Duplicate locs collapse (first wins). Empty list is rejected.
    """
    if not isinstance(entries, (list, tuple)) or not entries:
        raise SitemapError("entries must be a non-empty list")
    by_loc = {}
    for entry in entries:
        normalized = normalize_entry(entry, today=today)
        by_loc.setdefault(normalized["loc"], normalized)
    root = ET.Element("urlset", {"xmlns": _NS})
    for loc in sorted(by_loc):
        entry = by_loc[loc]
        node = ET.SubElement(root, "url")
        ET.SubElement(node, "loc").text = entry["loc"]
        if "lastmod" in entry:
            ET.SubElement(node, "lastmod").text = entry["lastmod"]
        if "changefreq" in entry:
            ET.SubElement(node, "changefreq").text = entry["changefreq"]
        if "priority" in entry:
            ET.SubElement(node, "priority").text = f"{entry['priority']:.1f}"
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def parse_sitemap(xml_text, *, today=None):
    """Parse a ``urlset`` document into normalized entries (round-trips build)."""
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise SitemapError("sitemap XML must be a non-empty string")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise SitemapError(f"invalid sitemap XML: {exc}")
    if root.tag.rsplit("}", 1)[-1] != "urlset":
        raise SitemapError("sitemap root must be <urlset>")
    entries = []
    for node in root:
        if node.tag.rsplit("}", 1)[-1] != "url":
            continue
        entry = {}
        for child in node:
            entry[child.tag.rsplit("}", 1)[-1]] = (child.text or "").strip()
        entries.append(normalize_entry(entry, today=today))
    if not entries:
        raise SitemapError("sitemap has no <url> entries")
    return entries
