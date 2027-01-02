"""Article read-time estimate with explicit exclusion accounting.

Estimates reading minutes from Markdown prose only: YAML frontmatter
(a leading ``---`` block closed by ``---`` or ``...``) and fenced code
blocks (`` ``` `` / ``~~~``, closing fence same char and at least as
long as the opener; an unclosed fence runs to EOF) are excluded, and
the report says how many words each exclusion removed. Distinct from
``ft7_read_time_p9`` (badge-only, also drops indented code) and
``ft7_case_read_min`` (per-section density tiers): this is a single
article-level estimate with a prose/code/frontmatter word ledger and
configurable rounding. Pure stdlib.
"""
import math
import re

SCHEMA = "l3-portfolio/ft7-read-tm-r28/v1"
DEFAULT_WPM = 200

_WORD_RE = re.compile(r"[^\W_]+(?:['\u2019\-][^\W_]+)*", re.UNICODE)
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_RE = re.compile(r"<[^>\n]+>")


class ReadTmError(ValueError):
    """Raised for non-string text, bad wpm, or bad rounding."""


def _check(text, wpm, rounding):
    if not isinstance(text, str):
        raise ReadTmError(f"text must be a str, got {type(text).__name__}")
    if isinstance(wpm, bool) or not isinstance(wpm, (int, float)) \
            or not math.isfinite(wpm) or wpm <= 0:
        raise ReadTmError(f"wpm must be a positive finite number, got {wpm!r}")
    if rounding not in ("ceil", "round", "floor"):
        raise ReadTmError(f"rounding must be ceil/round/floor, got {rounding!r}")


def split_frontmatter(text):
    """Return ``(frontmatter_text_or_None, body)``.

    Frontmatter counts only when line 1 is ``---`` and a later line is
    ``---`` or ``...``; an unclosed opener is ordinary prose.
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            return "".join(lines[:idx + 1]), "".join(lines[idx + 1:])
    return None, text


def split_prose_and_code(body):
    """Return ``(prose_text, code_text)`` splitting on fenced blocks."""
    prose, code, in_fence, fence_char, fence_len = [], [], False, "", 0
    for line in body.splitlines(keepends=True):
        match = _FENCE_RE.match(line)
        if match and not in_fence:
            in_fence, fence_char, fence_len = True, match.group(1)[0], len(match.group(1))
            code.append(line)
        elif match and match.group(1)[0] == fence_char \
                and len(match.group(1)) >= fence_len:
            in_fence = False
            code.append(line)
        elif in_fence:
            code.append(line)
        else:
            prose.append(line)
    return "".join(prose), "".join(code)


def _clean(text):
    text = _COMMENT_RE.sub(" ", text)
    text = _IMAGE_RE.sub(r"\1", text)   # alt text is readable
    text = _LINK_RE.sub(r"\1", text)    # link text counts, URL does not
    text = _HTML_TAG_RE.sub(" ", text)
    return text.replace("`", " ")      # inline code words still count


def count_words(text):
    """Count word tokens in *text* after markup cleaning."""
    if not isinstance(text, str):
        raise ReadTmError(f"text must be a str, got {type(text).__name__}")
    return len(_WORD_RE.findall(_clean(text)))


def _minutes(words, wpm, rounding):
    if words == 0:
        return 0
    raw = words / wpm
    return {"ceil": math.ceil(raw), "round": round(raw),
            "floor": math.floor(raw)}[rounding]


def estimate_read_time(text, *, wpm=DEFAULT_WPM, rounding="ceil"):
    """Estimate read time for one Markdown article.

    Returns a ledger: ``prose_words``, ``code_words``,
    ``frontmatter_words``, ``total_words`` (all three), ``minutes``
    (per *rounding*), ``estimated_seconds``, ``wpm``, ``badge``.
    """
    _check(text, wpm, rounding)
    frontmatter, body = split_frontmatter(text)
    prose, code = split_prose_and_code(body)
    prose_words = count_words(prose)
    code_words = count_words(code)
    fm_words = count_words(frontmatter) if frontmatter is not None else 0
    minutes = _minutes(prose_words, wpm, rounding)
    return {
        "schema": SCHEMA,
        "prose_words": prose_words,
        "code_words": code_words,
        "frontmatter_words": fm_words,
        "total_words": prose_words + code_words + fm_words,
        "minutes": minutes,
        "estimated_seconds": round(prose_words * 60 / wpm),
        "wpm": wpm,
        "badge": "0 min read" if minutes == 0
                 else ("1 min read" if minutes == 1 else f"{minutes} min read"),
    }


def estimate_many(items, *, wpm=DEFAULT_WPM, rounding="ceil"):
    """Estimate read time for ``{id: text}`` or ``[(id, text), ...]``.

    Returns a list of estimate dicts, each with an added ``id`` key,
    in input order. Empty input returns ``[]``.
    """
    if isinstance(items, dict):
        pairs = list(items.items())
    elif isinstance(items, (list, tuple)):
        pairs = list(items)
    else:
        raise ReadTmError("items must be a dict or list of (id, text) pairs")
    results = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ReadTmError(f"each item must be an (id, text) pair, got {pair!r}")
        result = estimate_read_time(pair[1], wpm=wpm, rounding=rounding)
        result["id"] = pair[0]
        results.append(result)
    return results


def render_markdown(result):
    """Render one estimate (or an ``estimate_many`` entry) as Markdown."""
    if not isinstance(result, dict) or result.get("schema") != SCHEMA:
        raise ReadTmError("result must come from estimate_read_time")
    lines = [f"# Read time: {result['badge']} ({result['wpm']} wpm)", ""]
    if "id" in result:
        lines.append(f"- id: {result['id']}")
    lines += [
        f"- prose words: {result['prose_words']}",
        f"- code words excluded: {result['code_words']}",
        f"- frontmatter words excluded: {result['frontmatter_words']}",
        f"- total words: {result['total_words']}",
        f"- estimated seconds: {result['estimated_seconds']}",
    ]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "DEFAULT_WPM", "ReadTmError", "split_frontmatter",
           "split_prose_and_code", "count_words", "estimate_read_time",
           "estimate_many", "render_markdown"]
