"""OpenGraph meta validator (pure Python, stdlib only).

Confirms showcase title, description, image path, and card tags stay
complete and clean. Distinct from ``og_meta_completeness`` (HTML/dict
completeness plus image dimensions): this one validates a normalized
meta mapping with length bounds, placeholder/air-gap hygiene, a clean
relative-or-absolute image path, and ``twitter:card`` / ``og:type`` /
``og:url`` consistency.

Public API:
    normalize_meta(meta) -> dict
    validate_meta(meta, *, require_image=True, max_title=100,
                   max_description=300) -> dict
    validate_html(html, **kwargs) -> dict
    validate_file(path, **kwargs) -> dict
    render_markdown(report) -> str

Report: ``{schema, ok, issues, meta}``; ``ok`` is True when no
error-severity issue exists (warnings allowed). Issue:
``{code, field, message, severity}``. Strict L2/L3 air-gap.
"""
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-og-meta-validate/v1"

_ALIASES = {
    "title": "og:title", "og_title": "og:title", "og:title": "og:title",
    "description": "og:description", "og_description": "og:description",
    "og:description": "og:description",
    "image": "og:image", "og_image": "og:image", "og:image": "og:image",
    "card": "twitter:card", "twitter_card": "twitter:card",
    "twitter:card": "twitter:card",
    "type": "og:type", "og_type": "og:type", "og:type": "og:type",
    "url": "og:url", "og_url": "og:url", "og:url": "og:url",
}
_REQUIRED = ("og:title", "og:description", "twitter:card")
_CARDS = ("summary", "summary_large_image", "app", "player")
_TYPES = ("website", "article", "book", "profile")
_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif")
_PLACEHOLDERS = {"tbd", "todo", "unknown", "placeholder", "lorem ipsum", "n/a", "na"}
_AIR_GAP_RE = re.compile(
    r"\bL2\b|GlassThorn|Probate|koopa|bowser|mario|luigi|kingboo|"
    r"donkeykong|windtoad|firetoad|earthtoad|thor", re.I)


class OgMetaError(ValueError):
    """Raised for non-dict meta or non-str values."""


def normalize_meta(meta):
    """Map alias keys to canonical ``og:*``/``twitter:card`` keys.

    Unknown keys pass through lowercased. Values must be str; later
    duplicates of the same canonical key keep the first value.
    """
    if not isinstance(meta, dict):
        raise OgMetaError(f"meta must be a dict, got {type(meta).__name__}")
    normalized = {}
    for key, value in meta.items():
        if not isinstance(key, str):
            raise OgMetaError(f"meta key must be str, got {type(key).__name__}")
        if not isinstance(value, str):
            raise OgMetaError(f"meta[{key!r}] must be str, got {type(value).__name__}")
        canonical = _ALIASES.get(key.strip().lower(), key.strip().lower())
        normalized.setdefault(canonical, value.strip())
    return normalized


def _issue(code, field, message, severity="error"):
    return {"code": code, "field": field, "message": message, "severity": severity}


def _check_text(meta, field, *, max_len, min_len, issues, short_severity="warning"):
    value = meta.get(field)
    if value is None:
        issues.append(_issue("missing", field, f"{field} is required"))
        return
    if not value:
        issues.append(_issue("empty", field, f"{field} must not be empty"))
        return
    if len(value) > max_len:
        issues.append(_issue("too_long", field, f"{field} is {len(value)} chars (max {max_len})"))
    if len(value) < min_len:
        issues.append(_issue("too_short", field,
                             f"{field} is {len(value)} chars (min {min_len})", short_severity))
    if value.lower() in _PLACEHOLDERS:
        issues.append(_issue("placeholder", field, f"{field} looks like a placeholder: {value!r}"))
    if _AIR_GAP_RE.search(value):
        issues.append(_issue("air_gap", field, f"{field} breaks the strict L2/L3 air-gap"))


