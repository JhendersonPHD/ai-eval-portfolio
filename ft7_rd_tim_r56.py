"""Case-study read-time scorer: per-section times and code-to-prose ratios.

Splits Markdown into heading sections (preamble before the first heading
is its own section), counts prose words and code words separately
(fenced blocks + inline code), and reports per-section reading seconds
at configurable prose/code rates plus the code-to-prose ratio
(``code_words / prose_words``) and code share per section and overall.
Frontmatter is excluded from counts but reported separately. Distinct
from ``case_study_readtime`` (document totals + balance only),
``ft7_case_read_min`` (prose-only ceil minutes + density tiers) and
``ft7_read_tm_r28`` (article-level ledger, prose-only minutes).
Pure stdlib.
"""
import math
import re

SCHEMA = "l3-portfolio/ft7-rd-tim-r56/v1"
DEFAULT_PROSE_WPM = 200
DEFAULT_CODE_WPM = 120
_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_IMG_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_RE = re.compile(r"<[^>]+>")


class RdTimError(ValueError):
    """Raised for non-string text or bad rates."""


def _check(text, prose_wpm, code_wpm):
    if not isinstance(text, str):
        raise RdTimError(f"text must be a str, got {type(text).__name__}")
    for name, value in (("prose_wpm", prose_wpm), ("code_wpm", code_wpm)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value) or value <= 0:
            raise RdTimError(f"{name} must be a positive finite number, got {value!r}")


def _strip_frontmatter(text):
    if text.startswith("---\n") or text.startswith("---\r\n"):
        end = text.find("\n---", 4)
        if end != -1:
            return text[:end], text[end + 4:]
    return "", text


def _clean_prose(text):
    text = _IMG_RE.sub("", text)
    text = _LINK_RE.sub(r"\1", text)
    text = _HTML_RE.sub(" ", text)
    return re.sub(r"[*_~`]", " ", text)


def _count(text):
    return len(_WORD_RE.findall(text))


def _split_sections(body):
    """Yield (title, level, lines) per heading; preamble first if non-empty."""
    sections = []
    title, level, lines = "(preamble)", 0, []
    in_fence = False
    for line in body.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            lines.append(line)
            continue
        heading = None if in_fence else _HEADING_RE.match(line)
        if heading:
            sections.append((title, level, lines))
            title, level, lines = heading.group(2).strip(), len(heading.group(1)), []
        else:
            lines.append(line)
    sections.append((title, level, lines))
    return sections


def _section_stats(lines, prose_wpm, code_wpm):
    prose_words = code_words = 0
    in_fence = False
    for line in lines:
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            code_words += _count(line)
            continue
        inline = _INLINE_CODE_RE.findall(line)
        code_words += sum(_count(fragment) for fragment in inline)
        prose_words += _count(_clean_prose(_INLINE_CODE_RE.sub(" ", line)))
    total = prose_words + code_words
    seconds = prose_words / prose_wpm * 60 + code_words / code_wpm * 60
    return {
        "prose_words": prose_words, "code_words": code_words,
        "total_words": total, "seconds": round(seconds, 2),
        "minutes": math.ceil(seconds / 60) if total else 0,
        "code_to_prose_ratio": round(code_words / prose_words, 4)
        if prose_words else None,
        "code_share": round(code_words / total, 4) if total else 0.0,
    }


def score_case_study(text, *, prose_wpm=DEFAULT_PROSE_WPM,
                     code_wpm=DEFAULT_CODE_WPM):
    """Score *text* per section and overall.

    Returns ``{schema, prose_wpm, code_wpm, frontmatter_words,
    prose_words, code_words, total_words, seconds, minutes,
    code_to_prose_ratio, code_share, sections}``. Empty sections
    (no words) are omitted; empty input yields no sections.
    """
    _check(text, prose_wpm, code_wpm)
    frontmatter, body = _strip_frontmatter(text)
    sections = []
    for title, level, lines in _split_sections(body):
        stats = _section_stats(lines, prose_wpm, code_wpm)
        if stats["total_words"] == 0:
            continue
        sections.append({"title": title, "level": level, **stats})
    prose = sum(s["prose_words"] for s in sections)
    code = sum(s["code_words"] for s in sections)
    total = prose + code
    seconds = prose / prose_wpm * 60 + code / code_wpm * 60
    return {
        "schema": SCHEMA, "prose_wpm": prose_wpm, "code_wpm": code_wpm,
        "frontmatter_words": _count(frontmatter) if frontmatter else 0,
        "prose_words": prose, "code_words": code, "total_words": total,
        "seconds": round(seconds, 2),
        "minutes": math.ceil(seconds / 60) if total else 0,
        "code_to_prose_ratio": round(code / prose, 4) if prose else None,
        "code_share": round(code / total, 4) if total else 0.0,
        "sections": sections,
    }


def render_markdown(result):
    """Render a score_case_study result as a Markdown table."""
    if not isinstance(result, dict) or result.get("schema") != SCHEMA:
        raise RdTimError("result must come from score_case_study")
    lines = [f"# Read time: {result['minutes']} min "
             f"({result['total_words']} words, "
             f"code/prose={result['code_to_prose_ratio']})", "",
             "| section | level | prose | code | seconds | code/prose |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {s['title']} | {s['level']} | {s['prose_words']} | "
              f"{s['code_words']} | {s['seconds']} | "
              f"{s['code_to_prose_ratio']} |" for s in result["sections"]]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "DEFAULT_PROSE_WPM", "DEFAULT_CODE_WPM", "RdTimError",
           "score_case_study", "render_markdown"]
