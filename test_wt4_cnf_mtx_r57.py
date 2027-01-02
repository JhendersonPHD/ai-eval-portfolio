import pytest

from wt4_cnf_mtx_r57 import build_matrix, per_class_metrics, summarize

PAIRS = [
    ("hit", "hit"), ("hit", "hit"), ("hit", "off-by-margin"),
    ("off-by-margin", "off-by-margin"), ("off-by-margin", "hit"),
    ("wrong-sibling", "wrong-sibling"), ("wrong-sibling", "hallucinated"),
]


def test_matrix_and_per_class():
    labels, matrix = build_matrix(PAIRS)
    assert labels == ["hallucinated", "hit", "off-by-margin", "wrong-sibling"]
    assert matrix["hit"]["hit"] == 2 and matrix["hit"]["off-by-margin"] == 1
    assert matrix["wrong-sibling"]["hallucinated"] == 1
    m = per_class_metrics(labels, matrix)
    # hit: TP=2, pred_total=3, gold_total=3 -> P=R=F1=2/3.
    assert m["hit"]["precision"] == pytest.approx(2 / 3)
    assert m["hit"]["recall"] == pytest.approx(2 / 3)
    assert m["hit"]["f1"] == pytest.approx(2 / 3)
    assert m["hit"]["support"] == 3
    # hallucinated: never gold, predicted once -> all zeros, support 0.
    assert m["hallucinated"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0, "support": 0}


def test_summarize_averages():
    report = summarize(PAIRS)
    assert report["schema"] == "l3-portfolio/wt4-cnf-mtx-r57/v1"
    assert report["checked"] == 7
    assert report["accuracy"] == pytest.approx(4 / 7)
    # Macro F1 averages over all 4 labels including the zero-support one:
    # hit 2/3, off-by-margin 0.5, wrong-sibling 2/3, hallucinated 0.
    assert report["macro_avg"]["f1"] == pytest.approx((2 / 3 + 0.5 + 2 / 3) / 4)
    # Weighted F1 weights by support: hit 3, off-by-margin 2, wrong-sibling 2.
    assert report["weighted_avg"]["f1"] == pytest.approx(
        (3 * (2 / 3) + 2 * 0.5 + 2 * (2 / 3)) / 7)


def test_explicit_labels_and_empty():
    labels, matrix = build_matrix([("a", "a")], labels=["a", "b"])
    assert labels == ["a", "b"] and matrix["b"]["b"] == 0
    with pytest.raises(ValueError):
        build_matrix([("a", "c")], labels=["a", "b"])
    report = summarize([])
    assert report["checked"] == 0 and report["accuracy"] == 0.0
    assert report["macro_avg"]["f1"] == 0.0
