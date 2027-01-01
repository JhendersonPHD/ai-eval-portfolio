import json

from study_summary_bounds import (BOUNDS, check_study, check_text,
                                  lint_file, lint_json_text, lint_studies)


def _valid(**overrides):
    study = {
        "meta_description": "A grounded evaluation of judge agreement on "
                            "faithfulness tasks, with reproducible metrics.",
        "hero_tagline": "Judge agreement, measured and reproducible.",
    }
    study.update(overrides)
    return study


def _codes(text, kind="meta_summary"):
    return {i["code"] for i in check_text(text, kind)}


def test_valid_study_passes():
    assert lint_studies(_valid())["ok"] is True
    assert check_study(_valid()) == []


def test_meta_bounds_boundaries():
    assert check_text("x" * BOUNDS["meta_summary"][0], "meta_summary") == []
    assert check_text("x" * BOUNDS["meta_summary"][1], "meta_summary") == []
    assert "too_short" in _codes("x" * 49)
    assert "too_long" in _codes("x" * 161)


def test_hero_tagline_bounds():
    assert check_text("x" * 10, "hero_tagline") == []
    assert check_text("x" * 120, "hero_tagline") == []
    assert "too_short" in _codes("short", "hero_tagline")
    assert "too_long" in _codes("x" * 121, "hero_tagline")


def test_empty_whitespace_and_non_string():
    assert _codes("") == {"empty"}
    assert _codes("   \n  ") == {"empty"}
    assert _codes(42) == {"not_string"}


def test_control_chars_and_air_gap():
    assert "control_chars" in _codes("x" * 60 + "\n" + "y" * 10)
    assert "air_gap" in _codes("GlassThorn " + "x" * 60)
    assert "air_gap" in _codes("L2 " + "x" * 60)


def test_missing_fields_and_aliases():
    codes = {i["code"] for i in check_study({})}
    assert {"missing_meta_summary", "missing_hero_tagline"} <= codes
    study = {"description": "x" * 60, "tagline": "x" * 20}
    assert check_study(study) == []
    assert "not_object" in {i["code"] for i in check_study([1])}


def test_unknown_kind_raises():
    try:
        check_text("x" * 60, "nope")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_lint_studies_wrapper_and_shapes():
    assert lint_studies({"studies": [_valid(), _valid()]})["checked"] == 2
    assert lint_studies(42)["issues"][0]["code"] == "invalid_shape"
    assert lint_studies([_valid(), {}])["ok"] is False


def test_json_text_and_file(tmp_path):
    assert lint_json_text("{bad")["issues"][0]["code"] == "invalid_json"
    path = tmp_path / "study.json"
    path.write_text(json.dumps(_valid()), encoding="utf-8")
    assert lint_file(path)["ok"] is True
