import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from win_rate_elo_cli import build_report, fit_log_strengths, main, parse_pairs  # noqa: E402

PAIRS = ([("a", "b")] * 7 + [("b", "a")] * 3 + [("b", "c")] * 6 +
         [("c", "b")] * 4 + [("a", "c")] * 9 + [("c", "a")] * 1)


def test_fit_ordering_and_centering():
    strengths = fit_log_strengths(PAIRS)
    assert strengths["a"] > strengths["b"] > strengths["c"]
    assert abs(sum(strengths.values())) < 1e-9
    # a beats b 7:3 -> log-odds near ln(7/3) if only that pair mattered.
    assert 0.5 < strengths["a"] - strengths["b"] < 1.5


def test_disconnected_and_validation():
    assert fit_log_strengths([("a", "b"), ("c", "d")]) is None
    assert parse_pairs('[{"win": "a", "lose": "b"}]') == [("a", "b")]
    for bad in ('[{"winner": "a", "loser": "a"}]', '[{"winner": "a"}]', ""):
        try:
            parse_pairs(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")


def test_report_elo_and_bootstrap_ci():
    report = build_report(PAIRS, resamples=50, seed=42)
    assert report["schema"] == "l3-portfolio/win-rate-elo/v1"
    assert [r["item"] for r in report["ratings"]] == ["a", "b", "c"]
    top = report["ratings"][0]
    assert top["elo"] > 1500 and top["wins"] == 16 and top["losses"] == 4
    # a beats c 9:1, so the Elo gap should be near 400*log10(9) ~= 381, not > 400.
    assert 250 < report["ratings"][0]["elo"] - report["ratings"][2]["elo"] < 450
    assert report["resamples_used"] >= 40


def test_main_out_and_exit_codes(tmp_path):
    here = Path(__file__).parent
    dest = tmp_path / "nested" / "report.json"
    assert main([str(here / "win_rate_elo_example.jsonl"), "--resamples", "20",
                 "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["n_comparisons"] == 30 and report["ratings"][0]["item"] == "model-a"
    assert main([str(tmp_path / "missing.jsonl")]) == 2
