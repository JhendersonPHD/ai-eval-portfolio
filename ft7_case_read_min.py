"""Case-study read-time + section-density estimator (pure Python, stdlib only).

Distinct from ``ft7_cs_read_mins`` (whole-document clean estimate, code at
120 wpm): this module splits a showcase page into heading sections and
reports, per section, prose words, ceil-minutes at a configurable WPM,
share of total words, and a density tier (``dense`` / ``standard`` /
``thin`` / ``empty``). Fenced code blocks are excluded from prose counts
and reported separately as ``code_words``; frontmatter, HTML comments,
images, link URLs, and markdown syntax are stripped, link labels kept.

Minutes use ``ceil(words / wpm)`` per section and for the total, so a
non-empty page never reports 0. Empty input reports 0 minutes, no
sections beyond the (empty) preamble handling: preamble with no words
is omitted, so empty input yields ``sections == []``.
"""
import math
import re
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-case-read-min/v1"
DEFAULT_WPM = 200
DEFAULT_DENSE_THRESHOLD = 600
DEFAULT_THIN_THRESHOLD = 100

_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019-][A-Za-z0-9]+)*")
_FENCE_RE = re.compile(r"^\s{0,3}(```+|~~~+)")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|!\[[^\]]*\]\[[^\]]*\]")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)|\[([^\]]*)\]\[[^\]]*\]")
_AUTOLINK_RE = re.compile(r"<(?:https?://|www\.)[^>\s]+>")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SYNTAX_RE = re.compile(
    r"^\s{0,3}(?:>\s?|(?:[-*+]|\d+[.)])\s+|---+\s*|===+\s*|\|\s*[-:| ]+\|\s*)\s*",
    re.M)


class CaseReadMinError(ValueError):
    """Raised for malformed inputs or options."""


def _validate(text, wpm, dense_threshold, thin_threshold):
    if not isinstance(text, str):
        raise CaseReadMinError(f"text must be a string, got {type(text).__name__}")
    if isinstance(wpm, bool) or not isinstance(wpm, (int, float)) \
            or not math.isfinite(wpm) or wpm <= 0:
        raise CaseReadMinError(f"wpm must be a positive finite number, got {wpm!r}")
    for name, value in (("dense_threshold", dense_threshold),
                        ("thin_threshold", thin_threshold)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise CaseReadMinError(f"{name} must be a non-negative int, got {value!r}")
    if dense_threshold <= thin_threshold:
        raise CaseReadMinError(
            f"dense_threshold ({dense_threshold}) must exceed thin_threshold ({thin_threshold})")


def _split_sections(text):
    """Split frontmatter-stripped text into (heading, level, body) sections.

    Fenced code blocks are kept with their section but tracked separately;
    headings inside fences do not start sections. Returns sections plus
    the fenced-code text per section index.
    """
    text = _FRONTMATTER_RE.sub("", text, count=1)
    sections = [{"heading": None, "level": 0, "lines": [], "code_lines": []}]
    in_fence = False
    fence_marker = None
    for line in text.splitlines():
        fence = _FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)[:3]
            if not in_fence:
                in_fence, fence_marker = True, marker
                sections[-1]["code_lines"].append(line)
            elif marker == fence_marker:
                in_fence, fence_marker = False, None
                sections[-1]["code_lines"].append(line)
            else:
                sections[-1]["code_lines"].append(line)
            continue
        if in_fence:
            sections[-1]["code_lines"].append(line)
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            sections.append({"heading": heading.group(2).strip(),
                             "level": len(heading.group(1)),
                             "lines": [], "code_lines": []})
            continue
        sections[-1]["lines"].append(line)
    return sections


def _clean_words(lines):
    text = "\n".join(lines)
    text = _COMMENT_RE.sub("", text)
    text = _IMAGE_RE.sub("", text)
    text = _LINK_RE.sub(lambda m: m.group(1) or m.group(2) or "", text)
    text = _AUTOLINK_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    text = _SYNTAX_RE.sub("", text)
    return len(_WORD_RE.findall(text))


def _tier(words, dense_threshold, thin_threshold):
    if words == 0:
        return "empty"
    if words >= dense_threshold:
        return "dense"
    if words < thin_threshold:
        return "thin"
    return "standard"


def estimate_case_study(text, *, wpm=DEFAULT_WPM,
                        dense_threshold=DEFAULT_DENSE_THRESHOLD,
                        thin_threshold=DEFAULT_THIN_THRESHOLD):
    """Estimate read time and section density for showcase markdown."""
    _validate(text, wpm, dense_threshold, thin_threshold)
    raw_sections = _split_sections(text)
    sections = []
    total_words = 0
    total_code_words = 0
    for raw in raw_sections:
        words = _clean_words(raw["lines"])
        code_words = len(_WORD_RE.findall("\n".join(raw["code_lines"])))
        total_words += words
        total_code_words += code_words
        if raw["heading"] is None and words == 0 and code_words == 0:
            continue  # empty preamble: not a section
        sections.append({
            "heading": raw["heading"], "level": raw["level"],
            "words": words, "code_words": code_words,
            "minutes": math.ceil(words / wpm) if words else 0,
            "share": 0.0,
            "density": _tier(words, dense_threshold, thin_threshold),
        })
    for section in sections:
        if total_words:
            section["share"] = round(section["words"] / total_words, 4)
    return {
        "schema": SCHEMA, "wpm": wpm, "total_words": total_words,
        "code_words": total_code_words,
        "minutes": math.ceil(total_words / wpm) if total_words else 0,
        "sections": sections,
        "dense_sections": sum(1 for s in sections if s["density"] == "dense"),
        "thin_sections": sum(1 for s in sections if s["density"] == "thin"),
        "empty_sections": sum(1 for s in sections if s["density"] == "empty"),
        "max_section_words": max((s["words"] for s in sections), default=0),
        "mean_words_per_section": (
            round(total_words / len(sections), 2) if sections else 0.0),
    }


estimate = estimate_case_study
estimate_markdown = estimate_case_study


def estimate_file(path, **kwargs):
    """Estimate from a markdown file on disk."""
    return estimate_case_study(Path(path).read_text(encoding="utf-8"), **kwargs)


def format_read_time(result):
    """Render as ``"N min read"`` (``"0 min read"`` when empty)."""
    return f"{result['minutes']} min read"


def render_markdown(result):
    """Render the estimate and per-section density table as Markdown."""
    lines = [
        f"Read time: **{result['minutes']} min** "
        f"({result['total_words']} words at {result['wpm']} wpm, "
        f"{result['code_words']} code words excluded)",
        "",
        "| section | level | words | minutes | share | density |",
        "|---|---|---|---|---|---|",
    ]
    for section in result["sections"]:
        name = section["heading"] if section["heading"] else "(preamble)"
        lines.append(
            f"| {name} | {section['level']} | {section['words']} "
            f"| {section['minutes']} | {section['share']} | {section['density']} |")
    if not result["sections"]:
        lines.append("| (none) | 0 | 0 | 0 | 0.0 | empty |")
    return "\n".join(lines) + "\n"
