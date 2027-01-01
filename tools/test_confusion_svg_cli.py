"""Tests for tools/confusion_svg_cli.py — the quantised, dead-band-skipping
confusion-matrix heatmap SVG tool.

Contract under test:
  * WCAG AA relative-luminance math, and the ink "dead band" the quantised
    ladder is designed to never enter;
  * ingest normalisation for every accepted input shape, with strict
    rejection of floats/bools/negatives/non-squares/duplicate labels;
  * Fraction-exact metrics pinned against hand-derived values;
  * census (gzip+base64) embed/round-trip and --check drift detection;
  * the rc matrix 0/1/2/3/4 and the protected-archive write guard
    (including '..' traversal).
"""
import io
import os
import json
import sys
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree

import pytest

from tools.confusion_svg_cli import (
    ACCENT,
    CENSUS_TAG,
    DARK_TARGETS,
    DEAD_BAND,
    LIGHT_TARGETS,
    ContrastError,
    EmptyMatrix,
    InputError,
    band_index,
    build_ramp,
    census_decode,
    census_encode,
    census_sha,
    check_svg,
    contrast_ratio,
    demo_document,
    fmt_share,
    hex_to_rgb,
    ingest,
    is_protected,
    linear_to_srgb,
    load_text,
    main,
    make_census,
    markdown_report,
    metrics,
    pick_text_color,
    read_input,
    rel_lum,
    render_svg,
    require_writable,
    share_matrix,
    srgb_to_linear,
    truncate,
)

DEMO = [[412, 31, 7],
        [58, 203, 44],
        [11, 26, 291]]
LABELS = ["supported", "unsupported", "contradicted"]
BIG8 = [[400, 12, 5, 3, 9, 1, 2, 4],
        [20, 350, 14, 6, 2, 8, 1, 3],
        [7, 22, 300, 18, 5, 2, 9, 4],
        [3, 9, 25, 260, 12, 6, 2, 8],
        [11, 4, 8, 21, 220, 15, 6, 3],
        [2, 13, 5, 7, 24, 190, 17, 9],
        [6, 3, 15, 4, 9, 26, 160, 21],
        [1, 7, 4, 12, 6, 3, 28, 140]]


# ---------------------------------------------------------------- colour math
def test_srgb_linear_endpoints_and_monotonic():
    assert srgb_to_linear(0.0) == 0.0
    assert srgb_to_linear(255.0) == pytest.approx(1.0)
    lo = [srgb_to_linear(float(v)) for v in range(0, 256, 8)]
    assert lo == sorted(lo)


def test_linear_to_srgb_clamps_and_inverts():
    assert linear_to_srgb(-0.2) == 0
    assert linear_to_srgb(1.4) == 255
    for v8 in (0, 13, 128, 255):
        assert linear_to_srgb(srgb_to_linear(float(v8))) == v8


def test_hex_to_rgb_forms():
    assert hex_to_rgb("#0d1117") == (0x0D, 0x11, 0x17)
    assert hex_to_rgb("1f6feb") == (0x1F, 0x6F, 0xEB)


def test_rel_lum_known_values():
    assert rel_lum("#ffffff") == pytest.approx(1.0, abs=1e-6)
    assert rel_lum("#000000") == 0.0
    assert rel_lum("#808080") == pytest.approx(0.21586, abs=1e-4)


def test_contrast_ratio_symmetry_and_extremes():
    assert contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0)
    assert contrast_ratio("#0d1117", "#ffffff") == \
        contrast_ratio("#ffffff", "#0d1117")
    assert contrast_ratio("#abcdef", "#abcdef") == pytest.approx(1.0)


def test_accent_constants_are_linear_channels():
    assert len(ACCENT) == 3 and all(0.0 <= a <= 1.0 for a in ACCENT)
    # #1f6feb linearised (ramp accent is hand-tuned; blue differs ~0.016)
    assert ACCENT == pytest.approx(tuple(srgb_to_linear(float(c))
                                          for c in hex_to_rgb("#1f6feb")),
                                   abs=2e-2)


# ---------------------------------------------------------------- the ladder
def test_ramp_dark_is_sorted_by_luminance():
    ls = [rel_lum(h) for h in build_ramp(DARK_TARGETS)]
    assert ls == sorted(ls)


def test_ramp_light_is_reverse_sorted_by_luminance():
    ls = [rel_lum(h) for h in build_ramp(LIGHT_TARGETS)]
    assert ls == sorted(ls, reverse=True)


