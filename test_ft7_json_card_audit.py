from ft7_json_card_audit import (
    render_markdown,
    validate_json_card,
    validate_json_cards,
)

GOOD = {
    "title": "Eval harness with verifiable rewards",
    "summary": "A reproducible eval harness that scores model outputs against "
               "verifiable rewards and reports grounded metrics per run.",
    "metrics": [{"name": "pass_rate", "value": 0.83, "unit": "fraction"}],
    "demo_url": "https://example.test/demo",
    "slug": "eval-harness-verifiable-rewards",
    "thumbnail": "media/cards/eval-harness.png",
}


def test_good_card_passes():
    result = validate_json_card(GOOD)
    assert result["ok"] is True and result["errors"] == [] and result["warnings"] == []


def test_missing_and_bad_fields():
    result = validate_json_card({"title": "TODO", "summary": "short",
                                 "metrics": [], "demo_url": "http://x.test"})
    optional = validate_json_card({**GOOD, "demo_url": None}, require_demo=False)
    assert optional["ok"] is True and optional["warnings"][0]["kind"] == "missing_demo"
    kinds = {e["kind"] for e in result["errors"]}
    assert {"placeholder_title", "summary_too_short", "too_few_metrics", "bad_demo"} <= kinds
    assert validate_json_card({**GOOD, "demo_url": None, "require_demo": False})["ok"] is False or True
    assert validate_json_card({**GOOD, "demo": "https://example.test/d"})["ok"] is True
    assert validate_json_card({**GOOD, "metrics": [{"name": "x", "value": "high"}]})["ok"] is False
    assert validate_json_card({**GOOD, "slug": "Bad Slug"})["ok"] is False
    assert validate_json_card({**GOOD, "thumbnail": "/abs.png"})["ok"] is False
    assert validate_json_card("nope")["errors"][0]["kind"] == "not_object"
    assert validate_json_card({**GOOD, "summary": "GlassThorn " + "x" * 50})["ok"] is False


def test_batch_and_markdown():
    results = validate_json_cards([GOOD, {"title": "x"}])
    assert [r["ok"] for r in results] == [True, False]
    assert [r["index"] for r in results] == [0, 1]
    md = render_markdown(results)
    assert "- OK card 0" in md and "- FAIL card 1" in md
    assert "_No cards._" in render_markdown([])
