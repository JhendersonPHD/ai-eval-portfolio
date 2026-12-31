import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mcnemar_gate as mg  # noqa: E402


def _run(argv, capsys):
    try:
        rc = mg.main(argv)
    except SystemExit as exc:
        rc = exc.code if exc.code is not None else 2
    return rc, capsys.readouterr()


def test_no_discordant_and_tie():
    assert mg.compute_mcnemar(0, 0) == (0.0, 1.0)
    chi2, p = mg.compute_mcnemar(5, 5)
    assert chi2 == 1 / 10 and abs(p - math.erfc(math.sqrt(0.05))) < 1e-12


def test_demo_is_significant():
    result = mg.score_mcnemar(mg.demo_data())
    assert result == {"b": 12, "c": 3, "discordant": 15, "chi2": 4.2667,
                      "p": 0.0389, "alpha": 0.05, "significant": True}
    # symmetric: swapping b/c keeps chi2 and p
    assert mg.score_mcnemar({"b": 3, "c": 12})["chi2"] == 4.2667


def test_alpha_boundary_and_list_input():
    assert mg.score_mcnemar([12, 3], alpha=0.04)["significant"] is True
    assert mg.score_mcnemar([12, 3], alpha=0.03)["significant"] is False
    assert mg.score_mcnemar({"b": 5, "c": 5})["significant"] is False


def test_bad_inputs_raise():
    for bad in ({"b": -1, "c": 3}, {"b": 1.5, "c": 3}, {"b": True, "c": 3},
                {"b": 3}, {"c": 3}, [1, 2, 3], [1], "nope", {"b": 1, "c": "2"}):
        try:
            mg.score_mcnemar(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    for bad_alpha in (0.0, 1.0, -0.1, 1.5, float("nan")):
        try:
            mg.score_mcnemar(mg.demo_data(), alpha=bad_alpha)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for alpha {bad_alpha}")


def test_cli_demo_json_and_exit_codes(capsys):
    rc, cap = _run(["--demo", "--json"], capsys)
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["chi2"] == 4.2667 and payload["p"] == 0.0389
    assert set(payload) == {"b", "c", "discordant", "chi2", "p", "alpha", "significant"}
    rc, _ = _run(["--demo", "--alpha=0.01"], capsys)
    assert rc == 1
    rc, cap = _run(["--demo", "--alpha=nan"], capsys)
    assert rc == 2 and cap.out == "" and "error" in cap.err.lower() and "Traceback" not in cap.err
    rc, _ = _run(["--demo", "--input", "x.json"], capsys)
    assert rc == 2


def test_cli_input_file_with_extra_keys_ignored(tmp_path, capsys):
    p = tmp_path / "counts.json"
    p.write_text(json.dumps({"b": 12, "c": 3, "model_a": "secret-name"}))
    rc, cap = _run(["--input", str(p), "--json"], capsys)
    assert rc == 0
    assert "secret-name" not in cap.out
    assert json.loads(cap.out)["discordant"] == 15
