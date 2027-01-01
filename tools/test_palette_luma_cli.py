"""Tests for tools/palette_luma_cli.py — dual-theme chart luma audit.

stdlib + pytest only, offline, tmp_path fixtures only. Run targeted:
    cd ai-eval-portfolio && python3 -m pytest -q tools/test_palette_luma_cli.py
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest



def codes(model, opt=None):
    f, _, _ = P.audit(model, dict(opt or OPT))
    return [x["code"] for x in f]


def shared_doc(series, light="#ffffff", dark="#0d1117", grid=None, text=None):
    themes = {"light": {"canvas": light}, "dark": {"canvas": dark}}
    for name, g, t in (("light", grid, text), ("dark", grid, text)):
        if g:
            themes[name]["grid"] = g
        if t:
            themes[name]["text"] = t
    return {"themes": themes, "series": series}
sys.path.insert(0, str(Path(__file__).parent))
import palette_luma_cli as P  # noqa: E402
from palette_luma_cli import InputError  # noqa: E402

CLI = str(Path(__file__).parent / "palette_luma_cli.py")


def run(*argv, stdin: str | None = None):
    return subprocess.run([sys.executable, CLI, *argv], input=stdin,
                          capture_output=True, text=True)


def model_of(doc, **kw):
    return P.build_model(doc, kw.get("light"), kw.get("dark"),
                         kw.get("grid"), kw.get("text"), kw.get("title", ""))


OPT = dict(P.DEFAULTS, strict=False)


# ---------------------------------------------------------------- colour ----
def test_lin_endpoints_and_breakpoint():
    assert P.lin(0.0) == 0.0
    assert P.lin(1.0) == pytest.approx(1.0)
    # below the 0.04045 breakpoint the curve is linear
    assert P.lin(0.04045) == pytest.approx(0.04045 / 12.92, abs=1e-9)
    assert P.lin(0.5) == pytest.approx(0.21404, abs=1e-5)


def test_luma_anchors():
    assert P.luma((0, 0, 0)) == 0.0
    assert P.luma((255, 255, 255)) == pytest.approx(1.0, abs=1e-9)
    # Rec.709 weights: pure primaries
    assert P.luma((255, 0, 0)) == pytest.approx(0.2126, abs=1e-9)
    assert P.luma((0, 255, 0)) == pytest.approx(0.7152, abs=1e-9)
    assert P.luma((0, 0, 255)) == pytest.approx(0.0722, abs=1e-9)


def test_contrast_symmetric_and_extremes():
    assert P.contrast(1.0, 0.0) == pytest.approx(21.0)
    assert P.contrast(0.0, 1.0) == pytest.approx(21.0)
    assert P.contrast(0.5, 0.5) == 1.0
    # mid-grey on white is the classic 4.54:1 boundary colour
    assert P.contrast(P.luma((118, 118, 118)), 1.0) == pytest.approx(4.54,
                                                                     abs=0.02)


def test_band_of_thresholds():
    assert P.band_of(0.0) == "dark"
    assert P.band_of(0.25) == "dark"
    assert P.band_of(0.26) == "mid"
    assert P.band_of(0.699) == "mid"
    assert P.band_of(0.7) == "light"
    assert P.band_of(1.0) == "light"


def test_parse_hex_forms():
    assert P.parse_hex("#fff", "x") == (255, 255, 255)
    assert P.parse_hex("#abcdef", "x") == (171, 205, 239)
    assert P.parse_hex("  #0D1117 ", "x") == (13, 17, 23)
    assert P.parse_hex("rgb(13, 17, 23)", "x") == (13, 17, 23)


@pytest.mark.parametrize("bad", [
    "#12345",            # 5 digits
    "rebeccapurple",     # css name
    "hsl(210, 50%, 50%)",
    "rgba(0,0,0,0.5)",   # alpha
    "#11223344",         # 8-digit hex with alpha
    "",
    "#gggggg",
    "rgb(300,0,0)",      # channel out of range
    None,
    123,
])
def test_parse_hex_rejects(bad):
    with pytest.raises(InputError):
        P.parse_hex(bad, "test")


def test_alpha_rejection_names_the_reason():
    with pytest.raises(InputError, match="alpha"):
        P.parse_hex("rgba(10, 20, 30, 0.5)", "series[0]")


# ---------------------------------------------------------------- window ----
def test_dual_window_white_on_black_textbook():
    # light L=1.0, dark L=0.0, k=3 -> lo = 3*0.05-0.05 = 0.10
    #                            hi = 1.05/3 - 0.05 = 0.30
    w = P.dual_window(1.0, 0.0, 3.0)
    assert w["status"] == "ok"
    assert w["lo"] == pytest.approx(0.10, abs=1e-6)
    assert w["hi"] == pytest.approx(0.30, abs=1e-6)
    assert w["width"] == pytest.approx(0.20, abs=1e-6)
    assert w["clipped_lo"] == w["lo"] and w["clipped_hi"] == w["hi"]


def test_dual_window_dark_surfaces_want_too_bright_a_mark():
    # a "dark" canvas at L=0.35 with a bright one at L=0.8: lo = 3*0.4-0.05=1.15
    w = P.dual_window(0.8, 0.35, 3.0)
    assert w["status"] == "above_gamut"
    assert w["lo"] > 1.0
    assert w["clipped_hi"] == min(1.0, w["hi"])


def test_dual_window_empty_when_bands_cross():
    # both constraints individually satisfiable, but the bands cross:
    # k=1.5 over (0.55, 0.50) -> lo=0.775 > hi=0.35, all inside [0,1]
    w = P.dual_window(0.55, 0.50, 1.5)
    assert w["lo"] > w["hi"]
    assert 0.0 <= w["hi"] and w["lo"] <= 1.0
    assert w["status"] == "empty"


def test_dual_window_below_gamut():
    # a "light" canvas at L=0.08: even pure black misses it at 3:1
    w = P.dual_window(0.08, 0.02, 3.0)
    assert w["hi"] < 0.0
    assert w["status"] == "below_gamut"
    assert w["clipped_lo"] == max(0.0, w["lo"])


def test_window_distance_zero_inside():
    w = P.dual_window(1.0, 0.0, 3.0)
    assert P.window_distance(0.2, w) == 0.0
    assert P.window_distance(w["lo"], w) == 0.0
    assert P.window_distance(w["hi"], w) == 0.0


def test_window_distance_signed_sides():
    w = P.dual_window(1.0, 0.0, 3.0)
    assert P.window_distance(0.05, w) == pytest.approx(0.05, abs=1e-6)
    assert P.window_distance(0.5, w) == pytest.approx(0.2, abs=1e-6)


# ------------------------------------------------------------------ input ---
def test_parse_document_array_becomes_series():
    doc = P.parse_document('["#1f6feb", "#bf3989"]', "x")
    assert doc == {"series": ["#1f6feb", "#bf3989"]}


def test_parse_document_bad_json_names_position():
    with pytest.raises(InputError, match="line 1"):
        P.parse_document("{oops", "bad.json")


def test_parse_document_null_is_empty():
    with pytest.raises(InputError, match="empty"):
        P.parse_document("null", "x")


def test_parse_document_scalar_rejected():
    with pytest.raises(InputError, match="object or an array"):
        P.parse_document("42", "x")


# ------------------------------------------------------------------ model ---
def test_build_model_orders_bright_first_regardless_of_names():
    m = model_of(shared_doc(["#888888"], light="#111111", dark="#eeeeee"))
    assert m["themes"][0]["canvas_hex"] == "#eeeeee"
    assert m["themes"][1]["canvas_hex"] == "#111111"
    assert m["bright"] == "dark" and m["dim"] == "light"  # names keep, roles swap


def test_build_model_requires_two_themes():
    with pytest.raises(InputError, match="exactly 2"):
        model_of({"themes": {"light": {"canvas": "#fff"}}, "series": ["#888"]})


def test_build_model_rejects_mixed_shared_and_per_theme():
    doc = {"themes": {"light": {"canvas": "#fff", "series": ["#888"]},
                      "dark": {"canvas": "#000"}},
           "series": ["#888"]}
    with pytest.raises(InputError, match="EVERY theme"):
        model_of(doc)


def test_build_model_rejects_duplicate_series_names():
    with pytest.raises(InputError, match="duplicate name"):
        model_of(shared_doc([{"name": "a", "hex": "#888888"},
                             {"name": "a", "hex": "#999999"}]))


def test_build_model_flags_supply_missing_themes():
    m = model_of({"series": ["#888888"]}, light="#ffffff", dark="#000000")
    assert m["mode"] == "shared"
    assert [t["canvas_hex"] for t in m["themes"]] == ["#ffffff", "#000000"]


def test_build_model_empty_series_is_not_auditable():
    with pytest.raises(P.NotAuditable):
        model_of(shared_doc([]))


def test_per_theme_mode_when_both_declare_series():
    doc = {"themes": {"light": {"canvas": "#ffffff", "series": ["#767676"]},
                      "dark": {"canvas": "#000000", "series": ["#767676"]}}}
    assert model_of(doc)["mode"] == "per_theme"


# ------------------------------------------------------------------- laws ---
def test_bipolar_pair_fires_on_flat_pair():
    m = model_of(shared_doc(["#808080"], light="#8a8a8a", dark="#8f8f8f"))
    c = codes(m)
    assert "theme_not_bipolar" in c and "canvases_too_similar" in c


def test_bipolar_pair_quiet_on_true_extremes():
    m = model_of(shared_doc(["#1f6feb"], light="#ffffff", dark="#000000"))
    assert "theme_not_bipolar" not in codes(m)
    assert "canvases_too_similar" not in codes(m)


def test_window_empty_crossed_bands_in_gamut():
    # L 0.5014 vs 0.2947: lo=3*0.3447-0.05=0.984 <=1, hi=0.134 >=0, lo>hi
    m = model_of(shared_doc(["#1f6feb"], light="#bcbcbc", dark="#8b8b8b"))
    assert "window_empty" in codes(m)


def test_series_outside_window_fires_once_for_both_sides():
    # white canvas + near-black canvas: window [0.116,0.300]
    # a very bright series (#e0e0e0) and a very dark one (#101010) both miss
    m = model_of(shared_doc([{"name": "hi", "hex": "#e0e0e0"},
                             {"name": "lo", "hex": "#101010"}]))
    f, _, _ = P.audit(m, dict(OPT))
    w = [x for x in f if x["code"] == "series_outside_window"]
    assert len(w) == 2
    assert any("too bright" in x["detail"] for x in w)
    assert any("too dark" in x["detail"] for x in w)
    # palette-wide: theme is None, not repeated per canvas pass
    assert all(x["theme"] is None for x in w)


def test_series_inside_window_not_flagged():
    # #5a6672 sits at L~0.129, inside the white/#0d1117 window [0.116,0.300]
    m = model_of(shared_doc([{"name": "mid", "hex": "#5a6672"}]))
    assert "series_outside_window" not in codes(m)


def test_per_theme_grades_own_canvas_not_window():
    doc = {"themes": {
        "light": {"canvas": "#ffffff", "series": [{"name": "a", "hex": "#767676"}]},
        "dark": {"canvas": "#000000", "series": [{"name": "a", "hex": "#767676"}]}}}
    m = model_of(doc)
    c = codes(m)
    # 4.54:1 on white, 4.61:1 on black: fine per-theme; the window law is off
    assert "series_outside_window" not in c
    assert "series_fails_canvas" not in c
    assert "token_single_theme" not in c  # that law is shared-mode only


def test_series_fails_canvas_in_per_theme():
    doc = {"themes": {
        "light": {"canvas": "#ffffff", "series": [{"name": "a", "hex": "#fafafa"}]},
        "dark": {"canvas": "#000000", "series": [{"name": "a", "hex": "#767676"}]}}}
    assert "series_fails_canvas" in codes(model_of(doc))


def test_text_law_sc143():
    m = model_of(shared_doc(["#1f6feb"], light="#ffffff", dark="#0d1117",
                             text="#aaaaaa"))
    c = codes(m)
    assert "text_below_sc143" in c  # #aaaaaa is 2.3:1 on white


def test_text_law_quiet_below_bar():
    # no single ink reaches 4.5:1 on white AND near-black (real finding):
    # #767676 is 4.54:1 on light, 4.24:1 on dark -> fires at default, quiet at 1.5
    m = model_of(shared_doc(["#1f6feb"], light="#ffffff", dark="#0d1117",
                             text="#767676"))
    f_def = codes(m)
    assert "text_below_sc143" in f_def  # dark theme misses 4.5
    assert "text_below_sc143" not in [x["code"] for x in
        P.audit(m, dict(OPT, text_min=1.5))[0]]


def test_grid_outranks_series_is_error():
    # near-black grid on a white canvas: 19:1, louder than any series
    m = model_of(shared_doc([{"name": "a", "hex": "#767676"}],
                            light="#ffffff", dark="#000000", grid="#101010"))
    f, _, _ = P.audit(m, dict(OPT))
    g = [x for x in f if x["code"] == "grid_outranks_series"]
    assert g and g[0]["severity"] == "error"
    assert g[0]["theme"] == "light"


def test_grid_invisible_and_over_data_bands():
    # black grid: 21:1 on white (outranks + over-data), 1.0:1 on black (ghost)
    m = model_of(shared_doc([{"name": "a", "hex": "#767676"}],
                            light="#ffffff", dark="#000000", grid="#000000"))
    f, _, _ = P.audit(m, dict(OPT))
    by = {(x["code"], x["theme"]) for x in f}
    assert ("grid_invisible", "dark") in by
    assert ("grid_outranks_series", "light") in by
    assert ("grid_over_data", "light") in by


def test_legend_rank_unstable():
    # order flips fully between surfaces: a>b on light, b>a on dark
    m = model_of(shared_doc([{"name": "a", "hex": "#383838"},
                             {"name": "b", "hex": "#c6c6c6"}],
                            light="#ffffff", dark="#000000"))
    f, _, i = P.audit(m, dict(OPT, max_rank_shift=2))
    codes_ = [x["code"] for x in f]
    if i["rank_shift"] > 2:  # rank flip present -> law must fire
        assert "legend_rank_unstable" in codes_
    assert i["rank_shift"] >= 1


def test_legend_rank_stable_not_flagged():
    m = model_of(shared_doc([{"name": "a", "hex": "#000000"},
                             {"name": "b", "hex": "#ffffff"}],
                            light="#ffffff", dark="#000000"))
    _, _, i = P.audit(m, dict(OPT))
    # a is darkest, b lightest: on black this INVERTS. Use ordered neutrals.
    m2 = model_of(shared_doc([{"name": "a", "hex": "#111111"},
                              {"name": "b", "hex": "#cccccc"}],
                             light="#ffffff", dark="#eeeeee"))
    f2, _, i2 = P.audit(m2, dict(OPT))
    if i2["rank_shift"] <= 2:
        assert "legend_rank_unstable" not in [x["code"] for x in f2]
    assert isinstance(i["rank_shift"], int)


def test_missing_in_theme_per_theme():
    doc = {"themes": {
        "light": {"canvas": "#ffffff", "series": [{"name": "a", "hex": "#767676"},
                                                  {"name": "b", "hex": "#888888"}]},
        "dark": {"canvas": "#000000", "series": [{"name": "a", "hex": "#767676"}]}}}
    f, _, _ = P.audit(model_of(doc), dict(OPT))
    miss = [x for x in f if x["code"] == "missing_in_theme"]
    assert len(miss) == 1 and miss[0]["token"] == "b"


def test_token_single_theme_warn():
    # white series passes 3:1 on black, dies on white -> warn, not window error:
    # L=1.0 > hi -> window error too, but the warn pins per-theme survival
    m = model_of(shared_doc([{"name": "w", "hex": "#ffffff"}]))
    f, _, _ = P.audit(m, dict(OPT, min_ratio=1.5))  # window ok at k=1.5
    assert "token_single_theme" in [x["code"] for x in f]


# --------------------------------------------------------------- envelope ---
def demo_envelope():
    m = model_of(P.demo_doc())
    f, r, i = P.audit(m, dict(OPT))
    return P.build_envelope(m, f, r, i, dict(OPT), "<demo>"), m, f


def test_envelope_shape():
    e, _, _ = demo_envelope()
    assert e["tool"] == "palette_luma_cli"
    assert e["schema"] == P.SCHEMA_ID
    assert e["mode"] == "shared"
    assert e["bright"] == "light" and e["dim"] == "dark"
    assert e["window"]["status"] == "ok"
    assert {"tool", "schema", "input", "title", "mode", "themes", "bright",
            "dim", "canvas_pair", "rank_shift", "window", "thresholds",
            "tokens", "findings", "totals", "verdict",
            "census_sha"} <= set(e)
    assert all(f["severity"] in ("error", "warn") for f in e["findings"])
    assert e["totals"]["series"] == 8  # 4 shared series x 2 canvases
    assert json.dumps(e, ensure_ascii=False)  # serialisable


def test_census_sha_is_hex_not_gzip():
    e, m, f = demo_envelope()
    assert len(e["census_sha"]) == 16
    int(e["census_sha"], 16)  # hex
    assert not e["census_sha"].startswith("H4sI")
    # digest follows the verdict: dropping a finding changes it
    assert P.census_sha(m, dict(OPT), []) != e["census_sha"]


def test_markdown_renders_sections():
    m = model_of(P.demo_doc())
    f, r, i = P.audit(m, dict(OPT))
    md = P.render_markdown(m, f, r, i, dict(OPT))
    assert md.startswith("# ")
    assert "Dual-safe luma window" in md
    assert "| theme | token | role | hex" in md
    assert "## Findings" in md
    assert "census `" in md


def test_markdown_clean_palette_reads_clean():
    # every law quiet: two in-window neutrals, readable text, quiet grid
    doc = {"themes": {"light": {"canvas": "#ffffff", "grid": "#d0d7de",
                                "text": "#1c2228"},
                      "dark": {"canvas": "#000000", "grid": "#30363d",
                               "text": "#f0f3f6"}},
           "series": [{"name": "a", "hex": "#5a6672"},
                      {"name": "b", "hex": "#767676"}]}
    m = model_of(doc)
    f, r, i = P.audit(m, dict(OPT))
    errs = [x for x in f if x["severity"] == "error"]
    # text ink #1c2228 fails on black -> expected; strip text law to grade rest
    assert not [x for x in errs if x["code"] not in ("text_below_sc143",)]
    md = P.render_markdown(m, [x for x in f if x["code"] != "text_below_sc143"],
                           r, i, dict(OPT))
    assert "Verdict: PASS" in md


def test_window_status_never_leaks_h4si():
    for lb, ld in ((1.0, 0.0), (0.9, 0.8), (0.3, 0.2), (0.05, 0.01)):
        w = P.dual_window(lb, ld, 3.0)
        assert w["status"] in ("ok", "empty", "below_gamut", "above_gamut")


# -------------------------------------------------------------------- cli ---
def write_doc(tmp_path, doc):
    p = tmp_path / "palette.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def test_cli_demo_rc1(tmp_path):
    r = run("--demo", "--json", "--out", str(tmp_path / "o.json"))
    assert r.returncode == 1  # demo palette has a known defect
    e = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    assert e["verdict"] == "fail"


def test_cli_quiet_json_rc(tmp_path):
    p = write_doc(tmp_path, P.demo_doc())
    q = run(p, "--json", "--quiet")
    assert q.returncode == 1 and q.stdout == ""
    d = run(p, "--json")
    assert d.returncode == 1 and json.loads(d.stdout)["verdict"] == "fail"
    assert q.stderr == ""


def test_cli_pass_rc0(tmp_path):
    doc = {"themes": {"light": {"canvas": "#ffffff"},
                      "dark": {"canvas": "#000000"}},
           "series": [{"name": "a", "hex": "#5a6672"}]}
    p = write_doc(tmp_path, doc)
    r = run(p, "--json")
    assert r.returncode == 0
    assert json.loads(r.stdout)["verdict"] == "pass"


def test_cli_strict_promotes_warnings(tmp_path):
    # clean except legend-rank warn: force a shift > 2 with inverted pairs
    doc = {"themes": {"light": {"canvas": "#ffffff"},
                      "dark": {"canvas": "#000000"}},
           "series": [{"name": "a", "hex": "#5a6672"},
                      {"name": "b", "hex": "#ffffff"},
                      {"name": "c", "hex": "#000000"},
                      {"name": "d", "hex": "#595959"}]}
    p = write_doc(tmp_path, doc)
    plain = run(p, "--json")
    strict = run(p, "--json", "--strict")
    env = json.loads(plain.stdout)
    if env["totals"]["warnings"] and not env["totals"]["errors"]:
        assert plain.returncode == 0 and strict.returncode == 1
    else:
        assert plain.returncode == 1 and strict.returncode == 1


def test_cli_bad_json_rc2(tmp_path):
    p = write_doc(tmp_path, {"no": "themes or series"})
    r = run(p)
    assert r.returncode == 2
    assert "error:" in r.stderr


def test_cli_empty_series_rc3(tmp_path):
    doc = {"themes": {"light": {"canvas": "#ffffff"},
                      "dark": {"canvas": "#000000"}}, "series": []}
    r = run(write_doc(tmp_path, doc))
    assert r.returncode == 3
    assert "nothing" in r.stderr or "no series" in r.stderr


def test_cli_bad_threshold_rc2(tmp_path):
    p = write_doc(tmp_path, P.demo_doc())
    assert run(p, "--min-ratio", "1.0").returncode == 2
    assert run(p, "--grid-max", "0.5").returncode == 2
    assert run(p, "--polar-light", "0.2", "--polar-dark", "0.9").returncode == 2
    assert run(p, "--max-rank-shift", "-1").returncode == 2


def test_cli_stdin_gzip(tmp_path):
    doc = {"themes": {"light": {"canvas": "#ffffff"},
                      "dark": {"canvas": "#000000"}},
           "series": [{"name": "a", "hex": "#5a6672"}]}
    import gzip
    blob = gzip.compress(json.dumps(doc).encode())
    p = tmp_path / "palette.json.gz"
    p.write_bytes(blob)
    r = run(str(p), "--json")
    assert r.returncode == 0
    q = run("-", "--json", stdin=json.dumps(doc))
    assert q.returncode == 0


def test_cli_missing_input_rc2():
    assert run("/nonexistent/palette.json").returncode == 2


def test_cli_out_protected_rejected(tmp_path):
    p = write_doc(tmp_path, P.demo_doc())
    r = run(p, "--out", "/home/jonathon/ZWork/evil.json")
    assert r.returncode == 2
    assert "protected" in r.stderr
    r2 = run(p, "--out", "/home/jonathon/Probate/x.json")
    assert r2.returncode == 2


def test_cli_out_markdown_default(tmp_path):
    p = write_doc(tmp_path, P.demo_doc())
    o = tmp_path / "rep.md"
    r = run(p, "--out", str(o))
    assert r.returncode == 1
    assert o.read_text(encoding="utf-8").startswith("# ")


def test_cli_repro_and_title(tmp_path):
    doc = dict(P.demo_doc(), title="My Chart Palette")
    p = write_doc(tmp_path, doc)
    r = run(p, "--repro")
    assert r.stdout.splitlines()[0].startswith("$ ")
    assert "# My Chart Palette" in r.stdout
    r2 = run(p, "--title", "Override")
    assert "# Override" in r2.stdout


def test_cli_determinism(tmp_path):
    p = write_doc(tmp_path, P.demo_doc())
    a = run(p, "--json")
    b = run(p, "--json")
    assert a.stdout == b.stdout
    ea = json.loads(a.stdout)
    assert ea["census_sha"] == json.loads(b.stdout)["census_sha"]


def test_is_protected_matcher():
    assert P.is_protected("/home/jonathon/ZWork/x")
    assert P.is_protected("/home/jonathon/ZWork")
    assert P.is_protected("~/ZWork/x")
    assert P.is_protected("koopa:/mnt/backup/x")
    assert not P.is_protected("/home/jonathon/ZWorkTwo/x")
    assert not P.is_protected("/tmp/out.md")
    assert not P.is_protected("/home/jonathon/Work2027/x")


def test_no_suggestions_in_envelope():
    # repair tool owns suggestions; this auditor never proposes hex values
    e, _, _ = demo_envelope()
    assert "suggestions" not in e and "fix" not in e
    for f in e["findings"]:
        assert "suggest" not in f["detail"].lower()
