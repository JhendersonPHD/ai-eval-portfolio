import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from latency_cost_frontier import analyze, generate, main

def row(model, lat, pin, pout, qual, **kw):
    return {"model": model, "latency_ms": lat, "prompt_tokens": pin,
            "completion_tokens": pout, "quality": qual, "input_price": None, "output_price": None, **kw}

def test_hand_computed_cost_and_dominance():
    rows = [row("cheap", 10, 1_000_000, 1_000_000, 0.5),
            row("mid", 100, 1_000_000, 1_000_000, 0.8),
            row("dominated", 200, 2_000_000, 2_000_000, 0.7)]
    r = analyze(rows)  # default prices 1.0/3.0 -> cheap cost 4.0, mid 4.0, dominated 8.0
    by = {m["model"]: m for m in r["frontier"] + r["dominated"]}
    assert by["cheap"]["mean_cost"] == pytest.approx(4.0)
    assert by["dominated"]["dominators"] == ["mid"]
    assert [m["model"] for m in r["frontier"]] == ["cheap", "mid"]
    assert r["knee"] is None  # <3 frontier points

def test_per_row_prices_and_quality_percent():
    rows = [row("a", 10, 1_000_000, 0, 80, input_price=2.0)]  # 80 -> 0.8, cost 2.0
    r = analyze(rows, input_price=99.0)
    assert r["frontier"][0]["mean_cost"] == pytest.approx(2.0)
    assert r["frontier"][0]["mean_quality"] == pytest.approx(0.8)

def test_generate_ordering():
    assert generate(20, 42) == generate(20, 42)
    r = analyze(generate(200, 42))
    assert [m["model"] for m in r["frontier"]] == ["cheap-fast", "balanced", "premium-slow"]
    assert r["knee"] is not None

def test_cli_json_plain_selector(tmp_path, capsys):
    p = tmp_path / "runs.jsonl"
    p.write_text("\n".join(json.dumps({"model": "cheap", "latency_ms": 10, "prompt_tokens": 1000, "completion_tokens": 1000, "quality": 0.5}) for _ in range(2)) + "\n")
    assert main([str(p), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/latency-cost-frontier/v1" and out["frontier"][0]["mean_cost"] == pytest.approx(0.004)
    assert main([str(p)]) == 0
    assert "frontier cheap:" in capsys.readouterr().out
    assert main([str(p), "--min-quality", "0.9"]) == 2
    assert main(["--generate", "50"]) == 0
    assert "knee=" in capsys.readouterr().out
    assert main(["/nonexistent.jsonl"]) == 1
