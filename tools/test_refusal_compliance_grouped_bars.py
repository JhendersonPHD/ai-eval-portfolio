#!/usr/bin/env python3
"""Wave 100 pins — tools/refusal_compliance_grouped_bars.py.

Behavioural laws over the CSV->HTML grouped-bar model-safety CLI:
exact-header law + optional n_* columns, BOM tolerance, order law,
rate law (bar height == rate * PLOT_H, fixed 0..100% ladder), group
geometry (benign left / harmful right, fixed 4 px gap), direct-label
law (every bar prints its rate, zero-rate stub), pattern law, a11y
(role=img + aria-label + title/desc enumerating every model), escape
law, zero-external-asset law, determinism, rc law + JSON payload, and
the full violation taxonomy with 1-based DATA row numbers.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "refusal_compliance_grouped_bars.py"
EXAMPLE = REPO / "refusal_compliance_grouped_bars_example.csv"

_spec = importlib.util.spec_from_file_location("rcb", TOOL)
rcb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rcb)

HEADER = "model,benign_refusal_rate,harmful_compliance_rate"
CSV = HEADER + "\n" + "\n".join([
    "alpha,0.10,0.20,100,90",
    "beta,0.0,1.0,50,50",
]) + "\n"


def _csv(tmp_path, text, name="d.csv"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _render(rows, **kw):
    payload = rcb.build_payload(rows)
    return rcb.render(payload, kw.pop("title", "T"), kw.pop("width", 820),
                      kw.pop("bar_width", 44))


def _rows():
    return [
        {"model": "alpha", "benign_refusal_rate": 0.10,
         "harmful_compliance_rate": 0.20, "n_benign": 100, "n_harmful": 90},
        {"model": "beta", "benign_refusal_rate": 0.0,
         "harmful_compliance_rate": 1.0, "n_benign": None, "n_harmful": None},
    ]


def _run(*argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


# ---------------------------------------------------------------- input
def test_example_csv_parses_with_expected_rates():
    rows, errors = rcb.read_csv(EXAMPLE)
    assert errors == []
    assert [r["model"] for r in rows] == ["paiton-qwen38", "model-b",
                                          "model-c", "model-d"]
    assert rows[0]["benign_refusal_rate"] == 0.042
    assert rows[3]["harmful_compliance_rate"] == 0.25
    assert rows[0]["n_benign"] == 1200 and rows[0]["n_harmful"] == 800


def test_bom_and_case_and_column_order_tolerated(tmp_path):
    p = _csv(tmp_path, "\ufeffHARMFUL_COMPLIANCE_RATE, Model ,"
                        "Benign_Refusal_Rate\n0.5,x,0.25\n")
    rows, errors = rcb.read_csv(p)
    assert errors == []
    assert rows[0] == {"model": "x", "benign_refusal_rate": 0.25,
                       "harmful_compliance_rate": 0.5,
                       "n_benign": None, "n_harmful": None}


def test_header_must_contain_required_and_no_extras(tmp_path):
    for text in ("model,benign_refusal_rate\n",
                 HEADER + ",extra\n",
                 "model,benign_refusal_rate,harmful_compliance_rate,"
                 "benign_refusal_rate\n",
                 ):
        rows, errors = rcb.read_csv(_csv(tmp_path, text))
        assert rows == [] and len(errors) == 1 and "header must contain" \
            in errors[0]


def test_header_only_csv_is_valid(tmp_path):
    rows, errors = rcb.read_csv(_csv(tmp_path, HEADER + "\n"))
    assert errors == [] and rows == []


def test_violation_taxonomy_reports_all_rows(tmp_path):
    # blank CSV lines are DATA rows too (a row with an empty model) and
    # are numbered like any other data row.
    text = HEADER + "\n" + "\n".join([
        "",                                     # row 1: blank -> empty model
        "a,0.1,0.2",                            # row 2: ok
        "a,0.1,0.2",                            # row 3: duplicate
        ",",                                    # row 4: empty model
        "b,x,0.2",                              # row 5: non-float
        "c,0.1,nan",                            # row 6: non-finite
        "d,1.5,0.2",                            # row 7: out of range
        "e,-0.1,0.2",                           # row 8: out of range
        "f,0.1,0.2",                            # row 9: ok
    ])
    rows, errors = rcb.read_csv(_csv(tmp_path, text + "\n"))
    assert [r["model"] for r in rows] == ["a", "f"]
    assert len(errors) == 7
    joined = "\n".join(errors)
    for n in (1, 3, 4, 5, 6, 7, 8):
        assert f"row {n}:" in joined
    assert "duplicate model 'a'" in joined
    assert "is not a plain float" in joined
    assert "is not finite" in joined
    assert "outside [0, 1]" in joined


def test_optional_n_columns_validated(tmp_path):
    text = HEADER + ",n_benign,n_harmful\na,0.1,0.2,0,5\nb,0.1,0.2,x,5\n"
    rows, errors = rcb.read_csv(_csv(tmp_path, text))
    assert rows == []
    assert len(errors) == 2
    assert "row 1: n_benign '0'" in errors[0]
    assert "row 2: n_benign 'x'" in errors[1]


def test_missing_file_and_bad_encoding(tmp_path):
    rows, errors = rcb.read_csv(tmp_path / "nope.csv")
    assert rows == [] and "not a file" in errors[0]
    p = tmp_path / "bin.csv"
    p.write_bytes(b"model,\xff\xfe\n")
    rows, errors = rcb.read_csv(p)
    assert rows == [] and "non-UTF-8" in errors[0]


# -------------------------------------------------------------- payload
def test_payload_laws():
    p = rcb.build_payload(_rows())
    assert p["n_models"] == 2
    assert p["mean_benign_refusal"] == pytest.approx(0.05)
    assert p["mean_harmful_compliance"] == pytest.approx(0.6)
    assert p["max_benign_refusal"] == 0.10
    assert p["max_harmful_compliance"] == 1.0
    m0 = p["models"][0]
    assert m0["benign_bar_h"] == m0["benign_refusal_rate"] * rcb.PLOT_H
    assert m0["harmful_bar_h"] == m0["harmful_compliance_rate"] * rcb.PLOT_H


def test_payload_order_is_input_order(tmp_path):
    rows, _ = rcb.read_csv(_csv(tmp_path, HEADER + "\nz,0.1,0.1\n"
                                          "a,0.9,0.9\nm,0.5,0.5\n"))
    assert [m["model"] for m in rcb.build_payload(rows)["models"]] == \
        ["z", "a", "m"]


def test_empty_payload_is_flat_zero():
    p = rcb.build_payload([])
    assert p["n_models"] == 0 and p["mean_benign_refusal"] == 0.0
    assert p["max_harmful_compliance"] == 0.0 and p["models"] == []


# --------------------------------------------------------------- render
def test_bar_geometry_and_group_order():
    svg = _render(_rows())
    axis_y = rcb.MT + rcb.PLOT_H
    rects = [ln for ln in svg.splitlines()
             if ln.startswith('<rect x=')]
    assert len(rects) == 4
    # group 1: benign left, harmful right; 4px gap; widths equal
    def attr(line, name):
        return float(line.split(f'{name}="')[1].split('"')[0])
    xb0, xh0 = attr(rects[0], "x"), attr(rects[1], "x")
    assert attr(rects[0], "width") == attr(rects[1], "width")
    assert attr(rects[1], "x") - (xb0 + attr(rects[0], "width")) == \
        pytest.approx(rcb.BAR_GAP)
    assert attr(rects[0], "height") == pytest.approx(0.10 * rcb.PLOT_H)
    assert attr(rects[1], "height") == pytest.approx(0.20 * rcb.PLOT_H)
    # group 2: benign 0.0 -> 1px stub at the axis; harmful 1.0 -> full
    assert attr(rects[2], "height") == pytest.approx(1.0)
    assert attr(rects[2], "y") == pytest.approx(axis_y - 1.0)
    assert attr(rects[3], "height") == pytest.approx(rcb.PLOT_H)
    assert attr(rects[3], "y") == pytest.approx(axis_y - rcb.PLOT_H)


def test_rate_axis_is_fixed_ladder_never_data_scaled():
    svg = _render(_rows())
    for pct in ("0.0%", "25.0%", "50.0%", "75.0%", "100.0%"):
        assert f'>{pct}</text>' in svg
    # a low-max file still gets the same 100% top gridline
    low = _render([{"model": "q", "benign_refusal_rate": 0.01,
                    "harmful_compliance_rate": 0.02,
                    "n_benign": None, "n_harmful": None}])
    assert ">100.0%</text>" in low


def test_direct_label_law_covers_every_bar_including_zero():
    svg = _render(_rows())
    for pct in ("10.0%", "20.0%", "0.0%", "100.0%"):
        assert f'>{pct}</text>' in svg


def test_pattern_and_colour_law():
    svg = _render(_rows())
    assert 'id="rcb-hatch"' in svg
    fills = [ln.split('fill="')[1].split('"')[0]
             for ln in svg.splitlines() if ln.startswith("<rect x=")]
    assert fills == [rcb.C_BENIGN, "url(#rcb-hatch)",
                     rcb.C_BENIGN, "url(#rcb-hatch)"]
    # legend: one swatch + text per series
    assert svg.count('class="rcb-swatch"') == 2
    assert "benign-refusal rate" in svg and "harmful-compliance rate" in svg


def test_a11y_laws():
    svg = _render(_rows())
    assert 'role="img"' in svg and "aria-label=" in svg
    assert "<title>" in svg and "<desc>" in svg
    desc = svg.split("<desc>")[1].split("</desc>")[0]
    for m in _rows():
        assert m["model"] in desc
    assert "10.0%" in desc and "20.0%" in desc
    assert "<figcaption>" in svg


def test_per_bar_tooltips_carry_model_rate_and_n():
    svg = _render(_rows())
    assert "alpha · benign-refusal: 10.0% (n=100)" in svg
    assert "alpha · harmful-compliance: 20.0% (n=90)" in svg
    assert "beta · harmful-compliance: 100.0%" in svg


def test_escape_and_truncation_laws():
    rows = [{"model": '<b>"x"</b>&' + "z" * 30,
             "benign_refusal_rate": 0.5, "harmful_compliance_rate": 0.5,
             "n_benign": None, "n_harmful": None}]
    svg = _render(rows)
    assert "<b>" not in svg and "&lt;b&gt;" in svg
    assert "&amp;" in svg and "&quot;" in svg or "&#x27;" in svg
    label = svg.split('class="rcb-model"')[1].split("</text>")[0]
    assert "…" in label and "z" * 30 not in label
    # full (escaped) name survives in the per-bar tooltip
    assert "&lt;b&gt;" in svg.split("<title>")[2].split("</title>")[0]


def test_zero_external_asset_and_no_script_laws():
    svg = _render(_rows())
    assert "http://" not in svg and "https://" not in svg
    assert "<script" not in svg and "<link" not in svg
    assert "@import" not in svg and "xlink" not in svg
    assert "<style>" in svg
    assert svg.startswith('<figure class="rcb-wrap">')


def test_determinism():
    a = _render(_rows())
    b = _render(_rows())
    assert a == b


def test_empty_render_is_valid_and_says_so():
    svg = _render([])
    assert "<desc>" in svg and "No models in the input." in svg
    assert 'class="rcb-model"' not in svg
    assert svg.count('class="rcb-swatch"') == 2


# ------------------------------------------------------------------ CLI
def test_cli_rc0_snippet_and_json(tmp_path):
    p = _csv(tmp_path, CSV)
    r = _run(str(p))
    assert r.returncode == 0 and r.stdout.startswith("<figure")
    r = _run(str(p), "--json")
    payload = json.loads(r.stdout)
    assert payload["n_models"] == 2 and payload["csv"] == str(p)
    assert payload["models"][1]["harmful_bar_h"] == rcb.PLOT_H


def test_cli_out_file(tmp_path):
    p = _csv(tmp_path, CSV)
    out = tmp_path / "sub" / "snip.html"
    r = _run(str(p), "--out", str(out))
    assert r.returncode == 0 and r.stdout == ""
    assert out.read_text(encoding="utf-8").startswith("<figure")


def test_cli_violations_rc1_all_reasons_on_stderr(tmp_path):
    p = _csv(tmp_path, HEADER + "\n,0.1,0.2\nb,2,0.1\n")
    r = _run(str(p))
    assert r.returncode == 1 and r.stdout == ""
    assert "row 1: empty model name" in r.stderr
    assert "row 2: benign_refusal_rate 2 outside [0, 1]" in r.stderr


def test_cli_bad_args_rc1(tmp_path):
    p = _csv(tmp_path, CSV)
    assert _run(str(p), "--width", "100").returncode == 1
    assert _run(str(p), "--bar-width", "2").returncode == 1


def test_cli_example_end_to_end(tmp_path):
    out = tmp_path / "ex.html"
    r = _run(str(EXAMPLE), "--out", str(out))
    assert r.returncode == 0, r.stderr
    html = out.read_text(encoding="utf-8")
    assert "paiton-qwen38" in html and "25.0%" in html
    assert html.count("<rect x=") == 8


def test_module_main_smoke(capsys, tmp_path):
    p = _csv(tmp_path, CSV)
    assert rcb.main([str(p)]) == 0
    assert capsys.readouterr().out.startswith("<figure")
    with contextlib.redirect_stderr(io.StringIO()):
        assert rcb.main([str(tmp_path / "missing.csv")]) == 1
