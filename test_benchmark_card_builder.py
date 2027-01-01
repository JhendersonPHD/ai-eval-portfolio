import json

import pytest

from benchmark_card_builder import (CardError, build_card, build_cards,
                                    render_gallery, render_html, to_json)

GOOD = {"id": "cs13-grounding", "title": "VLM grounding accuracy",
        "benchmark_id": "CS 13", "metric_name": "grounding_accuracy",
        "value": 85.42, "baseline": 44.2, "unit": "%", "sample_size": 240,
        "confidence_interval": [79.73, 89.71], "source": "runs/vlm-grounding-eval/",
        "verified": True}


def test_build_card_computes_delta():
    card = build_card(GOOD)
    assert card["delta"] == pytest.approx(41.22)
    assert card["delta_pct"] == pytest.approx(93.26, abs=0.01)
    assert card["schema"] == "l3-portfolio/benchmark-card/v1"
    card = build_card({**GOOD, "baseline": 0})
    assert card["delta"] == 85.42 and card["delta_pct"] is None
    card = build_card({k: v for k, v in GOOD.items() if k != "baseline"})
    assert card["delta"] is None and card["delta_pct"] is None


def test_validation():
    for patch in ({"value": "85.42%"}, {"value": True}, {"value": float("inf")},
                  {"sample_size": 0}, {"sample_size": 12.5},
                  {"confidence_interval": [90.0, 80.0]},
                  {"confidence_interval": [90.0, 95.0]},
                  {"confidence_interval": [85.42]},
                  {"title": "L2 GlassThorn grounding"}, {"source": ""},
                  {"unit": 5}):
        with pytest.raises(CardError):
            build_card({**GOOD, **patch})
    with pytest.raises(CardError):
        build_card("not a dict")
    with pytest.raises(CardError):
        build_cards([GOOD, GOOD])
    with pytest.raises(CardError):
        build_cards([])


def test_render_html_accessible_and_escaped():
    html_out = render_html(build_card(GOOD))
    assert 'aria-labelledby="benchmark-card-cs13-grounding"' in html_out
    assert "<h2 id=\"benchmark-card-cs13-grounding\">VLM grounding accuracy</h2>" in html_out
    assert "<dt>Value</dt>" in html_out and "<dd>85.42 %</dd>" in html_out
    assert "<dd>[79.73, 89.71]</dd>" in html_out and "Verified" in html_out
    assert 'data-benchmark-id="CS 13"' in html_out
    escaped = render_html(build_card({**GOOD, "title": "A <script> & \"quote\""}))
    assert "<script>" not in escaped and "&lt;script&gt;" in escaped
    unverified = render_html(build_card({**GOOD, "verified": False}))
    assert "Unverified" in unverified


def test_to_json_deterministic_and_gallery():
    card = build_card(GOOD)
    assert to_json(card) == to_json(build_card(GOOD))
    assert json.loads(to_json(card))["id"] == "cs13-grounding"
    gallery = render_gallery([card, build_card({**GOOD, "id": "cs14-routing"})])
    assert gallery.count('<article class="benchmark-card"') == 2
    assert 'aria-label="Benchmark summary cards"' in gallery
    with pytest.raises(CardError):
        render_gallery([])
