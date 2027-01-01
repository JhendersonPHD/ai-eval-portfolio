"""Validate accessibility attributes on inline SVG graphics.

Pure Python, stdlib only, offline, deterministic. Walks an HTML/SVG
string, finds every ``<svg>`` element, and judges the three facts a
screen reader needs (W3C SVG-AAM, https://www.w3.org/TR/svg-aam-1.0/;
MDN img role, https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/img_role):

  1. an INFORMATIVE svg (default) carries an accessible name —
     ``aria-label`` or a non-empty first ``<title>`` — and a role
     (``img`` / ``graphics-document`` / ``graphics-symbol``);
  2. a DECORATIVE svg (``aria-hidden="true"`` or ``role="presentation"``
     / ``"none"``) must NOT also advertise a name (hidden + named is a
     contradiction the AT layer resolves inconsistently across browsers);
  3. every svg with width+height or intended to scale needs a syntactically
     valid ``viewBox``: four numbers, non-negative width/height, so the
     graphic scales instead of clipping — but an explicit pixel
     width AND height make viewBox optional (fixed-size icons are legal).

Findings are structured dicts: ``{"code", "severity", "svg_index",
"detail"}``. Codes: ``A1_missing_name``, ``A2_missing_role``,
``A3_bad_viewbox``, ``A4_hidden_but_named``, ``A5_title_not_first``,
``A6_empty_title``, ``A7_duplicate_title``, ``A8_invalid_role``.
``severity`` is ``"error"`` (A1-A4, A8 — real AT breakage) or
``"advisory"`` (A5-A7 — smell, still announced). ``audit_svg()`` returns
the findings list; ``is_clean()`` gates on errors only. No file I/O, no
clock: the caller decides what is a report and what is a gate.
"""
from __future__ import annotations

import re
from xml.etree import ElementTree

__all__ = ["audit_svg", "is_clean", "ERROR_CODES"]

ERROR_CODES = frozenset(
    {"A1_missing_name", "A2_missing_role", "A3_bad_viewbox",
     "A4_hidden_but_named", "A8_invalid_role"})

# presentation/none/img/graphics-document/graphics-symbol/marquee are the
# roles SVG-AAM maps for <svg>; anything else on an <svg> is a mistake.
_VALID_ROLES = frozenset({"img", "graphics-document", "graphics-symbol",
                          "presentation", "none", "marquee"})
_DECORATIVE_ROLES = frozenset({"presentation", "none"})

_NUMBER_RE = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?",
                        re.ASCII)

_TAG_RE = re.compile(r"<svg\b[^>]*>?", re.IGNORECASE)


def _find(title_el) -> str:
    if title_el is None:
        return ""
    return (title_el.text or "").strip()


def _split_tag(raw: str) -> dict[str, str]:
    """Attribute dict of one opening tag, names lower-cased."""
    attrs: dict[str, str] = {}
    for m in re.finditer(r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*"""
                         r"""("([^"]*)"|'([^']*)')""", raw):
        name = m.group(1).lower()
        value = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        attrs[name] = value
    return attrs


def _iter_svg_tags(markup: str):
    """Yield (index, attrs, inner_html) per top-level-encountered <svg>."""
    index = 0
    pos = 0
    while True:
        m = _TAG_RE.search(markup, pos)
        if m is None:
            return
        attrs = _split_tag(m.group(0))
        if m.group(0).rstrip().endswith("/>"):  # self-closing <svg/>
            inner = ""
            pos = m.end()
        else:
            # match the *next* closing </svg> at the same nesting depth so
            # nested <svg> roots each get judged on their own slice
            depth = 1
            cursor = m.end()
            scanner = re.compile(r"<svg\b[^>]*>|</svg\s*>", re.IGNORECASE)
            inner_end = len(markup)
            for sm in scanner.finditer(markup, cursor):
                if sm.group(0).lower().startswith("</"):
                    depth -= 1
                    if depth == 0:
                        inner_end = sm.start()
                        break
                elif not sm.group(0).rstrip().endswith("/>"):
                    depth += 1
            inner = markup[m.end():inner_end]
            pos = m.end()  # nested svgs are found by the outer loop too
        yield index, attrs, inner
        index += 1


def _parse_number(token: str) -> float | None:
    """Float for a full SVG-spec number token, else None."""
    m = _NUMBER_RE.fullmatch(token)
    return float(token) if m else None


