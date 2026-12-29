import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import risk_coverage as cli  # noqa: E402

# Ranked risks: 0, 1/2, 1/3, 1/2 -> AURC = (0 + 0.5 + 1/3 + 0.5) / 4 = 1/3
ROWS = [(0.9, 1), (0.8, 0), (0.7, 1), (0.6, 0)]


def test_aurc_hand_computed_and_curve():
    r = cli.analyze(ROWS)
    assert r["aurc"] == pytest.approx(1 / 3)
    assert [p["risk"] for p in r["risk_coverage_curve"]] == pytest.approx([0.0, 0.5, 1 / 3, 0.5])
    assert r["risk_at_coverage"] == {"50": 0.5, "80": 0.5, "90": 0.5, "100": 0.5}
    assert r["full_coverage_risk"] == 0.5


def test_perfect_ordering_low_aurc():
    r = cli.analyze([(0.9, 1), (0.8, 1), (0.7, 1), (0.6, 0)])
    assert r["aurc"] == pytest.approx(0.25 / 4)  # risks 0,0,0,0.25


def test_threshold_summary():
    r = cli.analyze(ROWS, threshold=0.75)
    assert r["threshold"] == {"threshold": 0.75, "coverage": 0.5, "abstention_rate": 0.5,
                              "risk": 0.5, "n_answered": 2}
    assert cli.analyze(ROWS, threshold=0.95)["threshold"]["n_answered"] == 0


def test_load_aliases_bool_and_bad_conf(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"conf": 0.9, "correct": true}\n{"prob": 0.1, "y": 0}\n', encoding="utf-8")
    assert cli.load_jsonl(str(data)) == [(0.9, 1), (0.1, 0)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"confidence": 1.2, "label": 1}\n', encoding="utf-8")
    try:
        cli.load_jsonl(str(bad))
    except ValueError as exc:
        assert "line 1" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_generate_deterministic_and_valid():
    a = cli.generate(100, seed=5, mode="overconfident")
    assert a == cli.generate(100, seed=5, mode="overconfident")
    assert len(a) == 100 and all(0.0 <= c <= 1.0 and l in (0, 1) for c, l in a)
    assert 0.0 <= cli.analyze(a)["aurc"] <= 1.0


def test_cli_json_plain_threshold_max_aurc_stdin_generate():
    data = Path(__file__).with_name("rows.jsonl")
    data.write_text("\n".join(json.dumps({"confidence": c, "label": l}) for c, l in ROWS), encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                           capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/risk-coverage/v1"
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                                "--threshold", "0.75"], capture_output=True, text=True)
        assert plain.returncode == 0 and "aurc=0.3333" in plain.stdout and "coverage=0.5000" in plain.stdout
        over = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                               "--max-aurc", "0.3"], capture_output=True, text=True)
        assert over.returncode == 2
        stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                               input='{"confidence": 0.9, "label": 1}\n', capture_output=True, text=True)
        assert stdin.returncode == 0 and "aurc=0.0000" in stdin.stdout
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "20", "--seed", "3",
                              "--mode", "calibrated", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 20
    finally:
        data.unlink(missing_ok=True)
