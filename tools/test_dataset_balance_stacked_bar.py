#!/usr/bin/env python3
"""Wave 101 pins — tools/dataset_balance_stacked_bar.py.

Behavioural laws over the JSON->HTML 100%-stacked dataset-balance CLI:
schema law, count law (integer-only counts, unique names), zero-total
refusal, order law, conservation law, share geometry, skew law with
STRICT boundaries and per-category target_share basis, balance law
(inverse Simpson), direct-label law, pattern law, legend law (flag as a
WORD, never colour alone), a11y law, escape/truncation law,
zero-external-asset law, determinism, and the rc law + JSON payload.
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
TOOL = REPO / "dataset_balance_stacked_bar.py"
EXAMPLE = REPO / "dataset_balance_example.json"

_spec = importlib.util.spec_from_file_location("dsb", TOOL)
dsb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dsb)


def _doc(counts, **extra):
    d = {"schema": dsb.SCHEMA,
         "categories": [{"name": n, "count": c} for n, c in counts]}
    d.update(extra)
    return d


def _payload(counts, skew=2.0, **extra):
    return dsb.build_payload(_doc(counts, **extra), skew, "T")


def _json(tmp_path, doc, name="d.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def _run(*argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def _attr(line, name):
    return float(line.split(f'{name}="')[1].split('"')[0])


# ----------------------------------------------------------------- input
def test_example_json_parses():
    doc, errors = dsb.read_json(EXAMPLE)
    assert errors == []
    assert [c["name"] for c in doc["categories"]][0] == "single-hop-qa"
    p = dsb.build_payload(doc, 2.0, "T")
    assert p["total"] == 800 and p["n_categories"] == 6
    assert p["categories"][5]["basis"] == 0.2


def test_schema_law(tmp_path):
    for doc in ({"schema": "other", "categories": [{"name": "a",
                                                    "count": 1}]},
                {"categories": [{"name": "a", "count": 1}]},
                {"schema": dsb.SCHEMA, "categories": []},
                {"schema": dsb.SCHEMA, "categories": "x"},
                {"schema": dsb.SCHEMA},
                [1, 2]):
        _, errors = dsb.read_json(_json(tmp_path, doc))
        assert len(errors) == 1, doc
    p = tmp_path / "raw.json"
    p.write_text("{not json", encoding="utf-8")
    assert "bad JSON" in dsb.read_json(p)[1][0]
    assert "not a file" in dsb.read_json(tmp_path / "no.json")[1][0]
    p.write_bytes(b'{"schema": "\xff"}')
    assert "non-UTF-8" in dsb.read_json(p)[1][0]


def test_count_law_reports_every_category(tmp_path):
    doc = {"schema": dsb.SCHEMA, "categories": [
        {"name": "a", "count": 10},
        {"name": "a", "count": 5},          # 2: duplicate
        {"name": "", "count": 3},           # 3: empty name
        {"name": "b", "count": 1.0},        # 4: float count
        {"name": "c", "count": -2},         # 5: negative
        {"name": "d", "count": True},       # 6: bool
        {"name": "e", "count": "7"},        # 7: string
        ["not", "an object"],               # 8: not an object
        {"name": "f", "count": 4},
    ]}
    _, errors = dsb.read_json(_json(tmp_path, doc))
    joined = "\n".join(errors)
    assert "category 2: duplicate name 'a'" in joined
    assert "category 3: missing/empty name" in joined
    assert "category 4: count 1.0 is not a plain integer" in joined
    assert "category 5: count -2 < 0" in joined
    assert "category 6: count True is not a plain integer" in joined
    assert "category 7: count '7' is not a plain integer" in joined
    assert "category 8: not an object" in joined
    assert len(errors) == 7      # categories 2..8, the valid
    assert "category 9" not in joined   # trailing valid row is silent        # the valid row is silent


def test_target_share_law(tmp_path):
    ok = _doc([("a", 1)], **{})
    ok["categories"][0]["target_share"] = 0.5
    assert dsb.read_json(_json(tmp_path, ok))[1] == []
    for bad in (0, 0.0, -0.1, 1.5, "0.5", True, float("nan")):
        d = _doc([("a", 1)])
        d["categories"][0]["target_share"] = bad
        errs = dsb.read_json(_json(tmp_path, d))[1]
        assert len(errs) == 1 and "target_share" in errs[0]


def test_zero_total_is_refused(tmp_path):
    with pytest.raises(ValueError, match="grand total must be > 0"):
        dsb.build_payload(_doc([("a", 0), ("b", 0)]), 2.0, "T")
    r = _run(str(_json(tmp_path, _doc([("a", 0)]))))
    assert r.returncode == 1 and "grand total must be > 0" in r.stderr


# --------------------------------------------------------------- payload
def test_share_and_conservation_laws():
    p = _payload([("a", 75), ("b", 25)])
    assert p["total"] == 100
    assert [c["share"] for c in p["categories"]] == [0.75, 0.25]
    assert p["categories"][0]["start"] == 0.0
    assert p["categories"][1]["start"] == 0.75
    assert sum(c["width"] for c in p["categories"]) == pytest.approx(1.0)
    assert sum(c["count"] for c in p["categories"]) == p["total"]


def test_order_law_is_input_order():
    p = _payload([("z", 1), ("a", 9), ("m", 5)])
    assert [c["name"] for c in p["categories"]] == ["z", "a", "m"]


def test_skew_law_strict_boundaries():
    # uniform 4-way, basis 0.25: ratio exactly 2.0 and 0.5 stay OK (STRICT)
    p = _payload([("a", 50), ("b", 25), ("c", 25), ("d", 0)], skew=2.0)
    flags = {c["name"]: c["flag"] for c in p["categories"]}
    assert flags["a"] == "OK"                      # ratio 2.0 exactly
    assert flags["b"] == "OK" and flags["c"] == "OK"
    assert flags["d"] == "UNDER"                   # ratio 0.0
    over = _payload([("a", 51), ("b", 25), ("c", 24), ("d", 0)], skew=2.0)
    assert over["categories"][0]["flag"] == "OVER"
    assert over["categories"][0]["ratio"] == pytest.approx(51 / 25)


def test_skew_factor_is_respected():
    counts = [("a", 34), ("b", 10), ("c", 10), ("d", 10)]
    assert _payload(counts, skew=3.0)["categories"][0]["flag"] == "OK"
    assert _payload(counts, skew=2.0)["categories"][0]["flag"] == "OVER"
    assert _payload(counts, skew=2.0)["n_warnings"] == 1


def test_target_share_overrides_uniform_basis():
    p = dsb.build_payload(
        {"schema": dsb.SCHEMA,
         "categories": [{"name": "a", "count": 60},
                        {"name": "b", "count": 20, "target_share": 0.2},
                        {"name": "c", "count": 20}]}, 2.0, "T")
    by = {c["name"]: c for c in p["categories"]}
    assert by["a"]["basis"] == pytest.approx(1 / 3)
    assert by["b"]["basis"] == 0.2
    assert by["b"]["ratio"] == pytest.approx(0.20 / 0.2)
    assert by["b"]["flag"] == "OK"


def test_balance_law_inverse_simpson():
    uni = _payload([("a", 25), ("b", 25), ("c", 25), ("d", 25)])
    assert uni["effective_categories"] == pytest.approx(4.0)
    assert uni["balancedness"] == pytest.approx(1.0)
    assert uni["n_warnings"] == 0
    skew = _payload([("a", 97), ("b", 1), ("c", 1), ("d", 1)])
    assert 1.0 < skew["effective_categories"] < 4.0
    assert 0.0 < skew["balancedness"] < 1.0


# ---------------------------------------------------------------- render
def test_segment_geometry_tiles_the_plot():
    p = _payload([("a", 50), ("b", 25), ("c", 0), ("d", 25)])
    svg = dsb.render(p, 860)
    plot_w = 860 - dsb.ML - dsb.MR
    rects = [ln for ln in svg.splitlines() if ln.startswith("<rect x=")]
    assert len(rects) == 3                              # zero-count skipped
    assert _attr(rects[0], "x") == pytest.approx(dsb.ML)
    assert _attr(rects[0], "width") == pytest.approx(0.5 * plot_w)
    assert _attr(rects[1], "x") == pytest.approx(dsb.ML + 0.5 * plot_w)
    assert _attr(rects[1], "width") == pytest.approx(0.25 * plot_w)
    assert _attr(rects[2], "x") == pytest.approx(dsb.ML + 0.75 * plot_w)
    assert all(_attr(r, "height") == dsb.BAR_H for r in rects)
    assert all(_attr(r, "y") == dsb.MT for r in rects)


def test_share_axis_is_fixed_0_to_100():
    svg = dsb.render(_payload([("a", 90), ("b", 10)]), 860)
    for pct in ("0.0%", "25.0%", "50.0%", "75.0%", "100.0%"):
        assert f'>{pct}</text>' in svg


def test_direct_label_law_only_for_wide_segments():
    svg = dsb.render(_payload([("a", 990), ("b", 10)]), 860)
    assert ">99.0%</text>" in svg
    assert ">1.0%</text>" not in svg          # 1% of ~812px is too thin
    # but the thin category is still fully described in the legend
    assert "1.0% · " in svg


def test_pattern_and_colour_law():
    svg = dsb.render(_payload([("a", 1), ("b", 1), ("c", 1), ("d", 1),
                               ("e", 1), ("f", 1), ("g", 1)]), 860)
    for i in range(7):
        assert f'id="dsb-p{i}"' in svg
    fills = [ln.split('fill="')[1].split('"')[0]
             for ln in svg.splitlines() if ln.startswith("<rect x=")]
    assert fills == [f"url(#dsb-p{i})" for i in range(7)]
    assert 'stroke-width="1.2"' in svg       # hatch/dots strokes exist


def test_legend_law_lists_every_category_with_flag_words():
    p = _payload([("a", 97), ("b", 1), ("c", 1), ("d", 1)])
    svg = dsb.render(p, 860)
    assert svg.count('class="dsb-swatch"') == 4
    for flag in ("OVER", "UNDER"):
        assert f'>{flag}</text>' in svg
    assert svg.count('class="dsb-flag"') == 4


def test_a11y_laws():
    p = _payload([("a", 80), ("b", 8), ("c", 8), ("d", 4)])
    svg = dsb.render(p, 860)
    assert 'role="img"' in svg and "aria-label=" in svg
    desc = svg.split("<desc>")[1].split("</desc>")[0]
    assert "a: 80 items, share 80.0%, 3.20x basis, OVER" in desc
    assert "d: 4 items, share 4.0%, 0.16x basis, UNDER" in desc
    assert "<figcaption>" in svg
    assert "3.20x basis" in svg              # per-segment tooltip


def test_escape_and_truncation_laws():
    name = '<b>"x"</b>&' + "z" * 40
    svg = dsb.render(_payload([(name, 10), ("b", 10)]), 860)
    assert "<b>" not in svg and "&lt;b&gt;" in svg
    legend = svg.split('class="dsb-legend"')[1].split("</text>")[0]
    assert "…" in legend and "z" * 40 not in legend
    assert "&lt;b&gt;" in svg                # full name survives in <title>
    assert "&amp;" in svg


def test_zero_external_asset_and_no_script_laws():
    svg = dsb.render(_payload([("a", 1), ("b", 2)]), 860)
    assert "http://" not in svg and "https://" not in svg
    assert "<script" not in svg and "<link" not in svg
    assert "@import" not in svg and "xlink" not in svg
    assert "<style>" in svg
    assert svg.startswith('<figure class="dsb-wrap">')


def test_determinism():
    p = _payload([("a", 3), ("b", 5)])
    assert dsb.render(p, 860) == dsb.render(p, 860)


def test_single_category_renders_full_bar():
    svg = dsb.render(_payload([("only", 7)]), 860)
    rects = [ln for ln in svg.splitlines() if ln.startswith("<rect x=")]
    assert len(rects) == 1
    assert _attr(rects[0], "width") == pytest.approx(860 - dsb.ML - dsb.MR)
    assert ">100.0%</text>" in svg


# ------------------------------------------------------------------- CLI
def test_cli_rc0_snippet_json_and_out(tmp_path):
    p = _json(tmp_path, _doc([("a", 80), ("b", 8), ("c", 8), ("d", 4)]))
    r = _run(str(p))
    assert r.returncode == 0 and r.stdout.startswith("<figure")
    payload = json.loads(_run(str(p), "--json").stdout)
    assert payload["total"] == 100 and payload["json"] == str(p)
    assert payload["categories"][0]["flag"] == "OVER"
    assert payload["categories"][3]["flag"] == "UNDER"
    assert payload["n_warnings"] == 4   # a OVER + b, c, d UNDER
    out = tmp_path / "sub" / "s.html"
    r = _run(str(p), "--out", str(out))
    assert r.returncode == 0 and r.stdout == ""
    assert out.read_text(encoding="utf-8").startswith("<figure")


def test_cli_violations_rc1_all_reasons(tmp_path):
    doc = _doc([("a", 1), ("a", 2), ("b", -1)])
    r = _run(str(_json(tmp_path, doc)))
    assert r.returncode == 1 and r.stdout == ""
    assert "category 2: duplicate name 'a'" in r.stderr
    assert "category 3: count -1 < 0" in r.stderr


def test_cli_bad_args_rc1(tmp_path):
    p = _json(tmp_path, _doc([("a", 1)]))
    assert _run(str(p), "--width", "100").returncode == 1
    assert _run(str(p), "--skew-factor", "1.0").returncode == 1
    assert _run(str(p), "--skew-factor", "nan").returncode == 1


def test_cli_title_precedence(tmp_path):
    doc = _doc([("a", 1)], title="from-doc")
    p = _json(tmp_path, doc)
    assert "from-doc" in _run(str(p)).stdout
    r = _run(str(p), "--title", "from-flag")
    assert "from-flag" in r.stdout and "from-doc" not in r.stdout
    assert dsb.DEFAULT_TITLE in _run(str(_json(tmp_path, _doc([("a", 1)])))
                                     ).stdout


def test_cli_example_end_to_end(tmp_path):
    out = tmp_path / "ex.html"
    r = _run(str(EXAMPLE), "--out", str(out))
    assert r.returncode == 0, r.stderr
    html = out.read_text(encoding="utf-8")
    assert "800 items" in html and "6 categories" in html
    assert html.count("<rect x=") == 6
    assert ">UNDER</text>" in html


def test_module_main_smoke(capsys, tmp_path):
    p = _json(tmp_path, _doc([("a", 2), ("b", 2)]))
    assert dsb.main([str(p)]) == 0
    assert capsys.readouterr().out.startswith("<figure")
    with contextlib.redirect_stderr(io.StringIO()):
        assert dsb.main([str(tmp_path / "missing.json")]) == 1
