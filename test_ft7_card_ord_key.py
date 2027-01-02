import pytest

from ft7_card_ord_key import (
    CardOrdError,
    card_sort_key,
    is_card_order,
    render_markdown,
    sort_cards,
)


def _cards():
    return [
        {"title": "Zebra Eval", "date": "2026-12-20"},
        {"title": "apple bench", "date": "2026-12-20"},
        {"title": "Old Featured", "date": "2024-01-01", "featured": True},
        {"title": "New Featured", "date": "2026-01-01", "featured": True},
        {"title": "Undated", "featured": False},
        {"title": "Bad Date", "date": "not-a-date"},
    ]


def test_sort_featured_first_then_recency_then_title():
    ordered = sort_cards(_cards())
    assert [c["title"] for c in ordered] == [
        "New Featured", "Old Featured",   # featured, newest first
        "apple bench", "Zebra Eval",      # same date: casefold title
        "Bad Date", "Undated",            # missing/invalid date last, title order
    ]


def test_sort_cards_does_not_mutate_and_key_works_with_sorted():
    cards = _cards()
    snapshot = list(cards)
    assert sort_cards(cards) is not cards
    assert cards == snapshot
    assert sorted(cards, key=card_sort_key) == sort_cards(cards)
    assert is_card_order(sort_cards(cards))
    assert not is_card_order(cards)


def test_datetime_recency_with_z_and_offsets():
    cards = [
        {"title": "naive", "date": "2026-12-20T10:00:00"},
        {"title": "zulu", "date": "2026-12-20T12:00:00Z"},
        {"title": "offset", "date": "2026-12-20T13:00:00+02:00"},  # 11:00Z
    ]
    assert [c["title"] for c in sort_cards(cards)] == ["zulu", "offset", "naive"]


def test_custom_fields_and_validation():
    cards = [
        {"name": "b", "published": "2025-01-01", "pinned": True},
        {"name": "a", "published": "2026-01-01", "pinned": True},
        {"name": "c", "published": "2026-06-01"},
    ]
    ordered = sort_cards(cards, featured_field="pinned",
                         date_field="published", title_field="name")
    assert [c["name"] for c in ordered] == ["a", "b", "c"]
    with pytest.raises(CardOrdError):
        card_sort_key(["not-a-dict"])
    with pytest.raises(CardOrdError):
        sort_cards({"title": "x"})
    assert "1. New Featured" in render_markdown(sort_cards(_cards()))
