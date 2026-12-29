import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import abstain_curve as cli  # noqa: E402

# Ranked risks 0, 1/2, 1/3, 1/2 -> AURC 1/3. Abstention AUC: pos {0.9,0.7} vs
# neg {0.8,0.6}: wins 0.9>both (2), 0.7>0.6 only (1) -> 3/4 = 0.75.
ROWS = [(0.9, 1), (0.8, 0), (0.7, 1), (0.6, 0)]


def test_aurc_and_abstention_auc_hand_computed():
    r = cli.analyze(ROWS)
    assert r["aurc"] == pytest.approx(1 / 3)
    assert r["abstention_auc"] == pytest.approx(0.75)
    assert r["normalized_aurc"] == pytest.approx((1 / 3) / 0.5)
    assert r["full_coverage_risk"] == 0.5 and r["accuracy"] == 0.5
    assert r["risk_at_coverage"] == {"50": 0.5, "80": 0.5, "90": 0.5, "100": 0.5}
    assert r["coverage_at_risk"]["0.0"] == 0.25  # only top-1 has risk 0
    assert r["coverage_at_risk"]["0.2"] == 0.25

    assert cli.abstention_auc([(0.9, 1), (0.8, 0)]) == 1.0
    assert cli.abstention_auc([(0.9, 1), (0.8, 1)]) is None
    assert cli.abstention_auc([(0.5, 1), (0.5, 0)]) == pytest.approx(0.5)


def test_threshold_sweep():
    r = cli.analyze(ROWS, thresholds=[0.75, 0.95])
    assert r["threshold_sweep"][0] == {"threshold": 0.75, "coverage": 0.5,
        "abstention_rate": 0.5, "risk": 0.5, "n_answered": 2}
    assert r["threshold_sweep"][1]["n_answered"] == 0 and r["threshold_sweep"][1]["risk"] == 0.0


def test_load_aliases_and_errors(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"conf": 0.9, "correct": true}\n{"prob": 0.1, "y": 0}\n', encoding="utf-8")
    assert cli.load_jsonl(str(data)) == [(0.9, 1), (0.1, 0)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"confidence": 1.2, "label": 1}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        cli.load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    good = cli.generate(2000, seed=42, mode="good")
    rand = cli.generate(2000, seed=42, mode="random")
    inv = cli.generate(2000, seed=42, mode="inverted")
    assert good == cli.generate(2000, seed=42, mode="good")
    assert cli.analyze(good)["abstention_auc"] > 0.7
    assert 0.4 < cli.analyze(rand)["abstention_auc"] < 0.6
    assert cli.analyze(inv)["abstention_auc"] < 0.3
    assert cli.analyze(good)["aurc"] < cli.analyze(rand)["aurc"] < cli.analyze(inv)["aurc"]


def test_cli_json_plain_thresholds_exit_codes():
    data = Path(__file__).with_name("abstain_rows.jsonl")
    data.write_text("\n".join(json.dumps({"confidence": c, "label": l}) for c, l in ROWS), encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                           capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["abstention_auc"] == pytest.approx(0.75)
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data)],
                               capture_output=True, text=True)
        assert plain.returncode == 0 and "abstention_auc=0.75" in plain.stdout
        over = subprocess.run([sys.executable, str(Path(cli.__file__)),  # noqa: E501
                               "--input", str(data), "--min-abstention-auc", "0.8"], capture_output=True, text=True)
        assert over.returncode == 2
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "20", "--seed", "3",
                              "--mode", "good", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 20
    finally:
        data.unlink(missing_ok=True)
