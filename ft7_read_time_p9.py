"""Reading-minute badges from Markdown prose (pure Python, stdlib).

Badge-focused, prose-only estimator: fenced code blocks (``` / ~~~,
including unclosed fences) and indented code blocks (4 spaces / tab)
are excluded entirely -- not dual-rated like ``ft7_cs_read_mins`` and
not split per heading like ``ft7_case_read_min``. Frontmatter, HTML
comments/tags, inline code, and link/image URLs are stripped; link
and image *text* still counts as prose.

Minutes are ``ceil(prose_words / wpm)`` (0 for no prose), default
200 wpm. ``format_badge`` renders ``"1 min read"`` / ``"N min read"``
/ ``"No prose"`` for card badges.

Public API:
    count_prose_words(text) -> int
    estimate_read_time(text, *, wpm=200) -> dict
    badge_for_words(words, *, wpm=200) -> str
    format_badge(result) -> str
    render_markdown(result) -> str
"""
import math
import re

SCHEMA = "l3-portfolio/ft7-read-time-p9/v1"
DEFAULT_WPM = 200

_WORD_RE = re.compile(r"[^\W_]+(?:['\u2019\-][^\W_]+)*", re.UNICODE)
_FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1", re.DOTALL)
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_AUTOLINK_RE = re.compile(r"<https?://[^>\s]+>")
_HTML_TAG_RE = re.compile(r"<[^>\n]+>")
_HEADING_RE = re.compile(r"^ {0,3}#{1,6}\s+", re.MULTILINE)
_BLOCKQUOTE_RE = re.compile(r"^ {0,3}>\s?", re.MULTILINE)
_LIST_MARKER_RE = re.compile(r"^ {0,3}(?:[-*+]|\d+[.)])\s+", re.MULTILINE)


class ReadTimeError(ValueError):
    """Raised for non-string text or bad wpm."""


def _check(text, wpm):
    if not isinstance(text, str):
        raise ReadTimeError(f"text must be a string, got {text!r}")
    if isinstance(wpm, bool) or not isinstance(wpm, (int, float)) \
            or not math.isfinite(wpm) or wpm <= 0:
        raise ReadTimeError(f"wpm must be a positive finite number, got {wpm!r}")


def _strip_frontmatter(text):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return "\n".join(lines[i + 1:])
    return text


def _split_prose_code(text):
    """Return (prose_text, code_word_count) excluding fenced/indented code."""
    prose, code_words = [], 0
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or line.startswith("\t") or line.startswith("    "):
            code_words += len(_WORD_RE.findall(line))
            continue
        prose.append(line)
    return "\n".join(prose), code_words


def _clean_prose(text):
    text = _COMMENT_RE.sub(" ", text)
    text = _INLINE_CODE_RE.sub(" ", text)
    text = _IMAGE_RE.sub(r"\1", text)
    text = _LINK_RE.sub(r"\1", text)
    text = _AUTOLINK_RE.sub(" ", text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _HEADING_RE.sub("", text)
    text = _BLOCKQUOTE_RE.sub("", text)
    text = _LIST_MARKER_RE.sub("", text)
    return text


def count_prose_words(text):
    """Prose word count excluding code blocks, frontmatter, and markup."""
    _check(text, DEFAULT_WPM)
    prose, _ = _split_prose_code(_strip_frontmatter(text))
    return len(_WORD_RE.findall(_clean_prose(prose)))


def badge_for_words(words, *, wpm=DEFAULT_WPM):
    """Badge string for a prose word count at ``wpm`` (ceil minutes)."""
    if isinstance(words, bool) or not isinstance(words, int) or words < 0:
        raise ReadTimeError(f"words must be a non-negative int, got {words!r}")
    _check("", wpm)
    if words == 0:
        return "No prose"
    minutes = math.ceil(words / wpm)
    return "1 min read" if minutes == 1 else f"{minutes} min read"


def estimate_read_time(text, *, wpm=DEFAULT_WPM):
    """Prose-only read-time estimate with badge.

    Returns ``{schema, words, code_words, minutes, minutes_exact,
    wpm, badge}``. ``code_words`` is reported for transparency but
    never enters the minute calculation.
    """
    _check(text, wpm)
    prose, code_words = _split_prose_code(_strip_frontmatter(text))
    words = len(_WORD_RE.findall(_clean_prose(prose)))
    minutes = math.ceil(words / wpm) if words else 0
    return {"schema": SCHEMA, "words": words, "code_words": code_words,
            "minutes": minutes, "minutes_exact": round(words / wpm, 4),
            "wpm": wpm, "badge": badge_for_words(words, wpm=wpm)}


def format_badge(result):
    """Badge string from an ``estimate_read_time`` result."""
    return result["badge"]


def render_markdown(result):
    """Render an estimate as a Markdown summary."""
    return "\n".join([
        "## Read time",
        "",
        f"- badge: `{result['badge']}`",
        f"- prose words: {result['words']} (code words excluded: {result['code_words']})",
        f"- minutes: {result['minutes']} (exact {result['minutes_exact']} at {result['wpm']} wpm)",
        "",
    ])
