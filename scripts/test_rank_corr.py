import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rank_corr as cli  # noqa: E402


def test_perfect_and_reversed_monotonic():
    assert cli.kendall_tau_b([1.0, 2.0, 3.0], [10.0, 20.0, 30.0])["kendall_tau_b"] == 1.0
    assert cli.spearman_rho([1.0, 2.0, 3.0], [10.0, 20.0, 30.0]) == 1.0
    assert cli.kendall_tau_b([1.0, 2.0, 3.0], [30.0, 20.0, 10.0])["kendall_tau_b"] == -1.0
    assert cli.spearman_rho([1.0, 2.0, 3.0], [30.0, 20.0, 10.0]) == -1.0


def test_ties_hand_computed():
    # pairs: (0,1) tied x only, (0,2) concordant, (1,2) tied y only
    # tau-b = 1/sqrt((1+1)(1+1)) = 0.5; mid-rank Pearson also 0.5
    r = cli.kendall_tau_b([1.0, 1.0, 2.0], [1.0, 2.0, 2.0])
    assert r == {"kendall_tau_b": 0.5, "concordant": 1, "discordant": 0,
                 "ties_x": 1, "ties_y": 1, "ties_both": 0}
    assert cli.spearman_rho([1.0, 1.0, 2.0], [1.0, 2.0, 2.0]) == 0.5


def test_constant_and_singleton_are_zero():
    assert cli.kendall_tau_b([2.0, 2.0, 2.0], [1.0, 2.0, 3.0])["kendall_tau_b"] == 0.0
    assert cli.spearman_rho([2.0, 2.0, 2.0], [1.0, 2.0, 3.0]) == 0.0
    assert cli.spearman_rho([1.0], [1.0]) == 0.0


def test_analyze_slices_and_aliases(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"pred": 1, "human": 1, "slice": "A"}\n'
                    '{"y_pred": 2, "reference": 2, "slice": "A"}\n'
                    '{"model_score": 3, "gold": 1, "slice": {"lang": "en"}}\n', encoding="utf-8")
    records = cli.load_jsonl(str(data))
    assert records == [(1.0, 1.0, "A"), (2.0, 2.0, "A"), (3.0, 1.0, "lang=en")]
    r = cli.analyze(records)
    assert r["slices"]["A"]["kendall_tau_b"] == 1.0
    assert r["overall"]["n"] == 3 and r["overall"]["discordant"] == 1
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"prediction": true, "gold": 1}\n', encoding="utf-8")
    try:
        cli.load_jsonl(str(bad))
    except ValueError as exc:
        assert "line 1" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_cli_json_plain_min_tau_and_stdin(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"prediction": 1, "gold": 1}\n{"prediction": 2, "gold": 2}\n', encoding="utf-8")
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/rank-correlation/v1"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "kendall_tau_b=1.0000" in plain.stdout
    floor = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--min-tau-b", "1.0"],
                           capture_output=True, text=True)
    assert floor.returncode == 0
    stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                           input='{"prediction": 1, "gold": 2}\n{"prediction": 2, "gold": 1}\n',
                           capture_output=True, text=True)
    assert stdin.returncode == 0 and "kendall_tau_b=-1.0000" in stdin.stdout
