import pytest

from wt4_act_norm_r19 import canonical_action, normalize_step, normalize_trace


def test_aliases():
    assert canonical_action("Tap") == "click"
    assert canonical_action("enter_text") == "type"
    assert canonical_action("press_key") == "key"
    assert canonical_action("swipe") == "scroll"
    assert canonical_action("custom_verb") == "custom_verb"
    with pytest.raises(ValueError):
        canonical_action("")


def test_normalize_steps():
    assert normalize_step({"type": "tap", "element": " Submit "}) == \
        {"action": "click", "target": "Submit"}
    assert normalize_step({"verb": "press", "key": "Enter"}) == \
        {"action": "key", "key": "Enter"}
    assert normalize_step({"action": "input", "value": "hello", "x": 10}) == \
        {"action": "type", "text": "hello", "x": 10.0}
    assert normalize_step("click:submit") == {"action": "click", "target": "submit"}
    assert normalize_step({"action": "scroll", "delta": -300}) == \
        {"action": "scroll", "amount": -300.0}
    with pytest.raises(ValueError):
        normalize_step({"target": "x"})  # no verb


def test_normalize_trace():
    out = normalize_trace([
        {"type": "tap", "element": "Home"},
        {"action": "type", "text": "query"},
    ])
    assert out == [{"action": "click", "target": "Home"},
                   {"action": "type", "text": "query"}]
    assert normalize_trace([]) == []
