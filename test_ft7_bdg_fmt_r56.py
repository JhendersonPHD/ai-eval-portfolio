import pytest

from ft7_bdg_fmt_r56 import (
    BadgeError, build_badges_html, format_badge, format_badge_text,
    format_card_badges, render_markdown,
)


def test_fraction_half_up_and_tone():
    # 83.45% must round half-up to 83.5% (Decimal on str, not float).
    badge = format_badge("accuracy", 0.8345)
    assert badge["text"] == "83.5%"
    assert badge["unit"] == "%" and badge["decimals"] == 1
    assert badge["tone"] == "good"
    assert format_badge("accuracy", 0.6)["tone"] == "warn"
    assert format_badge("accuracy", 0.4)["tone"] == "neutral"
    assert format_badge("hallucination_rate", 0.05)["tone"] == "good"
    assert format_badge("hallucination_rate", 0.20)["tone"] == "warn"


def test_latency_and_throughput_scaling():
    assert format_badge("latency_ms", 12.35)["text"] == "12.4 ms"
    assert format_badge("latency_ms", 1234)["text"] == "1.23 s"
    assert format_badge("latency_ms", 1234)["tone"] == "neutral"
    assert format_badge("throughput_tok_s", 1500)["text"] == "1.5k/s"
    assert format_badge("throughput_tok_s", 2_500_000)["text"] == "2.5M/s"
    assert format_badge("throughput_tok_s", 42)["text"] == "42.0/s"


def test_count_ratio_money_score100():
    assert format_badge("eval_count", 1_234_567)["text"] == "1.2M"
    assert format_badge("eval_count", 1234)["text"] == "1,234"
    assert format_badge("speedup", 1.005)["text"] == "1.01x"  # half-up
    assert format_badge("cost_usd", 3.5)["text"] == "$3.50"
    assert format_badge("score_0_100", 83.45)["text"] == "83.5/100"
    assert format_badge("percent_points", 12.34)["text"] == "12.3%"


def test_validation_and_text_helper():
    with pytest.raises(BadgeError):
        format_badge("nope", 1)
    with pytest.raises(BadgeError):
        format_badge("accuracy", 1.2)
    with pytest.raises(BadgeError):
        format_badge("accuracy", True)
    with pytest.raises(BadgeError):
        format_badge("eval_count", 3.5)
    assert format_badge_text("accuracy", 0.835) == "Accuracy: 83.5%"
    assert format_badge("accuracy", 0.5, label="Custom")["label"] == "Custom"


def test_card_badges_html_and_markdown():
    badges = format_card_badges({"metrics": {"accuracy": 0.835,
                                             "latency_ms": 42}})
    assert [b["text"] for b in badges] == ["83.5%", "42.0 ms"]
    html = build_badges_html(badges)
    assert 'data-metric="accuracy"' in html and "Accuracy: 83.5%" in html
    assert "- Accuracy: 83.5% (good)" in render_markdown(badges)
    with pytest.raises(BadgeError):
        format_card_badges({"metrics": {"accuracy": 0.5},
                            "badges": [{"metric": "accuracy", "value": 0.5}]})
    with pytest.raises(BadgeError):
        format_card_badges({})
