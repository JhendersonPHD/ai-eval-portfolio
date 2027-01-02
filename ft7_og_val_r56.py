"""OpenGraph + Twitter card meta validator (pure stdlib).

Validates HTML ``<meta>`` tags (or a meta dict) for required keys and
length windows: ``og:title`` <= 60, ``twitter:title`` <= 70,
``og:description`` 50-160 (min is a warning), ``twitter:description``
<= 200, ``twitter:image:alt`` <= 420. Images must be absolute
``https://`` URLs with a known image extension; ``og:type`` and
``twitter:card`` must be known values. Twitter title/description/image
fall back to their ``og:`` counterparts when absent — the report's
``effective`` mapping shows the values crawlers actually see.
Distinct from ``ft7_og_meta_r54`` (four og/twitter keys, presence
only) and ``ft7_og_meta_validate`` (dict input, no twitter lengths).
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-og-val-r56/v1"
REQUIRED = ("og:title", "og:description", "og:image", "og:type",
            "og:url", "twitter:card")
CARD_VALUES = {"summary", "summary_large_image", "app", "player"}
TYPE_VALUES = {"website", "article", "book", "profile"}
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif")
# key -> (min_len, max_len, min_is_warning)
_LENGTHS = {
    "og:title": (1, 60, False),
    "twitter:title": (1, 70, False),
    "og:description": (50, 160, True),
    "twitter:description": (1, 200, False),
    "twitter:image:alt": (1, 420, False),
}
_FALLBACKS = {"twitter:title": "og:title",
              "twitter:description": "og:description",
              "twitter:image": "og:image"}


class OgValError(ValueError):
    """Raised for bad input types or required-key lists."""


class _MetaParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.fields = {}
        self.duplicates = []

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        values = dict(attrs)
        key = values.get("property") or values.get("name")
        content = values.get("content")
        if not key or content is None:
            return
        key = key.strip().lower()
        if key in self.fields:
            self.duplicates.append(key)
        else:
            self.fields[key] = content

    handle_startendtag = handle_starttag


def _fields_from(source):
    if isinstance(source, str):
        parser = _MetaParser()
        parser.feed(source)
        parser.close()
        return parser.fields, parser.duplicates
    if isinstance(source, dict):
        fields = {}
        for key, value in source.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise OgValError("meta dict keys and values must be str")
            fields.setdefault(key.strip().lower(), value)
        return fields, []
    raise OgValError(f"source must be HTML str or meta dict, got {type(source).__name__}")


def _issue(bucket, key, code, message):
    bucket.append({"key": key, "code": code, "message": message})


def _check_length(fields, key, errors, warnings):
    value = fields.get(key)
    if value is None or not value.strip():
        return
    min_len, max_len, min_is_warning = _LENGTHS[key]
    length = len(value.strip())
    if length > max_len:
        _issue(errors, key, "too_long",
               f"{key} is {length} chars, max {max_len}")
    elif length < min_len:
        _issue(warnings if min_is_warning else errors, key, "too_short",
               f"{key} is {length} chars, min {min_len}")


def _check_image(fields, key, errors):
    value = fields.get(key)
    if value is None or not value.strip():
        return
    parsed = urlparse(value.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        _issue(errors, key, "not_absolute_https",
               f"{key} must be an absolute https:// URL, got {value!r}")
    elif not parsed.path.lower().endswith(IMAGE_EXTS):
        _issue(errors, key, "bad_extension",
               f"{key} path must end in one of {IMAGE_EXTS}, got {value!r}")


def validate(source, *, required=REQUIRED):
    """Validate HTML or a meta dict.

    Returns ``{schema, ok, errors, warnings, fields, effective}``;
    ``ok`` means no errors. ``required`` replaces REQUIRED when given.
    """
    if isinstance(required, (list, tuple)) and required and all(
            isinstance(k, str) and k.strip() for k in required):
        required = tuple(k.strip().lower() for k in required)
    else:
        raise OgValError("required must be a non-empty list of non-empty str")
    fields, duplicates = _fields_from(source)
    errors, warnings = [], []
    for key in required:
        if key not in fields or not fields[key].strip():
            _issue(errors, key, "missing", f"{key} is required")
    for key in duplicates:
        _issue(warnings, key, "duplicate", f"{key} appears more than once; first wins")
    for key in _LENGTHS:
        _check_length(fields, key, errors, warnings)
    _check_image(fields, "og:image", errors)
    _check_image(fields, "twitter:image", errors)
    if fields.get("og:type") and fields["og:type"].strip().lower() not in TYPE_VALUES:
        _issue(errors, "og:type", "invalid_value",
               f"og:type {fields['og:type']!r} not one of {sorted(TYPE_VALUES)}")
    card = fields.get("twitter:card")
    if card and card.strip().lower() not in CARD_VALUES:
        _issue(errors, "twitter:card", "invalid_value",
               f"twitter:card {card.strip()!r} not one of {sorted(CARD_VALUES)}")
    elif card and card.strip().lower() == "summary_large_image" \
            and not fields.get("og:image", "").strip():
        _issue(errors, "twitter:card", "needs_image",
               "summary_large_image requires an og:image")
    effective = dict(fields)
    for twitter_key, og_key in _FALLBACKS.items():
        if twitter_key not in effective and og_key in fields:
            effective[twitter_key] = fields[og_key]
    return {"schema": SCHEMA, "ok": not errors, "errors": errors,
            "warnings": warnings, "fields": fields, "effective": effective}


def render_markdown(result):
    """Render a validate() result as Markdown."""
    if not isinstance(result, dict) or result.get("schema") != SCHEMA:
        raise OgValError("result must come from validate")
    lines = [f"# OG meta: {'PASS' if result['ok'] else 'FAIL'} "
             f"({len(result['errors'])} errors, {len(result['warnings'])} warnings)", ""]
    lines += [f"- ERROR {e['key']} [{e['code']}] {e['message']}" for e in result["errors"]]
    lines += [f"- warn  {w['key']} [{w['code']}] {w['message']}" for w in result["warnings"]]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "REQUIRED", "CARD_VALUES", "TYPE_VALUES", "OgValError",
           "validate", "render_markdown"]
