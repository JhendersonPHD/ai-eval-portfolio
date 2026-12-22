"""W322 — WebVTT chapter-cue validator: 5 laws (L1 dogfood, L2 parse,
L3 findings on mutants, L4 payload contract, L5 spec parity)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CLI_PATH = HERE / "scripts" / "check_vtt_chapters.py"
FIXTURE = HERE / "fixtures" / "intro-chapters.vtt"

_spec = importlib.util.spec_from_file_location("check_vtt_chapters_w322", CLI_PATH)
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)

# PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md visual chapter plan
# (intro video 6.5s - 96.7s, five chapters).
SPEC_PLAN = [(6.5, 22.0), (22.0, 42.0), (42.0, 64.0), (64.0, 84.0), (84.0, 96.7)]


def _payload(tmp_path, text, *extra):
    src = tmp_path / "chapters.vtt"
    src.write_text(text, encoding="utf-8")
    out = tmp_path / "out.json"
    rc = cv.main([str(src), "--out", str(out), *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


# ---- L1: dogfood — the spec-derived intro chapters validate clean ----

def test_l1_dogfood_clean(tmp_path):
    rc, payload = _payload(tmp_path, FIXTURE.read_text(encoding="utf-8"))
    assert rc == 0
    assert payload["clean"] is True
    assert payload["violations"] == []
    assert payload["cue_count"] == 5
    assert payload["cues"][0]["start_s"] == pytest.approx(6.5)
    assert payload["cues"][-1]["end_s"] == pytest.approx(96.7)
    assert all(c["title"] for c in payload["cues"])


def test_l1_out_file_matches_stdout(tmp_path, capsys):
    src = tmp_path / "chapters.vtt"
    src.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "nested" / "out.json"
    rc = cv.main([str(src), "--out", str(out)])
    assert rc == 0
    assert out.read_text(encoding="utf-8") == capsys.readouterr().out


# ---- L2: WebVTT parse laws (timestamp forms, settings, tags) ----

def test_l2_timestamp_variants_and_settings(tmp_path):
    text = """WEBVTT

ch1
00:00:00.000 --> 00:00:06.000 line:5% align:start
canonical hh:mm:ss.mmm with cue settings

ch2
0:06 --> 0:12
short mm:ss form, no fractional digits

ch3
00:12,000 --> 00:18,000
comma-decimal lenient form
"""
    rc, payload = _payload(tmp_path, text)
    assert rc == 0
    assert payload["cue_count"] == 3
    for cue in payload["cues"]:
        assert cue["duration_s"] == pytest.approx(6.0)
    assert [c["start_s"] for c in payload["cues"]] == pytest.approx([0.0, 6.0, 12.0])
    assert payload["cues"][0]["identifier"] == "ch1"
    assert payload["cues"][0]["title"] == "canonical hh:mm:ss.mmm with cue settings"


def test_l2_title_inline_tags_stripped(tmp_path):
    text = """WEBVTT

