import json

from benchmark_json_lint import lint_artifact, lint_file, lint_json_text, lint_record


def _valid(**overrides):
    record = {"name": "rag-faithfulness", "seed": 42, "n": 500,
              "ci": {"low": 0.81, "high": 0.89, "level": 0.95}}
    record.update(overrides)
    return record


def test_valid_artifact_passes():
    report = lint_artifact(_valid())
    assert report["ok"] is True and report["checked"] == 1
    assert report["issues"] == []


def test_missing_seed_n_and_ci_each_reported():
    report = lint_artifact({"name": "x"})
    codes = {i["code"] for i in report["issues"]}
    assert {"missing_seed", "missing_n", "missing_ci"} <= codes
    assert report["ok"] is False


def test_aliases_and_nested_provenance_accepted():
    record = {"name": "x", "provenance": {"random_seed": 7, "sample_size": 100},
              "confidence_interval": [0.1, 0.2]}
    assert lint_artifact(record)["ok"] is True


def test_bad_seed_and_n_rejected():
    assert any(i["code"] == "invalid_seed" for i in lint_record(_valid(seed=True)))
    assert any(i["code"] == "invalid_seed" for i in lint_record(_valid(seed=-1)))
    assert any(i["code"] == "invalid_n" for i in lint_record(_valid(n=0)))
    assert any(i["code"] == "invalid_n" for i in lint_record(_valid(n=12.5)))


def test_ci_inverted_and_ci_95_implied_level():
    assert any(i["code"] == "ci_inverted"
               for i in lint_record(_valid(ci=[0.9, 0.8])))
    assert lint_artifact(_valid(ci_95=[0.1, 0.2]))["ok"] is True


def test_metrics_each_need_ci():
    record = _valid(metrics={"accuracy": {"value": 0.85, "ci": [0.8, 0.9]},
                             "f1": {"value": 0.8}})
    codes = {i["code"] for i in lint_record(record)}
    assert "missing_ci" in codes
    assert lint_record(_valid(metrics=[{"value": 0.5, "ci": [0.4, 0.6]}])) == []


def test_wrapper_list_and_bad_shapes():
    assert lint_artifact({"results": [_valid(), _valid(name="y")]})["checked"] == 2
    assert lint_artifact(42)["issues"][0]["code"] == "invalid_shape"
    assert lint_artifact([1])["issues"][0]["code"] == "not_object"


def test_json_text_and_file(tmp_path):
    assert lint_json_text("{not json")["issues"][0]["code"] == "invalid_json"
    path = tmp_path / "bench.json"
    path.write_text(json.dumps(_valid()), encoding="utf-8")
    assert lint_file(path)["ok"] is True


def test_air_gap_name_rejected():
    assert any(i["code"] == "air_gap" for i in lint_record(_valid(name="GlassThorn bench")))
