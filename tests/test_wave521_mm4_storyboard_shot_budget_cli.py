"""Wave 521 (mm4): storyboard_shot_budget_cli — shot-sum + on-screen CPS/CPL.

Offline, stdlib, tmp_path only. Run:
  TMPDIR=/home/jonathon/scratch/wave48-tmp /usr/bin/python3 -m pytest \
      --noconftest -q -p no:cacheprovider \
      tests/test_wave521_mm4_storyboard_shot_budget_cli.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import storyboard_shot_budget_cli as m  # noqa: E402

CLEAN = REPO / "tools" / "storyboard_shot_budget_examples" / "clean.json"
DEFECTIVE = (REPO / "tools" / "storyboard_shot_budget_examples"
             / "defective.json")


def run(argv, capsys):
    rc = m.main([str(a) for a in argv])
    out = capsys.readouterr().out
    payload = None
    if out.strip().startswith("{"):
        payload = json.loads(out)
    return rc, payload


def manifest(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def laws(payload):
    return [f["law"] for f in payload["findings"]]


def detail_of(payload, law):
    return [f["detail"] for f in payload["findings"] if f["law"] == law]


def board(shots, duration_s=30.0):
    return {"storyboards": [{"id": "b", "duration_s": duration_s,
                             "shot_list": shots}]}


# ---------- bundled examples -----------------------------------------------

def test_bundled_clean_rc0(capsys):
    rc, p = run(["--files", CLEAN, "--json"], capsys)
    assert rc == 0
    assert p["errors"] == 0 and p["advisories"] == 0 and p["clean"]
    entry = p["entries"][0]
    assert entry["sum_s"] == 30.0 and entry["total_s"] == 30.0
    assert entry["shots"] == 6 and entry["max_cps"] <= 17.0


def test_bundled_defective_laws(capsys):
    rc, p = run(["--files", DEFECTIVE, "--json"], capsys)
    assert rc == 1
    assert sorted(set(laws(p))) == ["A1", "A2", "A3", "A4", "C1", "C2",
                                    "S1", "S2"]
    assert p["errors"] == 5


def test_bundled_defective_entry_facts(capsys):
    rc, p = run(["--files", DEFECTIVE, "--json"], capsys)
    by = {e["id"]: e for e in p["entries"]}
    assert by["broken-sum"]["sum_s"] == 21.0
    assert by["broken-sum"]["total_s"] == 30.0
    assert by["no-durations"]["sum_s"] is None
    assert by["no-declared-total"]["total_s"] is None
    assert by["no-shot-list"]["shots"] == 0


# ---------- S1 shot-sum parity ----------------------------------------------

def test_s1_deficit(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "window_s": "0.0-6.0"},
        {"shot": 2, "window_s": "6.0-12.0"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["S1", "A3"]
    assert "12.00s of a declared 30.00s" in detail_of(p, "S1")[0]
    assert "18.00s unowned" in detail_of(p, "S1")[0]


def test_s1_overflow(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 40.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S1" in laws(p)
    assert "OVER the declared" in detail_of(p, "S1")[0]


def test_s1_within_tolerance_passes(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": 15.0}, {"shot": 2, "dur_s": 14.97}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and "S1" not in laws(p)


def test_tol_s_flag_widens(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 29.0}]))
    rc, p = run(["--files", f, "--tol-s", "1.5", "--json"], capsys)
    assert rc == 0 and "S1" not in laws(p)


# ---------- duration resolution ----------------------------------------------

def test_dur_key_preferred_over_window(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 15.0,
                                             "window_s": "0.0-20.0"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    # dur_s wins: sum is 15.0 (not the 20.0 window span) -> S1 vs 30.0
    assert rc == 1 and p["entries"][0]["sum_s"] == 15.0


def test_scenes_pair_resolution(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", {"title": "t", "duration_s": 30.0,
                                      "scenes": [
        {"id": "s1", "t_start": 0.0, "t_end": 15.0},
        {"id": "s2", "t_start": 15.0, "t_end": 30.0}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["shots"] == 2
    assert p["entries"][0]["sum_s"] == 30.0


def test_boolean_dur_is_unusable(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": True}, {"shot": 2, "dur_s": 30.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)
    assert "dur_s" in detail_of(p, "S2")[0]


def test_nonpositive_dur(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": 0.0}, {"shot": 2, "dur_s": 30.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)
    assert "non-positive dur_s" in detail_of(p, "S2")[0]


def test_reversed_window(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": 24.0}, {"shot": 2, "window_s": "10.0-5.0"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p) and "S1" in laws(p)


def test_malformed_window_string(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": 30.0},
        {"shot": 2, "window_s": "6 seconds"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)
    assert "window_s" in detail_of(p, "S2")[0]


def test_half_pair_nonnumeric(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", {"title": "t", "duration_s": 10.0,
                                      "scenes": [
        {"id": "s1", "t_start": 0.0, "t_end": 20.0},
        {"id": "s2", "t_start": 20.0, "t_end": "five"}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)


def test_null_dur_unusable(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": None}, {"shot": 2, "dur_s": 30.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)


def test_numeric_string_dur_unusable(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": "8"}, {"shot": 2, "dur_s": 22.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)


def test_untimed_shot_is_s2_once_a_neighbour_resolves(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "dur_s": 30.0}, {"shot": 2, "role": "cta"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "S2" in laws(p)  # blank hides an unowned gap
    assert "no duration field" in detail_of(p, "S2")[0]


def test_all_untimed_is_a1_not_s2(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([
        {"shot": 1, "role": "hook"}, {"shot": 2, "role": "cta"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and laws(p) == ["A1"]


# ---------- total resolution ---------------------------------------------------

def test_file_level_total(tmp_path, capsys):
    f = manifest(tmp_path, "s.json",
                 {"duration_s": 30.0,
                  "storyboards": [{"id": "b", "shot_list": [
                      {"shot": 1, "dur_s": 30.0}]}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["total_src"] == "file.duration_s"


def test_convention_total(tmp_path, capsys):
    f = manifest(tmp_path, "s.json",
                 {"narration_convention": {"duration_s": 30.0},
                  "storyboards": [{"id": "b", "shot_list": [
                      {"shot": 1, "dur_s": 30.0}]}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0
    assert p["entries"][0]["total_src"] == "narration_convention.duration_s"


def test_board_total_beats_file_total(tmp_path, capsys):
    f = manifest(tmp_path, "s.json",
                 {"duration_s": 99.0,
                  "storyboards": [{"id": "b", "duration_s": 30.0,
                                   "shot_list": [{"shot": 1,
                                                  "dur_s": 30.0}]}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0
    assert p["entries"][0]["total_src"] == "board.duration_s"


def test_bad_board_total_blocks_file_fallback(tmp_path, capsys):
    f = manifest(tmp_path, "s.json",
                 {"duration_s": 30.0,
                  "storyboards": [{"id": "b", "duration_s": -3.0,
                                   "shot_list": [{"shot": 1,
                                                  "dur_s": 30.0}]}]})
    rc, p = run(["--files", f, "--json"], capsys)
    # a declared-but-broken board total must NOT silently fall back
    assert rc == 0 and "A1" in laws(p)


def test_no_total_is_a1(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", {"storyboards": [{"id": "b",
                                                       "shot_list": [
        {"shot": 1, "dur_s": 30.0}]}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and "A1" in laws(p)
    assert "parity undecidable" in detail_of(p, "A1")[0]


# ---------- C1/C2/A4 on-screen copy ---------------------------------------------

def test_c1_over_ceiling(tmp_path, capsys):
    easy = "x" * 30 + "\n" + "x" * 30 + "\n" + "x" * 30  # 90ch/30s = 3 CPS
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 30.0, "on_screen": easy}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0  # readable: only A2/A3 rhythm advisories
    hard = "y" * 20 + "\n" + "y" * 9  # 30 chars over 1.0s = 30.0 CPS
    f2 = manifest(tmp_path, "t.json", board(
        [{"shot": 1, "dur_s": 1.0, "on_screen": hard},
         {"shot": 2, "dur_s": 29.0}]))
    rc, p = run(["--files", f2, "--json"], capsys)
    assert rc == 1 and "C1" in laws(p) and "C2" not in laws(p)
    assert "1.5s to read" in detail_of(p, "C1")[0]  # 30 chars / 20 CPS


def test_a4_band_between_warn_and_max(tmp_path, capsys):
    text = "y" * 27 + "\n" + "y" * 28  # 55 chars / 3.0s = 18.3 CPS
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 3.0, "on_screen": text},
         {"shot": 2, "dur_s": 27.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and "A4" in laws(p) and "C1" not in laws(p)


def test_cps_max_flag_moves_the_bar(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 1.0, "on_screen": "z" * 30},
         {"shot": 2, "dur_s": 29.0}]))
    rc, p = run(["--files", f, "--cps-max", "40", "--cps-warn", "39",
                 "--json"], capsys)
    assert rc == 0 and "C1" not in laws(p)


def test_c2_multiline_longest_line(tmp_path, capsys):
    text = "short\n" + "q" * 43
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 30.0, "on_screen": text}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "C2" in laws(p)
    assert "43 chars" in detail_of(p, "C2")[0]


def test_cpl_max_flag(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 30.0, "on_screen": "w" * 43}]))
    rc, p = run(["--files", f, "--cpl-max", "60", "--json"], capsys)
    assert rc == 0 and "C2" not in laws(p)


def test_cpl_exactly_42_ok(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 30.0, "on_screen": "v" * 42}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0


def test_burnin_key_reads_copy(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 1.0, "burn_in": "u" * 40},
         {"shot": 2, "dur_s": 29.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "C1" in laws(p)


def test_whitespace_only_copy_ignored(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 30.0, "on_screen": "   "}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["chars"] == 0


def test_cps_on_window_resolved_shot(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "window_s": "0.0-5.0", "on_screen": "a" * 130},
         {"shot": 2, "window_s": "5.0-30.0"}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "C1" in laws(p)


def test_copy_on_unresolved_shot_skips_cps(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 30.0},
         {"shot": 2, "dur_s": "x", "on_screen": "b" * 300}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "C1" not in laws(p) and "S2" in laws(p)


# ---------- A2 / A3 -----------------------------------------------------------

def test_a2_over_max_shot(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 7.0}, {"shot": 2, "dur_s": 23.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and laws(p).count("A2") == 2  # 7.0 AND 23.0 both over 6.0
    assert "7.00s" in detail_of(p, "A2")[0]


def test_exactly_max_shot_ok(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 6.0}, {"shot": 2, "dur_s": 6.0},
         {"shot": 3, "dur_s": 6.0}, {"shot": 4, "dur_s": 6.0},
         {"shot": 5, "dur_s": 6.0}, {"shot": 6, "dur_s": 6.0}],
        duration_s=36.0))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and not laws(p)  # 6.0 == --max-shot-s, not over it


def test_max_shot_flag(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 7.0}, {"shot": 2, "dur_s": 23.0}]))
    rc, p = run(["--files", f, "--max-shot-s", "25", "--json"], capsys)
    assert rc == 0 and "A2" not in laws(p)


def test_a3_low_shot_count(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and "A3" in laws(p)


def test_a3_suppressed_under_band(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 10.0}],
                                           duration_s=10.0))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and "A3" not in laws(p)


def test_a3_flag_min_shots(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": i + 1, "dur_s": 7.5} for i in range(4)]))
    rc, p = run(["--files", f, "--min-shots", "4", "--json"], capsys)
    assert rc == 0 and "A3" not in laws(p)


# ---------- X1 / gating ---------------------------------------------------------

def test_x1_non_object_shot(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(["just a description",
                                            {"shot": 1, "dur_s": 30.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "X1" in laws(p)


def test_x1_non_object_board(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", {"storyboards": ["oops"]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "X1" in laws(p)


def test_x1_explicit_unshaped_file(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {"budget": {"a": 1}})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]
    assert "not a storyboard-shaped manifest" in detail_of(p, "X1")[0]


def test_sweep_skips_unshaped(tmp_path, capsys):
    manifest(tmp_path, "p.json", {"budget": {"a": 1}})
    manifest(tmp_path, "b.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["sources"] == 2 and p["audited"] == 1
    assert p["skipped"] == 1


def test_string_shot_list_is_not_shaped(tmp_path, capsys):
    manifest(tmp_path, "d.json", {"shots": ["intro", "outro"]})
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["audited"] == 0 and p["skipped"] == 1


def test_nested_scene_dict_is_shaped(tmp_path, capsys):
    manifest(tmp_path, "n.json", {"meta": {"x": 1}, "scenes":
                                  [{"id": "s", "t_start": 0.0,
                                    "t_end": 30.0}]})
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert p["audited"] == 1 and p["entries"][0]["total_s"] is None
    assert rc == 0 and "A1" in laws(p)  # sum 30, no declared runtime


def test_sweep_bad_json_is_skipped(tmp_path, capsys):
    (tmp_path / "broken.json").write_text("{nope", encoding="utf-8")
    manifest(tmp_path, "ok.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["sources"] == 2 and p["skipped"] == 1


def test_explicit_unreadable_rc2(tmp_path, capsys):
    rc, _ = run(["--files", tmp_path / "missing.json", "--json"], capsys)
    assert rc == 2


def test_explicit_broken_json_rc2(tmp_path, capsys):
    f = tmp_path / "broken.json"
    f.write_text("{nope", encoding="utf-8")
    rc, _ = run(["--files", f, "--json"], capsys)
    assert rc == 2


def test_no_inputs_rc2(capsys):
    rc, _ = run(["--json"], capsys)
    assert rc == 2


def test_empty_root_rc2(tmp_path, capsys):
    rc, _ = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 2


def test_nonexistent_root_note(tmp_path, capsys):
    manifest(tmp_path, "ok.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, p = run(["--root", tmp_path, "--root", tmp_path / "ghost",
                 "--json"], capsys)
    assert rc == 0 and any("missing root" in n for n in p["notes"])


# ---------- flag validation -----------------------------------------------------

def test_inverted_cps_bands_rc2(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, _ = run(["--files", f, "--cps-warn", "25", "--cps-max", "20",
                 "--json"], capsys)
    assert rc == 2


def test_negative_tol_rc2(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, _ = run(["--files", f, "--tol-s", "-1", "--json"], capsys)
    assert rc == 2


def test_zero_cps_max_rc2(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, _ = run(["--files", f, "--cps-max", "0", "--json"], capsys)
    assert rc == 2


def test_zero_min_shots_rc2(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, _ = run(["--files", f, "--min-shots", "0", "--json"], capsys)
    assert rc == 2


# ---------- rc policy / outputs ---------------------------------------------------

def test_strict_advisories_flips_rc(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 8.0}, {"shot": 2, "dur_s": 22.0}]))
    rc, _ = run(["--files", f, "--strict-advisories", "--json"], capsys)
    assert rc == 1


def test_advisories_default_rc0(tmp_path, capsys):
    f = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 8.0}, {"shot": 2, "dur_s": 22.0}]))
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["advisories"] > 0 and p["errors"] == 0


def test_out_and_json_out_files(tmp_path, capsys):
    src = manifest(tmp_path, "s.json", board(
        [{"shot": 1, "dur_s": 8.0}, {"shot": 2, "dur_s": 22.0}]))
    out = tmp_path / "r.md"
    jout = tmp_path / "r.json"
    rc, _ = run(["--files", src, "--out", out, "--json-out", jout,
                 "--quiet"], capsys)
    assert rc == 0
    assert "shot-budget + on-screen copy audit" in out.read_text()
    payload = json.loads(jout.read_text())
    assert payload["schema"] == "l3-portfolio/storyboard-shot-budget/v1"
    assert payload["findings"]


def test_output_inside_root_refused(tmp_path, capsys):
    manifest(tmp_path, "s.json", board([{"shot": 1, "dur_s": 30.0}]))
    rc, _ = run(["--root", tmp_path, "--out", tmp_path / "r.md",
                 "--json"], capsys)
    assert rc == 2


def test_protected_tree_refused(capsys):
    rc, _ = run(["--root", "/home/jonathon/ZWork", "--json"], capsys)
    assert rc == 3
    rc, _ = run(["--files", "/home/jonathon/Probate/x.json", "--json"],
                capsys)
    assert rc == 3
    rc, _ = run(["--root", "/tmp", "--out",
                 "/home/jonathon/ZWork/o.md", "--json"], capsys)
    assert rc == 3


def test_protected_prefix_not_substring(capsys):
    rc, _ = run(["--root", "/home/jonathon/ZWorkshop-nonexistent",
                 "--json"], capsys)
    assert rc == 2  # no inputs found — the guard did NOT trip


# ---------- determinism / live corpus ----------------------------------------------

def test_byte_determinism(tmp_path, capsys):
    manifest(tmp_path, "a.json", board([{"shot": 1, "dur_s": 20.0},
                                        {"shot": 2, "dur_s": 10.0}]))
    manifest(tmp_path, "b.json", board([{"shot": 1, "dur_s": 30.0}]))
    _, p1 = run(["--root", tmp_path, "--json"], capsys)
    _, p2 = run(["--root", tmp_path, "--json"], capsys)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)


def test_live_notes_boards_sum_clean(capsys):
    rc, p = run(["--root", REPO / "notes", "--json"], capsys)
    assert rc == 1  # live C2 line-length findings, zero sum errors
    assert all(f["law"] == "C2" for f in p["findings"]
               if f["level"] == "error")
    live = [e for e in p["entries"]
            if "storyboard" in e["file"] or "storyboards" in e["file"]]
    assert live and all(e["sum_s"] == 30.0 and e["total_s"] == 30.0
                        for e in live)


def test_live_storyboard_example_shape(capsys):
    rc, p = run(["--files", REPO / "tools" / "storyboard_example.json",
                 "--json"], capsys)
    assert rc == 1 and p["entries"][0]["sum_s"] == 30.0
    assert p["entries"][0]["total_src"] == "board.duration_s"
    assert "C2" in laws(p)  # the 43-char line: 1 over the Netflix cap


def test_narration_pacing_does_not_see_copy(capsys):
    # incumbency witness: this CLI's C1/C2 fire on data narration_pacing
    # never reads (it has no on_screen awareness at all)
    src = (REPO / "tools" / "storyboard_shot_budget_examples"
           / "defective.json")
    rc, p = run(["--files", src, "--json"], capsys)
    text = (REPO / "scripts" / "narration_pacing_cli.py").read_text()
    assert "on_screen" not in text
    assert rc == 1 and "C1" in laws(p)


# ---------- unit probes -------------------------------------------------------------

def test_shot_duration_unit():
    assert m.shot_duration({"dur_s": 5}) == (5.0, "dur")
    assert m.shot_duration({"window_s": "1.5-4.0"}) == (2.5, "window")
    assert m.shot_duration({"t_start": 2, "t_end": 9}) == (7.0, "pair")
    assert m.shot_duration({}) == (None, "none")
    assert m.shot_duration({"dur_s": float("nan")}) == (None, "bad:dur_s")
    assert m.shot_duration({"window_s": 5}) == (None, "none")


def test_file_is_shaped_unit():
    assert not m.file_is_shaped([])
    assert not m.file_is_shaped({"x": 1})
    assert not m.file_is_shaped({"storyboards": []})
    assert m.file_is_shaped({"storyboards": ["scalar-board"]})
    assert m.file_is_shaped({"scenes": [{"t_start": 0}]})
    assert not m.file_is_shaped({"scenes": ["a", "b"]})


def test_text_and_label_unit():
    assert m.shot_text({"on_screen": "a", "burn_in": "b"}) == "a"
    assert m.shot_text({"burn_in": "b"}) == "b"
    assert m.shot_text({"visual": "b"}) == ""
    assert m._label_of({"role": "hook"}, 0) == "hook"
    assert m._label_of({"shot": 3}, 0) == "shot=3"
    assert m._label_of({}, 7) == "shot[7]"
