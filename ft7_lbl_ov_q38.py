"""Chart x-axis tick label overlap check (pure Python, stdlib only).

Estimates rendered text width from a per-character em-factor model
(no font metrics available in stdlib) and flags adjacent SVG
x-axis tick labels whose boxes collide or fall inside ``min_gap``.
Distinct from ``ft7_svg_label_wrap`` (wraps one label into lines)
and ``ft7_chart_tick_nice`` (chooses tick values): this audits the
geometry of labels already placed on an axis.

Anchors follow SVG ``text-anchor``: ``middle`` (box centred on x),
``end`` (box ends at x), ``start`` (box starts at x). Without
explicit positions, ticks are assumed evenly spaced across
``plot_width`` (categorical-axis default).
"""
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/ft7-lbl-ov-q38/v1"
DEFAULT_FONT_SIZE = 12
DEFAULT_MIN_GAP = 2.0

# Em-factors (fraction of font-size) by character class. Approximation
# for typical sans-serif UI fonts; digits are tabular-ish, wide
# glyphs (m, w) are widest, narrow glyphs (i, l, j, ., space) narrow.
_NARROW = set(" iljtf.,:;!|()[]{}'\"`^~")
_WIDE = set("mwMW@#%&")
_DIGITS = set("0123456789")


def _em_factor(char):
    if char in _NARROW:
        return 0.30
    if char in _WIDE:
        return 0.85
    if char in _DIGITS:
        return 0.55
    if char.isupper():
        return 0.68
    return 0.55


def estimate_text_width(text, *, font_size=DEFAULT_FONT_SIZE):
    """Estimate rendered width in px for *text* at *font_size*.

    Sum of per-character em-factors times ``font_size``. Empty text
    is 0.0. This is a heuristic, not a font-metric measurement.
    """
    if not isinstance(text, str):
        raise LblOvError(f"text must be a str, got {type(text).__name__}")
    if isinstance(font_size, bool) or not isinstance(font_size, (int, float)) \
            or font_size <= 0:
        raise LblOvError(f"font_size must be positive, got {font_size!r}")
    return sum(_em_factor(char) for char in text) * float(font_size)


class LblOvError(ValueError):
    """Raised for bad labels, positions, anchors, or plot width."""


def _validate_anchor(anchor):
    if anchor not in ("start", "middle", "end"):
        raise LblOvError(f"anchor must be start/middle/end, got {anchor!r}")
    return anchor


def _box(x, width, anchor):
    if anchor == "middle":
        return x - width / 2, x + width / 2
    if anchor == "end":
        return x - width, x
    return x, x + width  # start


def _positions_for(labels, positions, plot_width):
    if positions is not None:
        if len(positions) != len(labels):
            raise LblOvError(f"positions ({len(positions)}) must match "
                             f"labels ({len(labels)})")
        result = []
        for pos in positions:
            if isinstance(pos, bool) or not isinstance(pos, (int, float)):
                raise LblOvError(f"position must be a number, got {pos!r}")
            result.append(float(pos))
        return result
    if isinstance(plot_width, bool) or not isinstance(plot_width, (int, float)) \
            or plot_width <= 0:
        raise LblOvError(f"plot_width must be positive, got {plot_width!r}")
    if len(labels) <= 1:
        return [float(plot_width) / 2] * len(labels)
    step = float(plot_width) / (len(labels) - 1)
    return [i * step for i in range(len(labels))]


def check_labels(labels, *, positions=None, plot_width=None,
                 font_size=DEFAULT_FONT_SIZE, min_gap=DEFAULT_MIN_GAP,
                 anchor="middle"):
    """Flag adjacent label pairs whose boxes collide or are too tight.

    Returns ``{schema, ok, pairs, issues, labels}``. Each pair has
    ``left``/``right`` labels, ``gap_px`` (negative = overlap), and
    ``status`` ``ok``/``tight``/``overlap``. ``issues`` lists only
    non-ok pairs (``tight`` when ``0 <= gap < min_gap``, ``overlap``
    when ``gap < 0``). Labels must be non-empty strings.
    """
    _validate_anchor(anchor)
    if isinstance(min_gap, bool) or not isinstance(min_gap, (int, float)) \
            or min_gap < 0:
        raise LblOvError(f"min_gap must be >= 0, got {min_gap!r}")
    if not isinstance(labels, (list, tuple)) or not labels:
        raise LblOvError("labels must be a non-empty list")
    for label in labels:
        if not isinstance(label, str) or not label.strip():
            raise LblOvError(f"label must be a non-empty str, got {label!r}")
    xs = _positions_for(list(labels), positions, plot_width)
    widths = [estimate_text_width(label, font_size=font_size)
              for label in labels]
    pairs, issues = [], []
    for index in range(len(labels) - 1):
        left_start, left_end = _box(xs[index], widths[index], anchor)
        right_start, right_end = _box(xs[index + 1], widths[index + 1], anchor)
        gap = right_start - left_end
        status = "overlap" if gap < 0 else ("tight" if gap < min_gap else "ok")
        pair = {"index": index, "left": labels[index], "right": labels[index + 1],
                "left_x": xs[index], "right_x": xs[index + 1],
                "left_width": widths[index], "right_width": widths[index + 1],
                "gap_px": gap, "status": status}
        pairs.append(pair)
        if status != "ok":
            issues.append({"code": status, "index": index,
                           "left": labels[index], "right": labels[index + 1],
                           "gap_px": gap,
                           "message": f"{labels[index]!r} and "
                                      f"{labels[index + 1]!r} gap {gap:.1f}px "
                                      f"(min_gap {min_gap}px)"})
    return {"schema": SCHEMA, "ok": not issues, "pairs": pairs,
            "issues": issues, "labels": list(labels),
            "font_size": float(font_size), "min_gap": float(min_gap),
            "anchor": anchor}


