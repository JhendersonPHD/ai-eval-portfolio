import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from summary_trim_word import (  # noqa: E402
    TrimError, split_sentences, trim_cards, trim_excerpt, trim_to_words,
)

TEXT = ("The eval harness reproduces benchmark results end to end. "
        "It checks metric grounding before any public claim ships. "
        "A third sentence that should be cut away entirely.")


def test_sentence_mode_keeps_whole_sentences():
    result = trim_excerpt(TEXT, max_chars=120)
    assert result["boundary"] == "sentence" and result["truncated"] is True
    assert result["text"].startswith("The eval harness reproduces benchmark results end to end.")
    assert result["text"].endswith(" …")
    assert len(result["text"]) <= 120
    assert "A third sentence" not in result["text"]


def test_fits_and_word_mode_and_word_limit():
    fits = trim_excerpt("Short excerpt.", max_chars=280)
    assert fits["text"] == "Short excerpt." and fits["boundary"] == "none"
    assert fits["truncated"] is False
    word = trim_excerpt(TEXT, max_chars=60, mode="word")
    assert word["boundary"] == "word"
    assert word["text"].endswith("…") and len(word["text"]) <= 60
    assert " " not in word["text"][-2:]  # no split word / trailing space
    assert trim_to_words(TEXT, 5) == "The eval harness reproduces benchmark…"
    assert trim_excerpt(TEXT, max_words=3)["boundary"] == "word"


def test_sentence_fallback_and_ellipsis_rules():
    # First sentence alone exceeds budget -> word fallback, hard first word.
    result = trim_excerpt("Supercalifragilisticexpialidocious word here.", max_chars=10)
    assert result["boundary"] == "hard" and result["text"] == "Supercali…"
    no_ellipsis = trim_excerpt(TEXT, max_chars=120, ellipsis="")
    assert no_ellipsis["boundary"] == "sentence"
    assert not no_ellipsis["text"].endswith("…")
    assert trim_excerpt(TEXT, max_chars=120, ellipsis="...")["text"].endswith(" ...")
    assert split_sentences('He said "stop." Then left!') == \
        ['He said "stop."', "Then left!"]


def test_validation_and_air_gap():
    for kwargs in ({"max_chars": 0}, {"max_words": 0}, {"mode": "char"},
                   {"max_chars": None, "max_words": None}, {"ellipsis": 5}):
        with pytest.raises(TrimError):
            trim_excerpt("Text.", **kwargs)
    with pytest.raises(TrimError):
        trim_excerpt("GlassThorn excerpt.", max_chars=280)
    with pytest.raises(TrimError):
        trim_excerpt(42, max_chars=280)


def test_trim_cards_copies_and_reports():
    cards = [{"id": "c1", "summary": TEXT}, {"id": "c2", "summary": "Short."}]
    trimmed, report = trim_cards({"cards": cards}, max_chars=120)
    assert report["checked"] == 2 and report["truncated"] == 1
    assert report["entries"][0]["boundary"] == "sentence"
    assert trimmed[0]["summary"].endswith(" …")
    assert cards[0]["summary"] == TEXT  # input not mutated
    assert trimmed[1]["summary"] == "Short."