def test_no_ramp_fill_lands_in_the_ink_dead_band():
    """The design property: every quantised fill has SOME ink >= 4.5:1.
    A fill inside DEAD_BAND would fail with both white and near-black."""
    for targets in (DARK_TARGETS, LIGHT_TARGETS):
        for hexs in build_ramp(targets):
            L = rel_lum(hexs)
            assert not (DEAD_BAND[0] <= L <= DEAD_BAND[1]), \
                f"{hexs} sits in the dead band (L={L:.4f})"
            _, ratio = pick_text_color(hexs, "#0d1117")
            assert ratio >= 4.5, f"{hexs} best ink only {ratio:.3f}"


def test_dead_band_really_exists_for_synthetic_gray():
    """If the band were empty the previous test would prove nothing: a mid
    gray at L~0.19 must fail BOTH candidate inks."""
    fill = "#7b7b7b"
    assert DEAD_BAND[0] <= rel_lum(fill) <= DEAD_BAND[1]
    white = contrast_ratio("#ffffff", fill)
    dark = contrast_ratio("#0d1117", fill)
    assert white < 4.5 and dark < 4.5


def test_pick_text_color_tiebreak_uses_page_bg():
    ink, _ = pick_text_color("#7b7b7b", "#ffffff")   # dead-band fill
    assert ink in ("#ffffff", "#0d1117")
    ink, ratio = pick_text_color("#0d1117", "#0d1117")
    assert ink == "#ffffff" and ratio > 15
    ink, ratio = pick_text_color("#ffffff", "#ffffff")
    assert ink == "#0d1117" and ratio > 15


def test_band_index_edges():
    assert band_index(-0.5, 8) == 0
    assert band_index(0.0, 8) == 0
    assert band_index(0.12, 8) == 0
    assert band_index(0.999, 8) == 7
    assert band_index(1.5, 8) == 7


def test_truncate_ellipsis():
    assert truncate("short") == "short"
    assert truncate("exactly14chr!!") == "exactly14chr!!"
    cut = truncate("exactly15chr!!!")
    assert cut == "exactly15chr!\u2026" and len(cut) == 14


# ---------------------------------------------------------------- ingest
def test_ingest_object_counts_form():
    labs, cnt = ingest({"labels": LABELS, "counts": DEMO})
    assert labs == LABELS and cnt == DEMO


def test_ingest_object_matrix_alias():
    labs, cnt = ingest({"labels": ["a", "b"], "matrix": [[1, 2], [3, 4]]})
    assert labs == ["a", "b"] and cnt == [[1, 2], [3, 4]]


def test_ingest_bare_square_matrix():
    labs, cnt = ingest([[3, 1], [2, 8]])
    assert labs == ["c0", "c1"] and cnt == [[3, 1], [2, 8]]


def test_ingest_predictions_wrapper_and_keys():
    doc = {"predictions": [
        {"true": "a", "pred": "a"},
        {"actual": "a", "predicted": "b"},
        {"gold": "b", "output": "b"},
        {"label": "b", "model": "b"},
    ]}
    labs, cnt = ingest(doc)
    assert labs == ["a", "b"]
    assert cnt == [[1, 1], [0, 2]]


def test_ingest_bare_prediction_list():
    labs, cnt = ingest([{"true": "x", "pred": "x"},
                        {"true": "y", "pred": "x"}])
    assert labs == ["x", "y"] and cnt == [[1, 0], [1, 0]]


def test_ingest_label_order_first_appearance():
    labs, _ = ingest([{"true": "z", "pred": "m"},
                      {"true": "m", "pred": "z"}])
    assert labs == ["z", "m"]


def test_ingest_duplicate_keys_must_agree():
    with pytest.raises(InputError, match="conflicting"):
        ingest([{"true": "a", "gold": "b", "pred": "a"}])


def test_ingest_rejects_bad_cell_types():
    for bad in ([[1.5, 0], [0, 1]], [[True, 0], [0, 1]], [[-1, 0], [2, 3]]):
        with pytest.raises(InputError):
            ingest(bad)


def test_ingest_rejects_non_square():
    with pytest.raises(InputError, match="not square"):
        ingest([[1, 2]])
    with pytest.raises(InputError):
        ingest({"labels": ["a", "b"], "counts": [[1, 2], [3]]})


def test_ingest_rejects_out_of_range_label_counts():
    with pytest.raises(InputError, match="2..12"):
        ingest({"labels": ["a"], "counts": [[1]]})


