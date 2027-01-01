"""Code snippet line highlighter for lab docs (pure Python, stdlib).

Parses compact highlight range specs such as ``"1,3-5,9"`` into validated
1-based line sets, formats line sets back to the canonical compact form,
and renders escaped ``<pre><code>`` blocks with highlighted lines plus a
small light/dark theme stylesheet. Strict L3 air-gap on snippet text.
"""
import html
import re

SCHEMA = "l3-portfolio/code-block-theme/v1"
_TOKEN_RE = re.compile(r"^(\d+)(?:-(\d+))?$")

THEMES = {
    "light": {"background": "#f6f8fa", "text": "#1f2328",
              "highlight": "#fff8c5", "border": "#d0d7de"},
    "dark": {"background": "#0d1117", "text": "#e6edf3",
             "highlight": "#3d2e00", "border": "#30363d"},
}


class CodeBlockError(ValueError):
    pass


def _check_line(value, *, max_lines=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CodeBlockError(f"line numbers are 1-based positive integers: {value!r}")
    if max_lines is not None and value > max_lines:
        raise CodeBlockError(f"line {value} exceeds max_lines {max_lines}")
    return value


def parse_highlight_spec(spec, *, max_lines=None):
    """Parse ``"1,3-5,9"`` into a sorted list of unique 1-based line numbers.

    Accepts a string spec or an iterable of ints. Whitespace around tokens
    is ignored. Rejects 0, negatives, reversed ranges, empty tokens and
    lines above ``max_lines``.
    """
    if isinstance(spec, str):
        if not spec.strip():
            raise CodeBlockError("highlight spec must be non-empty")
        lines = set()
        for token in spec.split(","):
            token = token.strip()
            match = _TOKEN_RE.match(token)
            if not match:
                raise CodeBlockError(f"invalid highlight token: {token!r}")
            start = _check_line(int(match.group(1)), max_lines=max_lines)
            if match.group(2) is None:
                lines.add(start)
            else:
                end = _check_line(int(match.group(2)), max_lines=max_lines)
                if end < start:
                    raise CodeBlockError(f"reversed range: {token!r}")
                lines.update(range(start, end + 1))
        return sorted(lines)
    if isinstance(spec, (list, tuple, set, frozenset)):
        return sorted({_check_line(value, max_lines=max_lines) for value in spec})
    raise CodeBlockError("highlight spec must be a string or iterable of ints")


def format_highlight_spec(lines):
    """Canonical compact spec for a line set: ``"1,3-5,9"`` (runs collapsed)."""
    if isinstance(lines, str):
        lines = parse_highlight_spec(lines)
    ordered = sorted({_check_line(value) for value in lines})
    if not ordered:
        raise CodeBlockError("at least one line is required")
    parts, start, previous = [], ordered[0], ordered[0]
    for value in ordered[1:]:
        if value == previous + 1:
            previous = value
            continue
        parts.append(f"{start}-{previous}" if previous > start else str(start))
        start = previous = value
    parts.append(f"{start}-{previous}" if previous > start else str(start))
    return ",".join(parts)


def is_highlighted(line, spec):
    """True when 1-based ``line`` is in ``spec`` (string or iterable)."""
    _check_line(line)
    return line in parse_highlight_spec(spec)


def _check_code(code):
    if not isinstance(code, str):
        raise CodeBlockError("code must be a string")
    if re.search(r"\bL2\b|GlassThorn", code, re.I):
        raise CodeBlockError("code breaks the strict L3 air-gap")
    return code


def highlight_lines(code, spec):
    """Return ``[(line_no, text, highlighted), ...]`` for each code line."""
    _check_code(code)
    lines = code.splitlines()
    highlighted = set(parse_highlight_spec(spec, max_lines=len(lines)))
    return [(number, text, number in highlighted)
            for number, text in enumerate(lines, start=1)]


def render_theme_css(theme="light"):
    """CSS for ``.code-block`` / ``.hl`` under the named theme."""
    if theme not in THEMES:
        raise CodeBlockError(f"unknown theme: {theme!r} (expected one of {sorted(THEMES)})")
    colors = THEMES[theme]
    return (
        f".code-block {{ background: {colors['background']}; color: {colors['text']}; "
        f"border: 1px solid {colors['border']}; padding: 1em; overflow-x: auto; }}\n"
        f".code-block .hl {{ background: {colors['highlight']}; display: block; }}\n"
        f".code-block .code-line {{ display: block; }}\n")


def render_code_block(code, spec, *, language=None, theme="light"):
    """Render an escaped ``<pre><code>`` block with highlighted lines.

    Each line becomes ``<span class="code-line" data-line="N">``; highlighted
    lines add the ``hl`` class. ``language`` (if given) sets
    ``class="language-<lang>"``; ``theme`` is validated against THEMES.
    """
    if theme not in THEMES:
        raise CodeBlockError(f"unknown theme: {theme!r} (expected one of {sorted(THEMES)})")
    if language is not None and (not isinstance(language, str)
                                 or not re.match(r"^[a-zA-Z0-9_+-]+$", language.strip())):
        raise CodeBlockError("language must be a simple identifier")
    rendered = "".join(
        f'<span class="code-line{" hl" if highlighted else ""}" data-line="{number}">'
        f"{html.escape(text) or ' '}</span>\n"
        for number, text, highlighted in highlight_lines(code, spec))
    code_class = f' class="language-{html.escape(language.strip(), quote=True)}"' if language else ""
    return f'<pre class="code-block"><code{code_class}>\n{rendered}</pre>\n'