ch1
00:00:00.000 --> 00:00:30.000
<b>PhD rigor</b> & the <i>36-study</i> ecosystem
second body line is not the title
"""
    rc, payload = _payload(tmp_path, text)
    assert rc == 0
    assert payload["cues"][0]["title"] == "PhD rigor & the 36-study ecosystem"


# ---- L3: findings fire on mutants (fail-closed, rc 2) ----

def test_l3_empty_title(tmp_path):
    text = "WEBVTT\n\nch1\n00:00:00.000 --> 00:00:30.000\n\n   \n"
    rc, payload = _payload(tmp_path, text)
    assert rc == 2
    assert payload["clean"] is False
    v = payload["violations"][0]
    assert v["kind"] == "empty_title" and v["cue"] == 0


def test_l3_non_monotonic_bounds(tmp_path):
    inv = "WEBVTT\n\nch1\n00:00:30.000 --> 00:00:10.000\nInverted\n"
    rc, payload = _payload(tmp_path, inv)
    assert rc == 2
    v = payload["violations"][0]
    assert v["kind"] == "non_monotonic_bounds" and "inverted" in v["detail"]

    ooo = ("WEBVTT\n\nch1\n00:00:20.000 --> 00:00:30.000\nFirst\n\n"
           "ch2\n00:00:00.000 --> 00:00:10.000\nSecond\n")
    rc, payload = _payload(tmp_path, ooo)
    assert rc == 2
    v = payload["violations"][0]
    assert v["kind"] == "non_monotonic_bounds" and "out_of_order" in v["detail"]
    assert v["cue"] == 1

    ovl = ("WEBVTT\n\nch1\n00:00:00.000 --> 00:00:30.000\nFirst\n\n"
           "ch2\n00:00:20.000 --> 00:00:40.000\nSecond\n")
    rc, payload = _payload(tmp_path, ovl)
    assert rc == 2
    v = payload["violations"][0]
    assert v["kind"] == "non_monotonic_bounds" and "overlap" in v["detail"]


def test_l3_overrun_law(tmp_path):
    over = "WEBVTT\n\nch1\n00:00:00.000 --> 00:01:31.000\nToo long\n"
    rc, payload = _payload(tmp_path, over)
    assert rc == 2
    v = payload["violations"][0]
    assert v["kind"] == "chapter_overrun" and v["cue"] == 0
    assert "90" in v["detail"]

    edge = "WEBVTT\n\nch1\n00:00:00.000 --> 00:01:30.000\nNinety\n"
    rc, payload = _payload(tmp_path, edge)
    assert rc == 0  # exactly 90.0s is inside the budget (law is > 90s)

    rc, payload = _payload(tmp_path, edge, "--max-duration-s", "60")
    assert rc == 2
    assert payload["violations"][0]["kind"] == "chapter_overrun"


def test_l3_fail_closed_header_malformed_no_cues(tmp_path):
    no_header = "ch1\n00:00:00.000 --> 00:00:30.000\nTitle\n"
    rc, payload = _payload(tmp_path, no_header)
    assert rc == 2
    assert payload["violations"][0]["kind"] == "missing_header"

    malformed = "WEBVTT\n\nch1\nnot a timing line\nTitle\n"
    rc, payload = _payload(tmp_path, malformed)
    assert rc == 2
    assert payload["violations"][0]["kind"] == "malformed_cue"

    header_only = "WEBVTT\n"
    rc, payload = _payload(tmp_path, header_only)
    assert rc == 2
    assert payload["violations"][0]["kind"] == "no_cues"


# ---- L4: payload contract + determinism ----

def test_l4_payload_contract(tmp_path):
    rc, payload = _payload(tmp_path, FIXTURE.read_text(encoding="utf-8"))
    assert set(payload) == {"schema", "source", "max_duration_s", "cue_count",
                            "clean", "violations", "cues"}
    assert payload["schema"] == "l3-portfolio/vtt-chapter-validator/v1"
    assert payload["max_duration_s"] == 90.0
    assert [c["index"] for c in payload["cues"]] == list(range(payload["cue_count"]))
    for cue in payload["cues"]:
        assert set(cue) == {"index", "identifier", "title",
                            "start_s", "end_s", "duration_s"}
        assert cue["duration_s"] == pytest.approx(cue["end_s"] - cue["start_s"])
    for v in payload["violations"]:
        assert set(v) == {"kind", "cue", "detail"}


def test_l4_determinism(tmp_path, capsys):
    src = tmp_path / "chapters.vtt"
    src.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    rc1 = cv.main([str(src)])
    out1 = capsys.readouterr().out
    rc2 = cv.main([str(src)])
    out2 = capsys.readouterr().out
    assert rc1 == rc2 == 0
    assert out1 == out2


# ---- L5: fixture <-> spec chapter-plan parity + air-gap ----

def test_l5_spec_chapter_parity(tmp_path):
    rc, payload = _payload(tmp_path, FIXTURE.read_text(encoding="utf-8"))
    assert rc == 0
    got = [(c["start_s"], c["end_s"]) for c in payload["cues"]]
    assert got == pytest.approx(SPEC_PLAN)
    text = FIXTURE.read_text(encoding="utf-8").lower()
    for tok in ("glassthorn", "adult", "nsfw"):
        assert tok not in text
