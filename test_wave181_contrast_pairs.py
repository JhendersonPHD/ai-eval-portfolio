"""W181 pins — scripts/check_contrast_pairs.py (synthetic Markdown pairs only)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "scripts" / "check_contrast_pairs.py"
_spec = importlib.util.spec_from_file_location("cpairs", SCRIPT)
cp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cp)


def run(tmp_path: Path, body: str, *extra: str) -> subprocess.CompletedProcess:
    p = tmp_path / "pairs.md"
    p.write_text(body, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(p), *extra], capture_output=True, text=True
    )


def judge_one(fg: str, bg: str, role: str = "text", aaa_mode: str = "advisory") -> dict:
    return cp.judge({"label": "x", "line": 1, "shape": "bullet", "fg": fg, "bg": bg,
                     "role": role}, aaa_mode)


def laws(row: dict) -> list[str]:
    return sorted(f["law"] for f in row["findings"])


# ---------- primitives ----------

def test_parse_hex_accepts_short_and_long_forms():
    assert cp.parse_hex("#fff") == (255, 255, 255)
    assert cp.parse_hex("#0B0F14") == (11, 15, 20)


@pytest.mark.parametrize("bad", ["#ffff", "#gg0000", "ffffff", "#12345", "", "#", "rgb(0,0,0)"])
def test_parse_hex_rejects_unreadable_colors(bad):
    assert cp.parse_hex(bad) is None


def test_relative_luminance_extremes():
    assert cp.relative_luminance((0, 0, 0)) == 0.0
    assert cp.relative_luminance((255, 255, 255)) == pytest.approx(1.0, abs=1e-12)


def test_relative_luminance_uses_the_0_04045_breakpoint():
    # 10/255 = 0.0392 -> linear branch (10/255)/12.92, NOT the power branch
    assert cp.relative_luminance((10, 10, 10)) == pytest.approx((10 / 255) / 12.92, rel=1e-12)
    # 11/255 = 0.0431 -> power branch
    v = 11 / 255
    assert cp.relative_luminance((11, 11, 11)) == pytest.approx(((v + 0.055) / 1.055) ** 2.4,
                                                               rel=1e-12)


def test_contrast_ratio_black_on_white_is_21():
    assert cp.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=1e-9)


def test_contrast_ratio_is_symmetric():
    a, b = (11, 15, 20), (240, 244, 248)
    assert cp.contrast_ratio(a, b) == cp.contrast_ratio(b, a)


def test_contrast_ratio_identical_colors_is_one():
    assert cp.contrast_ratio((30, 30, 30), (30, 30, 30)) == pytest.approx(1.0, abs=1e-12)


# ---------- thresholds ----------

def test_text_aa_threshold_is_4_5_and_aaa_is_7():
    assert cp.AA["text"] == 4.5 and cp.AAA["text"] == 7.0


def test_large_text_thresholds_are_3_and_4_5():
    assert cp.AA["large-text"] == 3.0 and cp.AAA["large-text"] == 4.5


def test_ui_has_aa_3_and_no_aaa():
    assert cp.AA["ui"] == 3.0 and cp.AAA["ui"] is None


def test_aaa_boundary_7_0_passes_and_just_below_fails():
    # #595959 on white is the canonical 7:1 pair; #5a5a5a is just under.
    assert judge_one("#595959", "#ffffff")["passes_aaa"] is True
    assert judge_one("#5a5a5a", "#ffffff")["passes_aaa"] is False


def test_aa_boundary_is_not_rounded_up():
    # #777777 on white is 4.478:1 — SC 1.4.3 forbids rounding the comparison.
    row = judge_one("#777777", "#ffffff")
    assert row["ratio_display"] == 4.48
    assert row["passes_aa"] is False
    assert laws(row) == ["C1"]


def test_aa_pass_just_above_threshold():
    row = judge_one("#767676", "#ffffff")
    assert row["ratio"] >= 4.5 and row["passes_aa"] is True
    assert row["findings"] == []


# ---------- laws ----------

def test_c1_fires_below_aa_with_role_and_ratio_in_detail():
    row = judge_one("#999999", "#ffffff")
    assert laws(row) == ["C1"]
    assert "below AA 4.5:1 for text" in row["findings"][0]["detail"]


def test_large_text_passes_at_3_1_and_fails_text_at_the_same_ratio():
    fg, bg = "#949494", "#ffffff"
    assert judge_one(fg, bg, "large-text")["passes_aa"] is True
    assert judge_one(fg, bg, "text")["passes_aa"] is False


def test_ui_role_never_reports_aaa():
    row = judge_one("#ffffff", "#000000", "ui")
    assert row["passes_aaa"] is None and row["advisories"] == []


def test_a1_is_advisory_by_default_and_never_moves_rc():
    row = judge_one("#767676", "#ffffff")  # AA pass, AAA fail
    assert row["findings"] == []
    assert [a["law"] for a in row["advisories"]] == ["A1"]


def test_a1_becomes_a_finding_under_aaa_mode_finding():
    row = judge_one("#767676", "#ffffff", aaa_mode="finding")
    assert laws(row) == ["A1"]
    assert row["advisories"] == []


def test_x1_fires_for_unreadable_color_and_yields_no_ratio():
    row = judge_one("#12345", "#ffffff")
    assert laws(row) == ["X1"]
    assert row["ratio"] is None and row["passes_aa"] is None
    assert "#12345" in row["findings"][0]["detail"]


def test_x1_names_both_bad_colors():
    row = judge_one("#zz", "#yy")
    assert "#zz" in row["findings"][0]["detail"] and "#yy" in row["findings"][0]["detail"]


def test_x1_row_is_never_also_c1_or_a1():
    row = judge_one("#12345", "#12345")
    assert laws(row) == ["X1"] and row["advisories"] == []


def test_alpha_hex_is_unreadable_not_silently_accepted():
    assert cp.parse_hex("#ffffff80") is None


# ---------- parsing ----------

def test_parse_pairs_reads_pipe_row_in_document_order():
    body = "| label | fg | bg | role |\n|---|---|---|---|\n| body copy | #e6edf3 | #0b0f14 | text |\n"
    pairs = cp.parse_pairs(body)
    assert len(pairs) == 1
    p = pairs[0]
    assert (p["fg"], p["bg"], p["role"], p["label"], p["line"]) == (
        "#e6edf3", "#0b0f14", "text", "body copy", 3)


def test_parse_pairs_pipe_row_defaults_to_text_role():
    pairs = cp.parse_pairs("| a | #ffffff | #000000 |\n")
    assert pairs[0]["role"] == "text" and pairs[0]["label"] == "a"


def test_parse_pairs_pipe_separator_row_is_not_a_pair():
    assert cp.parse_pairs("|---|---|---|\n") == []


def test_parse_pairs_pipe_row_needs_two_colours():
    assert cp.parse_pairs("| only one | #ffffff |\n") == []


def test_parse_pairs_reads_bullet_shape_with_role():
    pairs = cp.parse_pairs("- hero: #ffffff on #0b0f14 (large-text)\n")
    assert pairs[0]["shape"] == "bullet"
    assert pairs[0]["role"] == "large-text" and pairs[0]["label"] == "hero"


def test_parse_pairs_bullet_without_role_defaults_to_text():
    pairs = cp.parse_pairs("- chip: #ffffff on #0b0f14\n")
    assert pairs[0]["role"] == "text"


def test_parse_pairs_unknown_role_word_falls_back_to_text():
    pairs = cp.parse_pairs("| x | #ffffff | #000000 | decorative |\n")
    assert pairs[0]["role"] == "text"


def test_parse_pairs_role_aliases_map_to_canonical_roles():
    body = "- a: #fff on #000 (body)\n- b: #fff on #000 (heading)\n- c: #fff on #000 (control)\n"
    assert [p["role"] for p in cp.parse_pairs(body)] == ["text", "large-text", "ui"]


def test_parse_pairs_ignores_prose_lines():
    assert cp.parse_pairs("# Heading\n\nSome prose with #fff mentioned once.\n") == []


def test_parse_pairs_bullet_must_say_on_between_colors():
    assert cp.parse_pairs("- x: #ffffff over #000000\n") == []


def test_parse_pairs_keeps_line_numbers_for_findings():
    body = "intro\n\n- a: #999999 on #ffffff\n\n- b: #999999 on #ffffff\n"
    assert [p["line"] for p in cp.parse_pairs(body)] == [3, 5]


# ---------- report / cli ----------

def test_build_report_tallies_findings_by_law():
    rows = [judge_one("#999999", "#ffffff"), judge_one("#12345", "#ffffff")]
    r = cp.build_report(rows, "pairs.md", "advisory")
    assert r["by_law"] == {"C1": 1, "X1": 1}
    assert r["findings_total"] == 2 and r["pairs"] == 2
    assert r["schema"] == cp.SCHEMA


def test_render_md_marks_fail_and_na():
    rows = [judge_one("#999999", "#ffffff"), judge_one("#12345", "#ffffff"),
            judge_one("#ffffff", "#000000", "ui")]
    md = cp.render_md(cp.build_report(rows, "p.md", "advisory"))
    assert "FAIL" in md and "n/a" in md and "## Findings" in md


def test_cli_clean_document_exits_zero(tmp_path):
    r = run(tmp_path, "- ok: #ffffff on #000000\n")
    assert r.returncode == 0, r.stderr


def test_cli_findings_exit_two_and_write_both_reports(tmp_path):
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    r = run(tmp_path, "- bad: #999999 on #ffffff\n", "--quiet", "--json", str(j), "--md", str(m))
    assert r.returncode == 2
    payload = json.loads(j.read_text())
    assert payload["schema"] == cp.SCHEMA and payload["by_law"] == {"C1": 1}
    assert m.read_text().startswith("# Colour-pair contrast audit")


def test_cli_aaa_mode_finding_flips_exit_code(tmp_path):
    body = "- aaa-fail: #767676 on #ffffff\n"
    assert run(tmp_path, body, "--quiet").returncode == 0
    assert run(tmp_path, body, "--quiet", "--aaa-mode", "finding").returncode == 2


def test_cli_empty_document_is_clean(tmp_path):
    r = run(tmp_path, "# no pairs here\n", "--quiet")
    assert r.returncode == 0


def test_cli_missing_input_exits_one(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "nope.md")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "not a file" in r.stderr


def test_cli_unreadable_pair_is_rc_two_not_a_silent_pass(tmp_path):
    r = run(tmp_path, "| x | #12345 | #ffffff |\n", "--quiet")
    assert r.returncode == 2


def test_cli_output_is_deterministic_across_runs(tmp_path):
    body = "- a: #999999 on #ffffff\n- b: #ffffff on #0b0f14 (large-text)\n"
    outs = []
    for _ in range(2):
        j = tmp_path / "r.json"
        run(tmp_path, body, "--quiet", "--json", str(j))
        outs.append(j.read_text())
    assert outs[0] == outs[1]
