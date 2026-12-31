"""W343 — tests for typography_scale_lineheight_sc_cli.py.

Behaviour-first via importlib path-load (W340/341/342 convention): unit
normalisation to px, ratio ladder fitting, leading normalisation, the five
error laws + advisory law, per-theme var()/data-theme/media routing,
determinism, and every rc gate. Fixtures live in tmp_path/<case>/src so
--json-out stays OUTSIDE the scanned root (the tool's own gate forbids it
inside). No LAN IPs, no secrets, no protected trees, no repo copies.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "typography_scale_lineheight_sc_cli.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("w343mod", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load_mod()


def s0():
    keys = ("calc_skipped", "size_unparsed", "var_unresolved",
            "var_fallback_used", "lineheight_normal",
            "lineheight_unparsed", "lineheight_no_own_size",
            "keyword_sizes", "kw_relative_skipped")
    return {k: 0 for k in keys}


def src_dir(tmp_path: Path, case: str) -> Path:
    d = tmp_path / case / "src"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ns(d: Path, **kw):
    base = dict(root=[str(d)], file=[], theme=None, ratio=None,
                tolerance=M.DEFAULT_RATIO_TOL, max_examples=120,
                strict_advisories=False, json_out=None, md_out=None)
    base.update(kw)
    return argparse.Namespace(**base)


def gate(tmp_path: Path, case: str, css_text: str, **kw):
    d = src_dir(tmp_path, case)
    (d / "styles.css").write_text(css_text, encoding="utf-8")
    return M.analyze([d], [], ns(d, **kw))


def laws(rep):
    return sorted(f["law"] for f in rep["findings"])


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT)] + args,
                          capture_output=True, text=True)


# ---- unit normalisation --------------------------------------------------

def test_rem_em_pt_percent_normalise_to_px():
    assert M.length_px("2rem", 16.0, None).px == 32.0
    assert M.length_px("1.5em", 16.0, 20.0).px == 30.0
    assert M.length_px("12pt", 16.0, None).px == 16.0
    assert M.length_px("150%", 16.0, 20.0).px == 30.0
    assert M.length_px("1rem", 10.0, None).px == 10.0  # theme root honoured


def test_em_without_own_size_falls_back_to_root():
    assert M.length_px("2em", 16.0, None).px == 32.0


def test_vw_marks_vw_units_and_nominal_px_estimate():
    ev = M.length_px("3.2vw", 16.0, None)
    assert ev.vw_units is True
    assert ev.rel_units is False
    assert ev.px == 3.2 / 100.0 * 1366.0


def test_keyword_sizes_mapped_and_relative_keywords_counted():
    st = s0()
    assert M.size_px("medium", 16.0, None, st).px == 16.0
    assert st["keyword_sizes"] == 1
    assert M.size_px("larger", 16.0, None, st) is None
    assert st["kw_relative_skipped"] == 1


def test_unparsable_size_counted_never_guessed():
    st = s0()
    assert M.size_px("calc(1rem + 4px)", 16.0, None, st) is None
    assert st["calc_skipped"] == 1
    st2 = s0()
    assert M.size_px("banana", 16.0, None, st2) is None
    assert st2["size_unparsed"] == 1


# ---- clamp() -------------------------------------------------------------

def test_clamp_grades_at_minimum_and_flags_relative_mix():
    st = s0()
    ev = M.size_px("clamp(1rem, 2.5vw, 2rem)", 16.0, None, st)
    assert ev.px == 16.0 and ev.fluid and ev.rel_units and ev.vw_units
    st2 = s0()
    ev2 = M.size_px("clamp(14px, 2.5vw, 28px)", 16.0, None, st2)
    assert ev2.px == 14.0 and not ev2.rel_units and ev2.vw_units


# ---- leading -------------------------------------------------------------

def test_line_height_unitless_percent_direct():
    st = s0()
    assert M.line_height("1.6", 20.0, 16.0, st) == 1.6
    assert M.line_height("175%", 20.0, 16.0, st) == 1.75
    assert M.line_height("24px", 16.0, 16.0, st) == 1.5


def test_line_height_px_without_own_size_counts_and_none():
    st = s0()
    assert M.line_height("24px", None, 16.0, st) is None
    assert st["lineheight_no_own_size"] == 1
    assert M.line_height("normal", 16.0, 16.0, st) is None
    assert st["lineheight_normal"] == 1


def test_absolute_leading_detects_px_em_rem_only():
    assert M.absolute_leading("24px") and M.absolute_leading("1.5em")
    assert M.absolute_leading("1.5rem")
    assert not M.absolute_leading("1.6") and not M.absolute_leading("150%")
    assert not M.absolute_leading("normal")


# ---- ladder fit ----------------------------------------------------------

def test_fit_ratio_reports_off_grid_pair():
    sizes = [10.0, 16.0, 17.0, 27.0]
    r, off = M.fit_ratio(sizes, None, 0.06)
    assert (16.0, 17.0) in off          # the squeeze pair always off-grid
    assert len(off) >= 1 and r > 1.0


def test_fit_ratio_override_honoured():
    sizes = [10.0, 16.0, 25.6]
    r, off = M.fit_ratio(sizes, 1.6, 0.02)
    assert r == 1.6 and off == []
    r2, off2 = M.fit_ratio(sizes, 1.25, 0.02)
    assert r2 == 1.25 and len(off2) == 2


# ---- parsing / routing ---------------------------------------------------

def test_rules_carry_line_and_media_context():
    text = ("a{color:red}\n"
            "@media (prefers-color-scheme: dark){b{font-size:1rem}}")
    rules = M.rules_from_css(text, 1)
    assert [r.sel for r in rules] == ["a", "b"]
    assert rules[1].media == "dark"
    assert rules[1].line == 2


def test_at_supports_traversed_at_fontface_skipped():
    text = ("@supports (display:grid){.g{font-size:1rem}}\n"
            "@font-face{font-family:x;src:url(a.woff2)}")
    rules = M.rules_from_css(text, 1)
    assert [r.sel for r in rules] == [".g"]


def test_build_themes_default_media_and_atk():
    text = (":root{--s:1rem}\n"
            "@media (prefers-color-scheme: dark){:root{--s:1.2rem}}\n"
            "[data-theme='dino']{--s:2rem}")
    rules = M.rules_from_css(text, 1)
    th = M.build_themes(rules)
    assert set(th) >= {"default", "media-dark", "dino"}
    assert th["default"]["--s"] == "1rem"
    assert th["media-dark"]["--s"] == "1.2rem"
    assert th["dino"]["--s"] == "2rem"


def test_resolve_var_deep_and_fallback_and_unresolved():
    st = s0()
    theme = {"--a": "var(--b)", "--b": "1.5rem"}
    assert M.resolve_value("var(--a)", theme, st).strip() == "1.5rem"
    assert M.resolve_value("var(--zz, 12px)", theme, st).strip() == "12px"
    assert st["var_fallback_used"] == 1
    assert M.resolve_value("var(--zz2)", theme, st) is None
    assert st["var_unresolved"] == 1


def test_resolve_value_loop_guard_depth_cap():
    st = s0()
    theme = {"--a": "var(--b)", "--b": "var(--a)"}
    assert M.resolve_value("var(--a)", theme, st) is None
    assert st["var_unresolved"] >= 1


# ---- end-to-end via analyze() --------------------------------------------

def test_T2_low_leading_body_scale(tmp_path):
    rep = gate(tmp_path, "t2", "p { font-size: 16px; line-height: 1.2; }")
    assert "T2" in laws(rep)
    t2 = [f for f in rep["findings"] if f["law"] == "T2"][0]
    assert t2["sc"] == "1.4.12" and t2["severity"] == "error"


def test_T3_loose_display_is_advisory_only(tmp_path):
    rep = gate(tmp_path, "t3",
               "h1 { font-size: 40px; line-height: 1.9; }"
               "body { font-size: 16px; line-height: 1.6; }")
    t3 = [f for f in rep["findings"] if f["law"] == "T3"]
    assert t3 and t3[0]["severity"] == "advisory"
    assert rep["counts"]["errors"] == 0


def test_T4_clamp_px_floor_and_T5_vw_only(tmp_path):
    rep = gate(tmp_path, "t45",
               ".h { font-size: clamp(14px, 2vw, 30px); }\n"
               ".v { font-size: 3.2vw; }")
    ls = laws(rep)
    assert ls.count("T4") >= 1 and ls.count("T5") >= 1
    assert all(f["sc"] == "1.4.4" for f in rep["findings"]
               if f["law"] in ("T4", "T5"))


def test_T4_not_fired_for_rem_floor_clamp(tmp_path):
    rep = gate(tmp_path, "t4ok", ".h { font-size: clamp(1rem, 2vw, 2rem); }")
    assert "T4" not in laws(rep) and "T5" not in laws(rep)


def test_T1_offgrid_ladder_step_and_clean_ladder(tmp_path):
    rep = gate(tmp_path, "t1bad",
               "a{font-size:10px} b{font-size:16.18px} c{font-size:26.18px}"
               " d{font-size:42.36px} e{font-size:17px}")
    assert "T1" in laws(rep)
    rep2 = gate(tmp_path, "t1ok",
                "a{font-size:10px} b{font-size:16.18px}"
                " c{font-size:26.18px} d{font-size:42.36px}",
                tolerance=0.05)
    assert "T1" not in laws(rep2)


def test_A1_absolute_lineheight_advisory(tmp_path):
    rep = gate(tmp_path, "a1",
               "h3 { font-size: 1.25rem; line-height: 30px; }")
    a1 = [f for f in rep["findings"] if f["law"] == "A1"]
    assert a1 and a1[0]["severity"] == "advisory"


def test_per_theme_ladder_media_dark_changes_sizes(tmp_path):
    rep = gate(tmp_path, "themed",
               ":root{--b:1rem}\n"
               "@media (prefers-color-scheme: dark){:root{--b:1.25rem}}\n"
               "body{font-size:var(--b)}\n"
               ".two{font-size:13.7px}")
    assert rep["census"]["sizes_graded"] >= 3
    assert "media-dark" in rep["themes"]


def test_inline_style_rules_graded(tmp_path):
    d = src_dir(tmp_path, "inline")
    (d / "page.html").write_text(
        "<html><body><p style='font-size:1.2rem;line-height:1.1'>x</p>"
        "<span style='color:red'>y</span></body></html>", encoding="utf-8")
    rep = M.analyze([d], [], ns(d))
    t2 = [f for f in rep["findings"] if f["law"] == "T2"]
    assert t2 and t2[0]["selector"] == "[inline]"
    assert t2[0]["line"] == 1


def test_var_unresolved_counted_not_crashed(tmp_path):
    rep = gate(tmp_path, "vrunres",
               "p { font-size: var(--nope); line-height: 1.6; }")
    assert rep["census"]["var_unresolved"] >= 1


def test_vacuous_scan_raises(tmp_path):
    d = src_dir(tmp_path, "vac")
    (d / "x.css").write_text("a { color: red; }", encoding="utf-8")
    try:
        M.analyze([d], [], ns(d))
        assert False, "vacuous must raise InputLaw"
    except M.InputLaw:
        pass


# ---- subprocess rc gates -------------------------------------------------

def test_rc0_clean_fixture(tmp_path):
    d = src_dir(tmp_path, "rc0")
    (d / "s.css").write_text(":root{font-size:16px} body{font-size:1rem;"
                             "line-height:1.6}", encoding="utf-8")
    r = run(["--root", str(d)])
    assert r.returncode == 0, r.stderr


def test_rc1_errors(tmp_path):
    d = src_dir(tmp_path, "rc1")
    (d / "s.css").write_text("p{font-size:16px;line-height:1.2}",
                             encoding="utf-8")
    assert run(["--root", str(d)]).returncode == 1


def test_rc0_advisory_only_and_rc1_strict(tmp_path):
    d = src_dir(tmp_path, "strict")
    (d / "s.css").write_text(
        "h3{font-size:32px;line-height:1.9}body{font-size:16px;"
        "line-height:1.6}", encoding="utf-8")
    assert run(["--root", str(d)]).returncode == 0
    assert run(["--root", str(d), "--strict-advisories"]).returncode == 1


def test_rc2_input_gates(tmp_path):
    assert run([]).returncode == 2
    assert run(["--root", str(tmp_path / "nope")]).returncode == 2
    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    assert run(["--file", str(f)]).returncode == 2
    d = src_dir(tmp_path, "rc2")
    (d / "s.css").write_text("p{font-size:16px;line-height:1.2}",
                             encoding="utf-8")
    assert run(["--root", str(d), "--tolerance", "0"]).returncode == 2
    assert run(["--root", str(d), "--ratio", "9"]).returncode == 2
    assert run(["--root", str(d), "--json-out",
                str(d / "out.json")]).returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "x.css").write_text("a{color:red}", encoding="utf-8")
    assert run(["--root", str(empty)]).returncode == 2  # vacuous


def test_rc3_protected_prefix_and_lan():
    assert run(["--root", "/home/jonathon/ZWork"]).returncode == 3
    assert run(["--root", "192.168.1.20"]).returncode == 3
    assert run(["--root", "/mnt/backup/x"]).returncode == 3


def test_rc3_stderr_never_echoes_value():
    r2 = run(["--root", "10.1.2.3"])
    assert r2.returncode == 3
    assert "10.1.2.3" not in r2.stderr


def test_json_and_md_outputs(tmp_path):
    d = src_dir(tmp_path, "out")
    (d / "s.css").write_text("p{font-size:16px;line-height:1.2}",
                             encoding="utf-8")
    j = tmp_path / "o.json"
    m = tmp_path / "o.md"
    r = run(["--root", str(d), "--json-out", str(j), "--md-out", str(m)])
    assert r.returncode == 1, r.stderr
    rep = json.loads(j.read_text())
    assert rep["schema"] == M.SCHEMA
    assert {"errors", "advisories"} <= set(rep["counts"])
    assert rep["findings"][0]["law"] in ("T1", "T2", "T4", "T5")
    assert "ladder" in m.read_text() or "law" in m.read_text()


def test_determinism_same_bytes(tmp_path):
    d = src_dir(tmp_path, "det")
    (d / "s.css").write_text(
        ":root{--s:1rem} p{font-size:var(--s);line-height:1.2}"
        "h2{font-size:2.31rem;line-height:34px}", encoding="utf-8")
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    run(["--root", str(d), "--json-out", str(a)])
    run(["--root", str(d), "--json-out", str(b)])
    assert a.read_bytes() == b.read_bytes()


def test_theme_filter_no_crash(tmp_path):
    d = src_dir(tmp_path, "tf")
    (d / "s.css").write_text(
        "[data-theme='dino']{--s:2rem}body{font-size:var(--s,1rem);"
        "line-height:1.6}", encoding="utf-8")
    assert run(["--root", str(d), "--theme", "dino"]).returncode in (0, 1)
    r2 = run(["--root", str(d), "--theme", "nope"])
    assert "Traceback" not in r2.stderr
    assert r2.returncode in (0, 1, 2)


def test_md_render_smoke_from_rep(tmp_path):
    rep = gate(tmp_path, "mdr", "p{font-size:16px;line-height:1.2}")
    md = M.render_md(rep)
    assert md.startswith("# Typography")
    assert "| law | SC | sev |" in md
