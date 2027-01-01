"""Chart axis label wrapper (pure Python, stdlib only).

Breaks long benchmark labels into at most two compact SVG lines,
balancing the split so neither line dominates (a greedy first-fit
wrap leaves a stub second line). Distinct from ``og_card_spec`` /
``port_caption_wrap_cli`` (plain char-budget wraps): this one is
axis-label specific, hard-splits over-long words, and renders
``<text>``/``<tspan>`` SVG directly.

Public API:
    wrap_axis_label(text, *, max_chars=24, max_lines=2) -> list[str]
    render_label_svg(lines, *, x, y, dy=1.2, text_anchor="end",
                     font_size=12, class_name="axis-label") -> str
    wrap_axis_labels(labels, **kwargs) -> list[list[str]]
    render_markdown(wrapped) -> str

Labels that fit in one line stay one line. Over-long single words
are hard-split at ``max_chars``. If two lines still cannot hold the
text, line 2 is filled to ``max_chars - 1`` and closed with ``…``.
Strict L2/L3 air-gap.
"""
import html

SCHEMA = "l3-portfolio/ft7-svg-label-wrap/v1"


class LabelWrapError(ValueError):
    """Raised for bad text, budgets, or render options."""


def _check_budget(max_chars, max_lines):
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars < 1:
        raise LabelWrapError(f"max_chars must be a positive int, got {max_chars!r}")
    if max_lines not in (1, 2):
        raise LabelWrapError(f"max_lines must be 1 or 2, got {max_lines!r}")


def _chunk_words(words, max_chars):
    """Hard-split words longer than max_chars into max_chars chunks."""
    chunks = []
    for word in words:
        if len(word) <= max_chars:
            chunks.append(word)
        else:
            chunks.extend(word[i:i + max_chars] for i in range(0, len(word), max_chars))
    return chunks


def _balanced_split(words, max_chars):
    """Split word list into two lines minimizing the longer line."""
    best, best_cost = None, None
    for index in range(1, len(words)):
        line1, line2 = " ".join(words[:index]), " ".join(words[index:])
        cost = (max(len(line1), len(line2)), abs(len(line1) - len(line2)))
        if best_cost is None or cost < best_cost:
            best, best_cost = (line1, line2), cost
    return best


def _greedy_two_lines(words, max_chars):
    """Fill line 1, then line 2 up to max_chars-1 plus an ellipsis."""
    line1, line2 = "", ""
    for word in words:
        if not line1 and len(word) <= max_chars:
            line1 = word
        elif line1 and len(line1) + 1 + len(word) <= max_chars:
            line1 += " " + word
        elif not line2 and len(word) <= max_chars - 1:
            line2 = word
        elif line2 and len(line2) + 1 + len(word) <= max_chars - 1:
            line2 += " " + word
    return [line1, line2 + "…"] if line2 else [line1 + "…"]


def wrap_axis_label(text, *, max_chars=24, max_lines=2):
    """Wrap one label into at most ``max_lines`` balanced lines."""
    _check_budget(max_chars, max_lines)
    if not isinstance(text, str):
        raise LabelWrapError(f"text must be a string, got {type(text).__name__}")
    cleaned = " ".join(text.split())
    if not cleaned:
        raise LabelWrapError("text must be non-empty")
    if len(cleaned) <= max_chars:
        return [cleaned]
    if max_lines == 1:
        return [cleaned[:max_chars - 1].rstrip() + "…"]
    words = _chunk_words(cleaned.split(), max_chars)
    if len(words) == 1:
        return [words[0]]
    split = _balanced_split(words, max_chars)
    if max(len(split[0]), len(split[1])) <= max_chars:
        return list(split)
    return _greedy_two_lines(words, max_chars)


def render_label_svg(lines, *, x, y, dy=1.2, text_anchor="end",
                     font_size=12, class_name="axis-label"):
    """Render wrapped lines as an SVG ``<text>`` with ``<tspan>`` rows."""
    if not lines or not all(isinstance(line, str) for line in lines):
        raise LabelWrapError("lines must be a non-empty list of strings")
    if text_anchor not in ("start", "middle", "end"):
        raise LabelWrapError(f"text_anchor must be start/middle/end, got {text_anchor!r}")
    if isinstance(font_size, bool) or not isinstance(font_size, (int, float)) or font_size <= 0:
        raise LabelWrapError(f"font_size must be positive, got {font_size!r}")
    tspans = []
    for index, line in enumerate(lines):
        attrs = f'x="{x}"' + (f' dy="{dy}em"' if index else "")
        tspans.append(f"<tspan {attrs}>{html.escape(line)}</tspan>")
    return (f'<text x="{x}" y="{y}" text-anchor="{text_anchor}" '
            f'font-size="{font_size}" class="{html.escape(class_name, quote=True)}">'
            + "".join(tspans) + "</text>")


def wrap_axis_labels(labels, **kwargs):
    """Wrap a batch of labels, preserving order."""
    try:
        items = list(labels)
    except TypeError:
        raise LabelWrapError(f"labels must be iterable, got {type(labels).__name__}") from None
    return [wrap_axis_label(item, **kwargs) for item in items]


def render_markdown(wrapped):
    """Render wrapped labels as a Markdown list."""
    lines = [f"# Wrapped axis labels ({len(wrapped)})", ""]
    if not wrapped:
        lines.append("_No labels._")
    else:
        for entry in wrapped:
            lines.append("- " + " / ".join(f"`{line}`" for line in entry))
    return "\n".join(lines) + "\n"
