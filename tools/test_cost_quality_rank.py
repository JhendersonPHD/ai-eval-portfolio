import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cost_quality_rank import RankError, main, rank_rows  # noqa: E402

ROWS = [
    {"model": "cheap", "accuracy_pct": "50", "cost_usd_per_1k": "0.1",
     "latency_s": "1.0"},
    {"model": "balanced", "accuracy_pct": "80", "cost_usd_per_1k": "0.5",
     "latency_s": "2.0"},
    {"model": "premium", "accuracy_pct": "95", "cost_usd_per_1k": "2.0",
     "latency_s": "5.0"},
]


def test_ranking_and_percent_normalization():
    ranked = rank_rows(ROWS, "model", "accuracy_pct", "cost_usd_per_1k",
                       "latency_s")
    premium = next(r for r in ranked if r["name"] == "premium")
    assert premium["accuracy"] == pytest.approx(0.95)  # percent -> fraction
    # Default weights: balanced wins (0.5*0.8 + 0.3*(1-0.21) + 0.2*(1-0.25))
    assert ranked[0]["name"] == "balanced"
    assert ranked[-1]["name"] == "premium" or ranked[-1]["name"] == "cheap"
    assert ranked[0]["utility"] > ranked[1]["utility"]


def test_cost_quality_ratio_and_no_latency():
    ranked = rank_rows(ROWS, "model", "accuracy_pct", "cost_usd_per_1k", None)
    cheap = next(r for r in ranked if r["name"] == "cheap")
    assert cheap["cost_quality_ratio"] == pytest.approx(0.5 / 0.1)
    assert cheap["latency"] is None


def test_errors_and_missing_rows():
    with pytest.raises(RankError, match="non-numeric"):
        rank_rows([{"model": "x", "accuracy_pct": "high", "cost_usd_per_1k": "1"}],
                  "model", "accuracy_pct", "cost_usd_per_1k", None)
    with pytest.raises(RankError, match="no rows"):
        rank_rows([{"model": "x", "accuracy_pct": "", "cost_usd_per_1k": "1"}],
                  "model", "accuracy_pct", "cost_usd_per_1k", None)


def test_main_json(tmp_path, capsys):
    csv_path = tmp_path / "in.csv"
    csv_path.write_text("model,accuracy_pct,cost_usd_per_1k\n"
                        "a,90,1.0\nb,50,0.1\n")
    assert main([str(csv_path), "--json"]) == 0
    ranked = json.loads(capsys.readouterr().out)
    assert [r["name"] for r in ranked] == ["a", "b"] or ranked[0]["utility"] >= ranked[1]["utility"]
    assert main([str(tmp_path / "nope.csv")]) == 2
