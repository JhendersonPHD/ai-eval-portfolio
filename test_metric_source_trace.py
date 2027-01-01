import json

from metric_source_trace import resolve_key, trace_cards, trace_from_files

ARTIFACTS = {
    "runs/rag/result.json": {
        "generated_at": "2027-01-01T10:00:00Z",
        "metrics": {"faithfulness": 0.87, "n": 500},
        "slices": [{"name": "hard", "score": 0.71}],
    }
}


def _card(**overrides):
    card = {"id": "faithfulness-card", "metric": "faithfulness",
            "artifact": "runs/rag/result.json", "key": "metrics.faithfulness",
            "value": 0.87}
    card.update(overrides)
    return card


def test_valid_card_traces_to_key_and_timestamp():
    report = trace_cards([_card()], ARTIFACTS)
    assert report["ok"] is True and report["checked"] == 1
    trace = report["traces"][0]
    assert trace["value"] == 0.87
    assert trace["timestamp"] == "2027-01-01T10:00:00Z"


def test_missing_artifact_and_missing_key():
    assert trace_cards([_card(artifact="nope.json")], ARTIFACTS)["issues"][0]["code"] == "missing_artifact"
    report = trace_cards([_card(key="metrics.nope")], ARTIFACTS)
    assert "missing_key" in {i["code"] for i in report["issues"]}


def test_value_mismatch_and_list_index_key():
    assert "value_mismatch" in {i["code"] for i in trace_cards([_card(value=0.5)], ARTIFACTS)["issues"]}
    report = trace_cards([_card(key="slices.0.score", value=0.71)], ARTIFACTS)
    assert report["ok"] is True


def test_missing_and_invalid_timestamp():
    artifacts = {"a.json": {"metrics": {"x": 1}}}
    assert "missing_timestamp" in {i["code"] for i in trace_cards(
        [_card(artifact="a.json", key="metrics.x")], artifacts)["issues"]}
    artifacts = {"a.json": {"generated_at": "yesterday", "metrics": {"x": 1}}}
    assert "invalid_timestamp" in {i["code"] for i in trace_cards(
        [_card(artifact="a.json", key="metrics.x")], artifacts)["issues"]}


def test_card_timestamp_must_match_artifact():
    report = trace_cards([_card(timestamp="2027-01-02T00:00:00Z")], ARTIFACTS)
    assert "timestamp_mismatch" in {i["code"] for i in report["issues"]}


def test_resolve_key_and_trace_from_files(tmp_path):
    assert resolve_key({"a": [{"b": 2}]}, "a.0.b") == (True, 2)
    assert resolve_key({"a": 1}, "a.b") == (False, None)
    artifact = tmp_path / "result.json"
    artifact.write_text(json.dumps(ARTIFACTS["runs/rag/result.json"]), encoding="utf-8")
    cards = tmp_path / "cards.json"
    cards.write_text(json.dumps([_card(artifact=str(artifact))]), encoding="utf-8")
    assert trace_from_files(cards, [artifact])["ok"] is True
