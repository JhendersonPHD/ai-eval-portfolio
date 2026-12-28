import json
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import psi_drift as cli  # noqa: E402


def test_psi_proportions_hand_computed():
    # (0.25-0.5)*ln(0.5) + (0.75-0.5)*ln(1.5) = 0.25*ln(3)
    assert math.isclose(cli.psi_proportions([0.5, 0.5], [0.25, 0.75]), 0.25 * math.log(3), rel_tol=1e-12)
    assert cli.psi_proportions([0.5, 0.5], [0.5, 0.5]) == 0.0


def test_identical_and_shifted():
    vals = list(range(100))
    assert cli.compute_psi(vals, vals)["psi"] == 0.0
    shifted = cli.compute_psi(vals, [v + 1000 for v in vals])
    assert shifted["psi"] > 0.25 and shifted["band"] == "significant"
    assert cli.compute_psi([5.0] * 10, [5.0] * 10)["psi"] == 0.0  # constant -> 1 bin


def test_quantile_edges_unique():
    edges = cli.quantile_edges([0, 0, 0, 0, 10], 4)
    assert edges == sorted(set(edges)) and all(0 <= e <= 10 for e in edges)


def _write(tmp_path, name, rows):
    f = tmp_path / name
    f.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return str(f)


def _run(args):
    return subprocess.run([sys.executable, str(Path(cli.__file__)), *args],
                          capture_output=True, text=True)


def test_cli_json_plain_exit_codes(tmp_path):
    base = _write(tmp_path, "base.jsonl", [{"age": v, "id": i} for i, v in enumerate(range(100))])
    same = _write(tmp_path, "same.jsonl", [{"age": v} for v in range(100)])
    j = _run(["--baseline", base, "--current", same, "--json"])
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/psi-drift/v1"
    assert payload["features"][0]["psi"] == 0.0
    shifted = _write(tmp_path, "shift.jsonl", [{"age": v + 1000} for v in range(100)])
    plain = _run(["--baseline", base, "--current", shifted])
    assert plain.returncode == 2 and "band=significant" in plain.stdout
    assert _run(["--baseline", base, "--current", str(tmp_path / "nope.jsonl")]).returncode == 1


def test_cli_single_feature_rows_and_missing_feature(tmp_path):
    base = _write(tmp_path, "b.jsonl", [{"feature": "age", "value": v} for v in range(20)])
    curr = _write(tmp_path, "c.jsonl", [{"feature": "age", "value": v} for v in range(20)])
    assert _run(["--baseline", base, "--current", curr]).returncode == 0
    other = _write(tmp_path, "o.jsonl", [{"other": v} for v in range(20)])
    assert _run(["--baseline", base, "--current", other]).returncode == 1
    bad = _write(tmp_path, "bad.jsonl", [{"age": "old"}])
    assert _run(["--baseline", bad, "--current", curr]).returncode == 1
