import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from slice_error_table import build_report, main, parse_records, render_markdown, wilson_interval  # noqa: E402

RECORDS = ([(1, 0, "easy")] + [(0, 0, "easy")] * 9 + [(1, 1, "easy")] * 10 +
           [(1, 0, "hard")] * 4 + [(0, 0, "hard")] * 6 + [(0, 1, "hard")] * 3 +
           [(1, 1, "hard")] * 7 + [(1, 0, "unspecified"), (0, 1, "unspecified")])


def test_wilson_interval_bounds():
    lo, hi = wilson_interval(1, 10, 95)
    assert 0.0 <= lo < 0.1 < hi <= 1.0
    assert wilson_interval(0, 0) == (None, None)
    assert abs(wilson_interval(10, 10, 95)[1] - 1.0) < 1e-12


def test_per_slice_rates_and_ranking():
    report = build_report(RECORDS)
    assert [r["slice"] for r in report["slices"]] == ["unspecified", "hard", "easy"]  # error rates 1.0, 0.35, 0.05
    hard = report["slices"][1]
    assert hard["fp_rate_ci"][0] < 0.4 < hard["fp_rate_ci"][1]
    easy = report["slices"][-1]
    assert easy["fp_rate"] == 0.1 and easy["fn_rate"] == 0.0
    assert report["overall"]["n"] == 42 and report["overall"]["error_rate"] == 10 / 42  # 6 FP + 4 FN
    # Ranking by fp_rate puts unspecified (1/1) first.
    assert build_report(RECORDS, rank_by="fp_rate")["slices"][0]["slice"] == "unspecified"


def test_parse_aliases_and_validation():
    assert parse_records('[{"pred": 1, "true": 0, "group": "x"}]') == [(1, 0, "x")]
    assert parse_records('[{"predicted": 0, "label": 1}]') == [(0, 1, "unspecified")]
    for bad in ('[{"predicted": 2, "label": 0}]', '[{"predicted": 1, "label": 0, "slice": ""}]', ""):
        try:
            parse_records(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")


def test_main_out_markdown_and_exit_codes(tmp_path):
    here = Path(__file__).parent
    dest, md = tmp_path / "nested" / "report.json", tmp_path / "table.md"
    assert main([str(here / "slice_error_table_example.jsonl"), "--out", str(dest),
                 "--markdown", str(md)]) == 0
    report = json.loads(dest.read_text())
    assert report["slices"][0]["slice"] == "unspecified" and report["n"] == 42
    assert "| unspecified |" in md.read_text() and "FP rate" in md.read_text()
    assert main([str(tmp_path / "missing.jsonl")]) == 2
    assert main([str(here / "slice_error_table_example.jsonl"), "--rank-by", "fn_rate"]) == 0