def _check_image(meta, *, require_image, issues):
    value = meta.get("og:image")
    if value is None:
        if require_image:
            issues.append(_issue("missing", "og:image", "og:image is required"))
        return
    if not value:
        issues.append(_issue("empty", "og:image", "og:image must not be empty"))
        return
    if any(ch.isspace() for ch in value) or "\\" in value:
        issues.append(_issue("bad_image_path", "og:image",
                             "og:image must not contain spaces or backslashes"))
    parsed = urlparse(value)
    if parsed.scheme:
        if parsed.scheme != "https" or not parsed.netloc:
            issues.append(_issue("bad_image_path", "og:image",
                                 "absolute og:image must be an https URL"))
        path = parsed.path
    else:
        if value.startswith("/"):
            issues.append(_issue("bad_image_path", "og:image",
                                 "relative og:image must not start with '/'"))
        if parsed.query or parsed.fragment:
            issues.append(_issue("bad_image_path", "og:image",
                                 "og:image must not carry a query or fragment"))
        path = value
    if ".." in path.split("/"):
        issues.append(_issue("bad_image_path", "og:image", "og:image must not contain '..' segments"))
    if not path.lower().endswith(_IMAGE_EXTS):
        issues.append(_issue("bad_image_path", "og:image",
                             f"og:image must end with one of {_IMAGE_EXTS}"))
    elif path != path.lower():
        issues.append(_issue("bad_image_path", "og:image", "og:image path must be lowercase"))


def _check_card(meta, issues):
    value = meta.get("twitter:card")
    if value is None:
        issues.append(_issue("missing", "twitter:card", "twitter:card is required"))
        return
    if value not in _CARDS:
        issues.append(_issue("bad_card", "twitter:card",
                             f"twitter:card must be one of {_CARDS}, got {value!r}"))
    elif value == "summary_large_image" and not meta.get("og:image"):
        issues.append(_issue("missing", "og:image",
                             "summary_large_image card requires og:image"))


def _check_type_and_url(meta, issues):
    value = meta.get("og:type")
    if value is not None and value not in _TYPES and not value.startswith(("video.", "music.", "product.")):
        issues.append(_issue("bad_type", "og:type",
                             f"og:type must be one of {_TYPES} or video./music./product.*, got {value!r}"))
    url = meta.get("og:url")
    if url is not None:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            issues.append(_issue("bad_url", "og:url", "og:url must be an absolute https URL"))


def validate_meta(meta, *, require_image=True, max_title=100, max_description=300):
    """Validate a meta dict; returns ``{schema, ok, issues, meta}``."""
    if max_title < 1 or max_description < 1:
        raise OgMetaError("max_title and max_description must be >= 1")
    normalized = normalize_meta(meta)
    issues = []
    _check_text(normalized, "og:title", max_len=max_title, min_len=1, issues=issues)
    _check_text(normalized, "og:description", max_len=max_description, min_len=40, issues=issues)
    _check_image(normalized, require_image=require_image, issues=issues)
    _check_card(normalized, issues)
    _check_type_and_url(normalized, issues)
    return {"schema": SCHEMA, "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues, "meta": normalized}


class _HeadParser(HTMLParser):
    """Collect <meta property/name> contents and duplicate keys."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.values = {}
        self.duplicates = []

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        attr = dict(attrs)
        key = attr.get("property") or attr.get("name")
        content = attr.get("content")
        if key and content is not None:
            key = key.strip().lower()
            if key in self.values:
                self.duplicates.append(key)
            else:
                self.values[key] = content.strip()


def validate_html(html, **kwargs):
    """Validate meta tags extracted from an HTML document string."""
    if not isinstance(html, str):
        raise OgMetaError(f"html must be str, got {type(html).__name__}")
    parser = _HeadParser()
    parser.feed(html)
    report = validate_meta(parser.values, **kwargs)
    for key in parser.duplicates:
        report["issues"].append(_issue("duplicate", key, f"{key} appears more than once", "warning"))
    report["ok"] = not any(i["severity"] == "error" for i in report["issues"])
    return report


def validate_file(path, **kwargs):
    """Validate meta tags in an HTML file on disk."""
    return validate_html(Path(path).read_text(encoding="utf-8"), **kwargs)


def render_markdown(report):
    """Render a validate_* report as Markdown."""
    lines = [f"# OG meta validation: {'OK' if report['ok'] else 'ISSUES'}", ""]
    if not report["issues"]:
        lines.append("_All checks passed._")
    else:
        for issue in report["issues"]:
            lines.append(f"- [{issue['severity']}] {issue['code']} ({issue['field']}): {issue['message']}")
    return "\n".join(lines) + "\n"
