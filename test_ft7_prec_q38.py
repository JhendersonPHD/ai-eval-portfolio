import pytest

from ft7_prec_q38 import (
    PrecError, check_card, check_cards, check_percent, decimal_places,
    format_percent, normalize_card, parse_percent, render_markdown,
)


def test_parse_and_format():
    assert parse_percent("85.40%") == (parse_percent("85.40%")[0], 2)
    assert decimal_places("85%") == 0 and decimal_places("85.4%") == 1
    assert format_percent(85.45, decimals=1) == "85.5%"  # half-up, not banker's
    assert format_percent("85.4%", decimals=2) == "85.40%"
    assert format_percent(85, decimals=0) == "85%"
    for bad in ("85.4%%", "1e2%", "8,5%", "", 85.4, None):
        with pytest.raises(PrecError):
            parse_percent(bad)


def test_check_percent_range_and_precision():
    assert check_percent("85.4%")["ok"] is True
    assert [i["code"] for i in check_percent("101.0%")["issues"]] == ["out_of_range"]
    assert [i["code"] for i in check_percent("85.40%", expected_decimals=1)["issues"]] \
        == ["wrong_precision"]
    assert check_percent("n/a")["decimal_places"] is None


def test_card_infers_modal_precision():
    card = {"kpis": [{"label": "accuracy", "value": "85.4%"},
                     {"label": "recall", "value": "91.2%"},
                     {"label": "precision", "value": "88%"}]}
    report = check_card(card)
    assert report["expected_decimals"] == 1 and report["ok"] is False
    assert [i["code"] for i in report["issues"]] == ["inconsistent_precision"]
    assert check_card(card, expected_decimals=1)["issues"][0]["label"] == "precision"
    good = {"metrics": {"accuracy": "85.4%", "recall": "91.2%"}}
    assert check_card(good)["ok"] is True
    with pytest.raises(PrecError):
        check_card({"title": "no kpis"})


def test_normalize_card_and_batch():
    card = {"kpis": [{"label": "accuracy", "value": "85%"},
                     {"label": "recall", "value": "91.25%"}]}
    fixed = normalize_card(card, decimals=1)
    assert [k["value"] for k in fixed["kpis"]] == ["85.0%", "91.3%"]
    assert card["kpis"][0]["value"] == "85%"  # original untouched
    batch = check_cards([card, {"metrics": {"x": "1.0%"}}])
    assert batch["total"] == 2 and batch["ok"] is False
    assert "FAIL" in render_markdown(batch)
