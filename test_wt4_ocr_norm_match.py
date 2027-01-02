import pytest

from wt4_ocr_norm_match import (best_match, edit_distance, match_label,
                                match_labels, normalize_ocr, similarity)


def test_normalize_folds_case_punct_accents():
    assert normalize_ocr("  Café — Submit!  ") == "cafe submit"
    assert normalize_ocr(None) == ""


def test_normalize_ocr_confusions():
    assert normalize_ocr("Cance1 0K") == "cancel ok"
    assert normalize_ocr("Cance1 0K", confusions=False) == "cance1 0k"

def test_edit_distance_and_similarity():
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance("", "abc") == 3
    assert similarity("Submit", "submit") == 1.0
    assert similarity("", "") == 1.0
    assert similarity("abc", "") == 0.0


def test_match_label_threshold():
    assert match_label("Subm1t", "Submit")["match"] is True
    assert match_label("Cancel", "Submit")["match"] is False
    with pytest.raises(ValueError):
        match_label("a", "a", threshold=1.5)


def test_best_match_picks_highest_and_empty():
    r = best_match("Cance1", ["Submit", "Cancel", "Delete"])
    assert r["candidate"] == "cancel" and r["match"] is True
    assert best_match("x", []) is None


def test_match_labels_batch_report():
    results, report = match_labels([("Subm1t", "Submit"), ("Nope", "Cancel")])
    assert report["checked"] == 2 and report["matched"] == 1
    assert results[0]["score"] == 0.8333
