"""Poster aspect verifier: 16:9 or 3:2 tolerance windows (pure stdlib).

Accepts dimensions from ``<img width height>`` attributes or manifest
entries (``width``/``height`` or a ``"WxH"`` string) and flags posters
outside both windows. A poster passes when its relative deviation
``|actual - target| / target`` is within *tolerance* (default 1%) of
either 16:9 or 3:2; the report names the nearest target either way.
Distinct from ``ft7_poster_ratio_ok`` (single expected ratio, plus
crop/letterbox geometry) and ``poster_aspect_audit`` (file-header
dims, og 1200x630 target, max-crop gate). No I/O. Strict L2/L3 air-gap.
"""
import re
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/ft7-poster-r19/v1"
TARGETS = {"16:9": 16 / 9, "3:2": 3 / 2}
DEFAULT_TOLERANCE = 0.01
_DIMS_RE = re.compile(r"^\s*(\d+)\s*x\s*(\d+)\s*$", re.I)


class PosterR19Error(ValueError):
    """Raised for bad dimensions, tolerance, or entries."""


def _positive_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise PosterR19Error(f"{field} must be a positive int, got {value!r}")
    return value


def _check_tolerance(tolerance):
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) \
            or not 0 <= tolerance < 1:
        raise PosterR19Error(f"tolerance must be in [0, 1), got {tolerance!r}")
    return float(tolerance)


def check_dimensions(width, height, *, tolerance=DEFAULT_TOLERANCE):
    """Check *width* x *height* against the 16:9 and 3:2 windows.

    Returns ``{width, height, ratio, nearest_target, deviation,
    matched_target, ok, tolerance}``; ``matched_target`` is the target
    inside tolerance, else ``None``.
    """
    width = _positive_int(width, "width")
    height = _positive_int(height, "height")
    tolerance = _check_tolerance(tolerance)
    ratio = width / height
    deviations = {name: abs(ratio - target) / target
                  for name, target in TARGETS.items()}
    nearest = min(deviations, key=deviations.get)
    matched = next((name for name, dev in deviations.items()
                    if dev <= tolerance), None)
    return {"width": width, "height": height, "ratio": ratio,
            "nearest_target": nearest, "deviation": deviations[nearest],
            "matched_target": matched, "ok": matched is not None,
            "tolerance": tolerance}


def _parse_dims_string(value):
    match = _DIMS_RE.match(value) if isinstance(value, str) else None
    if not match:
        raise PosterR19Error(f"dimensions must be 'WxH', got {value!r}")
    return int(match.group(1)), int(match.group(2))


def _dims_from_entry(entry):
    if not isinstance(entry, dict):
        raise PosterR19Error(f"poster entry must be a dict, got {type(entry).__name__}")
    if "dimensions" in entry and entry["dimensions"] is not None:
        return _parse_dims_string(entry["dimensions"])
    if "width" in entry or "height" in entry:
        return _positive_int(entry.get("width"), "width"), \
            _positive_int(entry.get("height"), "height")
    raise PosterR19Error(f"poster entry needs width/height or dimensions: {entry!r}")


def check_posters(entries, *, tolerance=DEFAULT_TOLERANCE):
    """Batch-check manifest entries (dicts with id + dims).

    Returns ``{schema, ok, total, passed, results}``; each result gains
    the entry's ``id`` (``None`` when absent) and ``name`` when present.
    """
    if not isinstance(entries, (list, tuple)):
        raise PosterR19Error(f"entries must be a list, got {type(entries).__name__}")
    _check_tolerance(tolerance)
    results = []
    for entry in entries:
        width, height = _dims_from_entry(entry)
        result = check_dimensions(width, height, tolerance=tolerance)
        result["id"] = entry.get("id")
        if "name" in entry:
            result["name"] = entry["name"]
        results.append(result)
    passed = sum(1 for r in results if r["ok"])
    return {"schema": SCHEMA, "ok": passed == len(results), "total": len(results),
            "passed": passed, "results": results}


class _ImgScanner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.images.append({"attrs": dict(attrs), "line": self.getpos()[0]})

    handle_startendtag = handle_starttag


def check_img_tags(html, *, tolerance=DEFAULT_TOLERANCE):
    """Check ``<img>`` width/height attributes in *html*.

    Images missing either attribute get ``ok=False`` with
    ``matched_target=None`` and a ``missing_dims`` flag; present dims
    are checked against both windows. Returns the check_posters shape
    plus per-result ``line``/``src``.
    """
    if not isinstance(html, str):
        raise PosterR19Error(f"html must be a str, got {type(html).__name__}")
    _check_tolerance(tolerance)
    scanner = _ImgScanner()
    scanner.feed(html)
    scanner.close()
    results = []
    for found in scanner.images:
        attrs = found["attrs"]
        try:
            width, height = int(attrs["width"]), int(attrs["height"])
        except (KeyError, TypeError, ValueError):
            width = height = None
        if width is None or width <= 0 or height is None or height <= 0:
            result = {"width": width, "height": height, "ratio": None,
                      "nearest_target": None, "deviation": None,
                      "matched_target": None, "ok": False,
                      "tolerance": float(tolerance), "missing_dims": True,
                      "line": found["line"], "src": attrs.get("src")}
        else:
            result = check_dimensions(width, height, tolerance=tolerance)
            result.update({"missing_dims": False, "line": found["line"],
                           "src": attrs.get("src")})
        results.append(result)
    passed = sum(1 for r in results if r["ok"])
    return {"schema": SCHEMA, "ok": passed == len(results), "total": len(results),
            "passed": passed, "results": results}


def render_markdown(report):
    """Render a check_posters/check_img_tags report as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise PosterR19Error("report must come from check_posters or check_img_tags")
    lines = [f"# Poster aspect: {report['passed']}/{report['total']} pass", ""]
    for result in report["results"]:
        label = result.get("id") or result.get("name") or result.get("src") or "?"
        dims = f"{result['width']}x{result['height']}" \
            if result.get("width") else "(missing dims)"
        lines.append(f"- [{'PASS' if result['ok'] else 'FAIL'}] {label}: {dims} "
                     f"nearest={result.get('nearest_target')} "
                     f"deviation={result.get('deviation')}")
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "TARGETS", "DEFAULT_TOLERANCE", "PosterR19Error",
           "check_dimensions", "check_posters", "check_img_tags",
           "render_markdown"]
