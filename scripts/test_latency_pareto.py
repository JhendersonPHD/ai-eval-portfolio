import json
import sys

import pytest

from latency_pareto import analyze, generate, load_jsonl, main, percentile_nearest_rank

# fast: p95=90 (nearest-rank of 100..90), quality 0.6; mid: p95=190, quality 0.8;
# slow: p95=900, quality 0.95; dominated: p95=150, quality 0.5 (fast beats it).
HAND = ([("fast", lat, 0.6) for lat in range(10, 101, 10)]
        + [("mid", lat, 0.8) for lat in range(100, 201, 10)]
        + [("slow", lat, 0.95) for lat in range(100, 1001, 100)]
        + [("dominated", 150.0, 0.5)] * 5)


def test_nearest_rank_percentile():
    assert percentile_nearest_rank(list(range(1, 101)), 95) == 95
    assert percentile_nearest_rank([10, 20, 30], 50) == 20
    assert percentile_nearest_rank([10, 20, 30], 95) == 30


def test_hand_computed_frontier_and_knee():
    r = analyze(HAND)
    by = {m["model"]: m for m in r["models"]}
    assert by["fast"]["p95_latency_ms"] == 100.0  # nearest-rank: ceil(0.95*10)=10th value
    assert by["mid"]["p95_latency_ms"] == 200.0  # ceil(0.95*11)=11th value
    assert by["slow"]["p95_latency_ms"] == 1000.0  # ceil(0.95*10)=10th value
    assert by["dominated"]["dominators"] == ["fast"]
    assert r["frontier"] == ["fast", "mid", "slow"]
    assert r["knee"] == "mid"  # only interior point, farthest from chord


def test_generate_ordering_and_determinism():
    r = analyze(generate(200, 42))
    by = {m["model"]: m for m in r["models"]}
    assert by["fast"]["p95_latency_ms"] < by["mid"]["p95_latency_ms"] < by["slow"]["p95_latency_ms"]
    assert by["fast"]["mean_quality"] < by["mid"]["mean_quality"] < by["slow"]["mean_quality"]
    assert r["frontier"] == ["fast", "mid", "slow"]
    assert generate(5, 7) == generate(5, 7)


def test_load_aliases_and_validation(tmp_path):
    f = tmp_path / "in.jsonl"
    f.write_text('{"model": "m", "latency": 10, "accuracy": 90}\n{"model": "m", "latency_ms": 20, "score": 0.8}\n')
    assert load_jsonl(str(f)) == [("m", 10.0, 0.9), ("m", 20.0, 0.8)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"model": "m", "latency_ms": -1, "quality": 0.5}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))
    with pytest.raises(ValueError, match="no records"):
        analyze([])


def test_cli_json_plain_selectors_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "200", "--seed", "42", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/latency-pareto/v1" and out["frontier"] == ["fast", "mid", "slow"]
    assert main(["--generate", "200", "--seed", "42", "--max-p95-ms", "300", "--min-quality", "0.7"]) == 0
    assert "selected=mid" in capsys.readouterr().out
    assert main(["--generate", "200", "--seed", "42", "--max-p95-ms", "10"]) == 2
    capsys.readouterr()
    assert main(["--generate", "2", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 6
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"model": "a", "latency_ms": 10, "quality": 0.9}\n{"model": "b", "latency_ms": 100, "quality": 0.5}\n'))
    assert main(["--input", "-"]) == 0
    assert "frontier=['a']" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
