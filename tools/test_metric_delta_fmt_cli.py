import json
import subprocess
import sys
from pathlib import Path

from tools.metric_delta_fmt_cli import InputError, format_comparisons, main

CLI = Path(__file__).with_name("metric_delta_fmt_cli.py")
GOOD = {"comparisons": [
    {"id": "acc-v2", "metric": "accuracy", "baseline": 0.84, "variant": 0.864},
    {"id": "lat-v2", "metric": "latency_ms", "baseline": 120, "variant": 90,
     "direction": "lower_better"},
]}


def test_deltas_verdicts_and_badges():
    rows, summary = format_comparisons(GOOD)
    assert summary == {"schema": "l3-portfolio/metric-delta-fmt/v1", "entries": 2,
                       "pass": 2, "fail": 0, "improved": 2, "regressed": 0, "unchanged": 0}
    assert rows[0]["absolute_delta"] == 0.02 and rows[0]["relative_delta_pct"] == 2.86
    assert rows[0]["badge"] == "+0.02 (+2.86%)" and rows[0]["color"] == "green"
    assert rows[0]["label"] == "accuracy: 0.84 -> 0.86 (+0.02 (+2.86%))"
    assert rows[1]["verdict"] == "improved" and rows[1]["badge"] == "-30.00 (-25.00%)"
    rows, _ = format_comparisons([{"id": "x", "metric": "recall",
                                   "baseline": 0.5, "variant": 0.4}])
    assert rows[0]["verdict"] == "regressed" and rows[0]["color"] == "red"
    assert rows[0]["badge"] == "-0.10 (-20.00%)"


def test_zero_baseline_unchanged_and_half_up_rounding():
    rows, _ = format_comparisons([{"id": "z", "metric": "score", "baseline": 0, "variant": 5}])
    assert rows[0]["relative_delta_pct"] is None and rows[0]["badge"] == "+5.00"
    assert rows[0]["verdict"] == "improved"
    rows, _ = format_comparisons([{"id": "u", "metric": "score", "baseline": 1.0,
                                   "variant": 1.0}])
    assert rows[0]["verdict"] == "unchanged" and rows[0]["color"] == "gray"
    assert rows[0]["badge"] == "+0.00 (+0.00%)"
    # 2.345 rounds half-up to 2.35 (banker's round() would give 2.34).
    rows, _ = format_comparisons([{"id": "r", "metric": "score", "baseline": 0,
                                   "variant": 2.345}])
    assert rows[0]["badge"] == "+2.35"
    rows, _ = format_comparisons([{"id": "r", "metric": "score", "baseline": 0,
                                   "variant": 2.345}], decimals=0)
    assert rows[0]["badge"] == "+2"


def test_aliases_air_gap_and_validation():
    rows, _ = format_comparisons([{"id": "a", "metric": "f1", "base": "0.50",
                                   "candidate": "0.60"}])
    assert rows[0]["badge"] == "+0.10 (+20.00%)"
    rows, _ = format_comparisons([{"id": "L2 thing", "metric": "accuracy",
                                   "baseline": 1, "variant": 2}])
    assert any(i["kind"] == "air_gap" for i in rows[0]["issues"]) and not rows[0]["ok"]
    for bad in ([], {"comparisons": []}, [{"metric": "m", "baseline": 1, "variant": 2}],
                [{"id": "x", "baseline": 1, "variant": 2}],
                [{"id": "x", "metric": "m", "baseline": True, "variant": 2}],
                [{"id": "x", "metric": "m", "baseline": "n/a", "variant": 2}],
                [{"id": "x", "metric": "m", "baseline": 1, "variant": 2,
                  "direction": "sideways"}],
                [{"id": "x", "metric": "m", "baseline": 1, "variant": 2},
                 {"id": "x", "metric": "m", "baseline": 1, "variant": 2}]):
        try:
            format_comparisons(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass
    for kwargs in ({"decimals": 7}, {"decimals": -1}, {"default_direction": "up"}):
        try:
            format_comparisons(GOOD, **kwargs)
            raise AssertionError(f"expected InputError for {kwargs}")
        except InputError:
            pass


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "comparisons.json"
    src.write_text(json.dumps(GOOD))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["improved"] == 2
    out = tmp_path / "badges.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["rows"][0]["badge"] == "+0.02 (+2.86%)"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "acc-v2: accuracy: 0.84 -> 0.86" in r.stdout
    assert main([str(src), "--decimals", "3", "--json"]) == 0
