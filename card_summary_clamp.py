"""Showcase card summary clamper (pure Python, stdlib only).

Truncates project card blurbs cleanly at word boundaries inside a
character budget, appending an ellipsis only when something was cut.
Whitespace is normalized first so a budget is never wasted on runs of
spaces or newlines. No CLI wrapper.

Public API: ``clamp`` / ``clamp_text`` (alias) / ``clamp_cards``.
Single-clamp report schema ``l3-portfolio/card-summary-clamp/v1``.
"""
import re

SCHEMA = "l3-portfolio/card-summary-clamp/v1"
DEFAULT_MAX_CHARS = 280
_WRAPPER_KEYS = ("cards", "entries", "items")
_SUMMARY_FIELDS = ("summary", "blurb", "description", "text")


def _normalize(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def clamp(text, max_chars=DEFAULT_MAX_CHARS, ellipsis="\u2026"):
    """Clamp text to ``max_chars`` at a word boundary.

    Returns ``{schema, text, truncated, original_length,
    clamped_length, max_chars}``. The ellipsis counts toward the
    budget; a single over-long word is hard-cut.
    """
    if max_chars < 1:
        raise ValueError("max_chars must be >= 1")
    normalized = _normalize(text)
    if len(normalized) <= max_chars:
        return {"schema": SCHEMA, "text": normalized, "truncated": False,
                "original_length": len(normalized),
                "clamped_length": len(normalized), "max_chars": max_chars}
    budget = max_chars - len(ellipsis)
    if budget <= 0:
        clamped = ellipsis[:max_chars]
    else:
        cut = normalized[:budget]
        boundary = cut.rfind(" ")
        clamped = (cut[:boundary].rstrip() if boundary > 0 else cut.rstrip()) + ellipsis
    return {"schema": SCHEMA, "text": clamped, "truncated": True,
            "original_length": len(normalized),
            "clamped_length": len(clamped), "max_chars": max_chars}


def clamp_text(text, **kwargs):
    """Alias for :func:`clamp`."""
    return clamp(text, **kwargs)


def clamp_cards(cards, max_chars=DEFAULT_MAX_CHARS, ellipsis="\u2026"):
    """Clamp the summary field of every card; return (cards, report).

    Accepts a list or wrapper dict ``{cards|entries|items}``. Input
    cards are copied, never mutated. Report entries carry the card id
    (``id``/``name``/``title``), truncation flag, and lengths.
    """
    if isinstance(cards, dict):
        for key in _WRAPPER_KEYS:
            if key in cards:
                cards = cards[key]
                break
        else:
            cards = [cards]
    if not isinstance(cards, list):
        raise ValueError("cards must be a list or wrapper dict")
    clamped_cards, entries = [], []
    for card in cards:
        if not isinstance(card, dict):
            clamped_cards.append(card)
            entries.append({"id": None, "truncated": False,
                            "original_length": 0, "clamped_length": 0})
            continue
        new_card = dict(card)
        field = next((f for f in _SUMMARY_FIELDS if isinstance(card.get(f), str)), None)
        if field is None:
            entries.append({"id": card.get("id") or card.get("name")
                            or card.get("title"), "truncated": False,
                            "original_length": 0, "clamped_length": 0})
        else:
            result = clamp(card[field], max_chars=max_chars, ellipsis=ellipsis)
            new_card[field] = result["text"]
            entries.append({"id": card.get("id") or card.get("name")
                            or card.get("title"),
                            "field": field, "truncated": result["truncated"],
                            "original_length": result["original_length"],
                            "clamped_length": result["clamped_length"]})
        clamped_cards.append(new_card)
    return clamped_cards, {"schema": SCHEMA, "checked": len(cards),
                           "truncated": sum(1 for e in entries if e["truncated"]),
                           "entries": entries}
