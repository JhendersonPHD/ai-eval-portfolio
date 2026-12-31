"""FT5 W363 — pins for tools/check_metric_consistency.py.

Cross-checks synthetic summary stats vs body prose figures in Markdown
case studies. 17 pins, inline + tmp_path fixtures only (NO dogfood
case-study paths).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOLS = REPO / "tools"
FIXTURE = TOOLS / "check_metric_consistency_example.md"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MC = _load("check_metric_consistency_w363", "check_metric_consistency.py")


def _line_of(text, needle):
    for i, ln in enumerate(text.splitlines(), 1):
        if needle in ln:
            return i
    raise AssertionError("needle not found: %r" % needle)


# --- fixtures (inline, synthetic) --------------------------------------------

CLEAN = """# Study

## Executive Summary

Rerank reached `84.17%` vs `43.83%`.

## Results

Rerank reached `84.17%` vs `43.83%`.
"""

NO_SUMMARY = "# Study\n\n## Results\n\nReached `84.17%`.\n"

MISSING = """## Summary

Claims `91.5%` easy-regime accuracy.

## Body

Reports `84.17%` rerank accuracy.
"""

DUP = """## Summary

Claims `91.5%` here and `91.5%` again.

## Body

No figures at all.
"""

UNIT = """## Summary

Headroom capture `72.0 pp`.

## Body

Headroom capture `72.0%`.
"""

PCTWORD = """## Summary

Gain `72.0%`.

## Body

The gain is `72.0 percent` overall.
"""

PLAIN = """## Summary

`600` synthetic problems.

## Body

Wall-clock `600 ms` median.
"""

FENCED = """## Summary

Reached `84.17%`.

```text
84.17 43.83
```

## Body

No matching figures here.
"""

NOSTATS = """## Executive Summary

No figures anywhere in this summary.

## Body

The figure is `3.0%`.
"""

TWO_SUMMARIES = """# Study

## Executive Summary

Alpha `12.5%`.

## Methods Summary

Beta `7.5%`.

## Results

Alpha `12.5%` confirmed.
"""

BOUNDARY = """# Study

### Results Summary

Alpha `12.5%`.

## Body