def suggest_stride(labels, *, positions=None, plot_width=None, **kwargs):
    """Smallest stride >= 1 whose kept labels (every *stride*-th) pass.

    Returns ``{"stride": k, "kept": [...], "dropped": n}``. With
    explicit positions, kept labels keep their original positions.
    Stride never exceeds ``len(labels)`` (a single label always passes).
    """
    if not isinstance(labels, (list, tuple)) or not labels:
        raise LblOvError("labels must be a non-empty list")
    base_positions = _positions_for(list(labels), positions, plot_width)
    for stride in range(1, len(labels) + 1):
        kept = list(labels[::stride])
        if len(kept) <= 1 or check_labels(
                kept, positions=base_positions[::stride], **kwargs)["ok"]:
            return {"stride": stride, "kept": kept,
                    "dropped": len(labels) - len(kept)}
    return {"stride": len(labels), "kept": list(labels[:1]),
            "dropped": len(labels) - 1}


class _TextParser(HTMLParser):
    """Collect <text> elements that carry an x attribute."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self._current = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "text":
            attr = dict(attrs)
            try:
                x = float(attr.get("x", ""))
            except ValueError:
                x = None
            self._current = {"x": x, "anchor": attr.get("text-anchor", "start"),
                             "font_size": attr.get("font-size"), "parts": []}

    def handle_data(self, data):
        if self._current is not None:
            self._current["parts"].append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "text" and self._current is not None:
            text = "".join(self._current["parts"]).strip()
            if self._current["x"] is not None and text:
                self.items.append({"x": self._current["x"], "text": text,
                                   "anchor": self._current["anchor"],
                                   "font_size": self._current["font_size"]})
            self._current = None


def extract_text_labels(svg):
    """Return ``[{x, text, anchor, font_size}]`` from SVG markup, sorted by x."""
    if not isinstance(svg, str) or not svg.strip():
        raise LblOvError("svg must be a non-empty string")
    parser = _TextParser()
    parser.feed(svg)
    return sorted(parser.items, key=lambda item: item["x"])


def check_svg(svg, *, font_size=DEFAULT_FONT_SIZE, min_gap=DEFAULT_MIN_GAP):
    """Check adjacent positioned ``<text>`` labels in an SVG string.

    Uses each element's own ``text-anchor``/``font-size`` when
    present, falling back to *font_size* and ``start``. Pairs are
    checked in x order with per-label anchors.
    """
    items = extract_text_labels(svg)
    if len(items) < 2:
        return {"schema": SCHEMA, "ok": True, "pairs": [], "issues": [],
                "labels": [item["text"] for item in items]}
    pairs, issues = [], []
    for index in range(len(items) - 1):
        left, right = items[index], items[index + 1]
        left_width = estimate_text_width(
            left["text"], font_size=_font_size(left, font_size))
        right_width = estimate_text_width(
            right["text"], font_size=_font_size(right, font_size))
        left_start, left_end = _box(left["x"], left_width,
                                    _validate_anchor(left["anchor"]))
        right_start, _ = _box(right["x"], right_width,
                              _validate_anchor(right["anchor"]))
        gap = right_start - left_end
        status = "overlap" if gap < 0 else ("tight" if gap < min_gap else "ok")
        pairs.append({"index": index, "left": left["text"],
                      "right": right["text"], "left_x": left["x"],
                      "right_x": right["x"], "left_width": left_width,
                      "right_width": right_width, "gap_px": gap,
                      "status": status})
        if status != "ok":
            issues.append({"code": status, "index": index,
                           "left": left["text"], "right": right["text"],
                           "gap_px": gap,
                           "message": f"{left['text']!r} and "
                                      f"{right['text']!r} gap {gap:.1f}px "
                                      f"(min_gap {min_gap}px)"})
    return {"schema": SCHEMA, "ok": not issues, "pairs": pairs,
            "issues": issues, "labels": [item["text"] for item in items]}


def _font_size(item, default):
    try:
        value = float(item.get("font_size") or "")
    except (TypeError, ValueError):
        return float(default)
    return value if value > 0 else float(default)


def render_markdown(report):
    """Render a check_labels/check_svg report as Markdown."""
    lines = [f"# Chart label overlap — {'PASS' if report.get('ok') else 'FAIL'}", ""]
    for pair in report.get("pairs", []):
        lines.append(f"- [{pair['status']}] {pair['left']!r} -> "
                     f"{pair['right']!r}: gap {pair['gap_px']:.1f}px")
    if not report.get("pairs"):
        lines.append("- Fewer than two labels; nothing to check.")
    return "\n".join(lines) + "\n"
