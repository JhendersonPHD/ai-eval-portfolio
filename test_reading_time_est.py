from reading_time_est import estimate, estimate_file

PROSE = " ".join(["word"] * 200) + "."  # 200 prose words, 1 sentence


def test_prose_only_uses_prose_rate():
    report = estimate(PROSE)
    assert report["prose_words"] == 200 and report["code_words"] == 0
    assert report["reading_seconds"] == 60
    assert report["reading_time_label"] == "1 min read"


def test_code_block_timed_at_code_rate_and_share():
    text = "# Title\n\n```python\n" + " ".join(["x"] * 120) + "\n```\n"
    report = estimate(text)
    assert report["code_blocks"] == 1 and report["code_words"] == 120
    assert report["code_share"] == 1.0
    assert report["reading_seconds"] == 60  # 120 words at 120 wpm


def test_inline_code_counts_as_code_and_links_drop_urls():
    report = estimate("See `run_eval.py` and [docs](https://example.com/x) now.")
    assert report["code_words"] == 1
    assert report["prose_words"] == 4  # See, and, docs, now.


def test_unterminated_fence_still_code():
    report = estimate("Intro text.\n\n```\ncode words here\n")
    assert report["code_blocks"] == 1 and report["code_words"] == 3


def test_scannable_with_headings_and_lists():
    text = "# Guide\n\n" + "\n".join(
        ["- item one", "- item two", "- item three"] * 5) + "\n\nSome text here."
    report = estimate(text)
    assert report["headings"] == 1 and report["list_items"] == 15
    assert report["scannable"] is True


def test_empty_and_invalid_rates():
    report = estimate("")
    assert report["words"] == 0 and report["scannability"] == 0
    assert report["reading_time_label"] == "<1 min read"
    try:
        estimate("hi", wpm=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_estimate_file(tmp_path):
    path = tmp_path / "draft.md"
    path.write_text(PROSE, encoding="utf-8")
    assert estimate_file(path)["prose_words"] == 200
