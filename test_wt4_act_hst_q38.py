import pytest

from wt4_act_hst_q38 import canonical_verb, histogram, histogram_jsonl, parse_jsonl


def test_alias_canonicalization():
    assert canonical_verb({"action": "left_click"}) == "click"
    assert canonical_verb({"action": "type_text"}) == "type"
    assert canonical_verb({"action": "scroll_down"}) == "scroll"
    assert canonical_verb({"action": "sleep"}) == "wait"
    assert canonical_verb({"action": "press"}) == "key"
    assert canonical_verb({"action": "custom_verb"}) == "custom_verb"
    assert canonical_verb({"target": "x"}) is None


def test_histogram_steps_and_episodes():
    result = histogram([
        {"action": "click"}, {"action": "left_click"}, {"action": "type"},
        {"id": "ep1", "steps": [{"action": "scroll"}, {"action": "wait"},
                                {"action": "wait"}]},
        {"action": "mystery"}, "click", 42,
    ])
    assert result["counts"] == {"click": 3, "wait": 2, "scroll": 1,
                                "type": 1, "mystery": 1}
    assert result["total"] == 8 and result["skipped"] == 1
    assert result["dominant"] == "click"
    assert result["shares"]["click"] == round(3 / 8, 4)
    assert list(result["counts"])[0] == "click"  # sorted by count desc


def test_jsonl_roundtrip_and_errors():
    text = '{"action": "click"}\n\n{"action": "type"}\n{"steps": [{"action": "wait"}]}\n'
    result = histogram_jsonl(text)
    assert result["counts"] == {"click": 1, "type": 1, "wait": 1}
    assert parse_jsonl("\n  \n") == []
    with pytest.raises(ValueError, match="line 2"):
        parse_jsonl('{"action": "click"}\nnot json\n')
    assert histogram([])["dominant"] is None
