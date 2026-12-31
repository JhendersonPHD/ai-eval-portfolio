"""tests for scripts/bench_delta_summary.py (mm4 wave 254) — 6 pins."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "bench_delta_summary.py"

sys.path.insert(0, str(SCRIPT.parent))
import bench_delta_summary as bds  # noqa: E402


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, timeout=60)


def write_json(path: Path, obj: dict) -> Path:
    path.write_text(json.dumps(obj), encoding="utf-8")
    return path


def test_flatten_direction_and_pct_math() -> None:
    """numeric leaves exclude bool/list/str; direction tokens; % pins."""
    doc = {"headline": {"accuracy": 0.80, "drift_rate": 0.05,
                        "flag": True, "ci": [0.7, 0.9], "model": "x"},
           "nested": {"deep": {"trials": 40}}}
    leaves = bds.numeric_leaves(doc)
    assert leaves == {"headline.accuracy": 0.80, "headline.drift_rate": 0.05,
                      "nested.deep.trials": 40.0}
    assert bds.direction("headline.accuracy", set(), set()) == "higher"
    assert bds.direction("headline.drift_rate", set(), set()) == "lower"
    assert bds.direction("headline.latency_ms", set(), set()) == "lower"
    assert bds.direction("headline.loss", set(), set()) == "lower"
    assert bds.direction("headline.accuracy", set(),
                         {"headline.accuracy"}) == "lower"
    rep = bds.compare({"a": 50.0}, {"a": 42.5}, threshold_pct=5.0,
                      noise_pct=1.0, improve_pct=5.0, abs_flag=0.0,
                      higher=set(), lower=set())
    row = rep["rows"][0]
    assert row["pct"] == "-15.0%"
    assert row["flag"] == "REGRESSION -15.0%"
    assert row["delta"] == "-7.5"


def test_r1_regression_and_improvement_with_noise() -> None:
    base = {"score": 100.0, "latency_ms": 100.0, "accuracy": 100.0}
    cand = {"score": 94.0, "latency_ms": 112.0, "accuracy": 100.4}
    rep = bds.compare(base, cand, threshold_pct=5.0, noise_pct=1.0,
                      improve_pct=5.0, abs_flag=0.0,
                      higher=set(), lower=set())
    by_key = {r["key"]: r for r in rep["rows"]}
    assert by_key["score"]["flag"] == "REGRESSION -6.0%"      # -6% worse
    assert by_key["latency_ms"]["flag"] == "REGRESSION -12.0%"  # lower-better
    c = rep["counts"]
    assert c["R1"] == 2 and c["laws"] == 2
    assert c["A2"] == 1 and c["advisories"] == 1
    assert by_key["accuracy"]["flag"] == "improved"          # +0.4% < 5%
    laws = {x["key"]: x["detail"] for x in rep["laws"]}
    assert "breaches 5%" in laws["score"]
    assert "lower-is-better" in laws["latency_ms"]


def test_r2_unpaired_r3_invalid_r4_zero_base() -> None:
    base = {"kept": 1.0, "dropped": 2.0, "zero": 0.0, "nan": 1.0}
    cand = {"kept": 1.0, "fresh": 3.0, "zero": 4.0, "nan": float("nan")}
    rep = bds.compare(base, cand, threshold_pct=5.0, noise_pct=1.0,
                      improve_pct=5.0, abs_flag=0.0,
                      higher=set(), lower=set())
    c = rep["counts"]
    assert (c["R2"], c["R3"], c["R4"]) == (2, 1, 1)
    flags = {r["key"]: r["flag"] for r in rep["rows"]}
    assert flags["dropped"] == "R2 unpaired"
    assert flags["fresh"] == "R2 unpaired"
    assert flags["nan"] == "R3 invalid"
    assert flags["zero"] == "R4 zero-base"
    assert flags["kept"] == "same"
    zero_row = next(r for r in rep["rows"] if r["key"] == "zero")
    assert zero_row["pct"] == "n/a" and zero_row["delta"] == "4"


def test_cli_rc0_rc2_and_report_files(tmp_path: Path) -> None:
    base = write_json(tmp_path / "base.json",
                      {"pass_rate_pct": 90.0, "trials": 200.0})
    good = write_json(tmp_path / "good.json",
                      {"pass_rate_pct": 91.8, "trials": 200.0})
    bad = write_json(tmp_path / "bad.json",
                     {"pass_rate_pct": 70.0, "trials": 200.0})
    root = tmp_path / "repo"
    (root / "reports").mkdir(parents=True)
    p0 = run([str(base), str(good), "--root", str(root)])
    assert p0.returncode == 0 and "| metric | baseline |" in p0.stdout
    assert "| `pass_rate_pct` | 90 | 91.8 | +1.8 | +2.0% |" in p0.stdout
    p2 = run([str(base), str(bad), "--md", "--quiet",
              "--root", str(root)])
    assert p2.returncode == 2
    assert "1 laws" in p2.stdout and "-> rc 2" in p2.stdout
    md = (root / "reports" / "bench-delta-summary-audit.md").read_text()
    js = json.loads(
        (root / "reports" / "bench-delta-summary-audit.json").read_text())
    assert "REGRESSION -22.2%" in md and "**R1**" in md
    assert js["schema"] == bds.SCHEMA
    assert js["counts"]["R1"] == 1 and js["counts"]["rows"] == 2
    assert md.count("| `") == 2  # deterministic table rows


def test_cli_fail_closed_rc1() -> None:
    missing = run(["/nonexistent/a.json", "/nonexistent/b.json"])
    assert missing.returncode == 1 and "not a file" in missing.stderr
    other = run([str(SCRIPT), "--help"])  # argparse sanity
    assert other.returncode == 0


def test_cli_bad_json_scalar_top_and_threshold_guards(tmp_path: Path) -> None:
    f1 = write_json(tmp_path / "a.json", {"x": 1.0})
    listy = tmp_path / "list.json"
    listy.write_text("[1, 2]", encoding="utf-8")
    p = run([str(f1), str(listy)])
    assert p.returncode == 1 and "top level" in p.stderr
    nanf = tmp_path / "nan.json"
    nanf.write_text('{"x": NaN}', encoding="utf-8")
    p = run([str(f1), str(nanf)])
    assert p.returncode == 1 and "invalid JSON constant" in p.stderr
    disjoint = write_json(tmp_path / "d.json", {"zz": 5.0})
    p = run([str(f1), str(disjoint)])
    assert p.returncode == 2  # R2 x2 paired-rows exist -> law
    p = run([str(f1), str(f1), "--threshold-pct", "0"])
    assert p.returncode == 1 and "must be positive" in p.stderr
    p = run([str(f1), str(f1), "--noise-pct", "-1"])
    assert p.returncode == 1
    p = run([str(f1), str(f1), "--quiet"])
    assert p.returncode == 0 and "0 laws" in p.stdout
    # determinism: same input twice -> byte-identical md
    a = run([str(f1), str(f1)]).stdout
    b = run([str(f1), str(f1)]).stdout
    assert a == b and "| `x` | 1 | 1 | 0 | +0.0% | higher | same |" in a
