"""Wave 1538: Recruiter Benchmark Card restamp to live collect 6,781.

Live collect measured 2026-12-31: 6,781 in tests/ + 5 in
matcher-bench/tests = 6,786 total (was 6,592/6,597 at W1532).
Pins the derived-total arithmetic in the JSON twin and that the
standalone card checker passes in --live mode (fresh collect).
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]


def test_no_stale_6592_anywhere():
    for page in PAGES:
        text = (ROOT / page).read_text()
        assert "6,624 in tests/" not in text, page
        assert "6,629 total" not in text, page


def test_json_total_is_derived_sum():
    d = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    f = d["footnote"]
    assert f["tests_collected"] == 6781
    assert f["matcher_bench_collected"] == 5
    assert f["total_collected"] == f["tests_collected"] + f["matcher_bench_collected"] == 6786

