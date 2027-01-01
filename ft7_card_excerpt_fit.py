"""Case-study card excerpt truncator (pure Python, stdlib only).

Cuts showcase summaries cleanly on word boundaries without dangling
punctuation: text already within both caps is returned unchanged
(whitespace-collapsed, HTML-stripped); over-limit text is cut to at
most ``max_words`` words (default 40) and ``max_chars`` characters
(default 280), trailing commas/semicolons/colons/dashes and unmatched
opening quotes/brackets are stripped, and an ellipsis marks the cut.
Distinct from ``ft7_card_excerpt_cap`` (pass/fail line+char lint on
markdown cards) and ``ft7_blurb_len_check`` (word-bound check).

Public API:
    trim_excerpt(text, *, max_words=40, max_chars=280,
                 ellipsis=" …") -> str
    fits(text, *, max_words=40, max_chars=280) -> bool
    trim_excerpts(excerpts, **kwargs) -> list[str]
"""
import html as _html
import re

SCHEMA = "l3-portfolio/ft7-card-excerpt-fit/v1"
DEFAULT_MAX_WORDS = 40
DEFAULT_MAX_CHARS = 280

_TAG_RE = re.compile(r"<[^>]+>")
_DANGLING_RE = re.compile(r"[\s,;:!?—–-]+$")  # trailing separators, not . or !? alone
_OPENERS = {'"', "'", "(", "[", "{"}


class ExcerptFitError(ValueError):
    """Raised for malformed inputs or invalid limits."""


def _validate(max_words, max_chars):
    if not isinstance(max_words, int) or isinstance(max_words, bool) or max_words < 1:
        raise ExcerptFitError(f"max_words must be a positive int, got {max_words!r}")
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 1:
        raise ExcerptFitError(f"max_chars must be a positive int, got {max_chars!r}")


def _clean(text):
    """Strip HTML tags, unescape entities, collapse whitespace."""
    if not isinstance(text, str):
        raise ExcerptFitError(f"text must be a string, got {text!r}")
    return " ".join(_html.unescape(_TAG_RE.sub(" ", text)).split())


def _word_count(text):
    return sum(1 for tok in text.split() if any(c.isalnum() for c in tok))


def _strip_dangling(candidate):
    """Remove trailing separators and unmatched opening punctuation."""
    candidate = _DANGLING_RE.sub("", candidate)
    while candidate and candidate[-1] in _OPENERS:
        candidate = candidate[:-1].rstrip()
    return candidate


def fits(text, *, max_words=DEFAULT_MAX_WORDS, max_chars=DEFAULT_MAX_CHARS):
    """True when *text* is already within both caps (no cut needed)."""
    _validate(max_words, max_chars)
    cleaned = _clean(text)
    return _word_count(cleaned) <= max_words and len(cleaned) <= max_chars


def trim_excerpt(text, *, max_words=DEFAULT_MAX_WORDS,
                 max_chars=DEFAULT_MAX_CHARS, ellipsis=" …"):
    """Trim *text* to fit both caps, cutting on word boundaries.

    Returns the cleaned text unchanged when it fits. Otherwise cuts
    to ``max_words`` words, then -- if still over ``max_chars`` --
    backtracks to the last space within ``max_chars - len(ellipsis)``,
    strips dangling punctuation, and appends *ellipsis*.
    """
    _validate(max_words, max_chars)
    if not isinstance(ellipsis, str):
        raise ExcerptFitError(f"ellipsis must be a string, got {ellipsis!r}")
    cleaned = _clean(text)
    if not cleaned or fits(cleaned, max_words=max_words, max_chars=max_chars):
        return cleaned
    candidate = " ".join(cleaned.split()[:max_words])
    if len(candidate) + len(ellipsis) > max_chars:
        budget = max(0, max_chars - len(ellipsis))
        cut = candidate[:budget]
        if " " in cut:
            cut = cut[:cut.rfind(" ")]
        candidate = cut
    candidate = _strip_dangling(candidate)
    return candidate + ellipsis if candidate else ellipsis.strip()


def trim_excerpts(excerpts, **kwargs):
    """Trim a list of excerpt strings (or dicts with an excerpt field)."""
    if not isinstance(excerpts, (list, tuple)):
        raise ExcerptFitError("excerpts must be a list")
    trimmed = []
    for item in excerpts:
        if isinstance(item, dict):
            for key in ("excerpt", "summary", "blurb", "description"):
                if isinstance(item.get(key), str):
                    item = item[key]
                    break
            else:
                raise ExcerptFitError(f"excerpt dict needs one of excerpt/summary/blurb/description: {item!r}")
        trimmed.append(trim_excerpt(item, **kwargs))
    return trimmed
