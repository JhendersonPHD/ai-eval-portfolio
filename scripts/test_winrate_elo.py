import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import winrate_elo as we  # noqa: E402

CLI = Path(__file__).parent / "winrate_elo.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "comparisons.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def by_model(result, name):
    return next(m for m in result["models"] if m["model"] == name)


def test_win_rate_excludes_ties_win_share_includes():
    r = we.analyze([("1", "x", "y", "x"), ("2", "x", "y", "y"), ("3", "x", "y", "tie")])
    assert by_model(r, "x")["win_rate"] == pytest.approx(0.5)
    assert by_model(r, "x")["win_share"] == pytest.approx(1 / 3)
    pair = r["pairs"][0]
    assert pair["models"] == ["x", "y"] and pair["games"] == 3 and pair["ties"] == 1


def test_elo_first_game_equal_ratings():
    r = we.analyze([("1", "x", "y", "x")], k=32)
    assert r["ratings"] == {"x": 1216.0, "y": 1184.0}


def test_elo_tie_from_equal_ratings_unchanged():
    r = we.analyze([("1", "x", "y", "tie")])
    assert r["ratings"] == {"x": 1200.0, "y": 1200.0}


def test_elo_second_game_uses_updated_expected():
    # After x beats y (1216/1184), x wins again: E_x = 1/(1+10**(-32/400))
    r = we.analyze([("1", "x", "y", "x"), ("2", "x", "y", "x")], k=32)
    expected_x = 1 / (1 + 10 ** (-32 / 400))
    assert r["ratings"]["x"] == pytest.approx(1216 + 32 * (1 - expected_x))
    assert r["ratings"]["y"] == pytest.approx(1184 - 32 * (1 - expected_x))


def test_cli_winner_by_model_id_and_aliases(tmp_path):
    rec = [{"id": "c1", "model_a": "x", "model_b": "y", "winner": "y"}]
    proc = run_cli(tmp_path, rec, stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["schema"] == "continuous/winrate-elo/v1"
    assert out["ratings"]["y"] == pytest.approx(1216.0)


def test_cli_threshold_exit_codes(tmp_path):
    rec = [{"id": "c1", "a": "x", "b": "y", "winner": "a"}]
    assert run_cli(tmp_path, rec, "--min-win-rate", "0.9").returncode == 0
    assert run_cli(tmp_path, rec, "--min-win-rate", "1.1").returncode == 2
    assert run_cli(tmp_path, rec, "--min-games", "2").returncode == 2
    assert run_cli(tmp_path, rec, "--min-games", "1").returncode == 0


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"a": "x", "b": "x", "winner": "a"}]).returncode == 1
    assert run_cli(tmp_path, [{"a": "x", "b": "y", "winner": "z"}]).returncode == 1
    assert run_cli(tmp_path, [{"a": "x", "b": "y", "winner": "c"}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1


def test_all_ties_win_rate_none_and_text_smoke(tmp_path):
    r = we.analyze([("1", "x", "y", "tie")])
    assert by_model(r, "x")["win_rate"] is None
    path = tmp_path / "c.jsonl"
    path.write_text(json.dumps({"a": "x", "b": "y", "winner": "a"}) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "x: elo=1216.0" in proc.stdout
