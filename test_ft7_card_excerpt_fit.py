import pytest

from ft7_card_excerpt_fit import ExcerptFitError, fits, trim_excerpt, trim_excerpts


def _words(n, word="alpha"):
    return " ".join([word] * n)


def test_fits_unchanged_and_boundary():
    text = "A short, safe summary."
    assert fits(text) is True and trim_excerpt(text) == text
    assert fits(_words(40)) is True and trim_excerpt(_words(40)) == _words(40)
    assert fits(_words(41)) is False
    cut = trim_excerpt(_words(41))
    assert cut == _words(40) + " …" and not cut.endswith("alpha … …")


def test_word_cut_strips_dangling_punctuation():
    text = " ".join(["alpha,"] * 40 + ["beta"])
    cut = trim_excerpt(text, max_chars=10000)
    assert cut == " ".join(["alpha,"] * 39 + ["alpha"]) + " …"
    assert not cut[:-2].rstrip().endswith((",", ";", ":", "—", "-"))
    assert trim_excerpt("word " * 45 + '"') == " ".join(["word"] * 40) + " …"


def test_char_cap_backtracks_to_space():
    text = " ".join(["word"] * 100)  # 499 chars, over 280
    cut = trim_excerpt(text)
    assert len(cut) <= 280 and cut.endswith(" …")
    assert cut.split()[0] == "word" and "word word" in cut
    assert len(trim_excerpt("x" * 300, max_chars=10)) <= 10


def test_html_and_batch():
    assert trim_excerpt("<p>A <b>short</b> summary.</p>") == "A short summary."
    batch = trim_excerpts([{"excerpt": _words(45)}, {"summary": "short ok"}, "also short"])
    assert batch[0].endswith(" …") and batch[1:] == ["short ok", "also short"]
    with pytest.raises(ExcerptFitError):
        trim_excerpts([{"title": "no excerpt"}])
    with pytest.raises(ExcerptFitError):
        trim_excerpt("hi", max_words=0)
    assert trim_excerpt("") == "" and trim_excerpt("   ") == ""
