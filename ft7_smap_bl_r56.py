"""Portfolio sitemap builder (pure stdlib).

Builds a deterministic XML sitemap from portfolio *project* metadata
rather than hand-written entries: the ``loc`` is derived from a
canonical HTTPS base URL plus a validated kebab-case slug, ``lastmod``
is taken from the project's ``updated_at`` / ``lastmod`` /
``published_at`` field (or an injected ``today``), and
``changefreq`` / ``priority`` default by project ``kind``.

Distinct from ``sitemap_lastmod`` / ``sitemap_entry_sort`` (raw
``{loc, lastmod, priority}`` entries) and ``ft7_sitemap_canon`` (audits
existing XML): this one is the project -> sitemap direction, with
dedupe-by-latest-lastmod and strict L2/L3 air-gap checks.
"""
import re
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from urllib.parse import urlsplit, urlunsplit
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/ft7-smap-bl-r56/v1"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
CHANGEFREQS = ("always", "hourly", "daily", "weekly", "monthly",
               "yearly", "never")
MAX_ENTRIES = 50000
# kind -> (default priority, default changefreq)
KIND_DEFAULTS = {
    "index": (1.0, "daily"),
    "case-study": (0.8, "weekly"),
    "demo": (0.7, "weekly"),
    "project": (0.6, "monthly"),
    "asset": (0.3, "yearly"),
}
_LASTMOD_KEYS = ("updated_at", "lastmod", "published_at")
_SEGMENT_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|\.ts\.net$|\.local$|^\d{1,3}(?:\.\d{1,3}){3}$", re.I)


class SitemapBuildError(ValueError):
    """Raised for bad base URLs, slugs, kinds, dates, or priorities."""


def _check_air_gap(text, field):
    if _AIRGAP_RE.search(str(text)):
        raise SitemapBuildError(f"{field} breaks the strict L3 air-gap: {text!r}")


