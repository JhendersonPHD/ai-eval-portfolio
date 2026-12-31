import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_kappa_gate as kappa  # noqa: E402
import pass_at_k_gate as pak  # noqa: E402
import wilson_ci_gate as wilson  # noqa: E402
from judge_kappa_gate import main as kappa_main  # noqa: E402
from pass_at_k_gate import main as pak_main  # noqa: E402
from wilson_ci_gate import main as wilson_main  # noqa: E402

BAD = ("nan", "-nan", "inf", "-inf", "NaN", "Infinity")


def _run(main, argv):
    """True CLI exit code: main() returns it, argparse raises SystemExit."""
    try:
        return main(argv)
    except SystemExit as exc:
        return exc.code if exc.code is not None else 2


def _assert_clean_rc2(capsys, rc):
    cap = capsys.readouterr()
    assert rc == 2
    assert cap.out == ""
    assert "error" in cap.err.lower()
    assert "Traceback" not in cap.err


def test_wilson_nan_inf_knobs_rejected(capsys):
    for knob in ("--z", "--min-lower"):
        for bad in BAD:
            _assert_clean_rc2(capsys, _run(wilson_main, ["--demo", f"{knob}={bad}", "--json"]))


def test_wilson_min_lower_range_enforced(capsys):
    for bad in ("-0.5", "1.5"):
        _assert_clean_rc2(capsys, _run(wilson_main, ["--demo", f"--min-lower={bad}"]))


def test_wilson_beyond_exact_float_total_rejected(tmp_path, capsys):
    p = tmp_path / "agg.json"
    p.write_text(json.dumps({"correct": 10 ** 17, "total": 10 ** 17}))
    _assert_clean_rc2(capsys, _run(wilson_main, ["--input", str(p)]))
    assert wilson.score_wilson({"correct": 2 ** 53, "total": 2 ** 53})["total"] == 2 ** 53


def test_passk_nan_inf_floor_rejected(capsys):
    for bad in BAD:
        _assert_clean_rc2(capsys, _run(pak_main, ["--demo", f"--min-pass-at-k={bad}", "--json"]))


def test_passk_floor_range_and_huge_n_rejected(tmp_path, capsys):
    for bad in ("-0.1", "1.1"):
        _assert_clean_rc2(capsys, _run(pak_main, ["--demo", f"--min-pass-at-k={bad}"]))
    p = tmp_path / "problems.json"
    p.write_text(json.dumps([{"n": 10 ** 6, "c": 1}]))
    _assert_clean_rc2(capsys, _run(pak_main, ["--input", str(p), "--k", "2"]))


def test_kappa_nan_inf_floor_rejected(capsys):
    for bad in BAD:
        _assert_clean_rc2(capsys, _run(kappa_main, ["--demo", f"--min-kappa={bad}", "--json"]))


def test_kappa_floor_range_enforced(capsys):
    for bad in ("-1.5", "1.5"):
        _assert_clean_rc2(capsys, _run(kappa_main, ["--demo", f"--min-kappa={bad}"]))


def test_json_output_is_strict_json(capsys):
    for main, argv in ((wilson_main, ["--demo", "--json"]),
                       (pak_main, ["--demo", "--k", "3", "--json"]),
                       (kappa_main, ["--demo", "--json"])):
        main(argv)
        out = capsys.readouterr().out
        assert "NaN" not in out and "Infinity" not in out
        json.loads(out, parse_constant=lambda tok: (_ for _ in ()).throw(
            AssertionError(f"non-standard JSON constant {tok}")))


def test_demo_values_and_verdicts_unchanged():
    r = wilson.score_wilson(wilson.demo_data())
    assert (r["lower"], r["upper"], r["passes"]) == (0.7149, 0.9166, True)
    r = pak.score_pass_at_k(pak.demo_data(), k=3)
    assert (r["mean_pass_at_k"], r["passes"]) == (0.3542, False)
    r = kappa.score_kappa(kappa.demo_data())
    assert (r["kappa"], r["passes"]) == (0.5238, False)


def test_normal_gate_verdicts_still_rc0_rc1(capsys):
    assert _run(wilson_main, ["--demo", "--min-lower=0.5"]) == 0
    assert _run(wilson_main, ["--demo", "--min-lower=0.9", "--json"]) == 1
    assert _run(pak_main, ["--demo", "--k", "3", "--min-pass-at-k=0.1"]) == 0
    assert _run(kappa_main, ["--demo", "--min-kappa=0.4"]) == 0
    assert _run(kappa_main, ["--demo", "--min-kappa=-0.4"]) == 0
    capsys.readouterr()
