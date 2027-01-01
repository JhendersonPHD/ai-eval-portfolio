import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kappa_ci_cli import (  # noqa: E402
    build_report, confusion_matrix, kappa, main, parse_pairs,
)

PAIRS_2X2 = [("pass", "pass")] * 3 + [("pass", "fail"), ("fail", "pass")] + [("fail", "fail")] * 3
ORDINAL = [(0, 0), (1, 1), (2, 2), (0, 2)]


def test_parse_pairs_aliases_and_shapes():
    assert parse_pairs('{"a": "x", "b": "y"}\n{"rater_a": "x", "rater_b": "y"}\n') == [("x", "y"), ("x", "y")]
    assert parse_pairs([{"pred": 1, "gold": 0}, {"first": 1, "second": 1}]) == [(1, 0), (1, 1)]
    assert parse_pairs({"pairs": [{"a": "x", "b": "x"}, {"a": "y", "b": "x"}]}) == [("x", "x"), ("y", "x")]
    for bad in ('{"a": "x"}\n', '[{"a": "x", "b": "y"}]', '[{"a": true, "b": "y"}, {"a": "x", "b": "y"}]'):
        try:
            parse_pairs(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_unweighted_kappa_hand_checked():
    po, pe, value = kappa(PAIRS_2X2)
    assert (po, pe, value) == (0.75, 0.5, 0.5)
    assert confusion_matrix(PAIRS_2X2, ["fail", "pass"]) == [[3, 1], [1, 3]]
    # Perfect agreement -> 1.0; single category -> pe == 1 -> None.
    assert kappa([("x", "x"), ("y", "y")])[2] == 1.0
    assert kappa([("x", "x"), ("x", "x")])[2] is None


def test_weighted_kappa_hand_checked():
    po, pe, value = kappa(ORDINAL, weighted=True)
    assert po == 0.75 and abs(pe - 0.59375) < 1e-12  # col marginals are (1,1,2)/4
    assert abs(value - 0.3846153846) < 1e-9
    # With two categories quadratic weights reduce to unweighted.
    assert kappa(PAIRS_2X2, weighted=True)[2] == kappa(PAIRS_2X2)[2]


def test_build_report_bootstrap_deterministic():
    report = build_report(PAIRS_2X2, resamples=200, seed=42, level=95)
    assert report["schema"] == "l3-portfolio/kappa-ci/v1" and report["n"] == 8
    assert report["kappa"] == 0.5 and report["categories"] == ["fail", "pass"]
    ci = report["kappa_ci"]
    assert ci["used"] + ci["skipped"] == 200 and ci["lo"] <= ci["hi"]
    assert build_report(PAIRS_2X2, resamples=200, seed=42) == report  # deterministic
    assert build_report([("x", "x"), ("x", "x")], resamples=10)["kappa_ci"] is None


def _write(tmp_path, payload, suffix=".jsonl"):
    src = tmp_path / f"pairs{suffix}"
    src.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, "\n".join(json.dumps({"a": a, "b": b}) for a, b in PAIRS_2X2))
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--resamples", "50", "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["kappa"] == 0.5
    assert main([str(_write(tmp_path, [{"a": "x", "b": "y"}], ".json"))]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
    assert main([str(src), "--resamples", "0"]) == 2
