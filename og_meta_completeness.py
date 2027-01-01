"""OG metadata completeness checker (pure Python, stdlib only).

Verifies case-study HTML (or an equivalent metadata dict) carries the
fields a social crawler needs: a real ``<title>``, a meta description,
an absolute canonical URL, and an absolute ``og:image`` with declared
``og:image:width`` / ``og:image:height``. No filesystem access: dims are
checked for presence/positivity (and warned against the 1200x630
standard), not against the image file. No CLI wrapper.

Public API: ``check_html``, ``check_metadata``, ``check_file``.
Report: ``{schema, ok, issues, metadata}``; ``ok`` means no errors.
"""
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/og-meta-completeness/v1"
_PLACEHOLDERS = {"tbd", "todo", "unknown", "placeholder", "lorem ipsum", ""}
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)


def _issue(code, field, message, severity="error"):
    return {"path": "$", "code": code, "field": field,
            "message": message, "severity": severity}


def _is_absolute_http(value):
    if not isinstance(value, str):
        return False
    parts = urlparse(value.strip())
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _is_positive_int(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return value > 0
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip()) > 0
    return False


class _HeadParser(HTMLParser):
    """Collect <title>, meta property/name->content, canonical href."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self._in_title = False
        self._title_parts = []
        self.meta = {}          # key -> first content
        self.duplicates = []    # keys seen more than once
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
            self._title_parts = []
        elif tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").strip().lower()
            if key:
                if key in self.meta:
                    self.duplicates.append(key)
                else:
                    self.meta[key] = attrs.get("content", "").strip()
        elif tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            if self.canonical is None:
                self.canonical = attrs.get("href", "").strip()

    def handle_data(self, data):
        if self._in_title:
            self._title_parts.append(data)

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self._in_title = False
            self.title = "".join(self._title_parts).strip()


def _extract_from_html(html):
    parser = _HeadParser()
    parser.feed(html)
    parser.close()
    return {
        "title": parser.title,
        "description": parser.meta.get("description") or parser.meta.get("og:description"),
        "canonical": parser.canonical,
        "og_title": parser.meta.get("og:title"),
        "og_url": parser.meta.get("og:url"),
        "og_image": parser.meta.get("og:image"),
        "image_width": parser.meta.get("og:image:width"),
        "image_height": parser.meta.get("og:image:height"),
        "og_type": parser.meta.get("og:type"),
        "twitter_card": parser.meta.get("twitter:card"),
        "_duplicates": parser.duplicates,
    }


def _first(mapping, keys):
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _extract_from_dict(data):
    if not isinstance(data, dict):
        raise ValueError("metadata must be a dict")
    return {
        "title": _first(data, ("title", "og_title")),
        "description": _first(data, ("description", "og_description")),
        "canonical": _first(data, ("canonical", "canonical_url")),
        "og_title": _first(data, ("og_title",)),
        "og_url": _first(data, ("og_url", "url")),
        "og_image": _first(data, ("og_image", "image", "image_url")),
        "image_width": _first(data, ("image_width", "og_image_width", "width")),
        "image_height": _first(data, ("image_height", "og_image_height", "height")),
        "og_type": _first(data, ("og_type",)),
        "twitter_card": _first(data, ("twitter_card",)),
        "_duplicates": [],
    }


def _validate(meta, *, expected_dims=(1200, 630)):
    issues = []
    for key in meta.get("_duplicates", []):
        issues.append(_issue("duplicate_meta", key, f"duplicate meta tag {key!r}"))

    title = meta.get("title")
    if not title or title.strip().lower() in _PLACEHOLDERS:
        issues.append(_issue("missing_title", "title",
                             "missing or placeholder <title>"))
    elif _AIR_GAP_RE.search(title):
        issues.append(_issue("air_gap", "title",
                             "title breaks the strict L3 air-gap (L2/GlassThorn)"))
    if meta.get("og_title") and title and meta["og_title"].strip() != title.strip():
        issues.append(_issue("og_title_mismatch", "og:title",
                             "og:title differs from <title>"))

    description = meta.get("description")
    if not description or description.strip().lower() in _PLACEHOLDERS:
        issues.append(_issue("missing_description", "description",
                             "missing or placeholder meta description"))
    elif len(description.strip()) < 20:
        issues.append(_issue("description_too_short", "description",
                             "description under 20 characters"))
    elif len(description) > 160:
        issues.append(_issue("description_too_long", "description",
                             "description over 160 characters", severity="warning"))
    elif _AIR_GAP_RE.search(description):
        issues.append(_issue("air_gap", "description",
                             "description breaks the strict L3 air-gap (L2/GlassThorn)"))

    canonical = meta.get("canonical")
    if not canonical:
        issues.append(_issue("missing_canonical", "canonical",
                             "missing <link rel=canonical>"))
    elif not _is_absolute_http(canonical):
        issues.append(_issue("canonical_not_absolute", "canonical",
                             "canonical must be an absolute http(s) URL"))
    if meta.get("og_url") and canonical and meta["og_url"].strip() != canonical.strip():
        issues.append(_issue("og_url_mismatch", "og:url",
                             "og:url differs from canonical"))

    image = meta.get("og_image")
    if not image:
        issues.append(_issue("missing_image", "og:image", "missing og:image"))
    elif not _is_absolute_http(image):
        issues.append(_issue("image_not_absolute", "og:image",
                             "og:image must be an absolute http(s) URL"))

    width, height = meta.get("image_width"), meta.get("image_height")
    if not _is_positive_int(width):
        issues.append(_issue("missing_image_width", "og:image:width",
                             "missing or non-positive og:image:width"))
    if not _is_positive_int(height):
        issues.append(_issue("missing_image_height", "og:image:height",
                             "missing or non-positive og:image:height"))
    if _is_positive_int(width) and _is_positive_int(height) and expected_dims:
        if (int(width), int(height)) != tuple(expected_dims):
            issues.append(_issue("image_dims_not_standard", "og:image",
                                 f"image dims {width}x{height} != standard "
                                 f"{expected_dims[0]}x{expected_dims[1]}",
                                 severity="warning"))

    if not meta.get("og_type"):
        issues.append(_issue("missing_og_type", "og:type",
                             "missing og:type", severity="warning"))
    if not meta.get("twitter_card"):
        issues.append(_issue("missing_twitter_card", "twitter:card",
                             "missing twitter:card", severity="warning"))
    return issues


def _report(meta, *, expected_dims=(1200, 630)):
    issues = _validate(meta, expected_dims=expected_dims)
    public = {k: v for k, v in meta.items() if not k.startswith("_")}
    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues, "metadata": public}


def check_html(html, *, expected_dims=(1200, 630)):
    """Check a full HTML document string."""
    return _report(_extract_from_html(html), expected_dims=expected_dims)


def check_metadata(data, *, expected_dims=(1200, 630)):
    """Check a metadata dict (title/description/canonical/og_image/dims)."""
    return _report(_extract_from_dict(data), expected_dims=expected_dims)


def check_file(path, *, expected_dims=(1200, 630)):
    """Check an HTML file on disk."""
    return check_html(Path(path).read_text(encoding="utf-8"),
                      expected_dims=expected_dims)
