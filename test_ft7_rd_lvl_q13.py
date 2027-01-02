import pytest

from ft7_rd_lvl_q13 import (
    RdLvlError,
    average_words_per_sentence,
    count_syllables,
    estimate_reading_level,
    flesch_reading_ease,
    is_executive_friendly,
    render_markdown,
    split_sentences,
)


def test_sentence_splitting_abbreviations():
    text = "Dr. Smith saw 3.5 cases. He left at 5 p.m. sharp. It rained..."
    sentences = split_sentences(text)
    assert len(sentences) == 3
    assert sentences[0].startswith("Dr. Smith")
    assert average_words_per_sentence("One two three. Four five.") == 2.5


def test_syllables_and_flesch():
    assert count_syllables("hello") == 2
    assert count_syllables("the") == 1
    assert count_syllables("make") == 1
    simple = "The cat sat. The dog ran. The bird flew."
    assert flesch_reading_ease(simple) > 90
    assert estimate_reading_level(simple)["ok"] is True
    assert is_executive_friendly(simple)


def test_long_sentences_fail_gate():
    long_text = " ".join((" ".join(["The"] * 30) + ".") for _ in range(2))
    report = estimate_reading_level(long_text)
    assert report["avg_words_per_sentence"] == 30.0
    assert report["ok"] is False
    assert "avg words/sentence: 30.0" in render_markdown(report)


def test_validation_and_empty():
    assert estimate_reading_level("")["ok"] is False
    with pytest.raises(RdLvlError):
        estimate_reading_level("Hi.", max_avg_words_per_sentence="25")
    with pytest.raises(RdLvlError):
        split_sentences(42)
