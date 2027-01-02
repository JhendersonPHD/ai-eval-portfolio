"""Open Graph image ratio validator (pure Python, stdlib only).

Verifies ``og:image`` dimensions against the Open Graph 1200x630
recommendation by *aspect ratio*, not exact pixel size: a 600x315
image has the same ratio and passes, while 1200x600 does not.
Exact-size enforcement is opt-in via ``require_exact_size``.

Distinct from ``ft7_poster_ratio_ok`` (generic 16:9 / 3:2 targets,
no OG tags) and ``ft7_og_meta_validate`` (text/card checks, no
``og:image:width`` / ``og:image:height`` handling).

Inputs: dimension pairs, meta dicts (``og:image:width`` /
``og:image:height`` or ``image:width`` / ``image:height`` aliases),
or HTML documents. Outputs plain dicts; ``render_markdown`` formats
batch results. No I/O except ``check_file``.
"""
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-og-rat-q13/v1"
OG_IMAGE_WIDTH = 1200
OG_IMAGE_HEIGHT = 630
EXPECTED_RATIO = OG_IMAGE_WIDTH / OG_IMAGE_HEIGHT  # 40/21 ~= 1.9047619
DEFAULT_TOLERANCE = 0.01  # relative deviation from expected ratio

_WIDTH_KEYS = ("og:image:width", "image:width", "og:image_width")
_HEIGHT_KEYS = ("og:image:height", "image:height", "og:image_height")
_IMAGE_KEYS = ("og:image", "og:image:url", "image")


class OgRatError(ValueError):
    """Raised for bad dimensions, tolerances, or meta shapes."""


def parse_dimension(value, field="dimension"):
    """Parse a positive-int dimension from an int or digit string.

    Integral floats (``1200.0``) are accepted; bools, floats with a
    fraction, non-digit strings, and non-positive values are rejected.
    """
    if isinstance(value, bool):
        raise OgRatError(f"{field} must be a positive int, got {value!r}")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, float) and value.is_integer():
        parsed = int(value)
    elif isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
    else:
        raise OgRatError(f"{field} must be a positive int, got {value!r}")
    if parsed <= 0:
        raise OgRatError(f"{field} must be positive, got {value!r}")
    return parsed


def _validate_tolerance(tolerance):
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
        raise OgRatError(f"tolerance must be a number, got {tolerance!r}")
    if not 0 <= tolerance < 1:
        raise OgRatError(f"tolerance must be in [0, 1), got {tolerance!r}")
    return float(tolerance)


def aspect_ratio(width, height):
    """Actual width/height ratio for positive integer dimensions."""
    return parse_dimension(width, "width") / parse_dimension(height, "height")


def check_dimensions(width, height, *, tolerance=DEFAULT_TOLERANCE,
                     require_exact_size=False):
    """Check a dimension pair against 1200x630 within relative tolerance.

    ``ok`` is aspect-based unless ``require_exact_size`` is set, in
    which case the pair must also be exactly 1200x630. Returns a
    dict with ``issues`` (empty when ok) using codes
    ``ratio_mismatch`` and ``not_exact_size``.
    """
    w = parse_dimension(width, "width")
    h = parse_dimension(height, "height")
    tol = _validate_tolerance(tolerance)
    actual = w / h
    deviation = abs(actual - EXPECTED_RATIO) / EXPECTED_RATIO
    issues = []
    if deviation > tol:
        issues.append({
            "code": "ratio_mismatch", "field": "og:image",
            "message": f"aspect {w}x{h} ({actual:.4f}) deviates "
                       f"{deviation:.2%} from 1200x630 "
                       f"({EXPECTED_RATIO:.4f}); tolerance {tol:.2%}",
        })
    if require_exact_size and (w, h) != (OG_IMAGE_WIDTH, OG_IMAGE_HEIGHT):
        issues.append({
            "code": "not_exact_size", "field": "og:image",
            "message": f"expected exactly {OG_IMAGE_WIDTH}x{OG_IMAGE_HEIGHT}, got {w}x{h}",
        })
    return {
        "schema": SCHEMA, "width": w, "height": h,
        "expected_width": OG_IMAGE_WIDTH, "expected_height": OG_IMAGE_HEIGHT,
        "actual_ratio": actual, "expected_ratio": EXPECTED_RATIO,
        "relative_deviation": deviation, "tolerance": tol,
        "require_exact_size": bool(require_exact_size),
        "ok": not issues, "issues": issues,
    }


def _lookup(meta, keys):
    for key in keys:
        if key in meta:
            return meta[key]
    return None