Alpha `12.5%` confirmed below the summary.
"""


# P1 ---------------------------------------------------------------------------
def test_p1_clean_doc_rc0_and_census():
    r = MC.check(CLEAN)
    assert r["rc"] == 0
    assert r["by_law"] == {}
    assert r["by_code"] == {}
    assert r["census"] == {"summary_sections": 1, "summary_stats": 2,
                           "stats_matched": 2, "stats_missing": 0,
                           "unit_mismatches": 0, "body_numbers": 2}


# P2 ---------------------------------------------------------------------------
def test_p2_s1_summary_section_missing():
    r = MC.check(NO_SUMMARY)
    assert r["by_law"] == {"summary_section_missing": 1}
    assert r["rc"] == 1
    f = r["findings"][0]
    assert f["line"] == 0
    assert f["stat"] == ""


# P3 ---------------------------------------------------------------------------
def test_p3_s1_detail_names_summary():
    r = MC.check(NO_SUMMARY)
    assert "summary" in r["findings"][0]["detail"]


# P4 ---------------------------------------------------------------------------
def test_p4_s2_stat_not_in_body():
    r = MC.check(MISSING)
    assert r["by_law"] == {"stat_not_in_body": 1}
    f = r["findings"][0]
    assert f["stat"] == "91.5%"
    assert f["line"] == _line_of(MISSING, "91.5%")
    assert r["census"]["stats_missing"] == 1


# P5 ---------------------------------------------------------------------------
def test_p5_s2_dedup_same_stat_twice():
    r = MC.check(DUP)
    assert len(r["findings"]) == 1
    assert r["census"]["summary_stats"] == 1


# P6 ---------------------------------------------------------------------------
def test_p6_u1_unit_mismatch():
    r = MC.check(UNIT)
    assert r["by_law"] == {"unit_mismatch": 1}
    f = r["findings"][0]
    assert f["stat"] == "72.0 pp"
    assert "pp" in f["detail"]
    assert r["census"]["unit_mismatches"] == 1
    assert r["rc"] == 1


# P7 ---------------------------------------------------------------------------
def test_p7_percent_word_normalizes_to_pct():
    r = MC.check(PCTWORD)
    assert r["rc"] == 0
    assert r["census"]["stats_matched"] == 1


# P8 ---------------------------------------------------------------------------
def test_p8_unitless_stat_matches_any_body_unit():
    r = MC.check(PLAIN)
    assert r["rc"] == 0
    assert r["census"]["stats_matched"] == 1


# P9 ---------------------------------------------------------------------------
def test_p9_fenced_code_is_not_prose():
    r = MC.check(FENCED)
    assert r["by_law"] == {"stat_not_in_body": 1}
    assert r["census"]["body_numbers"] == 0


# P10 --------------------------------------------------------------------------
def test_p10_a1_summary_without_numbers_advisory_rc_neutral():
    r = MC.check(NOSTATS)
    assert r["rc"] == 0
    assert r["by_code"] == {"summary_without_numbers": 1}
    a = r["advisories"][0]
    assert a["line"] == 1
    assert r["census"]["summary_stats"] == 0


# P11 --------------------------------------------------------------------------
def test_p11_a1_not_fired_when_stats_present():
    r = MC.check(CLEAN)
    assert r["advisories"] == []
    assert r["by_code"] == {}


# P12 --------------------------------------------------------------------------
def test_p12_multiple_summary_sections_all_scanned():
    r = MC.check(TWO_SUMMARIES)
    assert r["census"]["summary_sections"] == 2
    assert r["by_law"] == {"stat_not_in_body": 1}
    assert r["findings"][0]["stat"] == "7.5%"
    assert r["census"]["stats_matched"] == 1


# P13 --------------------------------------------------------------------------
def test_p13_summary_span_ends_at_next_le_heading():
    r = MC.check(BOUNDARY)
    assert r["rc"] == 0
    assert r["census"]["summary_sections"] == 1
    assert r["census"]["stats_matched"] == 1


# P14 --------------------------------------------------------------------------
def test_p14_fixture_end_to_end():
    txt = FIXTURE.read_text(encoding="utf-8")
    r = MC.check(txt)
    assert r["rc"] == 1
    assert r["by_law"] == {"stat_not_in_body": 1, "unit_mismatch": 1}
    assert r["census"] == {"summary_sections": 1, "summary_stats": 10,
                           "stats_matched": 8, "stats_missing": 1,
                           "unit_mismatches": 1, "body_numbers": 10}
    pairs = {(f["law"], f["stat"]) for f in r["findings"]}
    assert pairs == {("stat_not_in_body", "91.5%"),
                     ("unit_mismatch", "72.0 pp")}
    for f in r["findings"]:
        assert f["line"] == _line_of(txt, f["stat"])


# P15 --------------------------------------------------------------------------
def test_p15_main_rc2_missing_file(tmp_path, capsys):
    rc = MC.main([str(tmp_path / "nope.md")])
    assert rc == 2
    assert "check_metric_consistency" in capsys.readouterr().err


# P16 --------------------------------------------------------------------------
def test_p16_json_flag_shape(tmp_path, capsys):
    rc = MC.main([str(FIXTURE), "--json", "--quiet"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert set(payload) == {"schema", "census", "findings",
                            "advisories", "by_law", "by_code", "rc"}
    assert payload["schema"] == "l3-portfolio/metric-consistency/v1"


# P17 --------------------------------------------------------------------------
def test_p17_render_md_verdict_and_census():
    r = MC.check(FIXTURE.read_text(encoding="utf-8"))
    md = MC.render_md(r, "check_metric_consistency_example.md")
    assert "Verdict: 2 finding(s), 0 advisory(ies) - rc 1" in md
    assert "Census: summary_sections=1" in md
    assert "summary_stats=10" in md