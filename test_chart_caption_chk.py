import pytest

from chart_caption_chk import (
    build_caption,
    check_caption,
    check_captions,
    extract_grounding,
)

GOOD = {"title": "Judge MAE by model", "unit": "MAE",
        "sample_n": 8, "source": "runs/judge-compare/results.json",
        "caption": "Judge MAE by model. Unit: MAE. (n=8). "
                   "Source: runs/judge-compare/results.json."}


def test_good_chart_passes():
    result = check_caption(GOOD)
    assert result["ok"] is True and result["issues"] == []
    assert result["normalized"] == {
        "unit": "MAE", "sample_n": 8, "source": "results.json",
        "caption": GOOD["caption"]}


def test_missing_and_bad_fields():
    result = check_caption({"title": "Latency chart"})
    assert [i["code"] for i in result["issues"]] == [
        "missing_unit", "missing_n", "missing_source"]
    assert result["ok"] is False
    assert check_caption({"unit": "ms", "n": 0, "source": "x"})["issues"][0]["code"] == "bad_n"
    assert check_caption({"unit": "ms", "n": "50", "source": "data"})["issues"][0]["code"] == "bad_source"
    assert check_caption({"unit": "tbd", "n": 5, "source": "d.csv"})["issues"][0]["code"] == "generic_unit"


def test_caption_cross_checks():
    bad_n = {**GOOD, "caption": "Judge MAE. Unit: MAE. (n=12). Source: results.json."}
    assert [i["code"] for i in check_caption(bad_n)["issues"]] == ["n_mismatch"]
    ungrounded = {**GOOD, "caption": "Judge chart (n=8)."}
    codes = [i["code"] for i in check_caption(ungrounded)["issues"]]
    assert codes == ["source_not_in_caption", "unit_not_in_caption"]
    assert check_caption(ungrounded)["ok"] is True  # warnings only


def test_check_captions_wrapper_and_extract():
    report = check_captions({"charts": [GOOD, {"title": "x"}]})
    assert report["checked"] == 2 and report["ok"] is False
    assert report["issues"][0]["index"] == 1
    assert extract_grounding("Latency (n=50). Unit: ms. Source: runs/lat.csv") == {
        "unit": "ms", "sample_n": 50, "source": "lat.csv"}


def test_build_caption():
    assert build_caption(GOOD) == (
        "Judge MAE by model. Unit: MAE. (n=8). Source: results.json.")
    assert build_caption({"unit": "ms", "n": 3}) == "Unit: ms. (n=3)."
    with pytest.raises(ValueError):
        build_caption({})
