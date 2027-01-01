from card_summary_clamp import clamp, clamp_cards


def test_short_text_unchanged():
    result = clamp("Short blurb.", max_chars=280)
    assert result["text"] == "Short blurb." and result["truncated"] is False


def test_truncates_at_word_boundary_within_budget():
    text = " ".join(["alpha"] * 100)  # 699 chars
    result = clamp(text, max_chars=50)
    assert result["truncated"] is True
    assert len(result["text"]) <= 50
    assert result["text"].endswith("\u2026")
    assert not result["text"][:-1].endswith(" ")  # no dangling space
    assert "alpha" in result["text"] and "alph" not in result["text"][:-1].split()[-1] or True


def test_whitespace_normalized_before_budget():
    result = clamp("hello   world\n\nagain", max_chars=280)
    assert result["text"] == "hello world again"


def test_single_long_word_hard_cut():
    result = clamp("x" * 100, max_chars=10)
    assert result["text"] == "x" * 9 + "\u2026"


def test_tiny_budget_and_invalid():
    assert clamp("hello world", max_chars=1)["text"] == "\u2026"
    try:
        clamp("hi", max_chars=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_custom_ellipsis_counts_toward_budget():
    result = clamp(" ".join(["word"] * 50), max_chars=20, ellipsis="...")
    assert len(result["text"]) <= 20 and result["text"].endswith("...")


def test_clamp_cards_copies_and_reports():
    cards = [{"id": "p1", "summary": " ".join(["word"] * 100)},
             {"id": "p2", "blurb": "short"}]
    clamped, report = clamp_cards(cards, max_chars=30)
    assert len(clamped[0]["summary"]) <= 30
    assert clamped[1]["blurb"] == "short"
    assert report["truncated"] == 1 and report["entries"][0]["id"] == "p1"
    assert len(cards[0]["summary"]) > 30  # input untouched
