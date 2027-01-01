import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from spearman_rank_cli import build_report, exact_p_value, main, midranks, parse_pairs, spearman_rho  # noqa: E402


def test_midranks_ties():
    assert midranks([1, 2, 2, 3]) == [1.0, 2.5, 2.5, 4.0]
    assert midranks([3, 1, 2]) == [3.0, 1.0, 2.0]


def test_rho_perfect_and_tied():
    assert spearman_rho([(1, 1), (2, 2), (3, 3)]) == 1.0
    assert spearman_rho([(1, 3), (2, 2), (3, 1)]) == -1.0
    # Tied y: midranks (1, 2.5, 2.5, 4) vs x ranks (1,2,3,4) -> rho = 0.948683...
    assert abs(spearman_rho([(1, 1), (2, 2), (3, 2), (4, 3)]) - 0.9486832980505138) < 1e-12
    assert spearman_rho([(1, 1), (1, 2), (1, 3)]) is None  # constant x


def test_exact_p_value_small_n():
    # Perfect monotone n=3: only 2 of 6 permutations reach |rho| = 1.
    assert abs(exact_p_value([(1, 1), (2, 2), (3, 3)]) - 2 / 6) < 1e-12
    # n > max_exact_n -> None, rho still computed.
    pairs = [(i, i) for i in range(9)]
    assert exact_p_value(pairs) is None and spearman_rho(pairs) == 1.0


def test_parse_pairs_aliases():
    assert parse_pairs('{"judge_score": 1, "human_score": 2}\n{"x": 3, "y": 4}\n') == [(1.0, 2.0), (3.0, 4.0)]
    try:
        parse_pairs('[{"x": 1}]')
    except ValueError:
        pass
    else:
        raise AssertionError("need y")


def _write(tmp_path, payload, suffix=".jsonl"):
    src = tmp_path / f"pairs{suffix}"
    src.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, [{"x": i, "y": i} for i in range(1, 5)])
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["rho"] == 1.0 and report["p_value"] == 2 / 24  # 2 of 24 perms
    assert main([str(src), "--max-exact-n", "1"]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