def canonical_base_url(base_url):
    """Canonical HTTPS base URL: lowercase host, no default port,
    userinfo, query, or fragment; trailing slash stripped."""
    if not isinstance(base_url, str) or not base_url.strip():
        raise SitemapBuildError(f"base_url must be a non-empty str: {base_url!r}")
    parts = urlsplit(base_url.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise SitemapBuildError(f"base_url must be absolute https: {base_url!r}")
    if parts.username or parts.password:
        raise SitemapBuildError(f"base_url must not carry userinfo: {base_url!r}")
    _check_air_gap(parts.hostname, "base_url host")
    host = parts.hostname.lower()
    try:
        port = parts.port
    except ValueError:
        raise SitemapBuildError(f"base_url has a bad port: {base_url!r}") from None
    netloc = host if port in (None, 443) else f"{host}:{port}"
    path = parts.path.rstrip("/")
    return urlunsplit(("https", netloc, path, "", ""))


def canonical_loc(base_url, slug):
    """Join a validated kebab-case slug (or ``""`` for the root) onto
    a canonical base URL. Absolute URLs and ``..`` segments rejected."""
    base = canonical_base_url(base_url)
    if slug is None:
        slug = ""
    if not isinstance(slug, str):
        raise SitemapBuildError(f"slug must be a str: {slug!r}")
    slug = slug.strip().strip("/")
    if not slug:
        return base + "/"
    if "://" in slug or slug.startswith("//"):
        raise SitemapBuildError(f"slug must be a path, not a URL: {slug!r}")
    for segment in slug.split("/"):
        if not _SEGMENT_RE.match(segment):
            raise SitemapBuildError(f"slug segment not kebab-case: {segment!r}")
        _check_air_gap(segment, "slug")
    return base + "/" + slug


def normalize_lastmod(value, *, today=None):
    """Normalize a date/datetime/ISO string to an ISO date string.

    ``None`` means ``today`` (injected for determinism, else
    ``date.today()``). Datetimes are converted to UTC first.
    Future dates (relative to ``today``) are rejected.
    """
    if today is None:
        today = date.today()
    elif isinstance(today, datetime):
        today = today.astimezone(timezone.utc).date() if today.tzinfo else today.date()
    elif not isinstance(today, date):
        raise SitemapBuildError(f"today must be a date: {today!r}")
    if value is None:
        return today.isoformat()
    if isinstance(value, datetime):
        parsed = value.astimezone(timezone.utc).date() if value.tzinfo else value.date()
    elif isinstance(value, date):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00")).date() \
                if "T" in value or " " in value else date.fromisoformat(value.strip())
        except ValueError:
            raise SitemapBuildError(f"lastmod not ISO 8601: {value!r}") from None
        if isinstance(value, str) and ("T" in value or " " in value):
            # Re-parse as datetime to honour offsets before taking the date.
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            parsed = parsed.astimezone(timezone.utc).date() if parsed.tzinfo else parsed.date()
    else:
        raise SitemapBuildError(f"lastmod must be date/datetime/ISO str: {value!r}")
    if parsed > today:
        raise SitemapBuildError(f"lastmod {parsed} is after today {today}")
    return parsed.isoformat()


def _priority(value, default):
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise SitemapBuildError(f"priority must be numeric: {value!r}")
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise SitemapBuildError(f"priority must be numeric: {value!r}") from None
    if not Decimal(0) <= number <= Decimal(1):
        raise SitemapBuildError(f"priority must be in [0.0, 1.0]: {value!r}")
    return float(number.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _changefreq(value, default):
    if value is None:
        return default
    if value not in CHANGEFREQS:
        raise SitemapBuildError(f"changefreq must be one of {CHANGEFREQS}: {value!r}")
    return value


def build_entries(projects, base_url, *, today=None):
    """Build normalized, deduped, loc-sorted entries from project dicts.

    Each project needs ``slug`` (or ``path``) and ``kind``; ``lastmod``
    comes from the first present of ``updated_at`` / ``lastmod`` /
    ``published_at`` (else ``today``). ``priority`` / ``changefreq``
    override the kind defaults. Duplicate locs keep the latest
    ``lastmod`` (ties: higher priority, then first seen).
    """
    base = canonical_base_url(base_url)
    if not isinstance(projects, (list, tuple)) or not projects:
        raise SitemapBuildError("projects must be a non-empty list")
    if len(projects) > MAX_ENTRIES:
        raise SitemapBuildError(f"at most {MAX_ENTRIES} entries per sitemap, got {len(projects)}")
    by_loc = {}
    for project in projects:
        if not isinstance(project, dict):
            raise SitemapBuildError(f"project must be a dict: {project!r}")
        slug = project.get("slug", project.get("path"))
        if slug is None:
            raise SitemapBuildError(f"project needs 'slug' or 'path': {project!r}")
        kind = project.get("kind")
        if kind not in KIND_DEFAULTS:
            raise SitemapBuildError(f"kind must be one of {sorted(KIND_DEFAULTS)}: {kind!r}")
        default_priority, default_changefreq = KIND_DEFAULTS[kind]
        lastmod_value = next((project[k] for k in _LASTMOD_KEYS if project.get(k) is not None), None)
        entry = {
            "loc": canonical_loc(base, slug),
            "lastmod": normalize_lastmod(lastmod_value, today=today),
            "changefreq": _changefreq(project.get("changefreq"), default_changefreq),
            "priority": _priority(project.get("priority"), default_priority),
        }
        current = by_loc.get(entry["loc"])
        if current is None or (entry["lastmod"], entry["priority"]) > (current["lastmod"], current["priority"]):
            by_loc[entry["loc"]] = entry
    return [by_loc[loc] for loc in sorted(by_loc)]


def render_xml(entries):
    """Render normalized entries as a deterministic ``urlset`` document."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<urlset xmlns="{NS}">']
    for entry in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(entry['loc'])}</loc>")
        lines.append(f"    <lastmod>{escape(entry['lastmod'])}</lastmod>")
        lines.append(f"    <changefreq>{escape(entry['changefreq'])}</changefreq>")
        lines.append(f"    <priority>{entry['priority']:.1f}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def build_sitemap(projects, base_url, *, today=None):
    """Build a sitemap report: ``{schema, base_url, count, entries, xml}``."""
    base = canonical_base_url(base_url)
    entries = build_entries(projects, base, today=today)
    return {"schema": SCHEMA, "base_url": base, "count": len(entries),
            "entries": entries, "xml": render_xml(entries)}


def render_markdown(report):
    """Render a ``build_sitemap`` report as a Markdown summary."""
    lines = ["# Portfolio sitemap", "",
             f"- Base URL: {report['base_url']}",
             f"- Entries: {report['count']}", "",
             "| loc | lastmod | changefreq | priority |",
             "|---|---|---|---|"]
    for entry in report["entries"]:
        lines.append(f"| {entry['loc']} | {entry['lastmod']} | "
                     f"{entry['changefreq']} | {entry['priority']:.1f} |")
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "NS", "CHANGEFREQS", "MAX_ENTRIES", "KIND_DEFAULTS",
           "SitemapBuildError", "canonical_base_url", "canonical_loc",
           "normalize_lastmod", "build_entries", "render_xml",
           "build_sitemap", "render_markdown"]
