"""Case-study excerpt trimmer at sentence or word boundaries (pure Python).

Prefers whole sentences: in ``sentence`` mode it keeps the longest prefix
of complete sentences fitting both the character and word budgets, and
only falls back to a word-boundary cut when no sentence fits. In
``word`` mode it cuts at a word boundary (never splitting a word, except
a single over-long first word, which is hard-cut). The ellipsis counts
toward the character budget; a sentence-boundary cut appends `` …``
(space + ellipsis) while a word cut appends the ellipsis directly.
Strict L3 air-gap: excerpts must not mention ``L2`` / ``GlassThorn``.
"""
import re

SCHEMA = "l3-portfolio/summary-trim-word/v1"
DEFAULT_MAX_CHARS = 280
_WRAPPER_KEYS = ("cards", "entries", "items")
_TEXT_FIELDS = ("summary", "blurb", "description", "text")
_SENTENCE_RE = re.compile(r"[^.!?]+[.!?][\"'”’)\]]*\s*")


class TrimError(ValueError):
    pass


def _normalize(text):
    if not isinstance(text, str):
        raise TrimError("text must be a string")
    return re.sub(r"\s+", " ", text).strip()

def split_sentences(text):
    """Split normalized text into sentences, keeping terminators."""
    normalized = _normalize(text)
    if not normalized:
        return []
    sentences, consumed = [], 0
    for match in _SENTENCE_RE.finditer(normalized):
        consumed = match.end()
        if match.group(0).strip():
            sentences.append(match.group(0).strip())
    if normalized[consumed:].strip():
        sentences.append(normalized[consumed:].strip())
    return sentences


def _check_limits(max_chars, max_words, ellipsis):
    if max_chars is not None and (isinstance(max_chars, bool)
                                  or not isinstance(max_chars, int) or max_chars < 1):
        raise TrimError("max_chars must be a positive integer")
    if max_words is not None and (isinstance(max_words, bool)
                                  or not isinstance(max_words, int) or max_words < 1):
        raise TrimError("max_words must be a positive integer")
    if max_chars is None and max_words is None:
        raise TrimError("pass max_chars and/or max_words")
    if not isinstance(ellipsis, str):
        raise TrimError("ellipsis must be a string")


def _word_cut(normalized, max_chars, max_words, ellipsis):
    """Cut at a word boundary within both budgets; returns (text, boundary)."""
    budget = max_chars - len(ellipsis) if max_chars is not None else None
    words = normalized.split(" ")
    if max_words is not None:
        words = words[:max_words]
        candidate = " ".join(words)
        if budget is not None and len(candidate) > budget:
            candidate = candidate[:budget]
            boundary = candidate.rfind(" ")
            candidate = candidate[:boundary].rstrip() if boundary > 0 else candidate.rstrip()
        return candidate, "word"
    if budget is None:  # unreachable: _check_limits requires a limit
        return normalized, "none"
    if budget <= 0:
        return "", "word"
    cut = normalized[:budget]
    boundary = cut.rfind(" ")
    if boundary > 0:
        return cut[:boundary].rstrip(), "word"
    return cut.rstrip(), "hard"  # single over-long first word


def trim_excerpt(text, *, max_chars=DEFAULT_MAX_CHARS, max_words=None,
                 mode="sentence", ellipsis="\u2026"):
    """Trim ``text`` to the budgets; returns a report dict.

    Report: ``{schema, text, truncated, boundary, original_length,
    clamped_length, max_chars, max_words}`` where ``boundary`` is
    ``"none"`` (fits), ``"sentence"``, ``"word"`` or ``"hard"``.
    """
    if mode not in ("sentence", "word"):
        raise TrimError("mode must be 'sentence' or 'word'")
    _check_limits(max_chars, max_words, ellipsis)
    normalized = _normalize(text)
    if re.search(r"\bL2\b|GlassThorn", normalized, re.I):
        raise TrimError("excerpt breaks the strict L3 air-gap")
    if (max_chars is None or len(normalized) <= max_chars) and \
            (max_words is None or len(normalized.split()) <= max_words):
        return {"schema": SCHEMA, "text": normalized, "truncated": False,
                "boundary": "none", "original_length": len(normalized),
                "clamped_length": len(normalized), "max_chars": max_chars,
                "max_words": max_words}
    if mode == "sentence":
        kept, kept_words = [], 0
        for sentence in split_sentences(normalized):
            candidate = " ".join(kept + [sentence])
            if (max_chars is not None and len(candidate) > max_chars) or \
                    (max_words is not None and len(candidate.split()) > max_words):
                break
            kept, kept_words = kept + [sentence], len(candidate.split())
        if kept:
            body = " ".join(kept)
            if ellipsis:
                body += f" {ellipsis}" if body.endswith((".", "!", "?")) else ellipsis
            return {"schema": SCHEMA, "text": body, "truncated": True,
                    "boundary": "sentence", "original_length": len(normalized),
                    "clamped_length": len(body), "max_chars": max_chars,
                    "max_words": max_words}
    body, boundary = _word_cut(normalized, max_chars, max_words, ellipsis)
    if ellipsis and body:
        body += ellipsis
    elif ellipsis and not body:
        body = ellipsis[:max_chars] if max_chars is not None else ellipsis
    return {"schema": SCHEMA, "text": body, "truncated": True,
            "boundary": boundary, "original_length": len(normalized),
            "clamped_length": len(body), "max_chars": max_chars,
            "max_words": max_words}


def trim_to_words(text, max_words, *, ellipsis="\u2026"):
    """Convenience: trim to at most ``max_words`` words, returning the string."""
    return trim_excerpt(text, max_chars=None, max_words=max_words,
                        mode="word", ellipsis=ellipsis)["text"]


def trim_cards(cards, **kwargs):
    """Trim the text field of every card; returns (cards, report).

    Accepts a list or wrapper dict ``{cards|entries|items}``. Input cards
    are copied, never mutated. Report entries carry id, boundary,
    truncation flag and lengths.
    """
    if isinstance(cards, dict):
        for key in _WRAPPER_KEYS:
            if isinstance(cards.get(key), list):
                cards = cards[key]
                break
        else:
            cards = [cards]
    if not isinstance(cards, list):
        raise TrimError("cards must be a list or wrapper dict")
    trimmed, entries = [], []
    for card in cards:
        if not isinstance(card, dict):
            trimmed.append(card)
            entries.append({"id": None, "truncated": False, "boundary": "none",
                            "original_length": 0, "clamped_length": 0})
            continue
        new_card = dict(card)
        field = next((f for f in _TEXT_FIELDS if isinstance(card.get(f), str)), None)
        if field is None:
            entries.append({"id": card.get("id") or card.get("name") or card.get("title"),
                            "truncated": False, "boundary": "none",
                            "original_length": 0, "clamped_length": 0})
        else:
            result = trim_excerpt(card[field], **kwargs)
            new_card[field] = result["text"]
            entries.append({"id": card.get("id") or card.get("name") or card.get("title"),
                            "field": field, "truncated": result["truncated"],
                            "boundary": result["boundary"],
                            "original_length": result["original_length"],
                            "clamped_length": result["clamped_length"]})
        trimmed.append(new_card)
    return trimmed, {"schema": SCHEMA, "checked": len(cards),
                     "truncated": sum(1 for e in entries if e["truncated"]),
                     "entries": entries}
