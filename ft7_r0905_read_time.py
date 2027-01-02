"""Case-study header read-time estimator (pure stdlib).

Estimates reading minutes for the *header* of a technical case study —
everything after frontmatter up to the first ``##`` heading — plus the
whole document, so a header badge can show the lead cost without
charging for the full article. Prose counts at ``wpm`` (default 200);
fenced, indented, and inline code counts at ``code_wpm`` (default
120). Distinct from ``ft7_cs_read_mins`` (whole document only) and
``ft7_case_read_min`` (per-section density tiers, no header badge,
no indented code blocks).
"""
import math
import re
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-r0905-read-time/v1"
DEFAULT_WPM = 200
DEFAULT_CODE_WPM = 120

_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019-][A-Za-z0-9]+)*")
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_H2_RE = re.compile(r"^\s{0,3}##\s+\S")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|!\[[^\]]*\]\[[^\]]*\]")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)|\[([^\]]*)\]\[[^\]]*\]")
_AUTOLINK_RE = re.compile(r"<(?:https?://|www\.)[^>\s]+>")
_INLINE_CODE_RE = re.compile(r"(`+)([^`]*?)\1")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_HEADING_LINE_RE = re.compile(r"^\s{0,3}#{1,6}\s+.*$", re.M)
_SYNTAX_RE = re.compile(
    r"^\s{0,3}(?:>\s?|(?:[-*+]|\d+[.)])\s+|---+\s*|===+\s*"
    r"|\|\s*[-:| ]+\|\s*)\s*", re.M)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)


class ReadTimeError(ValueError):
    """Raised for malformed inputs or non-positive rates."""


def _validate(text, wpm, code_wpm):
    if not isinstance(text, str):
        raise ReadTimeError(f"text must be a str: {type(text).__name__}")
    for name, rate in (("wpm", wpm), ("code_wpm", code_wpm)):
        if isinstance(rate, bool) or not isinstance(rate, (int, float)) or rate <= 0:
            raise ReadTimeError(f"{name} must be a positive number: {rate!r}")


def _split_code(lines):
    """Split lines into (prose_lines, code_lines).

    Fenced blocks (``` / ~~~, closing fence at least as long as the
    opener) and indented blocks (4 spaces or a tab) are code.
    """
    prose, code = [], []
    fence_char, fence_len = None, 0
    for line in lines:
        match = _FENCE_RE.match(line)
        if fence_char is None and match:
            # Opening delimiter (incl. info string) is not a code word.
            fence_char, fence_len = match.group(1)[0], len(match.group(1))
            continue
        if fence_char is not None:
            if match and match.group(1)[0] == fence_char \
                    and len(match.group(1)) >= fence_len:
                # Closing delimiter is not a code word either.
                fence_char, fence_len = None, 0
            else:
                code.append(line)
            continue
        if line.startswith("    ") or line.startswith("\t"):
            code.append(line)
        else:
            prose.append(line)
    return prose, code


def _header_lines(lines):
    """Lines before the first H2 outside fenced code (whole doc if none)."""
    fence_char, fence_len = None, 0
    for index, line in enumerate(lines):
        match = _FENCE_RE.match(line)
        if fence_char is None and match:
            fence_char, fence_len = match.group(1)[0], len(match.group(1))
        elif fence_char is not None:
            if match and match.group(1)[0] == fence_char \
                    and len(match.group(1)) >= fence_len:
                fence_char, fence_len = None, 0
        elif _H2_RE.match(line):
            return lines[:index]
    return lines


def _count(text, *, wpm, code_wpm):
    """Return (prose_words, code_words) for cleaned prose/code lines."""
    text = _HEADING_LINE_RE.sub("", text)
    text = _SYNTAX_RE.sub("", text)
    text = _IMAGE_RE.sub("", text)
    text = _LINK_RE.sub(lambda m: m.group(1) or m.group(2) or "", text)
    text = _AUTOLINK_RE.sub("", text)
    inline_code = []

    def _capture(match):
        inline_code.append(match.group(2))
        return " "

    text = _INLINE_CODE_RE.sub(_capture, text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _SYNTAX_RE.sub("", text)
    prose_words = len(_WORD_RE.findall(text))
    code_words = len(_WORD_RE.findall("\n".join(inline_code)))
    return prose_words, code_words


def _minutes(prose_words, code_words, *, wpm, code_wpm):
    return math.ceil(prose_words / wpm + code_words / code_wpm) \
        if prose_words or code_words else 0


def estimate_header(text, *, wpm=DEFAULT_WPM, code_wpm=DEFAULT_CODE_WPM):
    """Estimate header and whole-document read time for markdown.

    Returns word counts, float minute components, and integer
    (ceiling) ``minutes`` / ``header_minutes``. Frontmatter, HTML
    comments, and images are excluded; table cell text counts as prose.
    """
    _validate(text, wpm, code_wpm)
    body = _FRONTMATTER_RE.sub("", text, count=1)
    lines = body.splitlines()
    prose_lines, code_lines = _split_code(lines)
    prose_words, inline_words = _count("\n".join(prose_lines), wpm=wpm, code_wpm=code_wpm)
    code_words = len(_WORD_RE.findall("\n".join(code_lines))) + inline_words
    header_prose, header_code_lines = _split_code(_header_lines(lines))
    header_prose_words, header_inline = _count(
        "\n".join(header_prose), wpm=wpm, code_wpm=code_wpm)
    header_code_words = len(_WORD_RE.findall("\n".join(header_code_lines))) \
        + header_inline
    return {
        "schema": SCHEMA,
        "prose_words": prose_words,
        "code_words": code_words,
        "prose_minutes": prose_words / wpm,
        "code_minutes": code_words / code_wpm,
        "minutes": _minutes(prose_words, code_words, wpm=wpm, code_wpm=code_wpm),
        "header_prose_words": header_prose_words,
        "header_code_words": header_code_words,
        "header_minutes": _minutes(header_prose_words, header_code_words,
                                   wpm=wpm, code_wpm=code_wpm),
        "warnings": ["air_gap_token"] if _AIRGAP_RE.search(body) else [],
    }


estimate = estimate_header
estimate_markdown = estimate_header


def estimate_file(path, **kwargs):
    """Estimate from a markdown file on disk."""
    return estimate_header(Path(path).read_text(encoding="utf-8"), **kwargs)


def format_read_time(result):
    """Whole-document badge: ``"N min read"``."""
    return f"{result['minutes']} min read"


def format_header_badge(result):
    """Header badge from the lead section only: ``"N min read"``."""
    return f"{result['header_minutes']} min read"


def render_markdown(result):
    """Render an estimate as Markdown."""
    lines = ["# Read time", "",
             f"- Prose words: {result['prose_words']} "
             f"({result['prose_minutes']:.2f} min)",
             f"- Code words: {result['code_words']} "
             f"({result['code_minutes']:.2f} min)",
             f"- Whole document: {format_read_time(result)}",
             f"- Header (pre-H2): {format_header_badge(result)} "
             f"({result['header_prose_words']} prose + "
             f"{result['header_code_words']} code words)"]
    if result["warnings"]:
        lines.append(f"- Warnings: {', '.join(result['warnings'])}")
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "DEFAULT_WPM", "DEFAULT_CODE_WPM", "ReadTimeError",
           "estimate_header", "estimate", "estimate_markdown",
           "estimate_file", "format_read_time", "format_header_badge",
           "render_markdown"]
