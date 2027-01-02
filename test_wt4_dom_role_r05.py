import pytest

from wt4_dom_role_r05 import (label_overlap, normalize_role, rank_candidates,
                              score_candidate, tokenize)


def test_normalize_and_tokens():
    assert normalize_role(" Input ") == "textbox"
    assert normalize_role("A") == "link"
    assert normalize_role("CustomRole") == "customrole"
    assert tokenize("Submit Order!") == {"submit", "order"}
    assert label_overlap("submit order", "submit order now") == pytest.approx(2 / 3)
    assert label_overlap("", "") == 1.0 and label_overlap("x", "") == 0.0


def test_score_candidate():
    r = score_candidate("button", "Submit Order",
                        {"role": "button", "name": "Submit Order"})
    assert r["role_match"] and r["label_overlap"] == 1.0 and r["score"] == 1.0
    r = score_candidate("textbox", "search", {"role": "input", "text": "search"})
    assert r["role_match"] and r["score"] == 1.0  # alias input -> textbox
    r = score_candidate("button", "submit", {"role": "link", "label": "submit"})
    assert not r["role_match"] and r["score"] == pytest.approx(0.4)
    with pytest.raises(ValueError):
        score_candidate("button", "x", {"name": "x"})  # no role
    with pytest.raises(ValueError):
        score_candidate("button", "x", {"role": "button"}, role_weight=0.5,
                        label_weight=0.4)  # weights must sum to 1


def test_ranking_and_top_k():
    ranked = rank_candidates("button", "Submit Order", [
        {"role": "link", "name": "Submit Order"},      # 0.4
        {"role": "button", "name": "Cancel"},          # 0.6
        {"role": "button", "name": "Submit Order"},    # 1.0
    ])
    assert [r["index"] for r in ranked] == [2, 1, 0]
    assert rank_candidates("button", "x", [
        {"role": "button", "name": "x"}, {"role": "button", "name": "x"}],
        top_k=1)[0]["index"] == 0  # stable tie-break
    assert rank_candidates("button", "x", []) == []
    with pytest.raises(ValueError):
        rank_candidates("button", "x", [], top_k=0)
