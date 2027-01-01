"""Case-study read-time estimator (pure Python, stdlib only).

Analyzes Markdown case studies: prose vs fenced-code word counts,
reading time at separate prose/code rates (code is scanned slower),
code-block share, and per-section word balance. Headings, link
targets, and HTML tags are stripped before counting prose words.

Public API:
    analyze_markdown(text, *, prose_wpm=200, code_wpm=100)
    format_read_time(minutes)
"""
import math
import re

SCHEMA = "l3-portfolio/case-study-readtime/v1"
DEFAULT_PROSE_WPM = 200
DEFAULT_CODE_WPM = 100
BALANCED_RATIO = 3.0

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*```")
_LINK_RE = re.compile(r"!?\[[^\]]*\]\([^)]*\)")
_HTML_RE = re.compile(r"<[^>]+>")
_WORD_RE = re.compile(r"\S+")


def _validate_wpm(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number")
    return float(value)

def _prose_words(line):
    line = _LINK_RE.sub(lambda m: m.group(0).split("]")[0].lstrip("!["), line)
    line = _HTML_RE.sub(" ", line)
    return len(_WORD_RE.findall(line))


def analyze_markdown(text, *, prose_wpm=DEFAULT_PROSE_WPM,
                     code_wpm=DEFAULT_CODE_WPM):
    """Return read-time, code-share, and section-balance stats."""
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    prose_wpm = _validate_wpm("prose_wpm", prose_wpm)
    code_wpm = _validate_wpm("code_wpm", code_wpm)
    prose_words = code_words = code_blocks = 0
    sections = []
    current = None
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            if not in_fence:
                code_blocks += 1
            in_fence = not in_fence
            continue
        heading = _HEADING_RE.match(line)
        if heading and not in_fence:
            current = {"title": heading.group(2).strip(),
                       "level": len(heading.group(1)), "words": 0}
            sections.append(current)
            continue
        words = len(_WORD_RE.findall(line)) if in_fence else _prose_words(line)
        if in_fence:
            code_words += words
        else:
            prose_words += words
        if current is not None:
            current["words"] += words
    total_words = prose_words + code_words
    reading_seconds = prose_words / prose_wpm * 60 + code_words / code_wpm * 60
    reading_minutes = math.ceil(reading_seconds / 60) if total_words else 0
    if sections and total_words:
        for section in sections:
            section["share"] = round(section["words"] / total_words, 4)
        shares = [s["share"] for s in sections if s["words"]]
        ratio = max(shares) / min(shares) if len(shares) > 1 else 1.0
        balance = {"max_share": max(shares), "min_share": min(shares),
                   "ratio": round(ratio, 4),
                   "balanced": ratio <= BALANCED_RATIO}
    else:
        balance = {"max_share": 0.0, "min_share": 0.0, "ratio": 0.0,
                   "balanced": True}
    return {"schema": SCHEMA, "prose_words": prose_words,
            "code_words": code_words, "total_words": total_words,
            "code_blocks": code_blocks,
            "code_share": round(code_words / total_words, 4) if total_words else 0.0,
            "reading_seconds": round(reading_seconds, 2),
            "reading_minutes": reading_minutes,
            "prose_wpm": prose_wpm, "code_wpm": code_wpm,
            "sections": sections, "section_balance": balance}


def format_read_time(minutes):
    """Human label: '1 min read' / '12 min read' / '0 min read'."""
    if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes < 0:
        raise ValueError("minutes must be a non-negative integer")
    return f"{minutes} min read"
