#!/usr/bin/env python3
"""W1525: JSON footnote carries the computed total the HTML states.

The card HTML prints "= 6,839 total" twice (Boundary + Footnote) but the
JSON twin carried only the two parts, so a re-stamp could fix the parts
and leave the total unchecked. Pin: total_collected == tests + matcher,
and the HTML total string matches the JSON total.
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_json_total_is_sum_of_parts():
    d = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    f = d["footnote"]
    assert f["total_collected"] == f["tests_collected"] + f["matcher_bench_collected"], f
    assert f["total_collected"] == 6839, f


def test_html_total_matches_json():
    html = (ROOT / "site/recruiter-benchmark-card.html").read_text()
    d = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    assert f"= {d['footnote']['total_collected']:,} total" in html
    assert len(re.findall(r"= [\d,]+ total", html)) >= 2


def test_builder_check_passes():
    r = subprocess.run([sys.executable, "scripts/build_recruiter_benchmark_card_json.py", "--check"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, (r.stdout, r.stderr)
