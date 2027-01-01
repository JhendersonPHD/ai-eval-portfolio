"""Case-study reading-time estimator (pure Python, stdlib only).

Estimates reading duration, code-block share, and scannability from
markdown drafts. Prose and code are timed separately (code is scanned
slower than prose). No CLI wrapper.

Scannability (0-100, transparent): base 50, +10 per heading per 1000
words (max +30), +10 per list item per 1000 words (max +30),
-5 per paragraph over 150 prose words, -20 per unit of code share
above 0.5. ``scannable`` means score >= 60.

Public API: ``estimate`` / ``estimate_markdown`` (alias) /
``estimate_file``. Report schema ``l3-portfolio/reading-time/v1``.
"""
import math
import re
from pathlib import Path

SCHEMA = "l3-portfolio/reading-time/v1"
DEFAULT_WPM = 200
DEFAULT_CODE_WPM = 120
LONG_PARAGRAPH_WORDS = 150

_FENCE_RE = re.compile(r"^\s*(```+|~~~+)(.*)$")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+\S")
_LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_INLINE_CODE_RE = re.compile(r"(`+)([^`]*?)\1")
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_RE = re.compile(r"<[^>]+>")
_WORD_RE = re.compile(r"\S+")
_SENTENCE_RE = re.compile(r"[.!?]+(?=\s|$)")


def _split_fences(text):
    """Return (prose_lines, code_blocks) splitting on ``` / ~~~ fences."""
    prose, code_blocks, current = [], [], None
    for line in text.splitlines():
        match = _FENCE_RE.match(line)
        if match:
            if current is None:
                current = []
            else:
                code_blocks.append(current)
                current = None
            continue
        if current is None:
            prose.append(line)
        else:
            current.append(line)
    if current is not None:  # unterminated fence: still counts as code
        code_blocks.append(current)
    return prose, code_blocks


def _prose_words_and_code(line):
    """Count prose words and inline-code words on one prose line."""
    code_words = 0
    for match in _INLINE_CODE_RE.finditer(line):
        code_words += len(_WORD_RE.findall(match.group(2)))
    stripped = _INLINE_CODE_RE.sub(" ", line)
    stripped = _IMAGE_RE.sub(" ", stripped)
    stripped = _LINK_RE.sub(r"\1", stripped)
    stripped = _HTML_RE.sub(" ", stripped)
    stripped = re.sub(r"^\s{0,3}#{1,6}\s+", "", stripped)
    stripped = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", stripped)
    return len(_WORD_RE.findall(stripped)), code_words


def _paragraph_word_counts(prose_lines):
    """Prose-word counts per blank-line-separated block (headings excluded)."""
    counts, current = [], []
    for line in prose_lines:
        if not line.strip():
            if current:
                counts.append(current)
                current = []
            continue
        if _HEADING_RE.match(line):
            if current:
                counts.append(current)
                current = []
            continue
        current.append(line)
    if current:
        counts.append(current)
    result = []
    for block in counts:
        words = sum(_prose_words_and_code(line)[0] for line in block)
        if words:
            result.append(words)
    return result


def _scannability(headings, list_items, words, long_paragraphs, code_share):
    if words <= 0:
        return 0
    score = 50.0
    score += 10 * min(headings / words * 1000, 3)
    score += 10 * min(list_items / words * 1000, 3)
    score -= 5 * long_paragraphs
    score -= 20 * max(0.0, code_share - 0.5)
    return max(0, min(100, round(score)))


def estimate(text, *, wpm=DEFAULT_WPM, code_wpm=DEFAULT_CODE_WPM):
    """Estimate reading time and scannability for a markdown draft."""
    if wpm <= 0 or code_wpm <= 0:
        raise ValueError("wpm and code_wpm must be positive")
    prose_lines, code_blocks = _split_fences(text)
    prose_words = code_words = 0
    headings = list_items = 0
    for line in prose_lines:
        if _HEADING_RE.match(line):
            headings += 1
            continue
        if _LIST_RE.match(line):
            list_items += 1
        words, inline_code = _prose_words_and_code(line)
        prose_words += words
        code_words += inline_code
    for block in code_blocks:
        code_words += sum(len(_WORD_RE.findall(line)) for line in block)
    words = prose_words + code_words
    paragraph_counts = _paragraph_word_counts(prose_lines)
    long_paragraphs = sum(1 for c in paragraph_counts if c > LONG_PARAGRAPH_WORDS)
    prose_text = "\n".join(prose_lines)
    sentences = max(1, len(_SENTENCE_RE.findall(prose_text))) if prose_words else 0
    seconds = prose_words / wpm * 60 + code_words / code_wpm * 60
    code_share = round(code_words / words, 4) if words else 0.0
    score = _scannability(headings, list_items, words, long_paragraphs, code_share)
    return {
        "schema": SCHEMA,
        "words": words,
        "prose_words": prose_words,
        "code_words": code_words,
        "code_share": code_share,
        "code_blocks": len(code_blocks),
        "headings": headings,
        "list_items": list_items,
        "paragraphs": len(paragraph_counts),
        "long_paragraphs": long_paragraphs,
        "avg_paragraph_words": (round(sum(paragraph_counts) / len(paragraph_counts), 2)
                                if paragraph_counts else 0.0),
        "avg_sentence_words": (round(prose_words / sentences, 2) if prose_words else 0.0),
        "reading_seconds": round(seconds),
        "reading_minutes": round(seconds / 60, 2),
        "reading_time_label": ("<1 min read" if seconds < 60
                               else f"{math.ceil(seconds / 60)} min read"),
        "scannability": score,
        "scannable": score >= 60,
        "wpm": wpm,
        "code_wpm": code_wpm,
    }


def estimate_markdown(text, **kwargs):
    """Alias for :func:`estimate`."""
    return estimate(text, **kwargs)


def estimate_file(path, **kwargs):
    """Estimate from a markdown file on disk."""
    return estimate(Path(path).read_text(encoding="utf-8"), **kwargs)