def test_ingest_rejects_duplicate_labels_and_blanks():
    with pytest.raises(InputError, match="unique"):
        ingest({"labels": ["a", "a"], "counts": [[1, 2], [3, 4]]})
    with pytest.raises(InputError):
        ingest({"labels": ["a", "  "], "counts": [[1, 2], [3, 4]]})


def test_ingest_rejects_unsupported_shapes():
    with pytest.raises(InputError):
        ingest("nope")
    with pytest.raises(InputError):
        ingest({"labels": ["a", "b"]})
    with pytest.raises(InputError):
        ingest([1, 2, 3])


def test_load_text_and_read_input_errors(tmp_path):
    assert load_text('{"a": 1}') == {"a": 1}
    assert load_text("# comment only line\n[1, 2]") == [1, 2]
    with pytest.raises(InputError, match="empty input"):
        load_text("")
    with pytest.raises(InputError, match="invalid JSON"):
        load_text("{oops")
    with pytest.raises(InputError, match="not found"):
        read_input(str(tmp_path / "missing.json"))
    good = tmp_path / "ok.json"
    good.write_text("[[1,2],[3,4]]", encoding="utf-8")
    assert read_input(str(good)) == "[[1,2],[3,4]]"


# ---------------------------------------------------------------- metrics
def test_metrics_demo_pins_exact_fractions():
    m = metrics(LABELS, DEMO)
    assert m["n"] == 1083
    assert m["accuracy_exact"] == "302/361"
    assert Fraction(m["accuracy_exact"]) == Fraction(906, 1083)
    per = m["per_class"]
    assert Fraction(per[0]["precision"] * 481).limit_denominator(999) == 412
    assert per[0]["support"] == 450 and per[0]["predicted"] == 481
    assert per[0]["f1"] == pytest.approx(
        float(2 * Fraction(412, 481) * Fraction(412, 450)
              / (Fraction(412, 481) + Fraction(412, 450))))
    macro = sum(Fraction(p["f1"]).limit_denominator(10 ** 9)
                for p in per) / 3
    assert m["macro_f1"] == pytest.approx(float(macro), abs=1e-9)
    bal = (Fraction(412, 450) + Fraction(203, 305) + Fraction(291, 328)) / 3
    assert m["balanced_accuracy"] == pytest.approx(float(bal), abs=1e-9)


def test_metrics_binary_exact():
    m = metrics(["p", "n"], [[3, 1], [2, 8]])
    assert m["accuracy_exact"] == "11/14"
    assert m["classes"] == 2
    assert m["per_class"][0]["false_positive"] == 2
    assert m["per_class"][0]["false_negative"] == 1


def test_metrics_zero_column_precision_is_none():
    m = metrics(["a", "b"], [[0, 5], [0, 5]])
    pc = m["per_class"][0]
    assert pc["precision"] is None and pc["f1"] == 0.0
    assert pc["recall"] == 0.0


def test_metrics_rejects_empty():
    with pytest.raises(EmptyMatrix):
        metrics(["a", "b"], [[0, 0], [0, 0]])


def test_share_matrix_modes_and_none_denominator():
    cnt = [[2, 2], [0, 4]]
    sh, sc = share_matrix(cnt, "row")
    assert sh[0][0] == Fraction(1, 2) and sc[1][0] == 0.0
    sh, _ = share_matrix(cnt, "col")
    assert sh[0][1] == Fraction(1, 3) and sh[1][1] == Fraction(2, 3)
    sh, _ = share_matrix(cnt, "total")
    assert sh[1][1] == Fraction(1, 2) and sh[0][0] == Fraction(1, 4)
    sh, sc = share_matrix([[0, 5], [0, 5]], "row")
    assert sh[1][0] == Fraction(0, 5)
    sh, sc = share_matrix([[0, 5], [0, 5]], "col")
    assert sh[0][0] is None and sc[0][0] == 0.0
    sh, sc = share_matrix([[0, 0], [1, 1]], "col")
    assert sh[0][0] == Fraction(0, 1) and sh[1][0] == Fraction(1, 1)


def test_fmt_share():
    assert fmt_share(None) == "\u2014"
    assert fmt_share(Fraction(1, 3)) == "33.3%"


# ---------------------------------------------------------------- census
def test_census_roundtrip():
    cen = make_census(LABELS, DEMO, {"mode": "row"})
    blob = f"prefix {CENSUS_TAG} {census_encode(cen)} suffix"
    assert census_decode(blob) == cen


