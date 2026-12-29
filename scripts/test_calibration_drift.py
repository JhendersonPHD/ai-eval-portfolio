import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import calibration_drift as cli  # noqa: E402


def rec(conf, label, **kw):
    return {"confidence": conf, "label": label, **kw}


def test_perfect_calibration_zero_ece_brier():
    # p=1.0 always correct, p=0.0 always wrong: perfect.
    records = [rec(1.0, 1), rec(0.0, 0), rec(1.0, 1), rec(0.0, 0)]
    m = cli.metrics(records)
    assert m["ece"] == pytest.approx(0.0) and m["brier"] == pytest.approx(0.0)
    assert m["accuracy"] == pytest.approx(0.5)  # fraction label==1


def test_overconfident_ece_and_brier():
    # All p=0.9, half correct: one bin, gap |0.9-0.5|=0.4; brier (0.01+0.81)/2=0.41
    records = [rec(0.9, 1), rec(0.9, 0)]
    m = cli.metrics(records)
    assert m["ece"] == pytest.approx(0.4)
    assert m["brier"] == pytest.approx(0.41)


def test_compare_deltas_and_improved():
    base = [rec(0.9, 1), rec(0.9, 0)]          # ece 0.4, brier 0.41
    cand = [rec(0.5, 1), rec(0.5, 0)]          # ece 0.0, brier 0.25
    r = cli.compare(base, cand)
    assert r["delta_ece"] == pytest.approx(-0.4)
    assert r["delta_brier"] == pytest.approx(-0.16)
    assert r["ece_improved"] is True and r["brier_improved"] is True
    assert cli.compare(cand, base)["ece_improved"] is False


def test_aliases_skips_and_empty():
    records = [{"prob": 1.0, "correct": True}, {"p": 0.0, "passed": "fail"},
               {"confidence": 1.5, "label": 1}, {"confidence": 0.5},
               {"confidence": "high", "label": 1}]
    m = cli.metrics(records)
    assert m["usable"] == 2 and m["skipped"] == 3
    assert cli.metrics([])["ece"] is None


def _write(tmp_path, name, records):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return p


def test_cli_json_plain_missing_and_threshold(tmp_path):
    base = _write(tmp_path, "base.jsonl", [rec(0.9, 1), rec(0.9, 0)])
    cand = _write(tmp_path, "cand.jsonl", [rec(0.5, 1), rec(0.5, 0)])
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--baseline", str(base),
                        "--candidate", str(cand), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/calibration-drift/v1"
    plain = subprocess.run([sys.executable, script, "--baseline", str(base),
                            "--candidate", str(cand)], capture_output=True, text=True)
    assert plain.returncode == 0 and "delta_ece: -0.4000" in plain.stdout
    over = subprocess.run([sys.executable, script, "--baseline", str(cand),
                           "--candidate", str(base), "--max-delta-ece", "0.1"],
                          capture_output=True, text=True)
    assert over.returncode == 2
    missing = subprocess.run([sys.executable, script, "--baseline",
                              str(tmp_path / "nope.jsonl"), "--candidate", str(cand)],
                             capture_output=True, text=True)
    assert missing.returncode == 1
