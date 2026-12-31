import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mcnemar_gate as mg  # noqa: E402


def _run(argv, capsys):
    try:
        rc = mg.main(argv)
    except SystemExit as exc:
        rc = exc.code if exc.code is not None else 2
    return rc, capsys.readouterr()


def test_exact_p_values():
    assert mg.compute_exact_mcnemar(12, 3) == 2 * 576 / 32768  # 0.03515625
    assert mg.compute_exact_mcnemar(0, 0) == 1.0
    assert mg.compute_exact_mcnemar(5, 5) == 1.0  # 2*638/1024 capped
    assert mg.compute_exact_mcnemar(10, 0) == 2 / 1024
    assert mg.compute_exact_mcnemar(3, 12) == mg.compute_exact_mcnemar(12, 3)


def test_exact_score_keeps_chi2_and_adds_method():
    r = mg.score_mcnemar({"b": 12, "c": 3}, exact=True)
    assert r == {"b": 12, "c": 3, "discordant": 15, "chi2": 4.2667,
                 "p": 0.0352, "alpha": 0.05, "significant": True, "method": "exact"}
    # default mode unchanged: no method key, chi-square p
    assert mg.score_mcnemar({"b": 12, "c": 3})["p"] == 0.0389
    assert "method" not in mg.score_mcnemar({"b": 12, "c": 3})


def test_exact_alpha_boundary():
    assert mg.score_mcnemar([12, 3], alpha=0.04, exact=True)["significant"] is True
    assert mg.score_mcnemar([12, 3], alpha=0.03, exact=True)["significant"] is False


def test_cli_exact_json_and_text(capsys):
    rc, cap = _run(["--demo", "--exact", "--json"], capsys)
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["p"] == 0.0352 and payload["method"] == "exact"
    assert set(payload) == {"b", "c", "discordant", "chi2", "p", "alpha",
                            "significant", "method"}
    rc, cap = _run(["--demo", "--exact"], capsys)
    assert rc == 0 and "method=exact" in cap.out and "p=0.0352" in cap.out
    rc, cap = _run(["--demo"], capsys)
    assert rc == 0 and "method=exact" not in cap.out
