"""Sitemap URL canonical checker (pure Python, stdlib only).

Audit-only parser for ``<urlset>`` sitemaps: verifies every ``<loc>`` is
an absolute HTTPS URL in canonical form, locs are unique (exactly and
after canonicalization), and ``<lastmod>`` values are valid ISO dates
not in the future. Also validates ``<changefreq>`` vocabulary and
``<priority>`` range.

Canonical form: lowercase scheme/host, no userinfo, no fragment, no
default ``:443`` port, no trailing slash except the root path. Query
strings are allowed (they are part of the canonical URL).

Distinct from ``sitemap_lastmod`` (builds/normalizes entries) and
``sitemap_entry_sort`` (sorts/dedupes): this module only audits XML.

Verified against https://www.sitemaps.org/protocol.html via search_hub
(SearXNG tier1, 2027-01-02).
"""
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

SCHEMA = "l3-portfolio/ft7-sitemap-canon/v1"
CHANGEFREQS = ("always", "hourly", "daily", "weekly", "monthly", "yearly", "never")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_AIRGAP_HOST_RE = re.compile(r"\.ts\.net$|\.local$", re.I)


class SitemapCanonError(ValueError):
    """Raised for malformed XML or bad inputs."""


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _issue(code, message, severity="error", **extra):
    return {"code": code, "message": message, "severity": severity, **extra}


def canonical_loc(url):
    """Return the canonical form of *url*, or ``None`` if not absolute HTTPS."""
    if not isinstance(url, str) or not url.strip() or any(c.isspace() for c in url):
        return None
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != "https" or not parts.netloc or "@" in parts.netloc:
        return None
    host = parts.hostname
    if not host:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    netloc = host.lower()
    if port is not None and port != 443:
        netloc = f"{netloc}:{port}"
    path = parts.path
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return urlunsplit(("https", netloc, path, parts.query, ""))


def is_canonical_loc(url):
    """True when *url* is already in canonical form."""
    canonical = canonical_loc(url)
    return canonical is not None and canonical == url


def _check_loc(url, index, issues):
    """Validate one loc; append issues; return canonical form or None."""
    if not isinstance(url, str) or not url.strip():
        issues.append(_issue("missing_loc", f"url[{index}] has no loc", index=index))
        return None
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != "https":
        issues.append(_issue("not_https", f"url[{index}] loc {url!r} must be absolute https", index=index))
    if not parts.netloc:
        issues.append(_issue("not_absolute", f"url[{index}] loc {url!r} is not absolute", index=index))
    if "@" in parts.netloc:
        issues.append(_issue("userinfo", f"url[{index}] loc {url!r} has userinfo", index=index))
    if parts.fragment:
        issues.append(_issue("fragment", f"url[{index}] loc {url!r} has a fragment", index=index))
    try:
        port = parts.port
    except ValueError:
        issues.append(_issue("bad_port", f"url[{index}] loc {url!r} has a bad port", index=index))
        port = None
    if port == 443:
        issues.append(_issue("default_port", f"url[{index}] loc {url!r} uses default :443", index=index))
    raw_host = parts.netloc.rsplit("@", 1)[-1].split(":", 1)[0]
    if raw_host and raw_host != raw_host.lower():
        issues.append(_issue("uppercase_host", f"url[{index}] loc {url!r} has an uppercase host", index=index))
    if len(parts.path) > 1 and parts.path.endswith("/"):
        issues.append(_issue("trailing_slash", f"url[{index}] loc {url!r} has a trailing slash", index=index))
    if parts.hostname and _AIRGAP_HOST_RE.search(parts.hostname):
        issues.append(_issue("air_gap", f"url[{index}] loc {url!r} uses a private host", index=index))
    return canonical_loc(url)


