#!/usr/bin/env python3
"""test_check_chapter_timestamp_laws.py — pins for the chapter timestamp CLI.

Loaded by path with importlib, like the other tool suites here, so pytest runs
with no installed package and no conftest on ``sys.path``.

Pins assert what the description-timestamp grammar and the seek-bar rendering
rules require of a marker list, not what the implementation happens to do.
Fixtures are strings and ``tmp_path`` files only: no dogfood path, no media, no
ffprobe, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_chapter_timestamp_laws.py"


def _load():
    spec = importlib.util.spec_from_file_location("ctl", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CTL = _load()


def _payload(starts, duration=96.7, titles=True):
    chapters = []
    for i, start in enumerate(starts):
        entry = {"start_s": start}
        if titles:
            entry["title"] = f"Beat {i}"
        chapters.append(entry)
    return {"duration_s": duration, "chapters": chapters}


def _audit(payload, name="chapters.json", duration=None, **kwargs):
    if duration is not None and isinstance(payload, dict):
        payload = dict(payload, duration_s=duration)
    return CTL.analyze_documents({name: payload}, **kwargs)


def _kinds(report, law=None):
    return sorted(f["kind"] for f in report["findings"]
                  if law is None or f["law"] == law)


def _advisories(report):
    return sorted(a["kind"] for a in report["advisories"])


# --- parse_start: the timestamp grammar ------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("0:00", 0.0),
    ("0:06.5", 6.5),
    ("00:22", 22.0),
    ("1:05:30", 3930.0),
    ("2:05.250", 125.25),
    ("1:05.2", 65.2),
    ("  0:42  ", 42.0),
    ("84", 84.0),
    ("7.5", 7.5),
])
def test_parse_start_accepts_the_description_grammar(text, expected):
    assert CTL.parse_start(text) == pytest.approx(expected)


@pytest.mark.parametrize("value", [
    "1：05",          # full-width colon: the CJK copy-paste trap
    "1:5:30.1234",   # 4-digit fraction
    "0:60x",         # trailing junk
    "not-a-time",
    "",
    True,            # bool is not a timestamp
    None,
    float("nan"),
    float("inf"),
    [0],
])
def test_parse_start_rejects_everything_else(value):
    assert CTL.parse_start(value) is None


def test_parse_start_reads_numbers_as_written_including_negatives():
    assert CTL.parse_start(-2) == -2.0


# --- M1 strict monotonicity -------------------------------------------------

def test_a_clean_chain_has_no_findings():
    report = _audit(_payload([0.0, 12.0, 30.0, 55.0]))
    assert report["findings"] == []
    assert report["exit_code"] == 0


def test_duplicate_timestamp_is_non_monotonic_not_a_gap():
    report = _audit(_payload([0.0, 20.0, 20.0]))
    assert _kinds(report) == ["non_monotonic_start"]
    finding = report["findings"][0]
    assert finding["law"] == "M1"
    assert finding["index"] == 2
    assert finding["seconds"] == 0.0
    assert "duplicate" in finding["detail"]


def test_backwards_marker_carries_negative_drift():
    report = _audit(_payload([0.0, 30.0, 20.0]))
    finding = [f for f in report["findings"] if f["law"] == "M1"][0]
    assert finding["seconds"] == pytest.approx(-10.0)


def test_non_monotonic_marker_is_not_also_gap_flagged():
    report = _audit(_payload([0.0, 30.0, 20.0]))
    assert "gap_too_small" not in _kinds(report)


def test_monotonicity_is_judged_against_the_previous_marker_not_the_max():
    # 0, 30, 20, 25 — marker 3 follows marker 2 (which is itself backwards),
    # so only markers 2 and 3 are law-breaking: 2 is backwards, 3 is a gap of 5.
    report = _audit(_payload([0.0, 30.0, 20.0, 25.0]))
    laws = sorted((f["law"], f["index"]) for f in report["findings"]
                  if f["law"] in ("M1", "G1"))
    assert laws == [("G1", 3), ("M1", 2)]


def test_the_first_marker_has_no_predecessor():
    report = _audit(_payload([-5.0, 20.0, 40.0]))
    assert [f["index"] for f in report["findings"] if f["law"] == "M1"] == []


# --- G1 minimum gap ---------------------------------------------------------

def test_gap_exactly_at_the_floor_is_clean():
    report = _audit(_payload([0.0, 10.0, 20.0]))
    assert _kinds(report) == []


def test_gap_one_tick_under_the_floor_is_a_finding_with_shortfall():
    report = _audit(_payload([0.0, 9.999, 20.0]))
    finding = [f for f in report["findings"] if f["law"] == "G1"][0]
    assert finding["kind"] == "gap_too_small"
    assert finding["seconds"] == pytest.approx(9.999)
    assert "0.001s" in finding["detail"]


def test_min_gap_override_is_honoured():
    payload = _payload([0.0, 7.5, 15.0])
    assert _audit(payload)["findings"] != []
    assert _audit(payload, min_gap_s=7.5)["findings"] == []


def test_zero_min_gap_disables_the_gap_law_only():
    report = _audit(_payload([0.0, 0.001, 0.002]), min_gap_s=0.0)
    assert _kinds(report, "G1") == []


# --- B1 / B2 total-duration bounds -----------------------------------------

def test_marker_past_the_duration_carries_overrun_seconds():
    report = _audit(_payload([0.0, 40.0, 120.0]), duration=96.7)
    finding = [f for f in report["findings"] if f["law"] == "B1"][0]
    assert finding["index"] == 2
    assert finding["seconds"] == pytest.approx(23.3)


def test_marker_exactly_at_the_duration_is_empty_and_flagged():
    report = _audit(_payload([0.0, 40.0, 96.7]), duration=96.7)
    finding = [f for f in report["findings"] if f["law"] == "B1"][0]
    assert finding["seconds"] == 0.0
    assert "equals duration_s" in finding["detail"]


def test_negative_start_is_out_of_bounds():
    report = _audit(_payload([-2.0, 40.0, 80.0]))
    finding = [f for f in report["findings"] if f["law"] == "B1"][0]
    assert finding["seconds"] == -2.0


def test_tolerance_applies_to_the_upper_bound_only():
    payload = _payload([0.0, 40.0, 96.9], duration=96.7)
    assert _audit(payload)["findings"] != []
    assert _audit(payload, tol_s=0.2)["findings"] == []
    # and never rescues a negative start
    assert _audit(_payload([-0.1, 40.0]), tol_s=5.0)["findings"] != []


@pytest.mark.parametrize("duration", [0, -1, None, "30", True, float("nan")])
def test_invalid_duration_is_a_finding_and_suspends_the_bound(duration):
    payload = {"duration_s": duration,
               "chapters": [{"start_s": 0.0, "title": "A"},
                            {"start_s": 500.0, "title": "B"}]}
    report = _audit(payload)
    assert _kinds(report, "B2") == ["duration_invalid"]
    assert _kinds(report, "B1") == []
    assert report["exit_code"] == 2


def test_missing_duration_is_a_finding():
    report = _audit({"chapters": [{"start_s": 0.0, "title": "A"}]})
    assert _kinds(report, "B2") == ["duration_invalid"]


# --- X1 fail-closed ---------------------------------------------------------

@pytest.mark.parametrize("payload", [
    [],
    "chapters",
    42,
    None,
    {"duration_s": 30.0},
    {"duration_s": 30.0, "chapters": {}},
    {"duration_s": 30.0, "chapters": []},
    {"duration_s": 30.0, "chapters": ["0:00"]},
    {"duration_s": 30.0, "chapters": [{"start_s": "1：05"}]},
    {"duration_s": 30.0, "chapters": [{"title": "no start"}]},
    {"duration_s": 30.0, "chapters": [{"start_s": None}]},
])
def test_unreadable_payloads_fail_closed(payload):
    report = _audit(payload)
    assert _kinds(report, "X1") == ["malformed_chapter_list"]
    assert report["exit_code"] == 2
    assert report["documents"][0]["chapters"] == 0


def test_unparsable_json_text_fails_closed():
    report = _audit("__unparsable__:Expecting value")
    assert _kinds(report, "X1") == ["malformed_chapter_list"]


def test_one_bad_entry_does_not_hide_the_rest_of_the_timeline():
    payload = {"duration_s": 96.7,
               "chapters": [{"start_s": 0.0, "title": "A"},
                            "garbage",
                            {"start_s": 20.0, "title": "B"},
                            {"start_s": 120.0, "title": "C"}]}
    report = _audit(payload)
    kinds = sorted((f["law"], f["index"]) for f in report["findings"])
    assert kinds == [("B1", 3), ("X1", 1)]
    assert report["documents"][0]["chapters"] == 3


def test_start_alias_is_accepted():
    payload = {"duration_s": 30.0,
               "chapters": [{"start": 0.0, "title": "A"},
                            {"start": 15.0, "title": "B"}]}
    assert _audit(payload)["findings"] == []


# --- advisories (rc-neutral) -----------------------------------------------

def test_advisories_never_change_the_exit_code():
    report = _audit(_payload([5.0, 20.0, 40.0], titles=False))
    assert report["findings"] == []
    assert report["exit_code"] == 0
    assert _advisories(report) == ["first_start_not_zero", "title_missing",
                                   "title_missing", "title_missing"]


def test_list_not_opening_at_zero_is_advised():
    report = _audit(_payload([5.0, 20.0, 40.0]))
    assert "first_start_not_zero" in _advisories(report)


def test_list_opening_at_zero_is_not_advised():
    assert "first_start_not_zero" not in _advisories(_audit(_payload([0.0, 20.0])))


def test_too_few_chapters_is_advised_and_overridable():
    payload = _payload([0.0, 20.0])
    assert "too_few_chapters" in _advisories(_audit(payload))
    assert "too_few_chapters" not in _advisories(_audit(payload, min_chapters=2))


def test_duplicate_title_is_advised_once_per_repeat():
    payload = {"duration_s": 60.0,
               "chapters": [{"start_s": 0.0, "title": "Beat"},
                            {"start_s": 20.0, "title": "beat"},
                            {"start_s": 40.0, "title": "Other"}]}
    report = _audit(payload)
    dupes = [a for a in report["advisories"] if a["kind"] == "duplicate_title"]
    assert len(dupes) == 1
    assert dupes[0]["index"] == 1


# --- report shape, determinism, rendering ----------------------------------

def test_findings_carry_measured_seconds_where_a_law_measures():
    report = _audit(_payload([0.0, 5.0, 20.0, 120.0]), duration=96.7)
    measured = {f["law"] for f in report["findings"] if f["seconds"] is not None}
    assert measured == {"G1", "B1"}
    assert all(f["seconds"] is None for f in report["findings"]
               if f["law"] in ("X1", "B2"))


def test_findings_sort_by_law_then_index():
    report = _audit(_payload([0.0, 5.0, 3.0, 200.0]), duration=96.7)
    keys = [(f["law"], f["index"]) for f in report["findings"]]
    assert keys == sorted(keys)


def test_two_runs_on_one_input_are_identical():
    payload = _payload([0.0, 5.0, 5.0, 200.0])
    assert (_audit(payload, name="b.json")["findings"]
            == _audit(payload, name="b.json")["findings"])
    assert CTL.render_json(_audit(payload)) == CTL.render_json(_audit(payload))


def test_markdown_report_states_the_laws_it_applied():
    text = CTL.render_markdown(_audit(_payload([0.0, 5.0, 200.0])))
    assert "min gap 10s" in text
    assert "gap_too_small" in text
    assert "start_out_of_bounds" in text
    assert "Total: 2 finding(s)" in text


def test_markdown_report_of_a_clean_list_says_none():
    text = CTL.render_markdown(_audit(_payload([0.0, 20.0, 40.0])))
    assert "_None._" in text
    assert "Total: 0 finding(s)" in text


def test_markdown_escapes_pipes_in_a_detail():
    report = _audit({"duration_s": 30.0, "chapters": [{"start_s": "a|b"}]})
    assert "\\|" in CTL.render_markdown(report)


def test_json_report_carries_the_schema_and_exit_code():
    payload = json.loads(CTL.render_json(_audit(_payload([0.0, 20.0, 40.0]))))
    assert payload["schema"] == CTL.SCHEMA
    assert payload["exit_code"] == 0
    assert payload["documents"][0]["duration_s"] == pytest.approx(96.7)


# --- CLI --------------------------------------------------------------------

def _write(tmp_path, name, payload):
    path = tmp_path / name
    path.write_text(payload if isinstance(payload, str)
                    else json.dumps(payload), encoding="utf-8")
    return path


def test_cli_clean_file_exits_zero_and_writes_a_report(tmp_path, capsys):
    path = _write(tmp_path, "clean.json", _payload([0.0, 20.0, 40.0]))
    out = tmp_path / "report.md"
    assert CTL.main([str(path), "--out", str(out), "--quiet"]) == 0
    assert "Total: 0 finding(s)" in out.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""


def test_cli_findings_exit_two(tmp_path):
    path = _write(tmp_path, "bad.json", _payload([0.0, 5.0, 200.0]))
    assert CTL.main([str(path), "--quiet"]) == 2


def test_cli_unparsable_json_exits_two_not_one(tmp_path):
    path = _write(tmp_path, "broken.json", "{not json")
    assert CTL.main([str(path), "--quiet"]) == 2


def test_cli_unreadable_path_exits_one(tmp_path):
    assert CTL.main([str(tmp_path / "missing.json"), "--quiet"]) == 1


def test_cli_json_output_is_machine_readable(tmp_path, capsys):
    path = _write(tmp_path, "clean.json", _payload([0.0, 20.0, 40.0]))
    assert CTL.main([str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["schema"] == CTL.SCHEMA


def test_cli_is_deterministic_byte_for_byte(tmp_path):
    path = _write(tmp_path, "bad.json", _payload([0.0, 5.0, 5.0, 200.0]))
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    CTL.main([str(path), "--json", "--out", str(first), "--quiet"])
    CTL.main([str(path), "--json", "--out", str(second), "--quiet"])
    assert first.read_bytes() == second.read_bytes()


@pytest.mark.parametrize("flag", ["--min-gap-s", "--tol-s"])
def test_cli_rejects_negative_bounds(tmp_path, flag):
    path = _write(tmp_path, "clean.json", _payload([0.0, 20.0, 40.0]))
    assert CTL.main([str(path), flag, "-1", "--quiet"]) == 1


def test_cli_rejects_zero_min_chapters(tmp_path):
    path = _write(tmp_path, "clean.json", _payload([0.0, 20.0, 40.0]))
    assert CTL.main([str(path), "--min-chapters", "0", "--quiet"]) == 1


def test_cli_lints_several_files_into_one_report(tmp_path):
    clean = _write(tmp_path, "clean.json", _payload([0.0, 20.0, 40.0]))
    bad = _write(tmp_path, "bad.json", _payload([0.0, 5.0, 200.0]))
    out = tmp_path / "r.json"
    assert CTL.main([str(clean), str(bad), "--json", "--out", str(out),
                     "--quiet"]) == 2
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert [d["name"] for d in payload["documents"]] == ["bad.json", "clean.json"]
