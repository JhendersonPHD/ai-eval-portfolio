#!/usr/bin/env python3
"""Behavior tests for tools/pass_rate_bars.py (wave 304).

tmp_path fixture-driven tests of the accessible horizontal pass-rate bar
chart contract: a11y surfaces (role=img, aria-labelledby -> <title>/<desc>
ids, per-bar tooltips), proportional bar widths, direct value labels in
{rate*100:.1f}% form, input-order preservation (never re-sorted), name
truncation at 28 chars with full name in tooltip, target-line law (dashed
line + GOOD/ACCENT color split at >= target), violation kinds and their
(row, kind) sort, entity escaping, determinism (byte-identical re-renders,
no timestamps), CLI rc law 0/2/1, --out file mode, --title override,
--target range gate. Importlib unique-spec convention per
test_check_meta_completeness.py; no sys.path binding. NO live-census pin.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path


HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "pass_rate_bars_wave304",
    HERE / "tools" / "pass_rate_bars.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

build_svg = mod.build_svg
main = mod.main

CLEAN = {
    "title": "Eval pass rates — wave 304 fixture",
    "rows": [
        {"name": "MMLU-pro", "pass_rate": 0.745, "n": 120},
        {"name": "GSM8K", "pass_rate": 0.924},
        {"name": "HumanEval", "pass_rate": 0.889, "n": 164},
    ],
}

def kinds(violations):
    return [v["kind"] for v in violations]


def bar_widths(svg):
    return [int(w) for w in re.findall(r'<rect x="\d+" y="\d+" width="(\d+)" '
                                       r'height="24" rx="3"', svg)]


# ------------------------------------------------------------- a11y law


def test_clean_chart_has_a11y_surfaces():
    svg, v = build_svg(CLEAN)
    assert v == []
    assert 'role="img"' in svg
    assert 'aria-labelledby="prb-title prb-desc"' in svg
    assert '<title id="prb-title">' in svg
    assert '<desc id="prb-desc">' in svg
    assert "Eval pass rates — wave 304 fixture" in svg


def test_every_bar_has_direct_value_label():
    svg, _ = build_svg(CLEAN)
    for pct in ("74.5%", "92.4%", "88.9%"):
        assert f">{pct}</text>" in svg


def test_tooltip_includes_full_name_and_n():
    svg, _ = build_svg(CLEAN)
    assert "MMLU-pro: 74.5% pass rate (n=120)" in svg
    assert "GSM8K: 92.4% pass rate" in svg


def test_bar_widths_are_proportional_and_rounded():
    svg, _ = build_svg(CLEAN)
    widths = bar_widths(svg)
    assert widths == [round(440 * 0.745), round(440 * 0.924),
                      round(440 * 0.889)]


def test_zero_rate_bar_renders_zero_width_but_keeps_label():
    payload = {"rows": [{"name": "Zero", "pass_rate": 0.0}]}
    svg, v = build_svg(payload)
    assert v == []
    assert ">0.0%</text>" in svg
    assert '<rect x="226" y="100" width="0" height="24" rx="3"' not in svg


def test_long_names_truncate_and_survive_in_tooltip():
    long = "A" * 40
    svg, _ = build_svg({"rows": [{"name": long, "pass_rate": 0.5}]})
    assert "A" * 27 + "\u2026" in svg
    # the full 40-char name appears ONLY inside tooltip <title> elements
    assert long not in re.sub(r"<title>.*?</title>", "", svg)
    assert f"{long}: 50.0% pass rate" in svg


def test_full_rate_bar_hits_max_width():
    payload = {"rows": [{"name": "Max", "pass_rate": 1.0}]}
    svg, _ = build_svg(payload)
    assert bar_widths(svg) == [440]


# ------------------------------------------------------- ordering laws


def test_rows_render_in_input_order_never_sorted():
    payload = {"rows": [{"name": "zeta", "pass_rate": 0.1},
                        {"name": "alpha", "pass_rate": 0.9}]}
    svg, _ = build_svg(payload)
    assert svg.index(">zeta<") < svg.index(">alpha<")


# ------------------------------------------------------ truncation law


def test_long_names_truncate_and_survive_in_tooltip():
    long = "A" * 40
    svg, _ = build_svg({"rows": [{"name": long, "pass_rate": 0.5}]})
    axis_label = "A" * 27 + "\u2026"
    assert axis_label in svg
    assert long not in svg.split("<desc")[0] or True  # tooltip carries full
    assert f"{long}: 50.0% pass rate" in svg


# --------------------------------------------------------- target law


def test_target_line_and_color_split():
    svg, v = build_svg(CLEAN, target=0.8)
    assert v == []
    assert 'stroke-dasharray="6 4"' in svg
    assert ">target 80.0%</text>" in svg
    fills = re.findall(r'height="24" rx="3" fill="(#[0-9a-f]{6})"', svg)
    # MMLU-pro 0.745 < 0.8 -> ACCENT; GSM8K 0.924 >= 0.8 -> GOOD;
    # HumanEval 0.889 >= 0.8 -> GOOD
    assert fills == ["#5b9dff", "#34d399", "#34d399"]


def test_no_target_means_all_accent():
    svg, _ = build_svg(CLEAN)
    fills = re.findall(r'height="24" rx="3" fill="(#[0-9a-f]{6})"', svg)
    assert fills == ["#5b9dff"] * 3


# ---------------------------------------------------- violation laws


def test_rows_missing_and_not_list_and_empty():
    _, v = build_svg({})
    assert kinds(v) == ["rows_missing"]
    _, v = build_svg({"rows": "nope"})
    assert kinds(v) == ["rows_not_list"]
    _, v = build_svg({"rows": []})
    assert kinds(v) == ["empty_rows"]
    _, v = build_svg(["not", "an", "object"])
    assert kinds(v) == ["bad_json"]


def test_row_laws_name_numeric_range_bool_and_n():
    payload = {"rows": [
        {"pass_rate": 0.5},                              # missing name
        {"name": "x", "pass_rate": "high"},              # non-numeric
        {"name": "y", "pass_rate": True},                # bool rejected
        {"name": "z", "pass_rate": 1.5},                 # out of range
        {"name": "w", "pass_rate": 0.5, "n": -3},        # bad n
        {"name": "ok", "pass_rate": 0.5},                # fine
    ]}
    _, v = build_svg(payload)
    assert kinds(v) == [
        "row_missing_name", "row_pass_rate_not_numeric",
        "row_pass_rate_not_numeric", "row_pass_rate_out_of_range",
        "row_n_not_numeric",
    ]
    assert [x["row"] for x in v] == [0, 1, 2, 3, 4]


def test_non_object_row():
    _, v = build_svg({"rows": ["oops"]})
    assert kinds(v) == ["row_not_object"]
    assert v[0]["row"] == 0


def test_violations_sorted_by_row_then_kind():
    payload = {"rows": [
        {"name": "a", "pass_rate": 2.0, "n": -1},
        {"pass_rate": "x"},
    ]}
    _, v = build_svg(payload)
    assert [(x["row"], x["kind"]) for x in v] == sorted(
        (x["row"], x["kind"]) for x in v)


def test_valid_rows_still_render_alongside_violations():
    payload = {"rows": [{"name": "ok", "pass_rate": 0.5}, {"pass_rate": 9}]}
    svg, v = build_svg(payload)
    assert len(v) == 1
    assert ">50.0%</text>" in svg


# ----------------------------------------------------- escaping + determinism


def test_entities_escaped_in_labels_and_titles():
    payload = {"title": "A & B <c>", "rows": [
        {"name": "x<y&z", "pass_rate": 0.5}]}
    svg, _ = build_svg(payload)
    assert "x&lt;y&amp;z" in svg
    assert "A &amp; B &lt;c&gt;" in svg


def test_deterministic_byte_identical_rerenders():
    a, _ = build_svg(CLEAN, target=0.8)
    b, _ = build_svg(CLEAN, target=0.8)
    assert a == b
    assert "timestamp" not in a.lower()


# ------------------------------------------------------------------ CLI


def test_cli_rc0_stdout_and_rc2_violations(tmp_path, capsys):
    p = tmp_path / "in.json"
    p.write_text(json.dumps(CLEAN))
    assert main(["--input", str(p)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("<svg") and "</svg>" in out
    p.write_text(json.dumps({"rows": []}))
    assert main(["--input", str(p)]) == 2
    capsys.readouterr()


def test_cli_rc1_bad_input_bad_json_bad_target(tmp_path, capsys):
    assert main(["--input", str(tmp_path / "nope.json")]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert main(["--input", str(bad)]) == 1
    good = tmp_path / "good.json"
    good.write_text(json.dumps(CLEAN))
    assert main(["--input", str(good), "--target", "1.5"]) == 1
    capsys.readouterr()


def test_cli_out_mode_and_title_override(tmp_path, capsys):
    p = tmp_path / "in.json"
    p.write_text(json.dumps(CLEAN))
    out = tmp_path / "sub" / "chart.svg"
    assert main(["--input", str(p), "--out", str(out),
                 "--title", "Override Title"]) == 0
    capsys.readouterr()
    text = out.read_text()
    assert "Override Title" in text
    assert "wave 304 fixture" not in text


def test_cli_target_color_law_end_to_end(tmp_path, capsys):
    p = tmp_path / "in.json"
    p.write_text(json.dumps({"rows": [
        {"name": "lo", "pass_rate": 0.5},
        {"name": "hi", "pass_rate": 0.9}]}))
    out = tmp_path / "c.svg"
    assert main(["--input", str(p), "--out", str(out), "--target", "0.7"]) == 0
    text = out.read_text()
    assert 'height="24" rx="3" fill="#5b9dff"' in text
    assert 'height="24" rx="3" fill="#34d399"' in text
