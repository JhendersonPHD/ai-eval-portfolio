#!/usr/bin/env python3
"""Wave 86 pins — tools/schema_repair_table.py.

Root-level convention: importlib unique-spec load, tmp_path fixtures only,
no RNG/clock, hand-computed Fraction anchors (never literals copied from
the tool), sorted-by-name census.

Anchors (hand-computed from the integer census, independent of the tool):
  samples = 168+150+144+132+120+108 = 822
  pooled first pass = (131+96+88+84+92+57)/822 = 548/822
  union-type first rate = 57/108 (the argmin); union-type retry gain
    = (101-57)/108 = 44/108 (the argmax on the RATE law; the count
    leader array-of-objects (52) loses to union-type (44) only because
    union-type's n is smaller — exactly why the gain law is a RATE
    difference, pinned here against the wrong-count-law trap)
  union-type mean retries = 149/108
"""
from __future__ import annotations

import importlib.util
import json
import sys
from fractions import Fraction
from pathlib import Path
from statistics import fmean

import pytest

TOOL = Path(__file__).resolve().parent / "tools" / "schema_repair_table.py"
_spec = importlib.util.spec_from_file_location("w86_schema_repair_table", TOOL)
srt = importlib.util.module_from_spec(_spec)
sys.modules["w86_schema_repair_table"] = srt
_spec.loader.exec_module(srt)

# Independent re-derivation of every anchor from the raw census counts.
RAW = {
    "flat-object": (168, 131, 158, 165, 96),
    "array-of-objects": (150, 96, 141, 148, 121),
    "nested-object": (144, 88, 126, 139, 158),
    "enum-constrained": (132, 84, 118, 127, 133),
    "nullable-fields": (120, 92, 110, 116, 87),
    "union-type": (108, 57, 89, 101, 149),
}
SAMPLES = sum(v[0] for v in RAW.values())                     # 822
FIRST_TOTAL = sum(v[1] for v in RAW.values())                 # 548
POOLED_FIRST = Fraction(FIRST_TOTAL, SAMPLES)                 # 548/822
MACRO_FIRST = fmean(Fraction(v[1], v[0]) for v in RAW.values())
UNION_FIRST = Fraction(57, 108)
UNION_GAIN = Fraction(101 - 57, 108)                          # 44/108
UNION_MEAN_RETRIES = Fraction(149, 108)


@pytest.fixture()
def summary():
    return srt.build_summary()


def test_schema_id(summary):
    assert summary["schema"] == "l3-portfolio/schema-repair-table/v1"


def test_census_law(summary):
    assert summary["census"]["classes"] == 6
    assert summary["census"]["samples"] == SAMPLES == 822
    assert summary["census"]["retry_budget"] == 2


def test_names_and_sort_law(summary):
    names = [r["name"] for r in summary["classes"]]
    assert names == sorted(RAW)  # ascending, all six classes present


def test_rates_derive_from_counts_exactly(summary):
    for r in summary["classes"]:
        n, first, r1, r2, _ = RAW[r["name"]]
        assert (r["n"], r["first_pass"], r["pass_after_retry1"],
                r["pass_after_retry2"]) == (n, first, r1, r2)
        assert r["first_pass_rate"] == float(Fraction(first, n))
        assert r["after_retry1_rate"] == float(Fraction(r1, n))
        assert r["after_retry2_rate"] == float(Fraction(r2, n))
        assert r["retry_gain"] == pytest.approx(float(Fraction(r2 - first, n)))


def test_retry_monotonicity_law(summary):
    for r in summary["classes"]:
        assert r["first_pass_rate"] <= r["after_retry1_rate"] <= r["after_retry2_rate"]


def test_retry_budget_law(summary):
    for r in summary["classes"]:
        assert 0 <= r["mean_retries_to_success"] <= 2
        assert r["total_retries"] <= 2 * r["n"]
        assert r["mean_retries_to_success"] == pytest.approx(
            float(Fraction(r["total_retries"], r["n"])))


def test_pooled_vs_macro_first_pass(summary):
    m = summary["means"]
    assert m["pooled_first_pass"] == pytest.approx(float(POOLED_FIRST))
    assert m["macro_first_pass"] == pytest.approx(float(MACRO_FIRST))
    # the two means are NOT equal on this census (law, not coincidence)
    assert abs(m["pooled_first_pass"] - m["macro_first_pass"]) > 1e-3
    assert m["pooled_after_retry2"] == pytest.approx(
        float(sum(Fraction(v[3], SAMPLES) for v in RAW.values())))


def test_callout_anchors(summary):
    # worst first-pass: union-type 57/108 < flat-object 131/168 etc.
    assert summary["worst_first_pass_class"] == "union-type"
    worst = min(summary["classes"], key=lambda r: r["first_pass_rate"])
    assert worst["name"] == "union-type"
    assert worst["first_pass_rate"] == pytest.approx(float(UNION_FIRST))
    # largest retry gain on the RATE law: union-type 44/108 = 0.4074 beats
    # nested-object 51/144 = 0.3542 and array-of-objects 52/150 = 0.3467
    assert summary["largest_retry_gain_class"] == "union-type"
    gains = {r["name"]: r["retry_gain"] for r in summary["classes"]}
    assert max(gains, key=gains.get) == "union-type"
    assert gains["union-type"] == pytest.approx(float(UNION_GAIN))
    assert gains["union-type"] > gains["array-of-objects"]


