"""W349 (mm2) — tests for tools/css_font_step_ratio_cli.py.

Offline: tmp_path fixtures only, subprocess with cwd=ROOT, zero network, zero
reads of site/ assets except the two pinned dogfood assertions at the end.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "css_font_step_ratio_cli.py"
sys.path.insert(0, str(ROOT / "tools"))

import css_font_step_ratio_cli as m  # noqa: E402


def run(*args, expect=None):
    p = subprocess.run([sys.executable, str(CLI), *[str(a) for a in args]],
                       capture_output=True, text=True, cwd=str(ROOT))
    if expect is not None:
        assert p.returncode == expect, (p.returncode, expect, p.stderr[-800:])
    return p


def report(css_text, *args, tmp_path, name="a.css"):
    f = Path(tmp_path) / name
    f.write_text(css_text, encoding="utf-8")
    p = run(f, *args, "--quiet", expect=None)
    assert p.returncode in (0, 2), p.stderr[-500:]
    return json.loads(p.stdout), p


# ---------------------------------------------------------------- parser

def test_trailing_declaration_without_semicolon_is_kept(tmp_path):
    rep, _ = report(".a{font-size:12px}\n.b{font-size:24px}", tmp_path=tmp_path)
    assert [s["px"] for s in rep["sizes"]] == [12.0, 24.0]


def test_commented_font_size_is_ignored_and_lines_survive(tmp_path):
    rep, _ = report("/* .x{font-size:1px} */\n.a{font-size:12px}\n"
                    ".b{font-size:24px}", tmp_path=tmp_path)
    assert 1.0 not in [s["px"] for s in rep["sizes"]]
    occ = rep["sizes"][0]
    assert occ["selectors"] == [".a {font-size:12px}"]


def test_nested_media_records_the_at_block(tmp_path):
    rep, _ = report(".a{font-size:12px}\n@media (min-width:600px){.b{font-size:14px}}\n"
                    ".c{font-size:24px}", tmp_path=tmp_path)
    assert rep["census"]["exempt"]["print_scoped"] == 0
    assert len(rep["sizes"]) == 3


def test_print_scope_is_exempt_not_graded(tmp_path):
    rep, _ = report(".a{font-size:12px}\n@media print{.p{font-size:4px}}\n"
                    ".c{font-size:24px}", tmp_path=tmp_path)
    assert rep["census"]["exempt"]["print_scoped"] == 1
    assert all(s["px"] != 4.0 for s in rep["sizes"])
    assert any(e["reason"] == "@media print" for e in rep["exempt_items"])


def test_screen_and_print_media_counts_as_print(tmp_path):
    assert m.media_is_print("@media screen , print") is True
    assert m.media_is_print("@media (min-width:1px)") is False


def test_font_face_descriptor_is_exempt(tmp_path):
    rep, _ = report("@font-face{font-family:x;font-size:120%}\n"
                    ".a{font-size:12px}\n.b{font-size:24px}", tmp_path=tmp_path)
    assert rep["census"]["exempt"]["font_face_descriptor"] == 1


def test_important_is_stripped_and_value_measured(tmp_path):
    rep, _ = report(".a{font-size:12px !important}\n.b{font-size:24px}",
                    tmp_path=tmp_path)
    assert rep["sizes"][0]["px"] == 12.0


def test_at_statement_at_top_level_does_not_become_a_declaration(tmp_path):
    decls = m.parse_declarations('@import "x.css";\n.a{font-size:12px}')
    assert [d["prop"] for d in decls] == ["font-size"]


# ---------------------------------------------------------------- units

def test_rem_uses_declared_root(tmp_path):
    rep, _ = report("html{font-size:20px}\n.a{font-size:1rem}\n.b{font-size:2rem}",
                    tmp_path=tmp_path)
    assert rep["inputs"]["base_px"] == 20.0
    assert [s["px"] for s in rep["sizes"]] == [20.0, 40.0]


def test_rem_without_declared_root_falls_back_to_16(tmp_path):
    rep, _ = report(".a{font-size:1rem}\n.b{font-size:2rem}", tmp_path=tmp_path)
    assert rep["inputs"]["base_px"] == 16.0
    assert [s["px"] for s in rep["sizes"]] == [16.0, 32.0]


def test_base_px_flag_overrides_the_stylesheet(tmp_path):
    rep, _ = report("html{font-size:20px}\n.a{font-size:1rem}\n.b{font-size:2rem}",
                    "--base-px", "10", tmp_path=tmp_path)
    assert rep["inputs"]["base_px"] == 10.0
    assert "cli --base-px" in rep["inputs"]["base_source"]


def test_pt_and_pc_convert_to_px():
    assert m.parse_length("9pt")[:2] == ("abs", 12.0)
    assert (m.parse_length("1pc")[0], m._r(m.parse_length("1pc")[1])) == \
        ("abs", 21.3333)


def test_em_and_percent_are_parent_exempt(tmp_path):
    rep, _ = report(".a{font-size:.85em}\n.b{font-size:120%}\n"
                    ".c{font-size:12px}\n.d{font-size:24px}", tmp_path=tmp_path)
    assert rep["census"]["exempt"]["em_or_percent"] == 2
    assert all(e["reason"].startswith("em/%") for e in rep["exempt_items"]
               if e["reason"])


def test_keyword_values_are_exempt(tmp_path):
    rep, _ = report(".a{font-size:inherit}\n.b{font-size:larger}\n"
                    ".c{font-size:x-large}\n.d{font-size:24px}", tmp_path=tmp_path)
    assert rep["census"]["exempt"]["keyword"] == 3


def test_zero_is_exempt_not_unreadable(tmp_path):
    rep, _ = report(".a{font-size:0}\n.b{font-size:12px}\n.c{font-size:24px}",
                    tmp_path=tmp_path)
    assert rep["census"]["exempt"]["zero"] == 1
    assert not [f for f in rep["findings"] if f["law"] in ("F4", "F5")]


def test_calc_is_unparsed_and_reported(tmp_path):
    rep, _ = report(".a{font-size:calc(100% - 2px)}\n.b{font-size:12px}\n"
                    ".c{font-size:24px}", tmp_path=tmp_path)
    assert rep["census"]["unparsed"] == 1
    assert rep["unparsed"][0]["value"].startswith("calc")
    assert "function-not-supported" in rep["unparsed"][0]["note"]


def test_unknown_unit_is_unparsed(tmp_path):
    assert m.resolve_font_size("12qq", 16.0)["kind"] == "other"


# ---------------------------------------------------------------- fluid

def test_clamp_endpoints_join_the_ladder(tmp_path):
    rep, _ = report(".a{font-size:clamp(28px,3.8vw,44px)}\n.b{font-size:12px}",
                    tmp_path=tmp_path)
    pxs = [s["px"] for s in rep["sizes"]]
    assert 28.0 in pxs and 44.0 in pxs
    assert rep["census"]["fluid_endpoints_in_ladder"] == 2
    assert rep["census"]["exempt"]["fluid_declarations"] == 1


def test_exclude_fluid_endpoints_shrinks_the_ladder(tmp_path):
    css = ".a{font-size:clamp(28px,3.8vw,44px)}\n.b{font-size:12px}\n.c{font-size:13px}"
    a, _ = report(css, "--exclude-fluid-endpoints", tmp_path=tmp_path)
    b, _ = report(css, tmp_path=tmp_path)
    assert [s["px"] for s in a["sizes"]] == [12.0, 13.0]
    assert len(b["sizes"]) == 4


def test_min_max_functions_are_fluid_too(tmp_path):
    assert m.resolve_font_size("min(2rem,24px)", 16.0)["endpoints"] == [24.0, 32.0]


def test_viewport_only_clamp_has_no_endpoint(tmp_path):
    r = m.resolve_font_size("clamp(1vw,2vw,3vw)", 16.0)
    assert r["kind"] == "fluid" and r["endpoints"] == []


def test_findings_from_clamp_say_so(tmp_path):
    rep, _ = report(".a{font-size:clamp(11.5px,2vw,40px)}\n.b{font-size:11.52px}\n"
                    ".c{font-size:24px}", tmp_path=tmp_path)
    dup = [f for f in rep["findings"] if f["law"] == "F1"]
    assert dup and any("11.5" in f["message"] for f in dup)


# ---------------------------------------------------------------- laws

def test_f1_near_duplicate_rung_is_an_error(tmp_path):
    rep, _ = report(".a{font-size:11.5px}\n.b{font-size:11.52px}\n"
                    ".c{font-size:20px}", tmp_path=tmp_path)
    f1 = [f for f in rep["findings"] if f["law"] == "F1"]
    assert len(f1) == 1 and f1[0]["severity"] == "error"
    assert f1[0]["step"]["ratio"] == 1.0017
    assert rep["summary"]["verdict"] == "FAIL"


def test_f1_threshold_is_configurable(tmp_path):
    css = ".a{font-size:12px}\n.b{font-size:12.5px}\n.c{font-size:20px}"
    tight, _ = report(css, "--min-step", "0.01", tmp_path=tmp_path)
    loose, _ = report(css, "--min-step", "0.08", tmp_path=tmp_path)
    assert not [f for f in tight["findings"] if f["law"] == "F1"]
    assert [f for f in loose["findings"] if f["law"] == "F1"]


def test_f2_missing_rung_is_an_error(tmp_path):
    rep, _ = report(".a{font-size:12px}\n.b{font-size:40px}\n.c{font-size:60px}",
                    tmp_path=tmp_path)
    f2 = [f for f in rep["findings"] if f["law"] == "F2"]
    assert len(f2) == 1
    assert "12 -> 40" in f2[0]["message"].replace("px", "").replace("  ", " ") \
        or "40" in f2[0]["message"]


def test_f2_max_step_configurable(tmp_path):
    css = ".a{font-size:12px}\n.b{font-size:40px}\n.c{font-size:60px}"
    wide, _ = report(css, "--max-step", "4", tmp_path=tmp_path)
    assert not [f for f in wide["findings"] if f["law"] == "F2"]


def test_octave_rung_is_legal_not_a_gap(tmp_path):
    rep, _ = report(".a{font-size:12px}\n.b{font-size:24px}", tmp_path=tmp_path)
    assert rep["ladder"][0]["flag"] == "ok"


def test_f3_offscale_rung_is_advisory_only(tmp_path):
    # 12 -> 12.35 is 1.0292x: legal spacing, but 3.5% off the nearest named step
    rep, _ = report(".a{font-size:12px}\n.b{font-size:12.35px}\n.c{font-size:20px}",
                    tmp_path=tmp_path)
    f3 = [f for f in rep["findings"] if f["law"] == "F3"]
    assert [f["step"]["lo"] for f in f3] == [12.0]
    assert all(f["severity"] == "advisory" for f in f3)
    assert rep["summary"]["errors"] == 0
    assert rep["summary"]["verdict"] == "ADVISORY"


def test_strict_advisories_promotes_to_blocking(tmp_path):
    css = ".a{font-size:12px}\n.b{font-size:12.35px}\n.c{font-size:20px}"
    f = tmp_path / "a.css"
    f.write_text(css, encoding="utf-8")
    run(f, expect=0)
    run(f, "--strict-advisories", expect=2)


def test_f4_small_is_advisory_and_f5_unreadable_is_error(tmp_path):
    rep, _ = report(".a{font-size:9.5px}\n.b{font-size:12px}\n.c{font-size:20px}\n"
                    ".d{font-size:8px}", tmp_path=tmp_path)
    f4 = [f for f in rep["findings"] if f["law"] == "F4"]
    f5 = [f for f in rep["findings"] if f["law"] == "F5"]
    assert [f["px"] for f in f4] == [9.5] and [f["px"] for f in f5] == [8.0]
    assert rep["summary"]["errors"] == 1


def test_floors_are_configurable(tmp_path):
    css = ".a{font-size:11px}\n.b{font-size:12px}\n.c{font-size:20px}"
    strict, _ = report(css, "--min-px", "12", "--hard-min-px", "11.5",
                       tmp_path=tmp_path)
    floors = [f for f in strict["findings"] if f["law"] in ("F4", "F5")]
    assert [(f["law"], f["px"]) for f in floors] == [("F5", 11.0)]


def test_named_scale_ladder_produces_zero_findings(tmp_path):
    # perfect-fourth 1.333 from a 16px base
    sizes = [16, 21.3, 28.4, 37.9, 50.5]
    css = "\n".join(f".s{i}{{font-size:{v}px}}" for i, v in enumerate(sizes))
    rep, _ = report(css, tmp_path=tmp_path)
    assert rep["summary"]["verdict"] == "PASS", rep["findings"]
    assert rep["scale_family"]["dominant_named_step"] == "perfect-fourth"
    assert rep["scale_family"]["dominant_step_count"] == 4


def test_errors_and_advisories_are_separately_counted(tmp_path):
    rep, _ = report(".a{font-size:11.5px}\n.b{font-size:11.52px}\n"
                    ".c{font-size:20px}\n.d{font-size:21px}", tmp_path=tmp_path)
    s = rep["summary"]
    assert s["errors"] == 1 and s["advisories"] >= 1
    assert s["blocking"] is True


def test_findings_order_errors_before_advisories(tmp_path):
    rep, _ = report(".a{font-size:8px}\n.b{font-size:11.5px}\n.c{font-size:11.52px}\n"
                    ".d{font-size:20px}\n.e{font-size:20.9px}", tmp_path=tmp_path)
    laws = [f["law"] for f in rep["findings"]]
    assert laws[:2] == ["F1", "F5"] or laws[0] in ("F1", "F5")
    assert all(l in ("F1", "F2", "F5") for l in laws[:2])


# ---------------------------------------------------------------- scale family

def test_geometric_mean_and_dominant_step(tmp_path):
    css = ".a{font-size:12px}\n.b{font-size:15px}\n.c{font-size:18.75px}\n" \
          ".d{font-size:23.4px}"
    rep, _ = report(css, tmp_path=tmp_path)
    sf = rep["scale_family"]
    assert sf["dominant_named_step"] == "major-third"
    assert abs(sf["geometric_mean_step"] - 1.25) < 0.01


def test_units_seen_lists_mixed_grids(tmp_path):
    rep, _ = report("html{font-size:16px}\n.a{font-size:1rem}\n.b{font-size:12px}\n"
                    ".c{font-size:clamp(14px,2vw,30px)}\n.d{font-size:20px}",
                    tmp_path=tmp_path)
    assert set(rep["scale_family"]["units_seen"]) >= {"px", "rem", "clamp", "vw"}


def test_ladder_is_sorted_ascending(tmp_path):
    rep, _ = report(".a{font-size:40px}\n.b{font-size:12px}\n.c{font-size:24px}\n"
                    ".d{font-size:16px}", tmp_path=tmp_path)
    assert [st["lo"] for st in rep["ladder"]] == [12.0, 16.0, 24.0]
    assert all(st["ratio"] > 1 for st in rep["ladder"])


# ---------------------------------------------------------------- exit codes / io

def test_missing_file_is_rc1(tmp_path):
    p = run(tmp_path / "nope.css", expect=1)
    assert "missing file" in p.stderr


def test_vacuous_single_size_is_rc2(tmp_path):
    rep, _ = report(".a{font-size:12px}", tmp_path=tmp_path)
    assert rep["summary"]["vacuous"] is True
    assert rep["summary"]["verdict"] == "VACUOUS"


def test_vacuous_rc_and_allow_zero(tmp_path):
    f = tmp_path / "one.css"
    f.write_text(".a{font-size:12px}", encoding="utf-8")
    run(f, expect=2)
    run(f, "--allow-zero", expect=0)


def test_argument_validation_rejects_bad_thresholds(tmp_path):
    f = tmp_path / "a.css"
    f.write_text(".a{font-size:12px}\n.b{font-size:24px}", encoding="utf-8")
    run(f, "--min-step", "0", expect=1)
    run(f, "--max-step", "1", expect=1)
    run(f, "--hard-min-px", "20", "--min-px", "10", expect=1)
    run(f, "--step-tolerance", "0", expect=1)


def test_no_css_argument_is_rc1():
    p = run(expect=1)
    assert "at least one CSS file" in p.stderr


def test_reports_written_and_match_stdout(tmp_path):
    f = tmp_path / "a.css"
    f.write_text(".a{font-size:11.5px}\n.b{font-size:11.52px}\n.c{font-size:24px}",
                 encoding="utf-8")
    j, md = tmp_path / "r.json", tmp_path / "r.md"
    p = run(f, "--json-out", j, "--md-out", md, "--quiet", expect=2)
    assert json.loads(p.stdout) == json.loads(j.read_text(encoding="utf-8"))
    body = md.read_text(encoding="utf-8")
    assert "### " not in body and "| F1 | error |" in body
    assert "This is not a WCAG check" in body


def test_output_is_byte_deterministic(tmp_path):
    f = tmp_path / "a.css"
    f.write_text(".a{font-size:11.5px}\n.b{font-size:11.52px}\n.c{font-size:24px}\n"
                 ".d{font-size:9px}", encoding="utf-8")
    one, two = tmp_path / "1.json", tmp_path / "2.json"
    run(f, "--json-out", one, "--quiet")
    run(f, "--json-out", two, "--quiet")
    assert one.read_bytes() == two.read_bytes()


def test_json_is_sorted_and_schema_tagged(tmp_path):
    rep, _ = report(".a{font-size:12px}\n.b{font-size:24px}", tmp_path=tmp_path)
    assert rep["schema"] == "l3-portfolio/css-font-step/v1"
    keys = list(rep.keys())
    assert keys == sorted(keys)


def test_csv_or_html_input_is_parsed_not_crashed(tmp_path):
    f = tmp_path / "notcss.html"
    f.write_text("<style>.a{font-size:12px}</style><p>x</p>", encoding="utf-8")
    p = run(f, "--quiet")
    assert p.returncode in (0, 2)


def test_empty_file_is_vacuous(tmp_path):
    f = tmp_path / "e.css"
    f.write_text("", encoding="utf-8")
    run(f, expect=2)
    run(f, "--allow-zero", expect=0)


def test_no_network_or_clock_imports():
    src = CLI.read_text(encoding="utf-8")
    for banned in ("import urllib", "import requests", "import socket",
                   "import datetime", "import random", "time.time", "http://",
                   "subprocess"):
        if banned == "http://":
            assert banned not in src.replace("https://", "") or \
                src.count(banned) <= 2
        else:
            assert banned not in src, banned


def test_self_test_flag_passes():
    p = run("--self-test", expect=0)
    assert "self-test: 21/21 passed" in p.stdout


def test_adjacency_flag_names_the_census():
    p = run("--adjacency", expect=0)
    for other in ("check_font_family_stacks", "portfolio_font_swap_cli",
                  "font_subset_budget", "state_token_contrast_cli"):
        assert other in p.stdout, other


# ---------------------------------------------------------------- format helpers

def test_fmt_trims_trailing_zeros():
    assert m._fmt(12.0) == "12"
    assert m._fmt(11.52) == "11.52"
    assert m._fmt(0.0) == "0"
    assert m._fmt(-0.001, 2) == "0"


def test_split_args_respects_nested_parens():
    assert m.split_args("1px, calc(2px + 1vw), 3px") == \
        ["1px", "calc(2px + 1vw)", "3px"]


def test_nearest_ratio_ties_pick_the_smaller_value():
    # 1.619 (minor-seventh) vs 1.618 (golden) — golden is closer
    assert m.nearest_ratio(1.6185)[0] == "minor-seventh"
    assert m.nearest_ratio(1.618)[0] == "golden"


def test_build_ladder_skips_nonpositive():
    assert m.build_ladder({0: 1, 12: 1, 24: 1}, 0.02, 2.0, 0.02)[0]["lo"] == 12.0


# ---------------------------------------------------------------- dogfood (repo)

def test_repo_style_css_has_no_missing_rungs():
    rep = report_repo("site/style.css")
    assert not [f for f in rep["findings"] if f["law"] == "F2"], rep["findings"]
    assert rep["inputs"]["font_size_declarations_total"] > 100


def test_repo_landing_and_style_report_near_duplicate_rungs():
    # the finding this tool exists to surface: px rungs sitting a hair apart
    rep = report_repo("site/landing.css", "site/style.css")
    f1 = [f for f in rep["findings"] if f["law"] == "F1"]
    assert rep["summary"]["verdict"] == "FAIL"
    assert len(f1) >= 3
    pairs = {(f["step"]["lo"], f["step"]["hi"]) for f in f1}
    assert (16.8, 17.0) in pairs and (30.0, 30.4) in pairs
    assert rep["census"]["unparsed"] == 0
    assert rep["scale_family"]["dominant_named_step"] == "minor-second"


def report_repo(*rels, extra=()):
    p = run(*rels, *extra, "--quiet", expect=None)
    assert p.returncode in (0, 2), p.stderr[-600:]
    return json.loads(p.stdout)
