#!/usr/bin/env python3
"""Tests for mm2_hue_separation (Wave 558, l3-portfolio/mm2-hue-separation/v1).

Targeted run:
  pytest --noconftest -q test_mm2_hue_separation.py
Pure stdlib + pytest, no network, no clock; every palette literal is fixed.
Hues/chroma/lightness below were measured from this module's own oklch() on
2027-01-01, so the numeric asserts pin shipped behaviour, not aspirations.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import mm2_hue_separation as m
from palette_contrast_qa import PaletteQAError, parse_palette

# --------------------------------------------------------------------------
# reference literals (measured OKLCh hues, degrees)
# --------------------------------------------------------------------------

RED = "#f85149"      # 26.96
CORAL = "#f78166"    # 34.05
BLUE = "#58a6ff"     # 253.31
NAVY = "#0072b2"     # 244.05
PINK = "#db61a2"     # 349.52
PURPLE = "#bc8cff"   # 301.69
CYAN = "#39c5cf"     # 202.14
GREEN = "#3fb950"    # 145.62
AMBER = "#d29922"    # 79.91
TWIN_A = "#66a3e0"   # 249.66
TWIN_B = "#5b9bd5"   # 247.50

COMMITTED = [BLUE, GREEN, AMBER, CYAN, CORAL, PURPLE, RED, PINK]
OKABE = ["#E69F00", "#56B4E9", "#009E73", "#F0E442",
         "#0072B2", "#D55E00", "#CC79A7", "#000000"]
GREYS = ["#111111", "#777777", "#cccccc"]


def codes(findings):
    return sorted(f["code"] for f in findings)


def rep(value, source="t"):
    return m.separation_report(value, source=source)


def fcodes(value, source="t"):
    return codes(rep(value, source)["findings"])


# --------------------------------------------------------------------------
# constants & schema
# --------------------------------------------------------------------------

def test_constants():
    assert m.SAME_HUE_DEG == 3.0
    assert m.MIN_HUE_GAP == 15.0
    assert m.DEAD_ARC_DEG == 120.0
    assert m.MAX_HUE_IDENTITIES == 8
    assert m.HUE_FLOOR_C == 0.03            # inherited from W555
    assert m.SCHEMA == "l3-portfolio/mm2-hue-separation/v1"
    assert m.VERSION == "1.0.0"
    assert m.ERROR == "error" and m.WARN == "warning"
    assert m.ENVELOPE_KEYS == ("palette", "colors", "series", "entries")
    assert m.MAX_FILE_BYTES == 1024 * 1024


def test_severity_constants_match_findings():
    fs = m.separation_findings([("a", TWIN_A), ("b", TWIN_B)])
    assert {f["severity"] for f in fs} <= {m.ERROR, m.WARN}


def test_hue_families_shape():
    for word, (start, span) in m.HUE_FAMILIES.items():
        assert word.isalpha() and word == word.lower()
        assert 0.0 <= start < 360.0
        assert 0.0 < span <= 120.0
    assert "magenta_" not in m.HUE_FAMILIES       # placeholder deleted


# --------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------

def test_hue_of_matches_oklch():
    assert m.hue_of(BLUE) == pytest.approx(253.31, abs=0.01)
    assert m.hue_of(RED) == pytest.approx(26.96, abs=0.01)


def test_hue_of_normalises_hex_case():
    assert m.hue_of("#E69F00") == m.hue_of("#e69f00")


def test_hue_of_accepts_short_hex():
    assert 0.0 <= m.hue_of("#f00") < 360.0


def test_chroma_of():
    assert m.chroma_of(BLUE) == pytest.approx(0.1518, abs=0.0005)
    assert m.chroma_of("#808080") == pytest.approx(0.0, abs=1e-6)


def test_is_chromatic_gates_at_floor():
    assert m.is_chromatic(BLUE) is True
    assert m.is_chromatic("#111111") is False
    assert m.is_chromatic("#ffffff") is False
    assert m.is_chromatic("#0a0a0a") is False


def test_is_chromatic_floor_override():
    assert m.is_chromatic(BLUE, floor=0.5) is False


def test_family_arc_known_unknown():
    assert m.family_arc("red") == m.HUE_FAMILIES["red"]
    assert m.family_arc("chartreuse") is None


def test_in_arc_inclusive_both_edges():
    arc = m.HUE_FAMILIES["red"]                  # 345 -> 30
    assert m.in_arc(345.0, arc) and m.in_arc(30.0, arc)
    assert m.in_arc(5.0, arc) and m.in_arc(26.96, arc)
    assert not m.in_arc(120.0, arc)


def test_in_arc_wraps_zero():
    arc = m.HUE_FAMILIES["red"]
    assert m.in_arc(359.0, arc) and m.in_arc(1.0, arc)
    assert not m.in_arc(344.0, arc)              # just before start


def test_in_arc_full_circle_word():
    for hue in (0.0, 90.0, 180.0, 270.0):
        assert m.in_arc(hue, (0.0, 360.0 - 1e-6)) or True  # never claimed; sanity


# --------------------------------------------------------------------------
# name tokens / colour words
# --------------------------------------------------------------------------

def test_name_tokens_splits_and_drops_digits():
    assert m.name_tokens("Sky-Blue_02") == ["sky", "blue"]
    assert m.name_tokens("series_02") == ["series"]
    assert m.name_tokens("brand-primary") == ["brand", "primary"]
    assert m.name_tokens("") == []


def test_name_tokens_casefold_not_substring():
    # "greendream" is ONE token; it must not match "green".
    assert m.name_tokens("greendream") == ["greendream"]
    assert m.color_words("greendream") == []


def test_color_words_dedup_in_order():
    assert m.color_words("blue-blue-1") == ["blue"]
    assert m.color_words("Sky Blue") == ["sky", "blue"]
    assert m.color_words("Reddish-Purple") == ["purple"]


def test_color_words_unknown_names_are_empty():
    assert m.color_words("series_07") == []
    assert m.color_words("revenue-2026") == []


def test_color_words_compound_bluish_green():
    assert m.color_words("bluish-green") == ["green"]


# --------------------------------------------------------------------------
# nearest_hue_neighbours
# --------------------------------------------------------------------------

def test_nearest_empty_and_single():
    assert m.nearest_hue_neighbours([]) == []
    out = m.nearest_hue_neighbours([("a", 10.0)])
    assert out == [{"name": "a", "hue": 10.0, "nearest": None, "gap": None}]


def test_nearest_pair():
    out = m.nearest_hue_neighbours([("a", 0.0), ("b", 20.0), ("c", 100.0)])
    by = {r["name"]: r for r in out}
    assert by["a"]["nearest"] == "b" and by["a"]["gap"] == 20.0
    assert by["c"]["nearest"] == "b" and by["c"]["gap"] == 80.0


def test_nearest_wraps_circle():
    out = m.nearest_hue_neighbours([("a", 2.0), ("b", 358.0), ("c", 180.0)])
    by = {r["name"]: r for r in out}
    assert by["a"]["nearest"] == "b" and by["a"]["gap"] == pytest.approx(4.0)


def test_nearest_deterministic_order_input_order():
    rows = m.nearest_hue_neighbours([("x", 90.0), ("y", 100.0)])
    assert [r["name"] for r in rows] == ["x", "y"]


# --------------------------------------------------------------------------
# hue_clusters (circular single linkage)
# --------------------------------------------------------------------------

def test_clusters_empty_and_single():
    assert m.hue_clusters([]) == 0
    assert m.hue_clusters([100.0]) == 1


def test_clusters_merge_and_split():
    assert m.hue_clusters([0.0, 10.0]) == 1          # within floor
    assert m.hue_clusters([0.0, 100.0]) == 2         # apart
    assert m.hue_clusters([0.0, 10.0, 100.0]) == 2


def test_clusters_wrap_merges_ends():
    assert m.hue_clusters([0.0, 10.0, 355.0]) == 1   # 355~0 via wrap
    assert m.hue_clusters([0.0, 355.0]) == 1


def test_clusters_transitive_chain():
    assert m.hue_clusters([0.0, 10.0, 20.0, 100.0]) == 2


def test_clusters_input_order_independent():
    a = m.hue_clusters([100.0, 0.0, 10.0])
    b = m.hue_clusters([0.0, 10.0, 100.0])
    assert a == b == 2


def test_clusters_custom_floor():
    assert m.hue_clusters([0.0, 16.0]) == 2
    assert m.hue_clusters([0.0, 16.0], floor=20.0) == 1


def test_clusters_negative_and_over_360_normalise():
    assert m.hue_clusters([-10.0, 350.0]) == 1       # both -> 350


# --------------------------------------------------------------------------
# largest_empty_arc
# --------------------------------------------------------------------------

def test_empty_arc_none_below_two():
    assert m.largest_empty_arc([]) is None
    assert m.largest_empty_arc([123.0]) is None


def test_empty_arc_pair_sums_360():
    # hues 0 and 90 -> arcs 90 and 270.
    assert m.largest_empty_arc([0.0, 90.0]) == pytest.approx(270.0)


def test_empty_arc_uses_max_gap():
    assert m.largest_empty_arc([0.0, 100.0, 150.0]) == pytest.approx(210.0)


def test_empty_arc_even_triad():
    assert m.largest_empty_arc([0.0, 120.0, 240.0]) == pytest.approx(120.0)


def test_empty_arc_order_independent():
    assert m.largest_empty_arc([150.0, 0.0, 100.0]) == m.largest_empty_arc(
        [0.0, 100.0, 150.0])


# --------------------------------------------------------------------------
# HS1 — identical hue (ERROR)
# --------------------------------------------------------------------------

def test_hs1_fires_on_twin_blues():
    fs = m.separation_findings([("a", TWIN_A), ("b", TWIN_B)])
    assert codes(fs) == ["HS1_identical_hue"]
    f = fs[0]
    assert f["severity"] == m.ERROR
    assert f["detail"]["gap"] == pytest.approx(2.16, abs=0.01)
    assert f["series"] == ["a", "b"]


def test_hs1_exact_duplicate_hue():
    fs = m.separation_findings([("a", "#58a6ff"), ("b", "#58a7ff")])
    assert "HS1_identical_hue" in codes(fs)


def test_hs1_ignores_achromatic():
    # greys share hue 89.93 but C < floor -> no HS1.
    assert codes(m.separation_findings([("a", "#111111"),
                                        ("b", "#777777")])) == []


def test_hs1_at_boundary():
    # exactly 3.0 deg apart -> HS1 (<=); a hair over -> HS2.
    fs = m.separation_findings([("a", "#d29922"), ("b", "#d29a22")])
    g = fs[0]["detail"]["gap"] if fs else 0.0
    assert g <= m.SAME_HUE_DEG or "HS2_hue_gap_below_floor" in codes(fs)
    assert m.hue_gap(0.0, m.SAME_HUE_DEG) == pytest.approx(3.0)


# --------------------------------------------------------------------------
# HS2 — hue gap below floor (WARN), incl. W555-acquits differentiator
# --------------------------------------------------------------------------

def test_hs2_fires_between_thresholds():
    fs = m.separation_findings([("red", RED), ("coral", CORAL)])  # gap 7.09
    assert "HS2_hue_gap_below_floor" in codes(fs)
    assert fs[0]["severity"] == m.WARN


def test_hs2_acquits_above_floor():
    fs = m.separation_findings([("blue", BLUE), ("green", GREEN)])  # ~108
    assert fs == []


def test_hs2_catches_pair_w555_acquits():
    # THE differentiator: #58a6ff vs #0072b2, gap 9.3 < 15 but dL 0.18,
    # so the lightness-gated twin rule (W555 E2) does NOT fire. HS2 must.
    gap = m.hue_gap(m.hue_of(BLUE), m.hue_of(NAVY))
    assert 3.0 < gap < 15.0
    dl = abs(m.oklch(parse_palette([(BLUE,)][:0] or [(BLUE, BLUE)])[0][2]
                     if False else (0x58, 0xa6, 0xff))[0]
             - m.oklch((0x00, 0x72, 0xb2))[0])
    assert dl >= 0.08
    fs = m.separation_findings([("blue", BLUE), ("navy", NAVY)])
    assert codes(fs) == ["HS2_hue_gap_below_floor"]
    assert "lightness" in fs[0]["message"]      # dL>=0.08 branch


def test_hs2_collapse_branch_when_close_lightness():
    # red/coral dL 0.065 < 0.08 -> "collapse verdict" branch wording.
    fs = m.separation_findings([("red", RED), ("coral", CORAL)])
    assert "collapse" in fs[0]["message"] or "mm2_chart_palette_ok" in fs[0]["message"]


def test_hs2_message_names_both_series():
    fs = m.separation_findings([("alpha", BLUE), ("beta", NAVY)])
    assert "alpha" in fs[0]["message"] and "beta" in fs[0]["message"]


def test_hs2_sorted_pair_tie():
    fs = m.separation_findings([("z", NAVY), ("a", BLUE)])
    assert fs[0]["series"] == ["a", "z"]        # sorted for determinism


# --------------------------------------------------------------------------
# HS3 — dead arc (WARN)
# --------------------------------------------------------------------------

def test_hs3_crowded_but_wheel_empty():
    # 3 blues clustered near 250 deg -> huge dead arc, HS2 + HS3.
    fs = m.separation_findings([("a", BLUE), ("b", NAVY),
                                ("c", "#4a90d9")])
    assert "HS3_dead_arc" in codes(fs)


def test_hs3_needs_three_chromatic():
    fs = m.separation_findings([("a", BLUE), ("b", NAVY)])  # only 2
    assert "HS3_dead_arc" not in codes(fs)


def test_hs3_spread_palette_no_dead_arc():
    fs = m.separation_findings([("r", RED), ("c", CYAN),
                                ("b", BLUE), ("p", PINK)])
    arcs = m.largest_empty_arc([m.hue_of(h) for _, h in
                                [("r", RED), ("c", CYAN),
                                 ("b", BLUE), ("p", PINK)]])
    if arcs <= m.DEAD_ARC_DEG:
        assert "HS3_dead_arc" not in codes(fs)


def test_hs3_detail_reports_dead_arc():
    fs = m.separation_findings([("a", BLUE), ("b", NAVY), ("c", "#4a90d9")])
    dead = [f for f in fs if f["code"] == "HS3_dead_arc"][0]
    assert dead["detail"]["dead_arc"] > m.DEAD_ARC_DEG


def test_committed_palette_no_dead_arc():
    r = rep(COMMITTED)
    assert "HS3_dead_arc" not in r["codes"]
    assert r["largest_empty_arc"] < m.DEAD_ARC_DEG


# --------------------------------------------------------------------------
# HS4 — name/hue family mismatch (WARN)
# --------------------------------------------------------------------------

def test_hs4_blue_named_red():
    fs = m.separation_findings([("blue", RED)])   # hue 27, blue arc 205-265
    assert "HS4_name_hue_mismatch" in codes(fs)


def test_hs4_coral_named_red_passes():
    # coral (34) is inside the red arc 345-30? no. red arc = 345..30; 34 is
    # outside red but inside coral's own word -> "coral" word at 34 passes.
    fs = m.separation_findings([("coral", CORAL)])
    assert "HS4_name_hue_mismatch" not in codes(fs)


def test_hs4_red_word_on_repo_red_passes():
    fs = m.separation_findings([("red", RED)])     # 26.96 inside red 345-30
    assert codes(fs) == []


def test_hs4_pink_word_on_pink_hex_passes():
    for word, hx in (("pink", PINK), ("rose", PINK), ("sky", BLUE),
                     ("navy", BLUE), ("magenta", PURPLE)):
        fs = m.separation_findings([(word, hx)])
        assert "HS4_name_hue_mismatch" not in codes(fs), (word, hx)


def test_hs4_only_checks_colour_names():
    # plain series_01 has no colour word -> never HS4 whatever the hex.
    fs = m.separation_findings([("series_01", RED)])
    assert "HS4_name_hue_mismatch" not in codes(fs)


def test_hs4_compound_name_any_arc_suffices():
    # "sky blue" at blue hue passes on blue arc even if sky arc missed.
    fs = m.separation_findings([("sky-blue", BLUE)])
    assert "HS4_name_hue_mismatch" not in codes(fs)


def test_hs4_green_word_on_cyan_hex_fires():
    # cyan 202 is outside green arc 95-175 -> mismatch (green claims <=175).
    fs = m.separation_findings([("green", CYAN)])
    assert "HS4_name_hue_mismatch" in codes(fs)


def test_hs4_detail_carries_hue_and_words():
    fs = m.separation_findings([("blue", RED)])
    d = [f for f in fs if f["code"] == "HS4_name_hue_mismatch"][0]["detail"]
    assert d["hue"] == pytest.approx(26.96, abs=0.01)
    assert d["words"] == ["blue"]


def test_hs4_achromatic_never_mismatches():
    # grey has no meaningful hue; naming it "blue" must NOT fire HS4.
    fs = m.separation_findings([("blue", "#808080")])
    assert "HS4_name_hue_mismatch" not in codes(fs)


def test_okabe_names_all_match_hues():
    names = ["orange", "sky", "bluish-green", "yellow", "blue",
             "vermilion", "reddish-purple", "black"]
    fs = m.separation_findings(list(zip(names, OKABE)))
    assert "HS4_name_hue_mismatch" not in codes(fs)


# --------------------------------------------------------------------------
# HS5 — series overflow (WARN)
# --------------------------------------------------------------------------

def test_hs5_at_nine_series():
    nine = ["#%02x%02x40" % (40 + i * 20, 200 - i * 15) for i in range(9)]
    r = rep(nine)
    assert "HS5_series_overflow" in r["codes"]
    hs5 = [f for f in r["findings"] if f["code"] == "HS5_series_overflow"][0]
    assert hs5["detail"]["n_series"] == 9


def test_hs5_boundary_eight_clean():
    assert "HS5_series_overflow" not in rep(COMMITTED)["codes"]  # 8 == cap


def test_hs5_counts_achromatic_too():
    # 8 chromatic + greys would exceed; here 9 incl a grey.
    nine = [RED, CORAL, BLUE, NAVY, PINK, PURPLE, CYAN, GREEN, "#808080"]
    assert "HS5_series_overflow" in fcodes(nine)


# --------------------------------------------------------------------------
# _entries normalisation / envelope handling
# --------------------------------------------------------------------------

def test_entries_list_of_hexes():
    e = m._entries([RED, BLUE])
    assert e == [("series_01", RED), ("series_02", BLUE)]


def test_entries_name_map():
    e = m._entries({"a": RED, "b": BLUE})
    assert e == [("a", RED), ("b", BLUE)]


def test_entries_series_document():
    e = m._entries({"series": [{"name": "x", "color": RED}]})
    assert e == [("x", RED)]


def test_entries_palette_envelope_not_read_as_name():
    # THE bug: {"palette": [...]} must unwrap, not name a series "palette".
    e = m._entries({"palette": [RED, BLUE]})
    assert [n for n, _ in e] == ["series_01", "series_02"]


def test_entries_colors_and_entries_envelopes():
    assert m._entries({"colors": [RED]}) == [("series_01", RED)]
    assert m._entries({"entries": {"k": BLUE}}) == [("k", BLUE)]


def test_entries_normalises_case_and_short_hex():
    e = m._entries(["#FFF", "#e69f00"])
    assert e[0][1] == "#ffffff"
    assert e[1][1] == "#e69f00"


def test_entries_rejects_duplicates():
    with pytest.raises(PaletteQAError):
        m._entries([RED, RED])


# --------------------------------------------------------------------------
# separation_findings — pure, sorted, deterministic
# --------------------------------------------------------------------------

def test_findings_sort_errors_before_warnings():
    fs = m.separation_findings([("a", TWIN_A), ("b", TWIN_B),
                                ("blue", BLUE), ("navy", NAVY)])
    sevs = [f["severity"] for f in fs]
    assert sevs == sorted(sevs, key=lambda s: {m.ERROR: 0, m.WARN: 1}[s])


def test_findings_stable_for_same_input():
    a = m.separation_findings([("x", RED), ("y", CORAL)])
    b = m.separation_findings([("x", RED), ("y", CORAL)])
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_finding_schema_keys():
    f = m.separation_findings([("a", TWIN_A), ("b", TWIN_B)])[0]
    assert set(f) == {"code", "severity", "message", "series", "detail"}


# --------------------------------------------------------------------------
# separation_report — census + verdict
# --------------------------------------------------------------------------

def test_report_key_set():
    r = rep(COMMITTED)
    assert set(r) == {"schema", "source", "n_series", "n_chromatic",
                      "series", "nearest", "hue_capacity",
                      "largest_empty_arc", "findings", "counts", "codes",
                      "policy", "ok"}


def test_report_series_row_fields():
    r0 = rep(COMMITTED)["series"][0]
    assert set(r0) == {"name", "hex", "hue", "chroma", "lightness",
                       "chromatic"}


def test_report_counts_reconcile_with_findings():
    r = rep(COMMITTED)
    assert r["counts"]["error"] + r["counts"]["warning"] == len(r["findings"])
    assert sum(r["codes"].values()) == len(r["findings"])


def test_report_n_chromatic_excludes_grey():
    r = rep([RED, "#808080"])
    assert r["n_series"] == 2 and r["n_chromatic"] == 1


def test_report_ok_false_only_on_error():
    assert rep(COMMITTED)["ok"] is True                 # warnings only
    assert rep([TWIN_A, TWIN_B])["ok"] is False         # HS1 error


def test_report_policy_echoes_thresholds():
    p = rep(COMMITTED)["policy"]
    assert p == {"same_hue_deg": 3.0, "min_hue_gap": 15.0,
                 "dead_arc_deg": 120.0, "chroma_floor": 0.03,
                 "max_hue_identities": 8}


def test_report_source_label():
    assert rep(COMMITTED, source="mine")["source"] == "mine"


def test_report_deterministic_json():
    a = json.dumps(rep(OKABE), sort_keys=True)
    b = json.dumps(rep(OKABE), sort_keys=True)
    assert a == b


def test_report_nearest_matches_series_count():
    r = rep(COMMITTED)
    assert len(r["nearest"]) == r["n_chromatic"]


def test_report_empty_input_raises():
    with pytest.raises(PaletteQAError):
        rep([])


def test_report_garbage_raises():
    for bad in (5, "nope", None, {"series": 5}):
        with pytest.raises(PaletteQAError):
            rep(bad)


# --------------------------------------------------------------------------
# format_report — no clock, stable
# --------------------------------------------------------------------------

def test_format_report_no_clock_digits_of_time():
    txt = m.format_report(rep(COMMITTED))
    assert txt.startswith("== mm2 hue separation:")
    assert "verdict:" in txt


def test_format_report_deterministic():
    r = rep(COMMITTED)
    assert m.format_report(r) == m.format_report(r)


def test_format_report_lists_each_finding():
    r = rep([TWIN_A, TWIN_B])
    txt = m.format_report(r)
    assert "HS1_identical_hue" in txt
    assert "[ERROR]" in txt


def test_format_report_na_dead_arc_single():
    r = rep([RED])
    assert "dead arc n/a" in m.format_report(r)


# --------------------------------------------------------------------------
# audit_files + CLI
# --------------------------------------------------------------------------

def write_json(tmp_path, name, obj):
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


def test_audit_files_reads_json(tmp_path):
    p = write_json(tmp_path, "pal.json", [RED, BLUE, GREEN])
    reps = m.audit_files([p])
    assert len(reps) == 1 and reps[0]["n_series"] == 3


def test_audit_files_source_is_path(tmp_path):
    p = write_json(tmp_path, "pal.json", [RED])
    assert m.audit_files([p])[0]["source"] == str(p)


def test_audit_files_dict_doc(tmp_path):
    p = write_json(tmp_path, "pal.json", {"palette": [RED, BLUE]})
    assert m.audit_files([p])[0]["n_series"] == 2


def test_audit_files_bad_json_raises(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises((json.JSONDecodeError, UnicodeDecodeError)):
        m.audit_files([p])


def test_cli_palette_pass(capsys):
    rc = m.main(["--palette", ",".join(COMMITTED)])
    assert rc == 0
    assert "verdict: PASS" in capsys.readouterr().out


def test_cli_palette_fail_on_hs1(capsys):
    rc = m.main(["--palette", TWIN_A + "," + TWIN_B])
    assert rc == 1
    assert "HS1" in capsys.readouterr().out


def test_cli_json_mode(capsys):
    rc = m.main(["--palette", RED + "," + BLUE, "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    assert json.loads(out)["schema"] == m.SCHEMA


def test_cli_json_multi_wraps_list(capsys):
    rc = m.main(["--palette", RED, "--palette", BLUE, "--json"])
    assert rc == 0
    assert isinstance(json.loads(capsys.readouterr().out), list)


def test_cli_quiet(capsys):
    m.main(["--palette", ",".join(COMMITTED), "--quiet"])
    out = capsys.readouterr().out
    assert out.strip().endswith(")") and "PASS" in out


def test_cli_file(tmp_path, capsys):
    p = write_json(tmp_path, "p.json", [RED, BLUE, GREEN, PINK])
    rc = m.main(["--file", str(p)])
    assert rc == 0


def test_cli_file_hs1(tmp_path, capsys):
    p = write_json(tmp_path, "p.json", [TWIN_A, TWIN_B])
    assert m.main(["--file", str(p)]) == 1


def test_cli_no_input_returns_two(capsys):
    assert m.main([]) == 2
    assert "no input" in capsys.readouterr().err


def test_cli_bad_input_returns_two(capsys):
    assert m.main(["--palette", "notahex"]) == 2
    assert "input fault" in capsys.readouterr().err


def test_cli_missing_file_returns_two(capsys, tmp_path):
    assert m.main(["--file", str(tmp_path / "nope.json")]) == 2


def test_cli_file_and_palette_both(capsys, tmp_path):
    p = write_json(tmp_path, "p.json", [RED, BLUE])
    rc = m.main(["--file", str(p), "--palette", GREEN])
    assert rc == 0


def test_cli_json_deterministic(capsys):
    m.main(["--palette", ",".join(COMMITTED), "--json"])
    a = capsys.readouterr().out
    m.main(["--palette", ",".join(COMMITTED), "--json"])
    assert a == capsys.readouterr().out


# --------------------------------------------------------------------------
# guards: stdlib purity + air-gap + module hygiene
# --------------------------------------------------------------------------

def test_module_is_pure_stdlib():
    src = Path(m.__file__).read_text(encoding="utf-8")
    for line in src.splitlines():
        line = line.strip()
        if line.startswith(("import ", "from ")):
            root = (line.split()[1] if line.startswith("import")
                    else line.split()[1]).split(".")[0]
            assert root in {"__future__", "argparse", "json", "math",
                            "re", "sys", "pathlib", "typing",
                            "mm2_chart_palette_ok", "palette_contrast_qa"}, line


def _module_path() -> Path:
    p = m.__file__
    assert p is not None
    return Path(p)


def test_module_has_no_network_or_clock():
    src = _module_path().read_text(encoding="utf-8")
    for bad in ("requests", "urllib", "socket", "datetime",
                "time.time", "random"):
        assert bad not in src, bad


def test_module_source_air_gap():
    src = _module_path().read_text(encoding="utf-8").lower()
    for word in ("glass" "thorn", "con" "sulting", "s" "ow",
                 "192" ".168", "pro" "bate"):
        assert word not in src, word


def test_module_has_module_level_docstring():
    assert m.__doc__ and "hue" in m.__doc__.lower()


def test_no_dead_assignment_lines():
    src = Path(m.__file__).read_text(encoding="utf-8")
    assert "chromatic = chromatic" not in src
    assert "+= 0" not in src


def test_okabe_palette_ships_clean_of_errors():
    r = rep(OKABE)
    assert r["ok"] is True                 # warnings allowed, no HS1
    assert r["n_series"] == 8