def _parse_lastmod(value, index, today, issues):
    """Validate lastmod; return ISO date string or None."""
    if value is None:
        return None
    text = value.strip()
    parsed = None
    if _DATE_RE.match(text):
        try:
            parsed = date.fromisoformat(text)
        except ValueError:
            parsed = None
    else:
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            parsed = None
        if parsed is not None:
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(timezone.utc)
            parsed = parsed.date()
    if parsed is None:
        issues.append(_issue("bad_lastmod", f"url[{index}] lastmod {value!r} is not a valid ISO date", index=index))
        return None
    if parsed > today:
        issues.append(_issue("future_lastmod", f"url[{index}] lastmod {value!r} is in the future", index=index))
    return parsed.isoformat()


def parse_sitemap(xml_text, *, today=None):
    """Parse and audit a ``<urlset>`` document; return a report dict."""
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise SitemapCanonError("xml_text must be a non-empty string")
    if today is None:
        today = date.today()
    elif isinstance(today, datetime):
        today = today.date()
    if not isinstance(today, date):
        raise SitemapCanonError("today must be a date")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise SitemapCanonError(f"invalid XML: {exc}") from exc
    if _local(root.tag) != "urlset":
        raise SitemapCanonError(f"root element must be <urlset>, got <{_local(root.tag)}>")
    urls = [child for child in root if _local(child.tag) == "url"]
    if not urls:
        return {"schema": SCHEMA, "ok": False, "total": 0,
                "issues": [_issue("empty_sitemap", "urlset contains no <url> entries")], "entries": []}
    issues, entries, seen_exact, seen_canonical = [], [], {}, {}
    for index, url_el in enumerate(urls):
        fields = {}
        for child in url_el:
            fields.setdefault(_local(child.tag), (child.text or "").strip())
        loc = fields.get("loc")
        canonical = _check_loc(loc, index, issues) if loc else _check_loc(None, index, issues)
        if loc:
            if loc in seen_exact:
                issues.append(_issue("duplicate_loc", f"url[{index}] loc {loc!r} duplicates url[{seen_exact[loc]}]", index=index))
            else:
                seen_exact[loc] = index
            if canonical and canonical in seen_canonical and seen_canonical[canonical] != index:
                issues.append(_issue("duplicate_canonical", f"url[{index}] loc {loc!r} canonicalizes to url[{seen_canonical[canonical]}]", index=index))
            elif canonical:
                seen_canonical[canonical] = index
        lastmod = _parse_lastmod(fields.get("lastmod"), index, today, issues)
        changefreq = fields.get("changefreq")
        if changefreq is not None and changefreq not in CHANGEFREQS:
            issues.append(_issue("bad_changefreq", f"url[{index}] changefreq {changefreq!r} not in {CHANGEFREQS}", index=index))
        priority = fields.get("priority")
        priority_value = None
        if priority is not None:
            try:
                priority_value = float(priority)
            except ValueError:
                issues.append(_issue("bad_priority", f"url[{index}] priority {priority!r} is not a number", index=index))
            else:
                if not 0.0 <= priority_value <= 1.0:
                    issues.append(_issue("bad_priority", f"url[{index}] priority {priority!r} outside [0.0, 1.0]", index=index))
        entries.append({"index": index, "loc": loc, "canonical": canonical,
                        "lastmod": lastmod, "changefreq": changefreq, "priority": priority_value})
    return {"schema": SCHEMA, "ok": not any(i["severity"] == "error" for i in issues),
            "total": len(urls), "issues": issues, "entries": entries}


check_sitemap = parse_sitemap


def check_file(path, **kwargs):
    """Read an .xml file and audit it as a sitemap."""
    path = Path(path)
    if path.suffix.lower() != ".xml":
        raise SitemapCanonError(f"expected .xml file, got {path.suffix!r}")
    return parse_sitemap(path.read_text(encoding="utf-8"), **kwargs)


def render_markdown(report):
    """Render a parse report as Markdown."""
    lines = [f"# Sitemap canonical check — {'PASS' if report['ok'] else 'FAIL'}",
             f"- schema: `{report['schema']}`",
             f"- urls: {report['total']}"]
    for issue in report["issues"]:
        lines.append(f"- {issue['severity']} [{issue.get('index')}] `{issue['code']}`: {issue['message']}")
    if not report["issues"]:
        lines.append("- no issues")
    return "\n".join(lines) + "\n"
