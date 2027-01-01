"""Project thumbnail aspect-ratio geometry (pure Python, stdlib only).

Verifies card thumbnails match an expected 16:9 or 3:2 ratio and
computes the exact crop (cover) or padding (contain) needed to reach
it. Distinct from ``demo_thumb_aspect`` (declared vs actual, HTML
tags) and ``poster_aspect_audit`` (named targets, PNG header reads):
this one is pure dimension geometry, no file or HTML I/O.

Public API:
    ratio_of(width, height) -> float
    check_ratio(width, height, *, expected="16:9", tolerance=0.01) -> dict
    crop_to_ratio(width, height, expected) -> dict
    letterbox_to_ratio(width, height, expected) -> dict
    nearest_target(width, height, targets=("16:9", "3:2")) -> dict
    check_ratios(entries) -> list[dict]
    render_markdown(results) -> str

``expected`` may be ``"16:9"``/``"3:2"`` (or any ``"W:H"``), a
positive float ratio, or a ``(width, height)`` pair. Tolerance is a
relative deviation: ``abs(actual - expected) / expected``.
Strict L2/L3 air-gap.
"""
from fractions import Fraction

SCHEMA = "l3-portfolio/ft7-poster-ratio-ok/v1"
DEFAULT_TARGETS = ("16:9", "3:2")


class PosterRatioError(ValueError):
    """Raised for bad dimensions, ratios, or tolerances."""


def _positive_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise PosterRatioError(f"{field} must be a positive int, got {value!r}")
    return value


def _expected_ratio(expected):
    """Normalize an expected ratio to a Fraction (exact, no float drift)."""
    if isinstance(expected, bool):
        raise PosterRatioError(f"expected ratio invalid: {expected!r}")
    if isinstance(expected, (int, float)):
        if expected <= 0:
            raise PosterRatioError(f"expected ratio must be > 0, got {expected!r}")
        return Fraction(expected).limit_denominator(1000)
    if isinstance(expected, str) and ":" in expected:
        parts = expected.split(":")
        if len(parts) != 2:
            raise PosterRatioError(f"expected ratio must be 'W:H', got {expected!r}")
        try:
            width, height = int(parts[0]), int(parts[1])
        except ValueError:
            raise PosterRatioError(f"expected ratio must be 'W:H' ints, got {expected!r}") from None
        if width <= 0 or height <= 0:
            raise PosterRatioError(f"expected ratio parts must be > 0, got {expected!r}")
        return Fraction(width, height)
    if isinstance(expected, (tuple, list)) and len(expected) == 2:
        return Fraction(_positive_int(expected[0], "expected width"),
                        _positive_int(expected[1], "expected height"))
    raise PosterRatioError(f"expected ratio must be 'W:H', a float, or (w, h), got {expected!r}")


def _expected_label(expected, ratio):
    return expected if isinstance(expected, str) else f"{ratio.numerator}:{ratio.denominator}"


def ratio_of(width, height):
    """Actual width/height ratio for positive integer dimensions."""
    return _positive_int(width, "width") / _positive_int(height, "height")


def check_ratio(width, height, *, expected="16:9", tolerance=0.01):
    """Check dimensions against an expected ratio within relative tolerance."""
    width, height = _positive_int(width, "width"), _positive_int(height, "height")
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or tolerance < 0:
        raise PosterRatioError(f"tolerance must be a non-negative number, got {tolerance!r}")
    target = _expected_ratio(expected)
    deviation = abs(Fraction(width, height) - target) / target
    return {"schema": SCHEMA, "width": width, "height": height,
            "actual_ratio": width / height, "expected": _expected_label(expected, target),
            "expected_ratio": float(target), "relative_deviation": float(deviation),
            "tolerance": float(tolerance), "ok": deviation <= Fraction(str(tolerance))}


def crop_to_ratio(width, height, expected="16:9"):
    """Largest centered sub-rect of the source with exactly the expected ratio."""
    width, height = _positive_int(width, "width"), _positive_int(height, "height")
    target = _expected_ratio(expected)
    if Fraction(width, height) > target:  # too wide: crop width
        crop_width = int(height * target)  # floor; never exceeds source
        crop_height = height
    else:  # too tall (or exact): crop height
        crop_width = width
        crop_height = int(width / target)
    return {"schema": SCHEMA, "mode": "cover", "source": [width, height],
            "expected": _expected_label(expected, target),
            "crop": {"x": (width - crop_width) // 2, "y": (height - crop_height) // 2,
                     "width": crop_width, "height": crop_height}}


def letterbox_to_ratio(width, height, expected="16:9"):
    """Padding to add (centered) so the padded canvas has the expected ratio."""
    width, height = _positive_int(width, "width"), _positive_int(height, "height")
    target = _expected_ratio(expected)
    if Fraction(width, height) < target:  # too tall: pad width
        canvas_width = int(height * target)
        canvas_height = height
    else:  # too wide (or exact): pad height
        canvas_width = width
        canvas_height = int(width / target)
    return {"schema": SCHEMA, "mode": "contain", "source": [width, height],
            "expected": _expected_label(expected, target),
            "canvas": {"width": canvas_width, "height": canvas_height},
            "pad_x": (canvas_width - width) // 2, "pad_y": (canvas_height - height) // 2,
            "source_x": (canvas_width - width) // 2, "source_y": (canvas_height - height) // 2}


def nearest_target(width, height, targets=DEFAULT_TARGETS):
    """Closest expected target by relative deviation."""
    if not targets:
        raise PosterRatioError("targets must be non-empty")
    best = None
    for target in targets:
        result = check_ratio(width, height, expected=target)
        if best is None or result["relative_deviation"] < best["relative_deviation"]:
            best = result
    return {"target": best["expected"], "relative_deviation": best["relative_deviation"],
            "ok_16_9_or_3_2": best["relative_deviation"] <= 0.01}


def check_ratios(entries):
    """Batch-check ``{width, height, expected?, tolerance?}`` entries."""
    try:
        items = list(entries)
    except TypeError:
        raise PosterRatioError(f"entries must be iterable, got {type(entries).__name__}") from None
    results = []
    for entry in items:
        if not isinstance(entry, dict) or "width" not in entry or "height" not in entry:
            raise PosterRatioError("each entry must be a dict with 'width' and 'height'")
        kwargs = {k: v for k, v in entry.items() if k in ("expected", "tolerance")}
        results.append(check_ratio(entry["width"], entry["height"], **kwargs))
    return results


def render_markdown(results):
    """Render ratio checks as a Markdown list."""
    lines = [f"# Poster ratio checks ({len(results)})", ""]
    if not results:
        lines.append("_No ratio checks._")
    else:
        for result in results:
            status = "OK" if result["ok"] else "OFF"
            lines.append(f"- {status} {result['width']}x{result['height']} vs "
                         f"{result['expected']} (deviation {result['relative_deviation']:.2%})")
    return "\n".join(lines) + "\n"
