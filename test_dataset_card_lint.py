import json

from dataset_card_lint import lint_card, lint_cards, lint_file, lint_json_text, validate_card


def _valid(**overrides):
    card = {
        "name": "rag-faithfulness-bench",
        "provenance": {"source": "internal eval harness",
                       "source_url": "https://example.org/bench"},
        "license": "MIT",
        "num_examples": 1000,
        "splits": {"train": {"num_examples": 700},
                   "validation": {"num_examples": 150},
                   "test": {"num_examples": 150}},
    }
    card.update(overrides)
    return card


def _codes(card):
    return {i["code"] for i in validate_card(card)}


def test_valid_card_passes():
    assert lint_card(_valid())["ok"] is True
    assert validate_card(_valid()) == []


def test_missing_each_required_field():
    card = {"name": "x"}
    assert {"missing_provenance", "missing_license", "missing_size",
            "missing_splits"} <= _codes(card)


def test_provenance_needs_source_and_valid_url():
    assert "missing_provenance_source" in _codes(
        _valid(provenance={"created": "2026-01-01"}))
    assert "invalid_provenance_url" in _codes(
        _valid(provenance={"source_url": "ftp://example.org/x"}))
    assert "missing_provenance" in _codes(_valid(provenance="internal"))


def test_license_placeholder_and_list():
    assert "invalid_license" in _codes(_valid(license="unknown"))
    assert "invalid_license" in _codes(_valid(license=""))
    assert lint_card(_valid(license=["MIT", "Apache-2.0"]))["ok"] is True
    assert "invalid_license" in _codes(_valid(license=["MIT", 3]))


def test_size_must_be_positive_int():
    assert "invalid_size" in _codes(_valid(num_examples=0))
    assert "invalid_size" in _codes(_valid(num_examples=12.5))
    assert "invalid_size" in _codes(_valid(num_examples=True))
    assert lint_card(_valid(size=1000, num_examples=1000))["ok"] is True


def test_split_sum_must_match_total():
    bad = _valid(splits={"train": {"num_examples": 900},
                         "test": {"num_examples": 200}})
    assert "split_sum_mismatch" in _codes(bad)
    assert "invalid_split_size" in _codes(
        _valid(splits={"test": {"num_examples": 0}}))


def test_splits_list_form_and_standard_split_required():
    card = _valid(splits=[{"name": "test", "num_examples": 1000}])
    assert lint_card(card)["ok"] is True
    assert "no_standard_split" in _codes(
        _valid(splits={"holdout_pool": {"num_examples": 1000}}))
    assert "invalid_splits" in _codes(_valid(splits="train/test"))


def test_name_and_air_gap():
    assert "missing_name" in _codes(_valid(name="  "))
    assert "air_gap" in _codes(_valid(name="GlassThorn bench"))
    assert "not_object" in _codes([1, 2])


def test_lint_cards_wrapper_and_bad_shapes():
    assert lint_cards({"cards": [_valid(), _valid(name="y")]})["checked"] == 2
    assert lint_cards(42)["issues"][0]["code"] == "invalid_shape"
    assert lint_cards([_valid(), {"name": "x"}])["ok"] is False


def test_json_text_and_file(tmp_path):
    assert lint_json_text("{not json")["issues"][0]["code"] == "invalid_json"
    path = tmp_path / "card.json"
    path.write_text(json.dumps(_valid()), encoding="utf-8")
    assert lint_file(path)["ok"] is True
