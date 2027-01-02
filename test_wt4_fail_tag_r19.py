import pytest

from wt4_fail_tag_r19 import (classify_miss, distance_to_box, is_hit,
                              point_in_box, summarize, tag_misses)

GOLD = (100, 100, 40, 20)  # x 100-140, y 100-120
SIBLING = ("sibling", (200, 100, 40, 20))


def test_geometry():
    assert point_in_box((100, 100), GOLD) and point_in_box((140, 120), GOLD)
    assert not point_in_box((141, 110), GOLD)
    assert is_hit((120, 110), GOLD)
    assert distance_to_box((120, 110), GOLD) == 0.0
    assert distance_to_box((150, 110), GOLD) == 10.0
    assert distance_to_box((150, 130), GOLD) == pytest.approx((10 ** 2 + 10 ** 2) ** 0.5)


def test_each_tag():
    assert classify_miss((150, 110), GOLD)["tag"] == "off-by-margin"  # 10px away
    assert classify_miss((210, 110), GOLD, candidates=[SIBLING])["tag"] == "wrong-sibling"
    assert classify_miss((300, 300), GOLD)["tag"] == "hallucinated"
    # Gold below the fold: viewport height 200, gold at y=100..120 is visible,
    # so use a gold at y=250 with a 200-high viewport.
    r = classify_miss((300, 300), (100, 250, 40, 20), viewport=(0, 0, 800, 200))
    assert r["tag"] == "scroll-needed"


def test_precedence_and_margin_boundary():
    # Inside sibling AND within margin of gold? Sibling overlaps margin zone:
    # wrong-sibling wins over off-by-margin.
    r = classify_miss((150, 110), GOLD, candidates=[("near", (145, 100, 40, 20))])
    assert r["tag"] == "wrong-sibling" and r["hit_element_id"] == "near"
    # Exactly at margin counts as off-by-margin; just beyond is hallucinated.
    assert classify_miss((156, 110), GOLD, margin_px=16)["tag"] == "off-by-margin"
    assert classify_miss((157, 110), GOLD, margin_px=16)["tag"] == "hallucinated"
    # Scroll-needed beats wrong-sibling.
    r = classify_miss((210, 260), (100, 250, 40, 20),
                      candidates=[("sib", (200, 250, 40, 20))],
                      viewport=(0, 0, 800, 200))
    assert r["tag"] == "scroll-needed"


def test_errors():
    with pytest.raises(ValueError):
        classify_miss((120, 110), GOLD)  # hit, not a miss
    with pytest.raises(ValueError):
        classify_miss((300, 300), GOLD, margin_px=-1)
    with pytest.raises(ValueError):
        distance_to_box((0, 0), (0, 0, -1, 5))


def test_batch_and_summary():
    entries, report = tag_misses([
        {"id": "a", "pred": (150, 110), "gold": GOLD},
        {"id": "b", "pred": (210, 110), "gold": GOLD, "candidates": [SIBLING]},
        {"id": "c", "pred": (300, 300), "gold": GOLD},
    ])
    assert [e["id"] for e in entries] == ["a", "b", "c"]
    assert report["schema"] == "l3-portfolio/wt4-fail-tag-r19/v1"
    assert report["checked"] == 3
    assert report["counts"] == {"scroll-needed": 0, "wrong-sibling": 1,
                                "off-by-margin": 1, "hallucinated": 1}
    assert report["rates"]["hallucinated"] == pytest.approx(1 / 3)
    assert summarize([])["mean_distance_to_gold"] == 0.0
