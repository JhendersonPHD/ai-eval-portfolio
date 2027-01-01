"""Showcase page title fit checker (pure Python, stdlib only).

Keeps ``<title>`` text crisp inside desktop search display ceilings:
both a character cap (default 60) and a pixel-width estimate (default
600px, the desktop SERP title width used across this repo's audits).
Character counts alone misjudge wide text (``W``, ``M``) vs narrow
text (``i``, ``l``), so width is estimated per character.

Public API:
    estimate_title_width(title) -> float
    check_meta_title(title, *, char_limit=60, pixel_limit=600,
                     min_chars=15) -> dict
    check_meta_titles(titles, **kwargs) -> list[dict]
    render_markdown(results) -> str

Width weights (px, approximate SERP font): space 2.8, narrow
``iljtf.,:;!|()[]`` 3.5, wide ``mwMW`` 11.0, uppercase 8.5, digits
8.0, everything else 6.5. ``truncated_preview`` cuts at the last
word boundary inside the pixel budget and appends ``…``.
Strict L2/L3 air-gap.
"""
SCHEMA = "l3-portfolio/ft7-meta-title-fit/v1"
_NARROW = set("iljtf.,:;!|()[]`'\"")
_WIDE = set("mwMW")


class MetaTitleError(ValueError):
    """Raised for bad limits or non-string titles."""


def _char_width(char):
    if char == " ":
        return 2.8
    if char in _NARROW:
        return 3.5
    if char in _WIDE:
        return 11.0
    if char.isupper():
        return 8.5
    if char.isdigit():
        return 8.0
    return 6.5


def estimate_title_width(title):
    """Estimated rendered width in pixels for a title string."""
    if not isinstance(title, str):
        raise MetaTitleError(f"title must be a string, got {type(title).__name__}")
    return sum(_char_width(char) for char in title)


def _truncated_preview(title, pixel_limit):
    width, cut = 0.0, 0
    for index, char in enumerate(title):
        width += _char_width(char)
        if width > pixel_limit:
            break
        cut = index + 1
    preview = title[:cut].rstrip()
    if " " in preview:
        preview = preview.rsplit(" ", 1)[0].rstrip()
    return preview + "…" if preview else "…"


def check_meta_title(title, *, char_limit=60, pixel_limit=600, min_chars=15):
    """Check one title against char and pixel ceilings."""
    if isinstance(char_limit, bool) or not isinstance(char_limit, int) or char_limit < 1:
        raise MetaTitleError(f"char_limit must be a positive int, got {char_limit!r}")
    if isinstance(pixel_limit, bool) or not isinstance(pixel_limit, (int, float)) or pixel_limit <= 0:
        raise MetaTitleError(f"pixel_limit must be positive, got {pixel_limit!r}")
    if isinstance(min_chars, bool) or not isinstance(min_chars, int) or min_chars < 0:
        raise MetaTitleError(f"min_chars must be a non-negative int, got {min_chars!r}")
    if not isinstance(title, str):
        raise MetaTitleError(f"title must be a string, got {type(title).__name__}")
    text = title.strip()
    issues = []
    if not text:
        issues.append({"kind": "empty", "message": "title is empty"})
    elif len(text) < min_chars:
        issues.append({"kind": "too_short", "message": f"title is {len(text)} chars (< {min_chars})"})
    if len(text) > char_limit:
        issues.append({"kind": "too_long_chars",
                       "message": f"title is {len(text)} chars (> {char_limit})"})
    width = estimate_title_width(text)
    if width > pixel_limit:
        issues.append({"kind": "too_long_pixels",
                       "message": f"title estimates {width:.0f}px (> {pixel_limit:.0f}px)"})
    return {"schema": SCHEMA, "title": text, "length": len(text),
            "estimated_px": round(width, 1), "fits_chars": len(text) <= char_limit,
            "fits_pixels": width <= pixel_limit, "ok": not issues, "issues": issues,
            "truncated_preview": _truncated_preview(text, pixel_limit) if text else ""}


def check_meta_titles(titles, **kwargs):
    """Check a batch of titles, tagging each result with its index."""
    try:
        items = list(titles)
    except TypeError:
        raise MetaTitleError(f"titles must be iterable, got {type(titles).__name__}") from None
    results = []
    for index, title in enumerate(items):
        results.append({"index": index, **check_meta_title(title, **kwargs)})
    return results


def render_markdown(results):
    """Render title fit results as a Markdown list."""
    lines = [f"# Meta title fit ({len(results)})", ""]
    if not results:
        lines.append("_No titles._")
    else:
        for result in results:
            status = "OK" if result["ok"] else "FAIL"
            lines.append(f"- {status} title {result.get('index', '?')}: "
                         f"{result['length']} chars, ~{result['estimated_px']:.0f}px — "
                         f"{result['title'][:60]}")
    return "\n".join(lines) + "\n"
