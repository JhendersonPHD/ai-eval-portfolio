import json

from eval_seed_manifest import (lint_file, lint_json_text, lint_manifest,
                                lint_manifests, validate_manifest)

HASH = "a" * 64


def _valid(**overrides):
    spec = {"name": "rag-faithfulness-eval", "seed": 42,
            "model": "acme/eval-model-1.2.3",
            "dataset": {"name": "rag-golden-v3", "sha256": HASH},
            "n": 500}
    spec.update(overrides)
    return spec


def _codes(spec):
    return {i["code"] for i in validate_manifest(spec)}


def test_valid_manifest_passes():
    assert lint_manifest(_valid())["ok"] is True
    assert validate_manifest(_valid()) == []


def test_missing_each_required_field():
    assert {"missing_seed", "missing_model", "missing_dataset",
            "missing_dataset_hash"} <= _codes({"name": "x"})


def test_seed_list_and_bad_seeds():
    assert lint_manifest(_valid(seeds=[1, 2, 3], seed=None))["ok"] is True
    assert "duplicate_seeds" in _codes(_valid(seeds=[1, 1]))
    assert "invalid_seeds" in _codes(_valid(seeds=[]))
    assert "invalid_seeds" in _codes(_valid(seeds=[1, -2]))
    assert "invalid_seed" in _codes(_valid(seed=True))
    assert "invalid_seed" in _codes(_valid(seed=-1))


def test_model_pinned_and_dict_form():
    assert "unpinned_model" in _codes(_valid(model="latest"))
    assert "unpinned_model" in _codes(_valid(model="default"))
    assert lint_manifest(_valid(model={"id": "acme/model-2.0"}))["ok"] is True
    assert "missing_model" in _codes(_valid(model={"version": "1"}))


def test_dataset_hash_formats():
    assert lint_manifest(_valid(dataset={"name": "d", "hash": "sha256:" + HASH}))["ok"] is True
    assert lint_manifest(_valid(dataset="d", dataset_hash=HASH))["ok"] is True
    assert "invalid_dataset_hash" in _codes(_valid(dataset={"name": "d", "sha256": "abc123"}))
    assert "invalid_dataset_hash" in _codes(_valid(dataset={"name": "d", "sha256": "g" * 64}))
    assert "missing_dataset_hash" in _codes(_valid(dataset="d"))


def test_name_air_gap_and_n():
    assert "air_gap" in _codes(_valid(name="GlassThorn eval"))
    assert "missing_name" in _codes(_valid(name="  "))
    assert "invalid_n" in _codes(_valid(n=0))
    assert "not_object" in _codes([1])


def test_lint_manifests_wrapper_and_shapes():
    assert lint_manifests({"manifests": [_valid(), _valid(name="y")]})["checked"] == 2
    assert lint_manifests(42)["issues"][0]["code"] == "invalid_shape"
    assert lint_manifests([_valid(), {"name": "x"}])["ok"] is False


def test_json_text_and_file(tmp_path):
    assert lint_json_text("{bad")["issues"][0]["code"] == "invalid_json"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(_valid()), encoding="utf-8")
    assert lint_file(path)["ok"] is True
