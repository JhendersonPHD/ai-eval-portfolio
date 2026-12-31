"""W328 — chapter cue overlap & duration auditor: 19 pins.

Laws under test (scripts/check_chapter_cue_audit.py):
  P1 gap / P2 overlap (union-coverage law) / P3 nonpositive duration /
  P4 file-order monotonicity / P5 coverage invariant + determinism,
  fail-closed parse extras, MD+JSON surfaces, rc law, dogfood parity
  with W322's clean intro chapters.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CLI_PATH = HERE / "scripts" / "check_chapter_cue_audit.py"
GOOD = HERE / "fixtures" / "chapter_audit" / "good" / "good.vtt"
BAD = HERE / "fixtures" / "chapter_audit" / "bad" / "bad.vtt"
INTRO = HERE / "fixtures" / "intro-chapters.vtt"

_spec = importlib.util.spec_from_file_location("check_chapter_cue_audit_w328", CLI_PATH)
cca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cca)


def _payload(text: str):
    return cca.build_payload("mem.vtt", text)


def _find(payload, kind, cue=None):
    return [f for f in payload["findings"]
            if f["kind"] == kind and (cue is None or f["cue"] == cue)]


# ---- surface ----

def test_1_cli_exists_shebang_schema():
    assert CLI_PATH.is_file()
    head = CLI_PATH.read_text(encoding="utf-8").splitlines()[0]
    assert head.startswith("#!")
    assert cca.SCHEMA == "l3-portfolio/chapter-cue-audit/v1"


def test_2_timestamp_variants():
    cues, findings = cca.parse_vtt(
        "WEBVTT\n\n00:01.500 --> 00:03.000\na\n\n"
        "00:04.200 --> 00:06.000\nb\n\n"
        "01:02:03.004 --> 01:02:05.000\n<em>em</em>phasis\n\n"
        "00:07,250 --> 00:08.000\nd\n")
    assert findings == []
    assert cues[0]["start_s"] == pytest.approx(1.5)
    assert cues[1]["start_s"] == pytest.approx(4.2)
    assert cues[2]["start_s"] == pytest.approx(3723.004)
    assert cues[3]["start_s"] == pytest.approx(7.25)  # SRT comma lenient
    assert cues[2]["title"] == "emphasis"  # tags stripped


# ---- P1 gap ----

def test_3_gap_seconds_exact():
    p = _payload(BAD.read_text(encoding="utf-8"))
    gaps = _find(p, "chapter_gap")
    assert [g["seconds"] for g in gaps] == [3.5, 5.0]
    assert [g["cue"] for g in gaps] == [1, 5]


# ---- P2 overlap + union-coverage law ----

def test_4_overlap_multiset_and_union_law():
    p = _payload(BAD.read_text(encoding="utf-8"))
    ovs = _find(p, "cue_overlap")
    assert [(o["cue"], o["seconds"]) for o in ovs] == [(2, 2.0), (3, 9.0), (4, 5.0)]
    s = p["summary"]
    # union counts overlaps once -> covered < sum-of-durations
    assert s["covered_s"] == pytest.approx(56.5)
    assert s["sum_durations_s"] == pytest.approx(62.0)
    assert s["covered_s"] < s["sum_durations_s"]
    assert s["overlap_total_s"] == pytest.approx(16.0)


# ---- P3 durations ----

def test_5_negative_duration_signed_deficit():
    p = _payload(BAD.read_text(encoding="utf-8"))
    neg = _find(p, "nonpositive_duration")
    assert [(n["cue"], n["seconds"]) for n in neg] == [(3, -1.5)]


def test_6_zero_length_cue_is_finding():
    p = _payload("WEBVTT\n\n00:00.000 --> 00:05.000\nok\n\n"
                 "00:06.000 --> 00:06.000\nzero\n")
    neg = _find(p, "nonpositive_duration")
    assert len(neg) == 1 and neg[0]["seconds"] == 0.0


def test_7_good_duration_stats():
    s = _payload(GOOD.read_text(encoding="utf-8"))["summary"]
    assert s["cue_count"] == 5
    assert s["duration_min_s"] == pytest.approx(12.7)
    assert s["duration_max_s"] == pytest.approx(22.0)
    assert s["duration_mean_s"] == pytest.approx(18.04)


# ---- P4 monotonicity (file order) ----

def test_8_non_monotonic_drifts():
    p = _payload(BAD.read_text(encoding="utf-8"))
    starts = _find(p, "non_monotonic_cue")
    ends = _find(p, "non_monotonic_end")
    assert [(n["cue"], n["seconds"]) for n in starts] == [(4, 6.0)]
    assert [(n["cue"], n["seconds"]) for n in ends] == [(3, 0.5)]


# ---- P5 coverage invariant + determinism ----

@pytest.mark.parametrize("fixture", [GOOD, BAD])
def test_9_coverage_invariant(fixture):
    s = _payload(fixture.read_text(encoding="utf-8"))["summary"]
    assert s["covered_s"] + s["total_gap_s"] == pytest.approx(s["span_s"], abs=1e-6)
    if s["cue_count"]:
        assert 0.0 <= s["coverage_pct"] <= 100.0


def test_10_determinism():
    text = BAD.read_text(encoding="utf-8")
    a = cca.build_payload("bad.vtt", text)
    b = cca.build_payload("bad.vtt", text)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert cca.render_md(a) == cca.render_md(b)
    # findings sorted by (kind, cue, seconds)
    keys = [(f["kind"], f["cue"], f.get("seconds", 0.0)) for f in a["findings"]]
    assert keys == sorted(keys)


# ---- fail-closed ----

def test_11_missing_header():
    p = _payload("00:00.000 --> 00:01.000\norphan\n")
    assert not p["clean"]
    assert _find(p, "missing_header")


def test_12_no_cues_and_malformed():
    p = _payload("WEBVTT\n")
    assert _find(p, "no_cues")
    bad = _payload(BAD.read_text(encoding="utf-8"))
    mal = _find(bad, "malformed_cue")
    assert [(m["cue"], m["kind"]) for m in mal] == [(6, "malformed_cue")]


def test_13_unreadable_source_rc2(tmp_path, capsys):
    rc = cca.main([str(tmp_path / "nope.vtt")])
    assert rc == 2
    assert "Chapter cue audit" in capsys.readouterr().out


# ---- good fixture + rc law ----

def test_14_good_clean_full_coverage():
    rc_json = tmp = None
    p = _payload(GOOD.read_text(encoding="utf-8"))
    assert p["clean"] is True
    assert p["findings"] == []
    s = p["summary"]
    assert s["total_gap_s"] == 0.0
    assert s["coverage_pct"] == pytest.approx(100.0)
    assert s["covered_s"] == pytest.approx(s["sum_durations_s"])
    assert s["covered_s"] == pytest.approx(90.2)  # spec chain 6.5s-96.7s


# ---- MD surface ----

def test_15_md_surface():
    good_md = cca.render_md(_payload(GOOD.read_text(encoding="utf-8")))
    assert "# Chapter cue audit" in good_md
    assert "| # | start (s) | end (s) | duration (s) | title |" in good_md
    assert "CLEAN" in good_md
    assert "(none — timeline chains clean)" in good_md
    bad_md = cca.render_md(_payload(BAD.read_text(encoding="utf-8")))
    assert "9 findings" in bad_md
    assert "**chapter_gap** @ cue 1 3.500s" in bad_md
    assert "**nonpositive_duration** @ cue 3 -1.500s" in bad_md


# ---- payload contract + CLI flags ----

def test_16_payload_keys():
    p = _payload(GOOD.read_text(encoding="utf-8"))
    assert set(p) == {"schema", "source", "clean", "findings", "summary", "cues"}
    assert set(p["summary"]) == {
        "cue_count", "span_s", "covered_s", "coverage_pct", "total_gap_s",
        "duration_min_s", "duration_max_s", "duration_mean_s",
        "overlap_total_s", "sum_durations_s"}
    assert set(p["cues"][0]) == {"index", "start_s", "end_s", "duration_s", "title"}


def test_17_cli_writes_md_and_json(tmp_path):
    md = tmp_path / "audit.md"
    js = tmp_path / "audit.json"
    rc = cca.main([str(BAD), "--md", str(md), "--json", str(js)])
    assert rc == 2
    assert "Chapter cue audit" in md.read_text(encoding="utf-8")
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == cca.SCHEMA
    assert len(payload["findings"]) == 9
    rc0 = cca.main([str(GOOD), "--md", str(tmp_path / "g.md")])
    assert rc0 == 0


# ---- dogfood parity with W322 ----

def test_18_dogfood_intro_clean():
    p = _payload(INTRO.read_text(encoding="utf-8"))
    assert p["clean"] is True
    assert p["summary"]["cue_count"] == 5
    assert p["summary"]["coverage_pct"] == pytest.approx(100.0)


def test_19_reports_exist():
    md = HERE / "reports" / "chapter-cue-audit.md"
    js = HERE / "reports" / "chapter-cue-audit.json"
    assert md.is_file() and js.is_file()
    payload = json.loads(js.read_text(encoding="utf-8"))
    # W330: this surface is legitimately EITHER a single-file payload OR
    # the portfolio sweep payload — pin the DUAL-MODE law, not one
    # generation of it (the sweep overwrote the hand-assembled 4-source
    # report by design).
    if payload["schema"] == cca.SWEEP_SCHEMA:
        assert payload["mode"] == "sweep"
        sources = [f["source"] for f in payload["files"]]
    else:
        assert payload["schema"] == cca.SCHEMA
        sources = [s["source"] for s in payload["sources"]]
    assert len(sources) >= 4
    assert any("intro-chapters.vtt" in s for s in sources)
    assert "chapter cue audit" in md.read_text(encoding="utf-8").lower()