def _viewbox_error(viewbox: str) -> str | None:
    # SVG "list-of-numbers": exactly 4 numbers separated by whitespace
    # and/or commas (https://www.w3.org/TR/SVG/coords.html#ViewBoxAttribute)
    tokens = [t for t in re.split(r"[,\s]+", viewbox.strip()) if t]
    if len(tokens) != 4:
        return f"viewBox is not four numbers: {viewbox!r}"
    nums = [_parse_number(t) for t in tokens]
    if any(n is None for n in nums):
        return f"viewBox is not four numbers: {viewbox!r}"
    _min_x, _min_y, width, height = nums
    if width < 0 or height < 0:
        return f"viewBox has negative size: {viewbox!r}"
    if width == 0 or height == 0:
        return f"viewBox has zero size: {viewbox!r}"
    return None


def _first_title(inner: str) -> tuple[str, bool, bool]:
    """(title text, tag present, title is the first element child)."""
    no_comments = re.sub(r"<!--.*?-->", "", inner, flags=re.DOTALL)
    if not re.search(r"<[a-zA-Z][\w:-]*\b", no_comments):
        return "", False, False
    title_first = no_comments.lstrip().lower().startswith("<title")
    try:
        root = ElementTree.fromstring(f"<_x>{inner}</_x>")
    except ElementTree.ParseError:
        return "", False, title_first
    titles = root.findall("./title")
    if not titles:
        return "", False, title_first
    return _find(titles[0]), True, title_first


def audit_svg(markup: str) -> list[dict]:
    """Every accessibility finding for every <svg> in ``markup``.

    ``svg_index`` is 0-based document order (nested roots get their own
    index). Empty list = the markup has no svgs or all pass.
    """
    if not isinstance(markup, str):
        raise TypeError("markup must be a str")
    findings: list[dict] = []

    def hit(code: str, svg_index: int, detail: str) -> None:
        findings.append({"code": code,
                         "severity": "error" if code in ERROR_CODES
                         else "advisory",
                         "svg_index": svg_index, "detail": detail})

    for svg_index, attrs, inner in _iter_svg_tags(markup):
        role = attrs.get("role", "").strip().lower()
        aria_hidden = attrs.get("aria-hidden", "").strip().lower()
        aria_label = attrs.get("aria-label", "").strip()
        labelledby = attrs.get("aria-labelledby", "").strip()
        viewbox = attrs.get("viewbox", "")
        width = attrs.get("width", "").strip()
        height = attrs.get("height", "").strip()

        if role and role not in _VALID_ROLES:
            hit("A8_invalid_role", svg_index,
                f'role="{role}" is not a valid SVG role')

        hidden = aria_hidden == "true"
        decorative = hidden or role in _DECORATIVE_ROLES
        title_text, title_present, title_first = _first_title(inner)
        named = bool(aria_label or labelledby or (title_present and title_text))
        if decorative:
            if named:
                hit("A4_hidden_but_named", svg_index,
                    'aria-hidden="true"/role="presentation" with an '
                    "accessible name; drop the name or stop hiding it")
            continue

        if not named:
            hit("A1_missing_name", svg_index,
                "informative <svg> has no aria-label, aria-labelledby "
                "or non-empty <title>")
        if not role:
            hit("A2_missing_role", svg_index,
                'no role attribute (expected "img" or a graphics role)')

        if title_present:
            if not title_text:
                hit("A6_empty_title", svg_index, "<title> is empty")
            if not title_first:
                hit("A5_title_not_first", svg_index,
                    "<title> is not the first element child; AT may "
                    "miss it")
            try:
                root = ElementTree.fromstring(f"<_x>{inner}</_x>")
                if len(root.findall("./title")) > 1:
                    hit("A7_duplicate_title", svg_index,
                        "more than one <title> child; only the first "
                        "is announced")
            except ElementTree.ParseError:
                pass  # malformed inner XML already limits A5/A7 checks

        if viewbox:
            err = _viewbox_error(viewbox)
            if err:
                hit("A3_bad_viewbox", svg_index, err)
        elif not (width and height):
            hit("A3_bad_viewbox", svg_index,
                "no viewBox and no explicit width+height pair; the "
                "graphic may not scale or may clip")

    return findings


def is_clean(markup: str) -> bool:
    """True when no ERROR-severity findings exist (advisories allowed)."""
    return all(f["severity"] != "error" for f in audit_svg(markup))