def test_macro_mean_retries_anchor(summary):
    m = summary["means"]
    assert m["pooled_mean_retries"] == pytest.approx(
        float(sum(Fraction(v[4], SAMPLES) for v in RAW.values())))
    assert m["macro_mean_retries"] == pytest.approx(
        float(fmean(Fraction(v[4], v[0]) for v in RAW.values())))
    # the union-type row specifically: 149/108 ~ 1.3796
    row = next(r for r in summary["classes"] if r["name"] == "union-type")
    assert row["mean_retries_to_success"] == pytest.approx(float(UNION_MEAN_RETRIES))


def test_markdown_laws(summary):
    md = srt.render_markdown(summary)
    for name in RAW:
        assert f"| {name} |" in md
    assert "| schema | n | first pass | +1 retry | +2 retries | retry gain (pp) | mean retries |" in md
    # hand-computed cell for union-type: 57/108 (52.8%) and gain +40.7
    assert "| union-type | 108 | 57/108 (52.8%) | 89/108 (82.4%) | 101/108 (93.5%) | +40.7 | 1.380 |" in md
    assert summary["worst_first_pass_class"] in md
    assert summary["largest_retry_gain_class"] in md
    assert md.count("\n1. ") == 1 and md.count("\n7. ") == 1  # 7 laws listed
    assert "https://github.com/ndcorder/outputguard" in md


def test_html_self_contained_dark(summary):
    h = srt.render_html(summary)
    assert "<script" not in h and "<link" not in h and 'href="http' not in h
    assert "<style>" in h and "color-scheme: dark" in h
    assert srt.BG in h and srt.PANEL in h and srt.GRID in h and srt.GOOD in h


def test_html_a11y_and_numbers(summary):
    h = srt.render_html(summary)
    assert "<caption>" in h and "aria" in h
    assert h.count('<th scope="col">') == 7
    assert h.count('<th scope="row">') == 6
    assert h.count('aria-hidden="true"') == 18  # 3 bars x 6 rows
    # values printed as numbers, never colour-only (union-type row anchor)
    assert '<th scope="row">union-type</th>' in h
    assert "57/108" in h and "(52.8%)" in h and "1.380" in h


def test_html_escape_law(summary):
    h = srt.render_html(summary)
    assert "<&>" not in h  # no raw escapes needed on this census
    assert "&lt;script&gt;" not in h
    # escaped-name probe through the real renderer
    patched = json.loads(json.dumps(summary))
    patched["classes"][0]["name"] = "<b>&amp;</b>"
    out = srt.render_html(patched)
    assert "&lt;b&gt;&amp;amp;&lt;/b&gt;" in out


def test_determinism_law():
    a = json.dumps(srt.build_summary(), indent=2, sort_keys=True)
    b = json.dumps(srt.build_summary(), indent=2, sort_keys=True)
    assert a == b


def test_fail_closed_count_violations(monkeypatch):
    monkeypatch.setattr(srt, "SYNTHETIC_CLASSES",
                        [("bad-class", 10, 11, 5, 3, 2)])
    with pytest.raises(ValueError, match="bad-class"):
        srt.class_records()
    monkeypatch.setattr(srt, "SYNTHETIC_CLASSES",
                        [("neg-retries", 10, 4, 6, 8, -1)])
    with pytest.raises(ValueError, match="total_retries"):
        srt.class_records()
    monkeypatch.setattr(srt, "SYNTHETIC_CLASSES",
                        [("budget-break", 10, 4, 6, 8, 21)])
    with pytest.raises(ValueError, match="budget"):
        srt.class_records()
    monkeypatch.setattr(srt, "SYNTHETIC_CLASSES",
                        [("non-monotone", 10, 8, 6, 9, 4)])
    with pytest.raises(ValueError, match="monotonicity"):
        srt.class_records()


def test_write_artifacts_roundtrip(tmp_path):
    paths = srt.write_artifacts(tmp_path)
    assert set(paths) == {"json", "md", "html"}
    for p in paths.values():
        assert p.exists() and p.stat().st_size > 0
    envelope = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert envelope == srt.build_summary()
    assert envelope["classes"] == sorted(
        envelope["classes"], key=lambda r: r["name"])


def test_main_rc0_and_census_line(tmp_path, capsys):
    rc = srt.main(["--out-dir", str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert out.startswith("SCHEMA-REPAIR:")
    assert "classes=6" in out and "samples=822" in out
    assert "pooled first 66.7%" in out and "after+2 96.8%" in out
    assert "worst=union-type" in out and "largest_gain=union-type" in out
    assert (tmp_path / "schema_repair_table.html").exists()


def test_main_json_flag(tmp_path, capsys):
    rc = srt.main(["--out-dir", str(tmp_path), "--json"])
    assert rc == 0
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["schema"] == "l3-portfolio/schema-repair-table/v1"
    assert len(envelope["classes"]) == 6
