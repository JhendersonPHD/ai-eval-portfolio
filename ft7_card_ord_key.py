"""Archive project-card ordering (pure Python, stdlib only).

Orders showcase archive cards by, in priority order:

1. featured status (featured first),
2. recency (newest ``date`` first; missing/invalid dates sort last),
3. title (case-insensitive, then exact title for determinism).

Distinct from ``ft7_tie_rank_sort`` (competition ranks for metric
rows) and ``benchmark_table_sort`` (numeric table columns): this is
a card-archive key, not a ranker. ``card_sort_key`` returns a plain
tuple usable directly as ``sorted(cards, key=card_sort_key)``;
``sort_cards`` is the convenience wrapper and never mutates input.

Date values may be ISO-8601 dates (``2026-12-20``) or datetimes
(``2026-12-20T10:00:00Z`` / with offset). Naive datetimes are
assumed UTC. Non-string / unparseable dates count as missing.
"""
from datetime import datetime, timezone

SCHEMA = "l3-portfolio/ft7-card-ord-key/v1"


class CardOrdError(ValueError):
    """Raised for non-dict cards or bad field names."""


def _check_field(name, value):
    if not isinstance(value, str) or not value.strip():
        raise CardOrdError(f"{name} must be a non-empty string, got {value!r}")
    return value


def _parse_epoch(value):
    """Epoch seconds for an ISO-8601 date/datetime, else None."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def card_sort_key(card, *, featured_field="featured", date_field="date",
                  title_field="title"):
    """Sort key: featured first, newest first, then title (casefold).

    Returns ``(not_featured, missing_date, -epoch, title_casefold,
    title)`` so ascending sort yields the archive order. A missing
    title sorts as ``""`` (first among equal featured/date groups).
    """
    _check_field("featured_field", featured_field)
    _check_field("date_field", date_field)
    _check_field("title_field", title_field)
    if not isinstance(card, dict):
        raise CardOrdError(f"card must be a dict, got {card!r}")
    featured = bool(card.get(featured_field, False))
    epoch = _parse_epoch(card.get(date_field))
    title = card.get(title_field, "")
    if not isinstance(title, str):
        title = str(title)
    return (0 if featured else 1,
            0 if epoch is not None else 1,
            -epoch if epoch is not None else 0.0,
            title.casefold(), title)


def sort_cards(cards, *, featured_field="featured", date_field="date",
               title_field="title"):
    """Return a new list of ``cards`` in archive order (input untouched)."""
    if not isinstance(cards, (list, tuple)):
        raise CardOrdError(f"cards must be a list or tuple, got {cards!r}")
    return sorted(cards, key=lambda c: card_sort_key(
        c, featured_field=featured_field, date_field=date_field,
        title_field=title_field))


def is_card_order(cards, *, featured_field="featured", date_field="date",
                  title_field="title"):
    """True iff ``cards`` already follow the archive order."""
    if not isinstance(cards, (list, tuple)):
        raise CardOrdError(f"cards must be a list or tuple, got {cards!r}")
    keys = [card_sort_key(c, featured_field=featured_field,
                          date_field=date_field, title_field=title_field)
            for c in cards]
    return keys == sorted(keys)


def render_markdown(sorted_cards, *, title_field="title"):
    """Render already-sorted cards as a numbered Markdown list."""
    _check_field("title_field", title_field)
    lines = ["## Archive card order", ""]
    for i, card in enumerate(sorted_cards, start=1):
        title = card.get(title_field, "") if isinstance(card, dict) else card
        lines.append(f"{i}. {title}")
    return "\n".join(lines) + "\n"
