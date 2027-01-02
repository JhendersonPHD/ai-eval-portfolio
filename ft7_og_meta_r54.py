"""OpenGraph + twitter:card completeness checker (pure stdlib).

Validates exactly four tags in an HTML ``<head>``: ``og:title``,
``og:description``, ``og:image`` and ``twitter:card``. Checks presence,
non-empty content, duplicates, absolute og:image URLs, a valid
twitter:card value, and that ``summary_large_image`` is backed by an
og:image. Description length is a warning (50-160), not an error.
Distinct from ``ft7_og_meta_checker`` (title/description/canonical/
og:image) and ``og_meta_completeness`` (1200x630 dims): this is the
four-tag social-card set with card/image consistency. No I/O.
"""
from html.parser import HTMLParser
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-og-meta-r54/v1"
REQUIRED = ("og:title", "og:description", "og:image", "twitter:card")
CARD_VALUES = {"summary", "summary_large_image", "app", "player"}
DESCRIPTION_MIN, DESCRIPTION_MAX = 50, 160


class OgMetaR54Error(ValueError):
    """Raised for non-string HTML input."""


class _HeadParser(HTMLParser):
    """Collect meta property/name -> content, first occurrence kept."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = {}
        self.duplicates = []
        self._in_head = False
        self._saw_head = False

    def handle_endtag(self, tag):
        if tag == "head":
            self._in_head = False

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self._in_head, self._saw_head = True, True
        if tag != "meta" or (self._saw_head and not self._in_head):
            return
        attr = dict(attrs)
        key = (attr.get("property") or attr.get("name") or "").strip().casefold()
        if not key or key not in REQUIRED:
            return
        if key in self.tags:
            self.duplicates.append(key)
        else:
            self.tags[key] = attr.get("content")


def extract_tags(html):
    """Return ``{tag: content_or_None}`` for the four required tags.

    Only ``<head>`` is scanned when a head element exists; otherwise the
    whole document is scanned. First occurrence wins.
    """
    if not isinstance(html, str):
        raise OgMetaR54Error(f"html must be a str, got {type(html).__name__}")
    parser = _HeadParser()
    parser.feed(html)
    parser.close()
    return {tag: parser.tags.get(tag) for tag in REQUIRED}, parser.duplicates


def _is_absolute_http(value):
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def check_og(html):
    """Validate the four tags. Returns {schema, ok, errors, warnings, fields}."""
    fields, duplicates = extract_tags(html)
    errors, warnings = [], []

    def issue(bucket, field, code, message):
        bucket.append({"field": field, "code": code, "message": message})

    for tag in REQUIRED:
        if tag not in fields or fields[tag] is None:
            issue(errors, tag, "missing", f"{tag} meta tag missing")
        elif not fields[tag].strip():
            issue(errors, tag, "empty", f"{tag} content is empty")
    for tag in duplicates:
        issue(warnings, tag, "duplicate", f"{tag} appears more than once; first used")

    description = fields["og:description"]
    if description and description.strip():
        if len(description.strip()) < DESCRIPTION_MIN:
            issue(warnings, "og:description", "short",
                  f"og:description is {len(description.strip())} chars (< {DESCRIPTION_MIN})")
        elif len(description.strip()) > DESCRIPTION_MAX:
            issue(warnings, "og:description", "long",
                  f"og:description is {len(description.strip())} chars (> {DESCRIPTION_MAX})")

    image = fields["og:image"]
    if image and image.strip():
        if not _is_absolute_http(image.strip()):
            issue(errors, "og:image", "not_absolute", "og:image must be an absolute http(s) URL")
        elif urlsplit(image.strip()).scheme == "http":
            issue(warnings, "og:image", "not_https", "og:image should use https")

    card = fields["twitter:card"]
    if card and card.strip():
        value = card.strip().casefold()
        if value not in CARD_VALUES:
            issue(errors, "twitter:card", "invalid_value",
                  f"twitter:card {card.strip()!r} not one of {sorted(CARD_VALUES)}")
        elif value == "summary_large_image" and not (image and image.strip()):
            issue(errors, "twitter:card", "needs_image",
                  "summary_large_image requires an og:image")

    return {"schema": SCHEMA, "ok": not errors, "errors": errors,
            "warnings": warnings, "fields": fields}


def is_og_complete(html):
    """True iff all four tags pass (warnings allowed)."""
    return check_og(html)["ok"]


def render_markdown(report):
    """Render a check_og report as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise OgMetaR54Error("report must come from check_og")
    lines = [f"# OpenGraph check: {'PASS' if report['ok'] else 'FAIL'}", ""]
    for tag in REQUIRED:
        value = report["fields"].get(tag)
        lines.append(f"- {tag}: {value!r}" if value is not None else f"- {tag}: (missing)")
    for bucket in ("errors", "warnings"):
        if report[bucket]:
            lines += ["", f"## {bucket}"]
            lines += [f"- {i['field']} [{i['code']}]: {i['message']}" for i in report[bucket]]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "REQUIRED", "CARD_VALUES", "OgMetaR54Error",
           "extract_tags", "check_og", "is_og_complete", "render_markdown"]
