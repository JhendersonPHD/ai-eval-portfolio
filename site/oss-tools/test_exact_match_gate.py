import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_match_gate import demo_data, exact_match_from_counts, main, score_exact_match  # noqa: E402

HERE = Path(__file__).resolve().parent

def test_counts_values():
    assert exact_match_from_counts(38, 50) == {"exact": 38, "total": 50, "exact_match": 0.76}
    assert exact_match_from_counts(10, 10)["exact_match"] == 1.0
    assert exact_match_from_counts(0, 0)["exact_match"] == 0.0  # zero total, no crash

def test_demo_below_default_floor():
    r = score_exact_match(demo_data())
    assert r["exact_match"] == 0.76 and r["passes"] is False
    assert score_exact_match(demo_data(), min_exact=0.7)["passes"] is True

def test_list_sums_before_scoring_and_fixture_file():
    fixture = json.loads((HERE / "exact_match_gate_example.json").read_text())
    r = score_exact_match(fixture)
    assert (r["exact"], r["total"]) == (38, 50) and r["exact_match"] == 0.76

def test_bad_inputs_raise():
    for bad in ({"exact": -1, "total": 5}, {"exact": 6, "total": 5}, {"exact": 1.5, "total": 5},
                {"total": 5}, {"exact": 1, "total": 5, "id": "leak-me"}, [], "nope"):
        with pytest.raises(ValueError):
            score_exact_match(bad)
    with pytest.raises(ValueError):
        score_exact_match(demo_data(), min_exact=1.5)

def test_cli_demo_input_json_and_zero_leak_output():
    assert main(["--demo", "--json"]) == 1
    assert main(["--demo", "--min-exact", "0.7"]) == 0
    assert main(["--input", str(HERE / "exact_match_gate_example.json"), "--json"]) == 1
    assert main([]) == 2
    out = subprocess.run([sys.executable, str(HERE / "exact_match_gate.py"), "--demo", "--json"],
                         capture_output=True, text=True)
    assert set(json.loads(out.stdout)) == {"exact", "total", "exact_match", "min_exact", "passes"}
    assert "leak" not in out.stdout and "text" not in out.stdout

def test_license_is_mit():
    license_text = (HERE / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("MIT License")
    assert "Permission is hereby granted" in license_text