def test_census_decode_absent_or_corrupt():
    assert census_decode("<svg>plain</svg>") is None
    assert census_decode(f"{CENSUS_TAG} not-base64!!") is None
    assert census_decode(f"{CENSUS_TAG} aGVsbG8=") is None  # gzip-decodes to str


def test_census_sha_changes_with_counts_only():
    a = make_census(["x", "y"], [[1, 2], [3, 4]], {})
    b = make_census(["x", "y"], [[1, 2], [3, 5]], {})
    c = make_census(["x", "y"], [[1, 2], [3, 4]], {"t": 1})
    assert census_sha(a) != census_sha(b)
    assert census_sha(a) != census_sha(c)


# ---------------------------------------------------------------- render
def render(cnt, labels=None, *, mode="row", theme="dark", floor=4.5):
    return render_svg(labels or [f"c{i}" for i in range(len(cnt))], cnt,
                      title="t", mode=mode, theme=theme, min_contrast=floor)


def test_render_geometry_and_xml_validity():
    svg, rep = render(DEMO, LABELS)
    ElementTree.fromstring(svg)
    assert (rep["width"], rep["height"]) == (378, 450)
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert 'role="img"' in svg and 'aria-labelledby="cm-ttl cm-dsc"' in svg
    assert "<title id=\"cm-ttl\">" in svg and "<desc id=\"cm-dsc\">" in svg


def test_render_carries_counts_and_shares_not_only_colour():
    svg, rep = render(DEMO, LABELS)
    for cell in rep["cells"]:
        assert f'>{cell["count"]}</text>' in svg
        assert f'>{cell["share"]}</text>' in svg


def test_render_ink_passes_aa_for_every_theme_and_mode():
    for cnt in (DEMO, BIG8):
        for theme in ("dark", "light"):
            for mode in ("row", "col", "total"):
                svg, rep = render(cnt, mode=mode, theme=theme)
                assert rep["min_cell_contrast"] >= 4.5, (cnt, theme, mode)
                for cell in rep["cells"]:
                    assert cell["ratio"] >= 4.5
                assert svg.count(f'{CENSUS_TAG} ') == 1


def test_render_refuses_impossible_floor_before_output():
    with pytest.raises(ContrastError, match="below floor"):
        render(DEMO, LABELS, floor=21.0)


def test_render_chrome_and_axis_floors():
    svg, rep = render(DEMO, LABELS, theme="light")
    assert rep["diagonal_contrast"] >= 3.0
    assert rep["border_contrast"] >= 3.0
    assert svg.count('stroke-width="3"') == 3  # diagonal markers only


def test_render_empty_denominator_shares_dash():
    svg, rep = render([[0, 5], [0, 5]], ["a", "b"], mode="col")
    assert any(c["share"] == "\u2014" for c in rep["cells"])


def test_render_escapes_title_and_labels():
    svg, _ = render(DEMO, ["a<b", "c&d", "ok"])
    assert "a&lt;b" in svg and "c&amp;d" in svg
    esc, _ = render_svg(["x", "y"], [[1, 2], [3, 4]], title="A & <b>",
                        mode="row", theme="dark", min_contrast=0.0)
    assert "A &amp; &lt;b&gt;" in esc


def test_render_embeds_decodable_census_matching_input():
    svg, rep = render(DEMO, LABELS, theme="light", mode="total")
    cen = census_decode(svg)
    assert cen["labels"] == LABELS
    assert cen["counts"] == DEMO
    assert cen["total"] == 1083 and cen["trace"] == 906
    assert cen["meta"]["mode"] == "total" and cen["meta"]["theme"] == "light"
    assert cen["meta"]["accuracy"] == "302/361"
    assert census_sha(cen)[:8] in rep["census_sha"]


# ---------------------------------------------------------------- guards
def test_is_protected_direct_and_traversal():
    assert is_protected("/home/jonathon/ZWork/x.svg")
    assert is_protected("/home/jonathon/ZWork")
    assert is_protected("/tmp/../home/jonathon/ZWork/x")
    assert is_protected("/home/jonathon/ZWork/../Probate/x")
    assert is_protected("koopa:/mnt/backup/x")
    assert is_protected("/mnt/backup/x")


def test_is_protected_allows_normal_and_sibling_prefixes():
    assert not is_protected("/tmp/ok/out.svg")
    assert not is_protected("/home/jonathon/Work2027/x.svg")
    assert not is_protected("/home/jonathon/ZWorkshop/x.svg")  # prefix trap
    assert not is_protected("koopa:/mnt/backup2/x")


