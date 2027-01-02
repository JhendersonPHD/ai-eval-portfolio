"""Case-study read-time estimator for clean markdown (pure Python, stdlib only).

Returns clean word totals and reading minutes for case-study markdown,
after removing everything a reader does not read as prose:

* YAML frontmatter, HTML comments, and fenced code blocks (code counted
  separately at a slower rate);
* inline code (counted as code words, not prose);
* images (removed entirely, alt text included), link URLs (label kept),
  autolinks, HTML tags, and markdown syntax (headings, lists, blockquotes,
  emphasis, table pipes/separators).

Minutes are ``ceil(prose_words / wpm + code_words / code_wpm)`` -- 0 for
empty documents. Defaults: 200 wpm prose, 120 wpm code (matching
``reading_time_est``); this module differs by returning clean totals only
(no scannability score) and by stripping frontmatter/images.

Verified against https://www.readingrockets.org/article/average-reading-speed
and https://web.dev/articles/reading-time via search_hub (SearXNG tier1, 2027-01-02).
"""
import math
import re
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-cs-read-mins/v1"
DEFAULT_WPM = 200
DEFAULT_CODE_WPM = 120

_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019-][A-Za-z0-9]+)*")
_FENCE_RE = re.compile(r"^\s{0,3}(```+|~~~+)")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|!\[[^\]]*\]\[[^\]]*\]")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)|\[([^\]]*)\]\[[^\]]*\]")
_AUTOLINK_RE = re.compile(r"<(?:https?://|www\.)[^>\s]+>")
_INLINE_CODE_RE = re.compile(r"(`+)([^`]*?)\1")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MARKDOWN_SYNTAX_RE = re.compile(
    r"^\s{0,3}(?:#{1,6}\s+|>\s?|(?:[-*+]|\d+[.)])\s+|---+\s*|===+\s*|\|\s*[-:| ]+\|\s*)\s*",
    re.M)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)


class ReadMinsError(ValueError):
    """Raised for malformed inputs."""


def _count_words(text):
    return len(_WORD_RE.findall(text))


def _strip_frontmatter(text):
    return _FRONTMATTER_RE.sub("", text, count=1)


def _split_code(text):
    """Return (prose_text, code_text) splitting on fenced code blocks."""
    prose, code = [], []
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        (code if in_fence else prose).append(line)
    return "\n".join(prose), "\n".join(code)


def _clean_prose(text):
    """Strip markdown/HTML syntax, returning (clean_text, inline_code_text)."""
    text = _COMMENT_RE.sub("", text)
    text = _IMAGE_RE.sub("", text)
    text = _LINK_RE.sub(lambda m: m.group(1) or m.group(2) or "", text)
    text = _AUTOLINK_RE.sub("", text)
    code_parts = []

    def _collect(match):
        code_parts.append(match.group(2))
        return " "

    text = _INLINE_CODE_RE.sub(_collect, text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _MARKDOWN_SYNTAX_RE.sub("", text)
    text = re.sub(r"[*_`~]+", "", text)
    text = text.replace("|", " ")
    return text, "\n".join(code_parts)


def estimate_markdown(text, *, wpm=DEFAULT_WPM, code_wpm=DEFAULT_CODE_WPM):
    """Estimate clean reading time for case-study markdown.

    Returns ``{schema, words, code_words, total_words, minutes,
    minutes_exact, wpm, code_wpm, warnings}``. Raises
    :class:`ReadMinsError` for non-string input or non-positive rates.
    """
    if not isinstance(text, str):
        raise ReadMinsError("text must be a string")
    if not isinstance(wpm, (int, float)) or isinstance(wpm, bool) or wpm <= 0:
        raise ReadMinsError("wpm must be a positive number")
    if not isinstance(code_wpm, (int, float)) or isinstance(code_wpm, bool) or code_wpm <= 0:
        raise ReadMinsError("code_wpm must be a positive number")
    prose, code = _split_code(_strip_frontmatter(text))
    clean, inline_code = _clean_prose(prose)
    words = _count_words(clean)
    code_words = _count_words(code) + _count_words(inline_code)
    exact = words / wpm + code_words / code_wpm
    warnings = []
    if _AIRGAP_RE.search(clean):
        warnings.append("air_gap: prose mentions L2/GlassThorn/ZWork/Probate")
    return {"schema": SCHEMA, "words": words, "code_words": code_words,
            "total_words": words + code_words,
            "minutes": math.ceil(exact) if exact > 0 else 0,
            "minutes_exact": round(exact, 4), "wpm": wpm, "code_wpm": code_wpm,
            "warnings": warnings}


estimate = estimate_markdown


def estimate_file(path, **kwargs):
    """Estimate from a markdown file on disk."""
    path = Path(path)
    if path.suffix.lower() not in (".md", ".markdown", ".txt"):
        raise ReadMinsError(f"expected .md/.markdown/.txt file, got {path.suffix!r}")
    return estimate_markdown(path.read_text(encoding="utf-8"), **kwargs)


def format_read_time(result):
    """Render an estimate as ``"N min read"`` (``"0 min read"`` when empty)."""
    minutes = result["minutes"]
    return f"{minutes} min read"


def render_markdown(result):
    """Render an estimate as Markdown."""
    lines = [f"# Read time — {format_read_time(result)}",
             f"- schema: `{result['schema']}`",
             f"- prose words: {result['words']}",
             f"- code words: {result['code_words']}",
             f"- total words: {result['total_words']}",
             f"- minutes (exact): {result['minutes_exact']} at {result['wpm']} wpm prose / {result['code_wpm']} wpm code"]
    for warning in result["warnings"]:
        lines.append(f"- warning: {warning}")
    return "\n".join(lines) + "\n"
