"""OpenGraph metadata inspector (pure Python, stdlib only).

Focused HTML <head> check for the four tags every showcase page must carry:
``<title>``, ``meta[name=description]``, ``link[rel=canonical]``, and
``og:image``. Enforces length bounds and absolute-HTTPS URLs, and flags
duplicates. Distinct from ``ft7_og_meta_validate`` (dict/full-OG set incl.
og:title/type/url/card) and ``og_meta_completeness`` (1200x630 dims).
No I/O. Strict L2/L3 air-gap.
"""
from html.parser import HTMLParser
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-og-meta-checker/v1"

TITLE_MAX = 60
TITLE_MIN = 15
DESCRIPTION_MIN = 50
DESCRIPTION_MAX = 160


class OgMetaCheckerError(ValueError):
    """Raised for bad HTML input."""


class _HeadParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self._in_title = False
        self._title_parts = []
        self.description = None
        self.canonicals = []
        self.og_images = []

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
            self._title_parts = []
        elif tag == "meta":
            if attrs.get("name", "").lower() == "description" and self.description is None:
                self.description = attrs.get("content", "")
            elif attrs.get("property", "").lower() == "og:image":
                self.og_images.append(attrs.get("content", ""))
        elif tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            self.canonicals.append(attrs.get("href", ""))

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self._in_title = False
            if self.title is None:
                self.title = "".join(self._title_parts).strip()

    def handle_data(self, data):
        if self._in_title:
            self._title_parts.append(data)


def inspect_head(html):
    """Extract title/description/canonical/og:image from an HTML document."""
    if not isinstance(html, str) or not html.strip():
        raise OgMetaCheckerError("html must be a non-empty string")
    parser = _HeadParser()
    parser.feed(html)
    parser.close()
    return {
        "title": parser.title,
        "description": parser.description,
        "canonical": parser.canonicals[0] if parser.canonicals else None,
        "og_image": parser.og_images[0] if parser.og_images else None,
        "duplicates": {
            "canonical": len(parser.canonicals),
            "og_image": len(parser.og_images),
        },
    }


def _is_absolute_https(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname)


def check_og_meta(html):
    """Validate the four required head tags. Returns {schema, ok, errors, warnings, fields}."""
    fields = inspect_head(html)
    errors, warnings = [], []

    title = fields["title"]
    if not title:
        errors.append("missing <title>")
    elif len(title) > TITLE_MAX:
        errors.append(f"title too long: {len(title)} > {TITLE_MAX} chars")
    elif len(title) < TITLE_MIN:
        warnings.append(f"title short: {len(title)} < {TITLE_MIN} chars")

    description = fields["description"]
    if not description:
        errors.append("missing meta description")
    elif len(description) > DESCRIPTION_MAX:
        errors.append(f"description too long: {len(description)} > {DESCRIPTION_MAX} chars")
    elif len(description) < DESCRIPTION_MIN:
        warnings.append(f"description short: {len(description)} < {DESCRIPTION_MIN} chars")

    for field in ("canonical", "og_image"):
        value = fields[field]
        if not value:
            errors.append(f"missing {field}")
        elif not _is_absolute_https(value):
            errors.append(f"{field} must be an absolute https URL, got {value!r}")

    for field, count in fields["duplicates"].items():
        if count > 1:
            warnings.append(f"duplicate {field}: {count} occurrences")

    return {"schema": SCHEMA, "ok": not errors, "errors": errors,
            "warnings": warnings, "fields": fields}


def is_og_meta_ok(html):
    """True iff title, description, canonical, and og:image all pass."""
    return check_og_meta(html)["ok"]


def render_markdown(report):
    """Render a check report as Markdown."""
    lines = [f"# OG metadata check ({SCHEMA})", ""]
    for error in report["errors"]:
        lines.append(f"- ERROR: {error}")
    for warning in report["warnings"]:
        lines.append(f"- WARN: {warning}")
    if report["ok"] and not report["warnings"]:
        lines.append("- OK: title, description, canonical, og:image all valid")
    lines.append("")
    return "\n".join(lines)