def check_og_image(meta, *, tolerance=DEFAULT_TOLERANCE,
                   require_exact_size=False, require_image=True):
    """Validate ``og:image:width``/``og:image:height`` in a meta dict.

    Missing/invalid dimensions yield ``missing_width``,
    ``missing_height``, ``invalid_width``, ``invalid_height`` issues
    instead of raising; a present pair is delegated to
    ``check_dimensions``. ``require_image`` flags a missing
    ``og:image`` URL with ``missing_image``.
    """
    if not isinstance(meta, dict):
        raise OgRatError(f"meta must be a dict, got {type(meta).__name__}")
    issues = []
    if require_image and not _lookup(meta, _IMAGE_KEYS):
        issues.append({"code": "missing_image", "field": "og:image",
                       "message": "og:image is required"})
    dims = {}
    for field, keys, code in (
            ("width", _WIDTH_KEYS, "missing_width"),
            ("height", _HEIGHT_KEYS, "missing_height")):
        raw = _lookup(meta, keys)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            issues.append({"code": code, "field": f"og:image:{field}",
                           "message": f"og:image:{field} is required"})
            continue
        try:
            dims[field] = parse_dimension(raw, f"og:image:{field}")
        except OgRatError:
            issues.append({"code": f"invalid_{field}",
                           "field": f"og:image:{field}",
                           "message": f"og:image:{field} must be a positive int, got {raw!r}"})
    if len(dims) == 2:
        result = check_dimensions(dims["width"], dims["height"],
                                  tolerance=tolerance,
                                  require_exact_size=require_exact_size)
        issues.extend(result["issues"])
        report = result
    else:
        report = {"width": dims.get("width"), "height": dims.get("height"),
                  "expected_width": OG_IMAGE_WIDTH,
                  "expected_height": OG_IMAGE_HEIGHT,
                  "actual_ratio": None, "expected_ratio": EXPECTED_RATIO,
                  "relative_deviation": None, "tolerance": _validate_tolerance(tolerance),
                  "require_exact_size": bool(require_exact_size)}
    report = {**report, "schema": SCHEMA, "ok": not issues, "issues": issues,
              "image": _lookup(meta, _IMAGE_KEYS)}
    return report


class _OgParser(HTMLParser):
    """Collect <meta property/name> contents for og:image* keys."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "meta":
            return
        attr = dict(attrs)
        key = (attr.get("property") or attr.get("name") or "").strip().lower()
        if key in _IMAGE_KEYS + _WIDTH_KEYS + _HEIGHT_KEYS:
            self.meta[key] = (attr.get("content") or "").strip()


def extract_og_meta(html):
    """Return the og:image* meta dict from an HTML document string."""
    if not isinstance(html, str):
        raise OgRatError(f"html must be a str, got {type(html).__name__}")
    parser = _OgParser()
    parser.feed(html)
    return parser.meta


def check_html(html, **kwargs):
    """Validate og:image dimensions extracted from an HTML string."""
    return check_og_image(extract_og_meta(html), **kwargs)


def check_file(path, **kwargs):
    """Validate og:image dimensions in an HTML file on disk."""
    return check_html(Path(path).read_text(encoding="utf-8"), **kwargs)


def resize_to_og(width, height):
    """Target size and uniform scale factor to reach exactly 1200x630.

    Aspect is not preserved when the source ratio differs; use
    ``crop_to_og`` first for a ratio-preserving fix.
    """
    w = parse_dimension(width, "width")
    h = parse_dimension(height, "height")
    return {"width": OG_IMAGE_WIDTH, "height": OG_IMAGE_HEIGHT,
            "scale_x": OG_IMAGE_WIDTH / w, "scale_y": OG_IMAGE_HEIGHT / h}


def crop_to_og(width, height):
    """Largest centered sub-rect of the source with exactly 1200:630 ratio."""
    w = parse_dimension(width, "width")
    h = parse_dimension(height, "height")
    target = Fraction(OG_IMAGE_WIDTH, OG_IMAGE_HEIGHT)
    if Fraction(w, h) > target:  # too wide: trim width
        crop_w = int(h * target)
        crop_h = h
    else:  # too tall (or exact): trim height
        crop_w = w
        crop_h = int(w / target)
    crop_w = max(1, crop_w)
    crop_h = max(1, crop_h)
    return {"width": crop_w, "height": crop_h,
            "source_x": (w - crop_w) // 2, "source_y": (h - crop_h) // 2}


def check_images(entries, **kwargs):
    """Batch-check dimension pairs or meta dicts.

    Accepts a list of ``{"width", "height"}`` dicts, meta dicts
    (with ``og:image:width``/``og:image:height``), or a
    ``{"images"|"items"|"entries": [...]}`` wrapper. Each result
    gains an ``id`` from ``id``/``name``/``url``/``og:image`` when
    present. Inputs are not mutated.
    """
    if isinstance(entries, dict):
        for key in ("images", "items", "entries"):
            if isinstance(entries.get(key), list):
                entries = entries[key]
                break
        else:
            entries = [entries]
    if not isinstance(entries, list):
        raise OgRatError(f"entries must be a list, got {type(entries).__name__}")
    results = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise OgRatError(f"entry must be a dict, got {entry!r}")
        if "width" in entry or "height" in entry:
            result = check_dimensions(entry.get("width"), entry.get("height"), **kwargs)
        else:
            result = check_og_image(entry, **kwargs)
        ident = entry.get("id") or entry.get("name") or entry.get("url") \
            or entry.get("og:image") or result.get("image")
        if ident:
            result = {"id": ident, **result}
        results.append(result)
    return results


def render_markdown(results):
    """Render ``check_dimensions``/``check_og_image`` results as Markdown."""
    if isinstance(results, dict):
        results = [results]
    lines = ["# OG image ratio (1200x630)", ""]
    for result in results:
        label = result.get("id") or result.get("image") or "og:image"
        dims = f"{result.get('width')}x{result.get('height')}"
        status = "PASS" if result.get("ok") else "FAIL"
        lines.append(f"- [{status}] {label}: {dims} "
                     f"(deviation {result.get('relative_deviation')})")
        for issue in result.get("issues", []):
            lines.append(f"  - {issue['code']}: {issue['message']}")
    return "\n".join(lines) + "\n"
