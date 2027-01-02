import pytest

from wt4_ocr_sim_r19 import (containment, evaluate_pairs, fold_text,
                             jaccard_similarity, score_pair, tokenize)


def test_fold_and_jaccard():
    assert fold_text("Submit-Order!") == "submit order"
    assert tokenize("Add to Cart!") == {"add", "to", "cart"}
    assert jaccard_similarity("Submit Order!", "submit-order") == 1.0
    assert jaccard_similarity("submit order now", "submit order") == pytest.approx(2 / 3)
    assert jaccard_similarity("", "") == 1.0 and jaccard_similarity("x", "") == 0.0
    assert containment("submit", "submit order") == 1.0
    assert containment("submit order", "submit order now") == 1.0


def test_score_pair():
    r = score_pair("Add-to-Cart!", "Add to Cart")
    assert r["jaccard"] == 1.0 and r["exact_folded"] and r["passes"]["1.0"]
    r = score_pair("cancel", "submit order")
    assert r["jaccard"] == 0.0 and not r["passes"]["0.5"]


def test_batch_report():
    entries, report = evaluate_pairs([
        ("Submit Order!", "submit order"),
        ("cancel", "submit order"),
    ])
    assert report["checked"] == 2
    assert report["mean_jaccard"] == pytest.approx(0.5)
    assert report["exact_folded_rate"] == 0.5 and report["pass@1.0"] == 0.5
    assert entries[1]["containment"] == 0.0
    assert evaluate_pairs([])[1]["mean_jaccard"] == 0.0
