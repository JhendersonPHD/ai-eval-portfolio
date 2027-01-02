import pytest

from ft7_card_grid_score import (
    CardGridScoreError,
    render_markdown,
    score_card,
    score_cards,
)

GOOD_SUMMARY = ("Grounded eval monitoring case study with reproducible "
                "benchmarks, charts, and verified metrics for reviewers.")


def test_balanced_card_scores_high():
    result = score_card({"id": "rag", "summary": GOOD_SUMMARY,
                         "tags": ["eval", "rag", "benchmarks"]})
    assert result["ok"] and result["score"] == 100
    assert result["summary_len"] == len(GOOD_SUMMARY) and result["tag_count"] == 3


def test_long_summary_and_missing_tags_penalized():
    long_card = score_card({"id": "long", "summary": "x" * 281, "tags": []})
    assert not long_card["ok"] and long_card["score"] == 40
    assert any("too long" in e for e in long_card["errors"])
    assert any("missing tags" in e for e in long_card["errors"])
    short = score_card({"summary": "Too short.", "tags": ["eval"]})
    assert short["score"] == 70 and any("summary short" in w for w in short["warnings"])
    assert any("only one tag" in w for w in short["warnings"])


def test_tag_hygiene():
    dup = score_card({"summary": GOOD_SUMMARY, "tags": ["Eval", "eval", "rag"]})
    assert dup["score"] == 90 and any("duplicate" in w for w in dup["warnings"])
    many = score_card({"summary": GOOD_SUMMARY,
                       "tags": [f"t{i}" for i in range(7)]})
    assert many["score"] == 90 and any("too many" in w for w in many["warnings"])
    empty = score_card({"summary": GOOD_SUMMARY, "tags": ["eval", "  ", "rag"]})
    assert any("empty tag" in w for w in empty["warnings"])
    with pytest.raises(CardGridScoreError):
        score_card({"summary": GOOD_SUMMARY, "tags": "eval"})
    with pytest.raises(CardGridScoreError):
        score_card("not-a-mapping")


def test_batch_and_markdown():
    results = score_cards([
        {"id": "good", "summary": GOOD_SUMMARY, "tags": ["eval", "rag"]},
        {"id": "bad", "summary": "x" * 300},
        "oops",
    ])
    assert [r["ok"] for r in results] == [True, False, False]
    assert results[1]["score"] == 40  # -30 long, -30 no tags
    md = render_markdown(results)
    assert "[OK] good: score=100" in md and "[FAIL] bad: score=40" in md
    with pytest.raises(CardGridScoreError):
        score_cards({"id": "x"})
