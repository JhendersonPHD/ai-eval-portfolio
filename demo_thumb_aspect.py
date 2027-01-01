"""Demo thumbnail aspect validator for showcase cards (pure Python, stdlib).

Verifies card poster metadata prevents layout shift (CLS) in responsive
grids: explicit positive width/height, an aspect ratio within tolerance
of an allowed target, and a declared ``aspect_ratio`` that matches the
actual dimensions. ``build_thumbnail_tag`` renders an ``<img>`` with
``width``/``height`` attributes (the browser reserves the box before
load) plus ``aspect-ratio`` CSS. Strict L3 air-gap on title/alt.
"""
import html
import re
from math import gcd

SCHEMA = "l3-portfolio/demo-thumb-aspect/v1"
ALLOWED_TARGETS = {"card": 16 / 9, "wide": 21 / 9, "square": 1.0, "four-three": 4 / 3}
_MIN_WIDTH, _MIN_HEIGHT = 320, 180
_MAX_WIDTH, _MAX_HEIGHT = 4096, 4096
_SRC_RE = re.compile(r"^(?:https?://\S+|\S+\.(?:webp|jpg|jpeg|png|avif))$", re.I)
_ASPECT_RE = re.compile(r"^\s*(\d+)\s*:\s*(\d+)\s*$")


class ThumbError(ValueError):
    pass


def _issue(code, message, *, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def aspect_ratio_str(width, height):
    """Reduced ``W:H`` string for positive dimensions, e.g. 1280x720 -> ``16:9``."""
    if not _positive_int(width) or not _positive_int(height):
        raise ThumbError("width and height must be positive integers")
    divisor = gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def parse_aspect(value):
    """Parse ``'16:9'`` or a positive float ratio into a float ratio."""
    if isinstance(value, bool):
        raise ThumbError(f"invalid aspect: {value!r}")
    if isinstance(value, (int, float)):
        if value <= 0:
            raise ThumbError(f"invalid aspect: {value!r}")
        return float(value)
    if isinstance(value, str):
        match = _ASPECT_RE.match(value)
        if match and int(match.group(1)) > 0 and int(match.group(2)) > 0:
            return int(match.group(1)) / int(match.group(2))
    raise ThumbError(f"invalid aspect: {value!r}")


def validate_thumbnail(entry, *, target="card", tolerance=0.01):
    """Return normalized thumbnail dict or raise ThumbError."""
    if target not in ALLOWED_TARGETS:
        raise ThumbError(f"unknown target: {target!r}")
    if not isinstance(entry, dict):
        raise ThumbError("thumbnail must be an object")
    for field in ("title", "alt"):
        value = entry.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ThumbError(f"{field} must be a non-empty string")
        if re.search(r"\bL2\b|GlassThorn", value, re.I):
            raise ThumbError(f"{field} breaks the strict L3 air-gap")
    src = entry.get("src")
    if not isinstance(src, str) or not _SRC_RE.match(src.strip()):
        raise ThumbError("src must be a relative or http(s) .webp/.jpg/.jpeg/.png/.avif path")
    if not _positive_int(entry.get("width")) or not _positive_int(entry.get("height")):
        raise ThumbError("width and height are required positive integers")
    out = {"title": entry["title"].strip(), "alt": entry["alt"].strip(),
           "src": src.strip(), "width": entry["width"], "height": entry["height"]}
    declared = entry.get("aspect_ratio")
    if declared is not None:
        parse_aspect(declared)  # validates form; normalized below
        out["aspect_ratio"] = declared.strip() if isinstance(declared, str) else declared
    return out


def check_thumbnail(entry, *, target="card", tolerance=0.01):
    """Check one entry; returns ``(normalized_or_None, issues)``."""
    try:
        thumb = validate_thumbnail(entry, target=target, tolerance=tolerance)
    except ThumbError as exc:
        return None, [_issue("invalid", str(exc))]
    issues = []
    if thumb["width"] < _MIN_WIDTH or thumb["height"] < _MIN_HEIGHT:
        issues.append(_issue("too_small",
                             f"{thumb['width']}x{thumb['height']} below minimum "
                             f"{_MIN_WIDTH}x{_MIN_HEIGHT}", severity="warning"))
    if thumb["width"] > _MAX_WIDTH or thumb["height"] > _MAX_HEIGHT:
        issues.append(_issue("too_large",
                             f"{thumb['width']}x{thumb['height']} above maximum "
                             f"{_MAX_WIDTH}x{_MAX_HEIGHT}"))
    actual = thumb["width"] / thumb["height"]
    if abs(actual - ALLOWED_TARGETS[target]) > tolerance:
        issues.append(_issue("aspect_mismatch",
                             f"actual {actual:.4f} differs from target {target} "
                             f"({ALLOWED_TARGETS[target]:.4f}) by more than {tolerance}"))
    if "aspect_ratio" in thumb and abs(parse_aspect(thumb["aspect_ratio"]) - actual) > tolerance:
        issues.append(_issue("declared_mismatch",
                             f"declared aspect_ratio {thumb['aspect_ratio']!r} does not "
                             f"match actual {aspect_ratio_str(thumb['width'], thumb['height'])}"))
    return thumb, issues


def is_layout_shift_safe(entry, *, target="card", tolerance=0.01):
    """True when dims are explicit, ratio matches target, declaration matches."""
    thumb, issues = check_thumbnail(entry, target=target, tolerance=tolerance)
    return thumb is not None and not any(i["severity"] == "error" for i in issues)


def check_manifest(data, *, target="card", tolerance=0.01):
    """Check a list or wrapper dict (``thumbnails``/``entries``/``items``)."""
    if isinstance(data, dict):
        for key in ("thumbnails", "entries", "items"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            raise ThumbError("manifest dict must contain thumbnails/entries/items list")
    if not isinstance(data, list):
        raise ThumbError("manifest must be a list")
    results, issues = [], []
    for entry in data:
        thumb, entry_issues = check_thumbnail(entry, target=target, tolerance=tolerance)
        results.append({"entry": thumb, "issues": entry_issues})
        issues.extend(entry_issues)
    return {"schema": SCHEMA, "results": results, "issues": issues,
            "ok": not any(i["severity"] == "error" for i in issues)}


def build_thumbnail_tag(entry, *, target="card", tolerance=0.01):
    """Render a CLS-safe ``<img>`` tag; raises ThumbError if not shift-safe."""
    thumb, issues = check_thumbnail(entry, target=target, tolerance=tolerance)
    if thumb is None or any(i["severity"] == "error" for i in issues):
        raise ThumbError(f"thumbnail not layout-shift-safe: {issues}")
    ratio = aspect_ratio_str(thumb["width"], thumb["height"])
    return (f'<img src="{html.escape(thumb["src"], quote=True)}" '
            f'alt="{html.escape(thumb["alt"], quote=True)}" '
            f'width="{thumb["width"]}" height="{thumb["height"]}" '
            f'loading="lazy" decoding="async" '
            f'style="aspect-ratio: {ratio};">')