def test_require_writable(tmp_path):
    p = require_writable(tmp_path / "a" / "b.svg")
    assert str(p).endswith("b.svg")
    with pytest.raises(InputError, match="protected"):
        require_writable("/home/jonathon/Probate/x.svg")


# ---------------------------------------------------------------- markdown
def test_markdown_table_shape_and_totals():
    svg, rep = render(DEMO, LABELS)
    md = markdown_report(LABELS, DEMO, rep, "row")
    lines = md.splitlines()
    assert lines[0].startswith("| actual \\ predicted |")
    grid = [l for l in lines if l.startswith("|")]
    assert len(grid) == 1 + 1 + len(LABELS) + 1 + 1 + len(LABELS) + 1
    assert "**412 (91.6%)**" in md
    assert "| **predicted total** | 481 | 260 | 342 | 1083 |" in md
    assert "302/361" in md


# ---------------------------------------------------------------- check
def write_demo_svg(tmp_path, **kw):
    argv = ["--demo", "--out", str(tmp_path / "cm.svg"), "--quiet"]
    for k, v in kw.items():
        argv += [f"--{k.replace('_', '-')}", v]
    assert main(argv) == 0
    return tmp_path / "cm.svg"


def test_check_clean_returns_zero(tmp_path):
    svg = write_demo_svg(tmp_path)
    rc, lines = check_svg(str(svg), demo_document(), "--demo",
                          mode="row", theme="dark")
    assert rc == 0 and lines[0].startswith("OK")


def test_check_detects_count_drift(tmp_path):
    svg = write_demo_svg(tmp_path)
    tampered = {"labels": LABELS,
                "counts": [[412, 31, 7], [58, 203, 44], [11, 26, 290]]}
    rc, lines = check_svg(str(svg), tampered, "t.json",
                          mode="row", theme="dark")
    assert rc == 2
    assert lines[0].startswith("DRIFT")
    assert any("counts differ" in l for l in lines)
    assert any("total differ" in l for l in lines)
    assert any("accuracy differs" in l for l in lines)


def test_check_detects_theme_and_mode_mismatch(tmp_path):
    svg = write_demo_svg(tmp_path, theme="light", mode="total")
    rc, lines = check_svg(str(svg), demo_document(), "--demo",
                          mode="row", theme="dark")
    assert rc == 2
    assert any("normalisation differs" in l for l in lines)
    assert any("theme differs" in l for l in lines)


def test_check_missing_or_censusless_svg(tmp_path):
    rc, lines = check_svg(str(tmp_path / "nope.svg"), demo_document(), "x",
                          mode="row", theme="dark")
    assert rc == 2 and "not found" in lines[0]
    plain = tmp_path / "plain.svg"
    plain.write_text("<svg/>", encoding="utf-8")
    rc, lines = check_svg(str(plain), demo_document(), "x",
                          mode="row", theme="dark")
    assert rc == 2 and "no decodable" in lines[0]


def test_cli_json_envelope(tmp_path, capsys):
    out = tmp_path / "cm.svg"
    assert main(["--demo", "--out", str(out), "--json"]) == 0
    env = json.loads(capsys.readouterr().out)
    for key in ("schema", "labels", "counts", "metrics", "min_cell_contrast",
                "diagonal_contrast", "border_contrast", "ramp", "geometry",
                "census_sha", "svg_bytes", "svg_path", "mode", "theme"):
        assert key in env
    assert env["metrics"]["accuracy_exact"] == "302/361"
    assert env["min_cell_contrast"] >= 4.5
    assert env["svg_path"] == str(out)
    assert env["geometry"] == {"width": 378, "height": 450, "cell": 64}
    assert main(["--demo", "--out-json", str(tmp_path / "x.json")]) == 2
    assert "needs --json" in capsys.readouterr().err


def test_cli_out_json_writes_file(tmp_path, capsys):
    j = tmp_path / "env.json"
    assert main(["--demo", "--json", "--out-json", str(j)]) == 0
    assert j.read_text(encoding="utf-8").startswith("{")
    assert "wrote" in capsys.readouterr().out


def test_cli_gate_rc1_and_pass_rc0(tmp_path, capsys):
    out = tmp_path / "cm.svg"
    assert main(["--demo", "--out", str(out), "--min-accuracy", "0.99",
                 "--quiet"]) == 1
    assert main(["--demo", "--out", str(out), "--min-accuracy", "0.5",
                 "--quiet"]) == 0
    assert main(["--demo", "--min-accuracy", "1.5"]) == 2
    assert "must be a fraction" in capsys.readouterr().err


