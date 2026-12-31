"""Offline tests for narration_pacing_cli.py (W500).

Every fixture is written under tmp_path as a synthetic
``l3-portfolio/video-storyboards-30s/v1`` document. The behaviours under
test are the SPOKEN-RUNTIME feasibility join, the declared-vs-recomputed
word count, the shot-window tiling, and the convention-beat alternation —
not attribute presence.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import narration_pacing_cli as cli  # noqa: E402


CONV = {
    "duration_s": 30.0,
    "pattern": "hook/problem -> mechanism -> measured impact -> proof close",
    "word_budget": "60-95 words (~2.5 words/s)",
    "wpm_target": 150,
}


def words(n):
    return " ".join("w%d" % i for i in range(n))


def shots(spec):
    """spec: list of (role, start, end) -> shot_list dicts."""
    return [{"shot": i + 1, "role": r, "visual": "v", "on_screen": "o",
             "motion": "m", "window_s": "%s-%s" % (s, e)}
            for i, (r, s, e) in enumerate(spec)]


CLEAN_SHOTS = [("hook", 0.0, 6.0), ("mechanism", 6.0, 14.0),
               ("measured impact", 14.0, 23.0), ("proof close", 23.0, 30.0)]


def board(sid="b1", script=None, declared=None, wpm=150, duration=30.0,
          shot_list=None, **extra):
    script = words(61) if script is None else script
    b = {
        "id": sid,
        "slug": sid,
        "title": sid,
        "duration_s": duration,
        "narration": {"script": script,
                      "word_count": len(script.split()) if declared is None else declared,
                      "wpm_target": wpm},
        "shot_list": shots(CLEAN_SHOTS) if shot_list is None else shot_list,
    }
    b.update(extra)
    return b


def doc(sbs, conv=None, schema=cli.STORYBOARD_SCHEMA):
    return {"schema": schema, "narration_convention": dict(CONV if conv is None else conv),
            "storyboards": list(sbs)}


def write(tmp_path, name="sb.json", payload=None):
    p = tmp_path / name
    p.write_text(json.dumps(doc([board()]) if payload is None else payload),
                 encoding="utf-8")
    return p


def run(tmp_path, payload=None, name="sb.json", **kw):
    return cli.analyse(str(write(tmp_path, name, payload)), **kw)


def laws(d):
    return [f["law"] for f in d["findings"]]


def errors(d):
    return sorted(f["law"] for f in d["findings"] if f["grade"] == "ERROR")


# --- input law ---------------------------------------------------------------


def test_missing_file_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(tmp_path / "nope.json"))


def test_bad_json_is_input_law(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(cli.InputLaw):
        cli.analyse(str(p))


def test_top_level_list_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        run(tmp_path, payload=[1, 2, 3])


def test_missing_storyboards_key_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        run(tmp_path, payload={"schema": cli.STORYBOARD_SCHEMA,
                               "narration_convention": dict(CONV)})


def test_empty_storyboards_list_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        run(tmp_path, payload=doc([]))


def test_non_object_storyboard_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        run(tmp_path, payload=doc(["not-an-object"]))


def test_input_law_rc_is_2(tmp_path, capsys):
    assert cli.main([str(tmp_path / "nope.json")]) == 2


# --- clean baseline ----------------------------------------------------------


def test_clean_board_has_no_findings(tmp_path):
    d = run(tmp_path)
    assert d["findings"] == []
    assert d["rc"] == 0
    assert d["census"]["storyboards"] == 1


def test_recomputed_metrics_on_clean_board(tmp_path):
    b = run(tmp_path)["storyboards"][0]
    assert b["recomputed_words"] == 61
    assert b["spoken_s"] == pytest.approx(61 / 2.5)
    assert b["runtime_slack_s"] == pytest.approx(30.0 - 61 / 2.5)
    assert b["windows_parsed"] == 4


def test_hyphenated_compound_and_numbers_count_as_one_word(tmp_path):
    d = run(tmp_path, payload=doc([board(script="forty-one tok/s 8x end",
                                         declared=4)]))
    assert d["storyboards"][0]["recomputed_words"] == 4
    assert errors(d) == []


# --- N1 declared vs recomputed ----------------------------------------------


def test_declared_word_count_drift_is_error(tmp_path):
    # 61 words still fits 30s at 150 wpm, so this isolates N1 from N2.
    d = run(tmp_path, payload=doc([board(script=words(61), declared=40)]))
    assert errors(d) == ["N1"]
    assert d["rc"] == 1
    assert "+21" in d["findings"][0]["detail"]


def test_matching_declared_word_count_is_clean(tmp_path):
    d = run(tmp_path, payload=doc([board(script=words(96), declared=96)]))
    assert "N1" not in laws(d)


def test_absent_word_count_is_not_a_finding(tmp_path):
    b = board()
    del b["narration"]["word_count"]
    d = run(tmp_path, payload=doc([b]))
    assert "N1" not in laws(d)


def test_bool_word_count_is_ignored(tmp_path):
    b = board()
    b["narration"]["word_count"] = True
    d = run(tmp_path, payload=doc([b]))
    assert "N1" not in laws(d)


# --- N2 spoken-runtime feasibility ------------------------------------------


def test_script_too_long_for_runtime_is_error(tmp_path):
    d = run(tmp_path, payload=doc([board(script=words(96), declared=96)]))
    assert "N2" in errors(d)
    n2 = next(f for f in d["findings"] if f["law"] == "N2")
    assert "over by" in n2["detail"]


def test_overrun_within_tolerance_is_clean(tmp_path):
    # 76 words @150wpm = 30.4s -> 0.4s over, inside the 0.5s default
    d = run(tmp_path, payload=doc([board(script=words(76), declared=76)]))
    assert "N2" not in laws(d)


def test_tolerance_is_honoured(tmp_path):
    p = write(tmp_path, payload=doc([board(script=words(76), declared=76)]))
    assert "N2" in [f["law"] for f in cli.analyse(str(p), tolerance=0.1)["findings"]]
    assert "N2" not in [f["law"] for f in cli.analyse(str(p), tolerance=1.0)["findings"]]


def test_exactly_at_runtime_is_clean(tmp_path):
    # 75 words @150wpm == exactly 30.0s
    d = run(tmp_path, payload=doc([board(script=words(75), declared=75)]))
    assert "N2" not in laws(d)
    assert d["storyboards"][0]["spoken_s"] == pytest.approx(30.0)


def test_faster_wpm_reduces_overrun(tmp_path):
    slow = run(tmp_path, payload=doc([board(script=words(96), declared=96, wpm=150)]))
    fast = run(tmp_path, name="b.json",
               payload=doc([board(script=words(96), declared=96, wpm=200)]))
    assert "N2" in laws(slow)
    assert "N2" not in laws(fast)


def test_missing_wpm_falls_back_to_convention(tmp_path):
    b = board(script=words(96), declared=96)
    del b["narration"]["wpm_target"]
    d = run(tmp_path, payload=doc([b]))
    assert "N2" in laws(d)
    assert d["storyboards"][0]["effective_wpm"] == 150.0


def test_missing_wpm_and_convention_uses_default_150(tmp_path):
    b = board(script=words(96), declared=96)
    del b["narration"]["wpm_target"]
    d = run(tmp_path, payload=doc([b], conv={}))
    assert d["storyboards"][0]["effective_wpm"] == cli.DEFAULT_WPM


# --- N3 / N4 convention drift ------------------------------------------------


def test_wpm_drift_from_convention_is_error(tmp_path):
    d = run(tmp_path, payload=doc([board(wpm=120)]))
    assert errors(d) == ["N3"]


def test_no_convention_wpm_means_no_n3(tmp_path):
    d = run(tmp_path, payload=doc([board(wpm=120)], conv={"duration_s": 30.0}))
    assert "N3" not in laws(d)


def test_duration_drift_from_convention_is_error(tmp_path):
    d = run(tmp_path, payload=doc([board(duration=25.0)]))
    assert "N4" in laws(d)


def test_convention_absent_means_no_n3_or_n4(tmp_path):
    d = run(tmp_path, payload=doc([board(duration=25.0, wpm=110)], conv={}))
    assert "N3" not in laws(d) and "N4" not in laws(d)


# --- W1 window parsing -------------------------------------------------------


@pytest.mark.parametrize("raw", ["6-14", "0.0 - 6.0", " 0.0-6.0 ", "0.0–6.0"])
def test_window_forms_accepted(raw, tmp_path):
    sl = shots([("hook", 0.0, 6.0)])
    sl[0]["window_s"] = raw
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert "W1" not in laws(d) if raw != "0.0–6.0" else "W1" in laws(d)


@pytest.mark.parametrize("raw", ["0.0", "a-b", "", None, 6.0, "0.0-", "-6.0"])
def test_unparseable_window_is_error(raw, tmp_path):
    sl = shots([("hook", 0.0, 6.0)])
    sl[0]["window_s"] = raw
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert "W1" in laws(d)


def test_absent_shot_list_is_not_a_window_law(tmp_path):
    b = board()
    del b["shot_list"]
    d = run(tmp_path, payload=doc([b]))
    assert "W1" not in laws(d) and "W2" not in laws(d)


# --- W2 window tiling --------------------------------------------------------


def test_gap_between_windows_is_error(tmp_path):
    sl = shots([("hook", 0.0, 6.0), ("mechanism", 8.0, 14.0),
                ("measured impact", 14.0, 23.0), ("proof close", 23.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert "W2" in laws(d)
    assert any("gap of 2.000s" in f["detail"] for f in d["findings"])


def test_overlap_between_windows_is_error(tmp_path):
    sl = shots([("hook", 0.0, 6.0), ("mechanism", 5.0, 14.0),
                ("measured impact", 14.0, 23.0), ("proof close", 23.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert any("overlap of 1.000s" in f["detail"] for f in d["findings"])


def test_touching_windows_are_clean(tmp_path):
    d = run(tmp_path, payload=doc([board(shot_list=shots(CLEAN_SHOTS))]))
    assert "W2" not in laws(d)


def test_first_window_not_starting_at_zero_is_error(tmp_path):
    sl = shots([("hook", 2.0, 6.0), ("mechanism", 6.0, 14.0),
                ("measured impact", 14.0, 23.0), ("proof close", 23.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert any("starts at 2.000s" in f["detail"] for f in d["findings"])


def test_last_window_short_of_runtime_is_error(tmp_path):
    sl = shots([("hook", 0.0, 6.0), ("mechanism", 6.0, 14.0),
                ("measured impact", 14.0, 23.0), ("proof close", 23.0, 27.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert any("3.000s of runtime unowned" in f["detail"] for f in d["findings"])


def test_zero_length_window_is_error(tmp_path):
    sl = shots([("hook", 0.0, 6.0), ("mechanism", 6.0, 6.0),
                ("measured impact", 6.0, 23.0), ("proof close", 23.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert any("non-positive length" in f["detail"] for f in d["findings"])


def test_windows_tiling_a_shorter_declared_duration_is_clean(tmp_path):
    sl = shots([("hook", 0.0, 6.0), ("mechanism", 6.0, 14.0),
                ("measured impact", 14.0, 23.0), ("proof close", 23.0, 25.0)])
    d = run(tmp_path, payload=doc([board(duration=25.0, shot_list=sl)]))
    assert "W2" not in laws(d)


# --- R1 convention beats -----------------------------------------------------


def test_slash_in_pattern_is_alternation_not_a_literal_role(tmp_path):
    """'hook/problem' means hook OR problem; a board using 'hook' satisfies it."""
    d = run(tmp_path, payload=doc([board(shot_list=shots(CLEAN_SHOTS))]))
    assert "R1" not in laws(d)


def test_problem_role_also_satisfies_the_first_beat(tmp_path):
    sl = shots([("problem", 0.0, 6.0), ("mechanism", 6.0, 14.0),
                ("measured impact", 14.0, 23.0), ("proof close", 23.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert "R1" not in laws(d)


def test_missing_beat_is_error(tmp_path):
    sl = shots([("hook", 0.0, 6.0), ("mechanism", 6.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert "R1" in laws(d)
    assert "measured impact / proof close" in d["findings"][0]["detail"]


def test_role_matching_is_case_insensitive(tmp_path):
    sl = shots([("HOOK", 0.0, 6.0), ("Mechanism", 6.0, 14.0),
                ("measured impact", 14.0, 23.0), ("Proof Close", 23.0, 30.0)])
    d = run(tmp_path, payload=doc([board(shot_list=sl)]))
    assert "R1" not in laws(d)


def test_no_convention_pattern_means_no_r1(tmp_path):
    conv = dict(CONV)
    del conv["pattern"]
    d = run(tmp_path, payload=doc([board(shot_list=shots([("x", 0.0, 30.0)]))],
                                  conv=conv))
    assert "R1" not in laws(d)


@pytest.mark.parametrize("raw,expected", [
    ("hook/problem -> mechanism", [["hook", "problem"], ["mechanism"]]),
    ("a → b", [["a"], ["b"]]),
    ("a, b", [["a"], ["b"]]),
    ("a ; b", [["a"], ["b"]]),
    ("a > b", [["a"], ["b"]]),
    ("", []),
    (None, []),
])
def test_parse_roles(raw, expected):
    assert cli.parse_roles(raw) == expected


# --- advisories --------------------------------------------------------------


def test_words_below_budget_band_is_advisory(tmp_path):
    d = run(tmp_path, payload=doc([board(script=words(40), declared=40)]))
    assert d["rc"] == 0
    assert [f["grade"] for f in d["findings"] if f["law"] == "A1"] == ["ADVISORY"]


def test_words_above_budget_band_is_advisory(tmp_path):
    d = run(tmp_path, payload=doc([board(script=words(96), declared=96)]))
    assert "A1" in laws(d)


def test_budget_band_edges_are_inclusive(tmp_path):
    for n in (60, 95):
        d = run(tmp_path, name="b%d.json" % n,
                payload=doc([board(script=words(n), declared=n)]))
        assert "A1" not in laws(d)


def test_empty_script_is_advisory(tmp_path):
    d = run(tmp_path, payload=doc([board(script="", declared=0)]))
    assert "A2" in laws(d)
    assert d["rc"] == 0


def test_duplicate_id_is_advisory(tmp_path):
    d = run(tmp_path, payload=doc([board("dup"), board("dup")]))
    assert "A3" in laws(d)
    assert d["rc"] == 0


def test_advisories_alone_rc_0_then_rc_1_under_strict(tmp_path):
    payload = doc([board(script=words(40), declared=40)])
    assert run(tmp_path, payload=payload)["rc"] == 0
    assert run(tmp_path, payload=payload, strict_advisories=True)["rc"] == 1


@pytest.mark.parametrize("raw,expected", [
    ("60-95 words (~2.5 words/s)", (60, 95)),
    ("60–95 words", (60, 95)),
    ("95 to 60 words", (60, 95)),
    ("no numbers here", None),
    (None, None),
])
def test_parse_budget(raw, expected):
    assert cli.parse_budget(raw) == expected


def test_unparseable_budget_falls_back_to_default(tmp_path):
    conv = dict(CONV)
    conv["word_budget"] = "about seventy words"
    d = run(tmp_path, payload=doc([board(script=words(40), declared=40)], conv=conv))
    assert d["convention"]["word_budget"] == list(cli.DEFAULT_BUDGET)
    assert "A1" in laws(d)


# --- multi-file merge --------------------------------------------------------


def test_merge_of_two_files_aggregates_and_stays_clean(tmp_path):
    a = write(tmp_path, "a.json", doc([board("a1")]))
    b = write(tmp_path, "b.json", doc([board("b1")]))
    d = cli.merge([cli.analyse(str(a)), cli.analyse(str(b))])
    assert d["census"]["storyboards"] == 2
    assert d["files"] == sorted([str(a), str(b)])
    assert d["rc"] == 0


def test_merge_propagates_an_error_from_one_file(tmp_path):
    a = write(tmp_path, "a.json", doc([board("a1")]))
    b = write(tmp_path, "b.json", doc([board("b1", script=words(96), declared=61)]))
    d = cli.merge([cli.analyse(str(a)), cli.analyse(str(b))])
    assert d["rc"] == 1
    assert {"N1", "N2"} <= set(errors(d))


def test_merge_of_one_file_is_identity(tmp_path):
    p = write(tmp_path)
    assert cli.merge([cli.analyse(str(p))]) == cli.analyse(str(p))


# --- determinism & output ----------------------------------------------------


def test_two_runs_are_byte_identical(tmp_path):
    payload = doc([board("x", script=words(96), declared=61), board("y")])
    a = json.dumps(run(tmp_path, payload=payload), sort_keys=True)
    b = json.dumps(run(tmp_path, payload=payload), sort_keys=True)
    assert a == b


def test_findings_sorted_by_file_id_law_detail(tmp_path):
    payload = doc([board("z", script=words(96), declared=61),
                   board("a", script=words(40), declared=40)])
    fs = run(tmp_path, payload=payload)["findings"]
    assert [(f["id"], f["law"], f["detail"]) for f in fs] == \
        sorted((f["id"], f["law"], f["detail"]) for f in fs)


def test_json_and_md_written_and_match_schema(tmp_path, capsys):
    p = write(tmp_path)
    j = tmp_path / "o.json"
    m = tmp_path / "o.md"
    rc = cli.main([str(p), "--json-out", str(j), "--md-out", str(m), "--quiet"])
    assert rc == 0
    assert json.loads(j.read_text(encoding="utf-8"))["schema"] == cli.SCHEMA
    assert "Errors (0)" in m.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""


def test_negative_tolerance_is_rc_2(tmp_path, capsys):
    assert cli.main([str(write(tmp_path)), "--tolerance", "-1"]) == 2


def test_laws_table_documents_every_emitted_law(tmp_path):
    payload = doc([board("x", script=words(96), declared=61),
                   board("y", script="", declared=0),
                   board("z", script=words(40), declared=40)])
    d = run(tmp_path, payload=payload)
    for f in d["findings"]:
        assert f["law"] in cli.LAWS
        assert f["law"] in d["laws"]


# --- live corpus -------------------------------------------------------------


def test_live_storyboard_corpus_is_clean():
    """The four shipped storyboard files must audit clean at rc 0."""
    root = Path(__file__).resolve().parents[1] / "notes"
    files = sorted(str(p) for p in root.glob("video-storyboard*-30s.json"))
    assert len(files) == 4, files
    d = cli.merge([cli.analyse(f) for f in files])
    assert d["rc"] == 0, d["findings"]
    assert d["census"]["storyboards"] == 13
    assert d["census"]["words_total"] == 825
    assert d["census"]["windows_unparsed"] == 0
