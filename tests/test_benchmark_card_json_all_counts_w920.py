"""W920: card JSON must agree with EVERY HTML collect-count mention.

The builder used COUNT_RE.search (first match only), so the committed
JSON kept 5,904 while both HTML mentions (Boundary + Footnote) said
5,954 — check_collect_census_live.py flagged 2 census values. The
builder now requires all mentions to be one distinct tuple (W916 law),
and the JSON is regenerated. Distinct from W916 (checker) and W308
(first-match JSON sync).
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_recruiter_benchmark_card_json as builder  # noqa: E402
from check_benchmark_card import COUNT_RE  # noqa: E402

PAGE = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text(encoding="utf-8"))


def test_json_footnote_matches_all_html_mentions():
    mentions = COUNT_RE.findall(PAGE)
    assert len(mentions) >= 2  # Boundary + Footnote
    assert len(set(mentions)) == 1
    assert DATA["footnote"] == {
        "tests_collected": int(mentions[0][0].replace(",", "")),
        "matcher_bench_collected": int(mentions[0][1]),
        "measured_date": mentions[0][2],
    }


def test_builder_rejects_stale_second_mention():
    first = PAGE.index("in tests/ +")
    second = PAGE.index("in tests/ +", first + 1)
    start = PAGE.rindex("(", 0, second)
    mutated = PAGE[:start] + "(9,999 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)" + PAGE[second + len("in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)"):]
    with pytest.raises(ValueError, match="collect-count mentions disagree"):
        builder.extract(mutated)


def test_builder_rejects_stale_second_date():
    first = PAGE.index("in tests/ +")
    second = PAGE.index("in tests/ +", first + 1)
    mutated = PAGE[:second] + PAGE[second:].replace("measured 2026-12-30", "measured 2026-12-29", 1)
    with pytest.raises(ValueError, match="collect-count mentions disagree"):
        builder.extract(mutated)


def test_json_in_sync_and_commands_expect_aligned():
    assert builder.main(["--root", str(ROOT), "--check"]) == 0
    assert len(DATA["commands"]) == len(DATA["expect"]) == 3
    assert DATA["commands"][0] == "python3 run_all_benchmarks.py --summary"
    assert DATA["pinned_subset"]["passed"] == 498
    assert DATA["pinned_subset"]["verified_date"] == DATA["footnote"]["measured_date"]
    assert DATA["air_gap_leaks"] == []
