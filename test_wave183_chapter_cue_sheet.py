"""W183 pins — scripts/check_chapter_cue_sheet.py (synthetic JSON cue sheets only)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "scripts" / "check_chapter_cue_sheet.py"
_spec = importlib.util.spec_from_file_location("cue", SCRIPT)
cue = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cue)


def sheet(chapters, duration=30.0) -> str:
    return json.dumps({"clip_duration_s": duration, "chapters": chapters})


def ch(start, end, title="T") -> dict:
    return {"start_s": start, "end_s": end, "title": title}


def v(chapters, duration=30.0, **kw) -> dict:
    return cue.validate_text(sheet(chapters, duration), **kw)


def laws(report: dict) -> list[str]:
    return sorted(f["law"] for f in report["findings"])


def adv(report: dict) -> list[str]:
    return sorted(a["law"] for a in report["advisories"])


def run(tmp_path: Path, body: str, *extra: str) -> subprocess.CompletedProcess:
    p = tmp_path / "sheet.json"
    p.write_text(body, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(p), *extra], capture_output=True, text=True
    )


CLEAN = sheet([ch(0, 7.5, "Hook"), ch(7.5, 15, "Problem"), ch(15, 22.5, "Method"),
               ch(22.5, 30, "Result")])

# ---------- primitives ----------

def test_num_accepts_int_and_float():
    assert cue._num(3) == 3.0 and cue._num(2.5) == 2.5


def test_num_rejects_bool_string_none_and_nonfinite():
    for bad in (True, "3", None, float("nan"), float("inf"), [1]):
        assert cue._num(bad) is None


def test_load_sheet_reads_duration_and_chapters():
    meta, chapters = cue.load_sheet(CLEAN)
    assert meta["clip_duration_s"] == 30.0 and len(chapters) == 4


def test_load_sheet_accepts_start_end_aliases():
    report = v([{"start": 0, "end": 30, "title": "All"}])
    assert report["findings"] == [] and report["rows"][0]["end_s"] == 30.0


# ---------- clean ----------

def test_clean_four_beat_sheet_has_no_findings_and_no_advisories():
    report = cue.validate_text(CLEAN)
    assert report["findings"] == [] and report["advisories"] == []
    assert report["chapters"] == 4 and report["by_law"] == {}


def test_rows_record_duration_and_keep_document_order():
    rows = cue.validate_text(CLEAN)["rows"]
    assert [r["index"] for r in rows] == [0, 1, 2, 3]
    assert rows[0]["duration_s"] == 7.5


# ---------- M1 monotonic ----------

def test_non_monotonic_start_is_m1_with_drift_seconds():
    report = v([ch(0, 10), ch(12, 20), ch(8, 15)])
    m1 = [f for f in report["findings"] if f["law"] == "M1"][0]
    assert m1["index"] == 2 and m1["seconds"] == 4.0


def test_equal_starts_are_monotonic_not_m1():
    assert "M1" not in laws(v([ch(0, 10), ch(10, 20)]))


# ---------- G1 gap ----------

def test_gap_between_chapters_is_g1_with_seconds():
    report = v([ch(0, 7.5), ch(9.0, 20)])
    g1 = [f for f in report["findings"] if f["law"] == "G1"][0]
    assert g1["index"] == 1 and g1["seconds"] == 1.5


def test_first_chapter_not_starting_at_zero_is_g1():
    report = v([ch(2.0, 10)])
    g1 = [f for f in report["findings"] if f["law"] == "G1"][0]
    assert g1["index"] == 0 and g1["seconds"] == 2.0


def test_chained_chapters_are_gap_free():
    assert "G1" not in laws(v([ch(0, 7.5), ch(7.5, 15), ch(15, 30)]))


# ---------- O1 overlap ----------

def test_overlap_is_o1_with_seconds():
    report = v([ch(0, 10), ch(8, 20)])
    o1 = [f for f in report["findings"] if f["law"] == "O1"][0]
    assert o1["index"] == 1 and o1["seconds"] == 2.0


def test_touching_boundaries_are_not_overlap():
    assert "O1" not in laws(v([ch(0, 10), ch(10, 20)]))


def test_overlap_and_gap_never_fire_on_the_same_cue():
    report = v([ch(0, 10), ch(12, 20)])
    assert laws(report) == ["G1"]


# ---------- N1 duration ----------

def test_zero_length_chapter_is_n1_with_zero_deficit():
    report = v([ch(0, 0)])
    n1 = [f for f in report["findings"] if f["law"] == "N1"][0]
    assert n1["seconds"] == 0.0


def test_reversed_chapter_is_n1_with_negative_deficit():
    report = v([ch(5, 2)])
    n1 = [f for f in report["findings"] if f["law"] == "N1"][0]
    assert n1["seconds"] == -3.0


# ---------- D1 bounds ----------

def test_end_past_clip_duration_is_d1_with_overrun():
    report = v([ch(0, 30.5)], duration=30.0)
    d1 = [f for f in report["findings"] if f["law"] == "D1"][0]
    assert d1["seconds"] == 0.5


def test_end_exactly_at_clip_duration_is_clean():
    assert "D1" not in laws(v([ch(0, 30)], duration=30.0))


def test_negative_start_is_d1():
    report = v([ch(-1.0, 10)])
    d1 = [f for f in report["findings"] if f["law"] == "D1"][0]
    assert d1["seconds"] == 1.0


def test_tol_s_relaxes_only_the_d1_upper_bound():
    chapters = [ch(0, 30.4)]
    assert "D1" in laws(v(chapters, duration=30.0))
    assert "D1" not in laws(v(chapters, duration=30.0, tol_s=0.5))


def test_tol_s_does_not_relax_a_gap():
    assert "G1" in laws(v([ch(0, 10), ch(10.2, 20)], tol_s=1.0))


# ---------- X1 fail-closed ----------

@pytest.mark.parametrize("body", [
    "{not json",
    "[]",
    json.dumps({"chapters": [ch(0, 30)]}),
    json.dumps({"clip_duration_s": 0, "chapters": [ch(0, 30)]}),
    json.dumps({"clip_duration_s": "30", "chapters": [ch(0, 30)]}),
    json.dumps({"clip_duration_s": 30.0, "chapters": []}),
    json.dumps({"clip_duration_s": 30.0}),
])
def test_malformed_sheet_is_x1_and_never_silently_clean(body):
    report = cue.validate_text(body)
    assert laws(report) == ["X1"]
    assert report["rows"] == []


def test_chapter_that_is_not_an_object_is_x1_and_others_still_validate():
    report = v(["nope", ch(0, 30)])
    assert "X1" in laws(report)
    assert report["chapters"] == 1


def test_non_numeric_start_is_x1():
    report = v([{"start_s": "0", "end_s": 30, "title": "t"}])
    assert laws(report) == ["X1"]


def test_bool_start_is_x1_not_accepted_as_one():
    assert laws(v([{"start_s": True, "end_s": 30, "title": "t"}])) == ["X1"]


def test_missing_end_is_x1():
    assert laws(v([{"start_s": 0, "title": "t"}])) == ["X1"]


# ---------- advisories ----------

def test_missing_title_is_a1_advisory_only():
    report = v([{"start_s": 0, "end_s": 30}])
    assert adv(report) == ["A1"] and report["findings"] == []


def test_whitespace_title_is_a1():
    assert adv(v([ch(0, 30, "   ")])) == ["A1"]


def test_duplicate_title_is_a2_on_the_second_occurrence():
    report = v([ch(0, 15, "Beat"), ch(15, 30, "Beat")])
    a2 = [a for a in report["advisories"] if a["law"] == "A2"]
    assert len(a2) == 1 and a2[0]["index"] == 1


def test_short_chapter_is_a3():
    report = v([ch(0, 1.0, "Blink"), ch(1.0, 30, "Rest")])
    assert adv(report) == ["A3"]


def test_min_chapter_s_threshold_is_inclusive():
    assert "A3" not in adv(v([ch(0, 2.0, "Ok"), ch(2.0, 30, "Rest")]))


def test_min_chapter_s_is_overridable():
    assert "A3" not in adv(v([ch(0, 1.0, "Blink"), ch(1.0, 30, "Rest")],
                            min_chapter_s=0.5))


def test_advisories_never_move_rc(tmp_path):
    body = sheet([{"start_s": 0, "end_s": 30}, ch(0, 0.5)])
    assert run(tmp_path, body, "--quiet").returncode == 2  # N1 from the zero-ish cue
    body2 = sheet([{"start_s": 0, "end_s": 30}, {"start_s": 30, "end_s": 1}])
    assert run(tmp_path, body2, "--quiet").returncode == 2
    body3 = sheet([{"start_s": 0, "end_s": 15}, {"start_s": 15, "end_s": 30, "title": ""}])
    assert run(tmp_path, body3, "--quiet").returncode == 0


# ---------- report / cli ----------

def test_findings_sort_by_law_then_index():
    report = v([ch(0, 10), ch(8, 9), ch(11, 40)], duration=30.0)
    keys = [(f["law"], f["index"]) for f in report["findings"]]
    assert keys == sorted(keys)


def test_by_law_tallies_every_law():
    report = v([ch(0, 10), ch(12, 40)], duration=30.0)
    assert report["by_law"] == {"D1": 1, "G1": 1}


def test_render_md_lists_rows_and_findings():
    md = cue.render_md(cue.validate_text(sheet([ch(0, 40)], 30.0)), "s.json")
    assert "| # | start_s | end_s |" in md and "## Findings" in md and "`D1`" in md


def test_cli_clean_sheet_exits_zero(tmp_path):
    r = run(tmp_path, CLEAN, "--quiet")
    assert r.returncode == 0, r.stderr


def test_cli_findings_exit_two_and_write_reports(tmp_path):
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    r = run(tmp_path, sheet([ch(0, 40)], 30.0), "--quiet", "--json", str(j), "--md", str(m))
    assert r.returncode == 2
    payload = json.loads(j.read_text())
    assert payload["schema"] == cue.SCHEMA and payload["by_law"] == {"D1": 1}
    assert m.read_text().startswith("# Chapter cue-sheet validation")


def test_cli_malformed_json_exits_two_not_one(tmp_path):
    assert run(tmp_path, "{not json", "--quiet").returncode == 2


def test_cli_missing_input_exits_one(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "nope.json")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "not a file" in r.stderr


def test_cli_rejects_negative_tolerance(tmp_path):
    r = run(tmp_path, CLEAN, "--quiet", "--tol-s", "-1")
    assert r.returncode == 1


def test_cli_output_is_deterministic_across_runs(tmp_path):
    body = sheet([ch(0, 10), ch(12, 40)], 30.0)
    outs = []
    for _ in range(2):
        j = tmp_path / "r.json"
        run(tmp_path, body, "--quiet", "--json", str(j))
        outs.append(j.read_text())
    assert outs[0] == outs[1]


def test_thirty_second_explainer_four_even_beats_validate():
    # the spec's 30s explainer shape: 4 x 7.5s, chained, ending on the clip end
    report = cue.validate_text(CLEAN)
    assert report["clip_duration_s"] == 30.0
    assert report["findings_total"] == 0
    assert report["rows"][-1]["end_s"] == 30.0