def test_cli_empty_matrix_rc3_no_file(tmp_path):
    doc = tmp_path / "e.json"
    doc.write_text('{"labels":["a","b"],"counts":[[0,0],[0,0]]}',
                   encoding="utf-8")
    out = tmp_path / "e.svg"
    assert main([str(doc), "--out", str(out)]) == 3
    assert not out.exists()


def test_cli_bad_input_rc2(tmp_path):
    assert main([str(tmp_path / "missing.json")]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    assert main([str(bad)]) == 2
    assert main([]) == 2  # nothing to do


def test_cli_protected_out_rc2(tmp_path):
    assert main(["--demo", "--out", "/home/jonathon/ZWork/w524.svg"]) == 2
    rel = os.path.relpath("/home/jonathon/ZWork/w524.svg", tmp_path)
    assert main(["--demo", "--out", str(tmp_path / rel)]) == 2
    assert not (tmp_path / "home" / "jonathon" / "ZWork").exists()


def test_cli_contrast_rc4_no_file(tmp_path):
    out = tmp_path / "never.svg"
    assert main(["--demo", "--out", str(out), "--min-contrast", "21"]) == 4
    assert not out.exists()


def test_cli_check_ok_and_drift(tmp_path, capsys):
    svg = write_demo_svg(tmp_path)
    assert main(["--demo", "--check", str(svg)]) == 0
    assert capsys.readouterr().out.startswith("OK")
    tampered = tmp_path / "t.json"
    tampered.write_text(
        '{"labels":["supported","unsupported","contradicted"],'
        '"counts":[[412,31,7],[58,203,44],[11,26,290]]}', encoding="utf-8")
    assert main([str(tampered), "--check", str(svg)]) == 2
    assert "DRIFT" in capsys.readouterr().err


def test_cli_check_needs_input_and_svg(tmp_path):
    assert main(["--check"]) == 2
    assert main(["--check", str(tmp_path / "x.svg")]) == 2


def test_cli_overwrite_census_conflict(tmp_path, capsys):
    svg = write_demo_svg(tmp_path)
    # identical census -> rewrite allowed
    assert main(["--demo", "--out", str(svg), "--quiet"]) == 0
    # embedded census disagrees -> refuse, leave the published file alone
    tampered = tmp_path / "t.json"
    tampered.write_text('{"labels":["a","b"],"counts":[[1,2],[3,4]]}',
                        encoding="utf-8")
    before = svg.read_text(encoding="utf-8")
    assert main([str(tampered), "--out", str(svg)]) == 2
    assert "different census" in capsys.readouterr().err
    assert svg.read_text(encoding="utf-8") == before


def test_cli_markdown_and_version(tmp_path, capsys):
    assert main(["--demo", "--markdown", "--out", str(tmp_path / "m.svg")]) == 0
    out = capsys.readouterr().out
    assert "| actual \\ predicted |" in out and "predicted total" in out
    assert main(["--version"]) == 0
    env = json.loads(capsys.readouterr().out)
    assert env["schema"].startswith("l3-portfolio/confusion-svg/")


def test_cli_stdin_predictions(tmp_path, monkeypatch):
    payload = ('{"predictions":[{"true":"a","pred":"a"},{"true":"a",'
               '"pred":"b"},{"true":"b","pred":"b"}]}')
    monkeypatch.setattr(sys, "stdin", io.StringIO(payload))
    out = tmp_path / "p.svg"
    assert main(["-", "--out", str(out)]) == 0
    cen = census_decode(out.read_text(encoding="utf-8"))
    assert cen["labels"] == ["a", "b"] and cen["counts"] == [[1, 1], [0, 1]]


def test_cli_title_row_col_labels(tmp_path):
    out = tmp_path / "t.svg"
    assert main(["--demo", "--out", str(out), "--title", "Hello <x>",
                 "--row-label", "gold", "--col-label", "model",
                 "--quiet"]) == 0
    text = out.read_text(encoding="utf-8")
    assert "Hello &lt;x&gt;" in text and "gold \u2193" in text
    cen = census_decode(text)
    assert cen["meta"]["row_label"] == "gold"


def test_demo_document_ingests():
    doc = demo_document()
    labs, cnt = ingest(doc)
    assert labs == LABELS and cnt == DEMO and doc["title"]
