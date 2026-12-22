#!/usr/bin/env python3
"""Pins for tools/csv_seed_variance_boxplot_html.py (wave 115).

Behavioural invariants only: CSV laws, the quantile law, the summary
invariants, the fixed-axis and order laws, the zero-CDN law, the
accessibility structure, the rounding single-source-of-truth, WCAG
contrast re-derivation, and determinism. No source-text pins.
"""
from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import csv_seed_variance_boxplot_html as svb  # noqa: E402

TOOL = Path(__file__).resolve().parent / "csv_seed_variance_boxplot_html.py"
EXAMPLE = (Path(__file__).resolve().parent
           / "csv_seed_variance_boxplot_example.csv")

HEADER = ["model", "seed", "score"]
MODELS = {"A": [10.0, 20.0, 30.0, 40.0], "B": [50.0, 50.0, 50.0, 50.0]}


def write_csv(tmp_path: Path, rows, header=HEADER, name="s.csv") -> Path:
    p = tmp_path / name
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            w.writerow(r)
    return p


def rows_for(groups):
    out = []
    for model, vals in groups.items():
        for i, v in enumerate(vals):
            out.append([model, str(i), repr(v)])
    return out


def run(argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def env_for(groups, title="T"):
    rows = [{"model": m, "seed": i, "score": v}
            for m, vals in groups.items() for i, v in enumerate(vals)]
    models, errors = svb.summarize(rows)
    assert errors == []
    return svb.build_envelope(rows, models, title)


# ---------------------------------------------------------------- CSV law
def test_example_fixture_parses():
    rows, errors = svb.read_csv(EXAMPLE)
    assert errors == []
    assert len(rows) == 20
    assert [r["model"] for r in rows[:5]] == ["gpt-fixture-a"] * 5
    assert [r["seed"] for r in rows[:5]] == [0, 1, 2, 3, 4]


def test_header_only_csv_is_valid_and_empty(tmp_path):
    rows, errors = svb.read_csv(write_csv(tmp_path, []))
    assert rows == [] and errors == []
    models, seed_errors = svb.summarize(rows)
    assert models == [] and seed_errors == []
    env = svb.build_envelope(rows, models, "T")
    assert env["n_models"] == 0 and env["median_rank"] == []
    assert env["widest_spread_model"] is None
    assert "0 models" in svb._caption_tail(env)
    assert "<svg" in svb.render(env, "T", 400)


@pytest.mark.parametrize("header", [
    ["model", "seed"],
    ["model", "seed", "score", "extra"],
    ["model", "seed", "seed"],
    ["Model", "SEED", "Score", "score"],
])
def test_bad_headers_rejected(tmp_path, header):
    rows, errors = svb.read_csv(write_csv(tmp_path, [], header=header))
    assert rows == []
    assert errors and "header must contain exactly" in errors[0]


def test_header_order_case_and_whitespace_tolerated(tmp_path):
    # Cells follow the HEADER order, so a valid fixture must permute with it.
    rows, errors = svb.read_csv(write_csv(
        tmp_path, [["12.5", "A", "7"]],
        header=[" SCORE ", "Model", "seed"]))
    assert errors == []
    assert rows == [{"model": "A", "seed": 7, "score": 12.5}]
    # a permuted header under an UNPERMUTED row is caught by the column
    # law: the cell under `seed` reads '12.5', and the seed law is
    # checked BEFORE the score law, so that is the reported violation.
    _, errors = svb.read_csv(write_csv(
        tmp_path, [["A", "7", "12.5"]],
        header=[" SCORE ", "Model", "seed"]))
    assert "seed '12.5' is not a non-negative integer literal" in errors[0]


def test_bom_tolerated(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_text("model,seed,score\nA,0,1.0\nA,1,2.0\n", encoding="utf-8-sig")
    rows, errors = svb.read_csv(p)
    assert errors == [] and len(rows) == 2


def test_non_utf8_rejected(tmp_path):
    p = tmp_path / "bin.csv"
    p.write_bytes(b"model,seed,score\n\xff\xfeA,0,1.0\n")
    rows, errors = svb.read_csv(p)
    assert rows == [] and "non-UTF-8" in errors[0]


def test_missing_file_and_empty_file(tmp_path):
    assert "not a file" in svb.read_csv(tmp_path / "nope.csv")[1][0]
    p = tmp_path / "e.csv"
    p.write_text("", encoding="utf-8")
    assert "empty CSV" in svb.read_csv(p)[1][0]


def test_empty_model_label_rejected(tmp_path):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["", "0", "1.0"]]))
    assert rows == [] and "empty model label" in errors[0]


@pytest.mark.parametrize("bad", ["+7", "-7", "7.0", "7e0", "", "²", "1_0"])
def test_seed_must_be_plain_decimal_digits(tmp_path, bad):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A", bad, "1.0"]]))
    assert rows == []
    assert "non-negative integer literal" in errors[0]


def test_seed_zero_is_accepted(tmp_path):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A", "0", "1.0"]]))
    assert errors == [] and rows[0]["seed"] == 0


def test_duplicate_model_seed_pair_rejected(tmp_path):
    rows, errors = svb.read_csv(write_csv(
        tmp_path, [["A", "0", "1.0"], ["A", "0", "2.0"]]))
    assert len(rows) == 1
    assert "duplicate (model, seed)" in errors[0]


def test_same_seed_under_two_models_is_fine(tmp_path):
    rows, errors = svb.read_csv(write_csv(
        tmp_path, [["A", "0", "1.0"], ["B", "0", "2.0"]]))
    assert errors == [] and len(rows) == 2


@pytest.mark.parametrize("bad", ["abc", "", "nan", "inf", "-inf", "1e999"])
def test_score_must_be_finite_float(tmp_path, bad):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A", "0", bad]]))
    assert rows == []
    assert errors[0].startswith("row 1: score")


@pytest.mark.parametrize("v", ["-0.1", "100.1", "101"])
def test_score_outside_percentage_domain_rejected(tmp_path, v):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A", "0", v]]))
    assert rows == [] and "outside [0, 100]" in errors[0]


@pytest.mark.parametrize("v", ["0", "100", "0.0", "100.0", "33.33"])
def test_score_domain_boundaries_accepted(tmp_path, v):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A", "0", v]]))
    assert errors == [] and len(rows) == 1


def test_short_data_row_is_a_violation_not_a_crash(tmp_path):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A"]]))
    assert rows == [] and errors


def test_error_message_carries_data_row_number(tmp_path):
    rows, errors = svb.read_csv(write_csv(
        tmp_path, [["A", "0", "1.0"], ["A", "1", "1.0"], ["A", "x", "1.0"]]))
    assert len(rows) == 2 and errors[0].startswith("row 3:")


# ----------------------------------------------------------- quantile law
def test_quantile_matches_the_documented_linear_type7_examples():
    v = [10.0, 20.0, 30.0, 40.0]
    assert svb.quantile(v, 0.10) == 13.0
    assert svb.quantile(v, 0.25) == 17.5
    assert svb.quantile(v, 0.50) == 25.0
    assert svb.quantile(v, 0.75) == 32.5
    assert svb.quantile(v, 0.90) == 37.0


def test_quantile_at_exact_positions_is_the_observation():
    v = [1.0, 2.0, 3.0, 4.0, 5.0]
    for q, expected in ((0.0, 1.0), (0.25, 2.0), (0.5, 3.0),
                        (0.75, 4.0), (1.0, 5.0)):
        assert svb.quantile(v, q) == expected


def test_quantile_of_singleton_and_empty():
    assert svb.quantile([7.5], 0.25) == 7.5
    with pytest.raises(ValueError):
        svb.quantile([], 0.5)


def test_quantile_is_monotone_in_q():
    v = [3.0, 9.0, 4.0, 1.0, 7.0, 2.0]
    v.sort()
    prev = svb.quantile(v, 0.0)
    for i in range(1, 101):
        cur = svb.quantile(v, i / 100)
        assert cur >= prev - 1e-12
        prev = cur


def test_quantile_stays_within_the_data_range():
    v = [0.0, 100.0]
    for i in range(101):
        assert 0.0 <= svb.quantile(v, i / 100) <= 100.0


# ------------------------------------------------------------ summary law
def test_summarize_five_numbers_of_the_example():
    rows, _ = svb.read_csv(EXAMPLE)
    models, errors = svb.summarize(rows)
    assert errors == []
    by = {m["model"]: m for m in models}
    a = by["gpt-fixture-a"]
    assert (a["min"], a["q1"], a["median"], a["q3"], a["max"]) == (
        69.8, 71.4, 72.0, 73.2, 74.6)
    assert a["n_seeds"] == 5
    assert a["iqr"] == pytest.approx(1.8)
    assert a["spread"] == pytest.approx(4.8)


def test_summary_ordering_invariants_hold_for_every_model():
    rows, _ = svb.read_csv(EXAMPLE)
    models, _ = svb.summarize(rows)
    assert models
    for m in models:
        assert m["min"] <= m["q1"] <= m["median"] <= m["q3"] <= m["max"]
        assert m["iqr"] >= 0.0
        assert m["spread"] >= m["iqr"]


def test_two_seed_box_spans_the_midpoints_of_the_pair():
    """n = 2 under type 7: the quartile positions are 0.25 and 0.75 of the
    pair, so the box is HALF the spread. An earlier pin of mine asserted
    the quartiles collapse onto the endpoints -- a different convention,
    and the tool was right."""
    models, errors = svb.summarize(
        [{"model": "A", "seed": 0, "score": 10.0},
         {"model": "A", "seed": 1, "score": 30.0}])
    assert errors == []
    m = models[0]
    assert (m["q1"], m["median"], m["q3"]) == (15.0, 20.0, 25.0)
    assert m["iqr"] == pytest.approx(10.0)
    assert m["spread"] == 20.0
    assert m["iqr"] == pytest.approx(m["spread"] / 2)


def test_constant_scores_give_a_zero_height_box():
    env = env_for({"A": [50.0, 50.0, 50.0]})
    m = env["models"][0]
    assert (m["min"], m["q1"], m["median"], m["q3"], m["max"]) == (
        50.0, 50.0, 50.0, 50.0, 50.0)
    assert m["iqr"] == 0.0 and m["spread"] == 0.0
    doc = svb.render(env, "T", 400)
    assert 'class="svb-box"' in doc          # rect still emitted
    assert 'height="0.00"' in doc
    assert 'class="svb-median"' in doc       # median still visible


def test_single_seed_model_is_a_violation():
    models, errors = svb.summarize([{"model": "A", "seed": 0, "score": 1.0}])
    assert models == []
    assert "at least 2" in errors[0]


def test_single_seed_violation_names_the_model():
    _, errors = svb.summarize(
        [{"model": "solo", "seed": 0, "score": 1.0},
         {"model": "pair", "seed": 0, "score": 1.0},
         {"model": "pair", "seed": 1, "score": 2.0}])
    assert len(errors) == 1 and "solo" in errors[0]


def test_model_order_is_first_appearance_not_sorted():
    rows = [{"model": m, "seed": i, "score": v}
            for m, vals in (("zebra", [1.0, 2.0]), ("alpha", [3.0, 4.0]))
            for i, v in enumerate(vals)]
    models, _ = svb.summarize(rows)
    assert [m["model"] for m in models] == ["zebra", "alpha"]


def test_summarize_ignores_seed_order_within_a_model():
    fwd = [{"model": "A", "seed": i, "score": v}
           for i, v in enumerate([10.0, 20.0, 30.0])]
    rev = [{"model": "A", "seed": i, "score": v}
           for i, v in enumerate([30.0, 10.0, 20.0])]
    assert svb.summarize(fwd)[0] == svb.summarize(rev)[0]


def test_uneven_seed_counts_are_fine():
    env = env_for({"A": [1.0, 2.0], "B": [1.0, 2.0, 3.0, 4.0, 5.0]})
    assert [m["n_seeds"] for m in env["models"]] == [2, 5]
    assert env["n_seeds_total"] == 7 and env["n_rows"] == 7


# ----------------------------------------------------------- envelope law
def test_envelope_extremes_and_rank():
    env = env_for({"A": [10.0, 20.0, 30.0, 40.0],
                   "B": [50.0, 50.0, 50.0, 50.0],
                   "C": [5.0, 60.0, 20.0, 35.0]})
    assert env["widest_spread_model"] == "C"
    assert env["narrowest_spread_model"] == "B"
    # C sorted [5, 20, 35, 60] -> median 27.5, above A's 25.
    assert env["median_rank"] == ["B", "C", "A"]


def test_median_rank_ties_break_on_model_name_ascending():
    env = env_for({"b": [10.0, 10.0], "a": [10.0, 10.0]})
    assert env["median_rank"] == ["a", "b"]


def test_median_rank_does_not_reorder_the_boxes():
    env = env_for({"b": [90.0, 90.0], "a": [10.0, 10.0]})
    assert env["median_rank"] == ["b", "a"]
    assert [m["model"] for m in env["models"]] == ["b", "a"]


def test_extreme_ties_resolve_to_first_document_order():
    env = env_for({"A": [10.0, 10.0], "B": [10.0, 10.0]})
    assert env["widest_spread_model"] == "A"
    assert env["narrowest_spread_model"] == "A"


def test_envelope_values_are_rounded_to_six_decimals():
    env = env_for({"A": [1.0, 2.0, 4.0, 8.0]})
    for key in ("min", "q1", "median", "q3", "max", "iqr", "spread"):
        assert env["models"][0][key] == round(env["models"][0][key], 6)


def test_schema_constant_is_stable():
    assert svb.SCHEMA == "l3-portfolio/csv-seed-variance-boxplot/v1"


# ------------------------------------------------------------- axis law
def test_y_axis_is_the_fixed_percentage_domain(tmp_path):
    env = env_for({"A": [70.0, 71.0], "B": [72.0, 73.0]})
    svg = svb._svg(env, "T", 400)
    for tick in (">0<", ">20<", ">40<", ">60<", ">80<", ">100<"):
        assert f'class="svb-tick" x="{svb.ML - 9}"' in svg
        assert tick in svg
    # every geometry y coordinate is inside the plot box
    for y in re.findall(r'y1="([-0-9.]+)"', svg):
        assert svb.MT - 1e-9 <= float(y) <= svb.MT + 2 * svb.ROW_H + 1e-9


def test_axis_is_not_cropped_to_the_data():
    env = env_for({"A": [70.0, 71.0]})
    svg = svb._svg(env, "T", 400)
    ys = [float(v) for v in re.findall(r'class="svb-axis" x1="72" y1="([0-9.]+)"',
                                       svg)]
    assert len(ys) == 2
    assert min(ys) == svb.MT and max(ys) == svb.MT + svb.ROW_H


def test_higher_score_is_higher_on_screen():
    env = env_for({"low": [10.0, 10.0], "high": [90.0, 90.0]})
    svg = svb._svg(env, "T", 400)
    rects = re.findall(r'<rect class="svb-box" [^>]*y="([0-9.]+)"', svg)
    assert len(rects) == 2 and float(rects[1]) < float(rects[0])


def test_one_slot_per_model_and_height_scales_with_n():
    env = env_for({f"m{i}": [1.0, 2.0] for i in range(5)})
    svg = svb._svg(env, "T", 600)
    assert svg.count('class="svb-series"') == 5
    assert svg.count('class="svb-box"') == 5
    assert f'height="{svb.MT + 5 * svb.ROW_H + svb.MB}"' in svg


def test_box_width_is_capped_and_scales_with_slot():
    def box_width(n_models):
        svg = svb._svg(env_for({f"m{i}": [1.0, 2.0]
                                for i in range(n_models)}), "T", 900)
        return float(re.search(r'<rect class="svb-box" [^>]*'
                               r'width="([0-9.]+)"', svg).group(1))

    assert box_width(2) == pytest.approx(svb.MAX_BOX_W)
    assert box_width(12) < box_width(2)
    # never wider than its own slot, whatever the model count
    assert box_width(40) <= (900 - svb.ML - svb.MR) / 40


def test_whisker_spans_min_to_max_with_both_caps():
    env = env_for({"A": [10.0, 20.0, 30.0, 40.0]})
    svg = svb._svg(env, "T", 400)
    assert svg.count('class="svb-whisker"') == 3      # 1 stem + 2 caps
    plot_h = svb.ROW_H

    def y_of(score):
        return svb.MT + (1.0 - score / 100.0) * plot_h

    ys = sorted(float(v) for v in re.findall(
        r'class="svb-whisker" x1="[0-9.]+" y1="([0-9.]+)"', svg))
    # the stem's y1 is the max cap's y1, and the min cap's y1 is lower
    assert ys == sorted([y_of(40.0), y_of(40.0), y_of(10.0)])
    assert ys[0] == pytest.approx(y_of(40.0))
    assert ys[-1] == pytest.approx(y_of(10.0))
    assert ys[-1] > ys[0]


def test_no_outlier_markers_or_fence_geometry():
    env = env_for({"A": [10.0, 20.0, 30.0, 40.0]})
    svg = svb._svg(env, "T", 400)
    assert "<circle" not in svg
    body = svg.split("</style>", 1)[1]
    # a Tukey fence would clip the whiskers inside Q1 -/+ 1.5 IQR; here
    # they reach the observed extremes and nothing is dashed away
    assert "stroke-dasharray" not in body
    assert 'class="svb-outlier"' not in body


def test_median_line_sits_between_the_box_edges():
    env = env_for({"A": [10.0, 20.0, 30.0, 40.0]})
    svg = svb._svg(env, "T", 400)
    rect_y = float(re.search(r'<rect class="svb-box" [^>]*y="([0-9.]+)"',
                             svg).group(1))
    rect_h = float(re.search(r'<rect class="svb-box" [^>]*height="([0-9.]+)"',
                             svg).group(1))
    med_y = float(re.search(r'<line class="svb-median" [^>]*y1="([0-9.]+)"',
                            svg).group(1))
    assert rect_y <= med_y <= rect_y + rect_h + 1e-9


def test_paint_order_grid_before_axes_before_boxes_before_labels():
    env = env_for({"A": [10.0, 20.0]})
    svg = svb._svg(env, "T", 400)
    body = svg.split("</style>", 1)[1]
    assert (body.index("svb-grid") < body.index("svb-axis")
            < body.index("svb-series") < body.index("svb-mlabel"))


def test_model_labels_are_in_document_order():
    env = env_for({"zebra": [1.0, 2.0], "alpha": [3.0, 4.0]})
    svg = svb._svg(env, "T", 400)
    labels = re.findall(r'class="svb-mlabel"[^>]*>([^<]+)<', svg)
    assert labels == ["zebra", "alpha"]


# ------------------------------------------------------- document law
def test_document_structure_and_accessibility():
    env = env_for(MODELS)
    doc = svb.render(env, "My title", 720)
    assert doc.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in doc
    assert "<h1>My title</h1>" in doc
    assert 'role="img"' in doc
    assert doc.count("<title>") >= 2          # head title + svg root title
    assert "<desc>" in doc
    assert '<figure class="svb-wrap">' in doc
    assert "<figcaption>" in doc
    assert "<table>" in doc and "<caption>" in doc
    assert '<th scope="col">model</th>' in doc
    assert '<th scope="row">A</th>' in doc


def test_figcaption_carries_the_tail_numbers():
    env = env_for(MODELS)
    doc = svb.render(env, "T", 400)
    assert "2 models · 8 seed runs" in doc
    assert "widest spread A (30.00)" in doc
    assert "narrowest spread B (0.00)" in doc


def test_table_mirrors_the_chart_values():
    env = env_for({"A": [10.0, 20.0, 30.0, 40.0]})
    doc = svb.render(env, "T", 400)
    for v in ("10.00", "17.50", "25.00", "32.50", "40.00", "15.00", "30.00"):
        assert f"<td>{v}</td>" in doc


def test_escaping_of_hostile_labels():
    rows = [{"model": "<script>x</script>", "seed": 0, "score": 1.0},
            {"model": "<script>x</script>", "seed": 1, "score": 2.0}]
    models, _ = svb.summarize(rows)
    doc = svb.render(svb.build_envelope(rows, models, "T"), "T", 400)
    assert "<script>x</script>" not in doc
    assert "&lt;script&gt;" in doc


def test_title_override_reaches_document_and_aria():
    env = env_for(MODELS)
    doc = svb.render(env, "Custom", 400)
    assert "<title>Custom</title>" in doc
    assert 'aria-label="Custom.' in doc


def test_zero_external_reference_law():
    doc = svb.render(env_for(MODELS), "T", 400)
    for forbidden in ("<link", "src=", "@import", "<script", "http://",
                      "https://", "xmlns", "url(", "<image"):
        assert forbidden not in doc


def test_zero_cdn_on_the_committed_artifact():
    committed = (Path(__file__).resolve().parents[1]
                 / "runs/seed-variance-boxplot/boxplot.html")
    if not committed.is_file():
        pytest.skip("committed artifact not present")
    text = committed.read_text(encoding="utf-8")
    for forbidden in ("<link", "src=", "@import", "<script", "http://",
                      "https://", "xmlns", "url("):
        assert forbidden not in text


# ------------------------------------------------------------- contrast
def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    parts = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        parts.append(c / 12.92 if c <= 0.04045
                     else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def _ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


TEXT_PAIRS = [
    (svb.TEXT, svb.BG), (svb.TEXT, svb.PANEL),
    (svb.MUTED, svb.BG), (svb.MUTED, svb.PANEL),
    (svb.TEXT, svb.BOX_FILL),
]
GRAPHIC_PAIRS = [
    (svb.BOX_EDGE, svb.PANEL),   # box stroke on the panel
    (svb.WHISKER, svb.PANEL),    # whiskers on the panel
    (svb.MEDIAN, svb.BOX_FILL),  # median line on the box fill
]


@pytest.mark.parametrize("ink,surface", TEXT_PAIRS)
def test_text_contrast_clears_4_5(ink, surface):
    assert _ratio(ink, surface) >= 4.5


@pytest.mark.parametrize("ink,surface", GRAPHIC_PAIRS)
def test_graphical_contrast_clears_3(ink, surface):
    assert _ratio(ink, surface) >= 3.0


# ------------------------------------------------------------------- CLI
def test_cli_renders_to_stdout():
    proc = run([str(EXAMPLE)])
    assert proc.returncode == 0
    assert proc.stdout.startswith("<!DOCTYPE html>")


def test_cli_json_payload_shape():
    proc = run([str(EXAMPLE), "--json"])
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["schema"] == svb.SCHEMA
    assert payload["n_models"] == 4 and payload["n_rows"] == 20
    assert payload["csv"] == "csv_seed_variance_boxplot_example.csv"
    assert set(payload["models"][0]) == {
        "model", "n_seeds", "min", "q1", "median", "q3", "max", "iqr",
        "spread"}


def test_cli_out_writes_and_matches_stdout(tmp_path):
    out = tmp_path / "deep" / "page.html"
    proc = run([str(EXAMPLE), "--out", str(out)])
    assert proc.returncode == 0 and proc.stdout == ""
    assert out.read_text(encoding="utf-8") == run([str(EXAMPLE)]).stdout


def test_cli_title_flag(tmp_path):
    proc = run([str(EXAMPLE), "--title", "Zed"])
    assert proc.returncode == 0 and "<title>Zed</title>" in proc.stdout


def test_cli_violation_rc_1_and_stderr(tmp_path):
    p = write_csv(tmp_path, [["A", "0", "1.0"], ["A", "0", "2.0"]])
    proc = run([str(p)])
    assert proc.returncode == 1
    assert "duplicate (model, seed)" in proc.stderr
    assert proc.stdout == ""


def test_cli_single_seed_rc_1(tmp_path):
    p = write_csv(tmp_path, [["A", "0", "1.0"]])
    proc = run([str(p)])
    assert proc.returncode == 1 and "at least 2" in proc.stderr


def test_cli_missing_file_rc_1(tmp_path):
    proc = run([str(tmp_path / "nope.csv")])
    assert proc.returncode == 1 and "not a file" in proc.stderr


def test_cli_argparse_error_rc_2():
    assert run([]).returncode == 2


def test_cli_renders_empty_document_for_header_only(tmp_path):
    p = write_csv(tmp_path, [])
    proc = run([str(p)])
    assert proc.returncode == 0 and "0 models" in proc.stdout


def test_cli_is_byte_identical_regardless_of_input_location(tmp_path):
    a = write_csv(tmp_path, rows_for(MODELS), name="a.csv")
    other = tmp_path / "elsewhere"
    other.mkdir()
    b = write_csv(other, rows_for(MODELS), name="b.csv")
    assert run([str(a)]).stdout == run([str(b)]).stdout


def test_render_is_deterministic():
    env = env_for(MODELS)
    assert svb.render(env, "T", 400) == svb.render(env, "T", 400)


def test_width_flag_changes_only_the_geometry():
    env = env_for(MODELS)
    narrow = svb.render(env, "T", 400)
    wide = svb.render(env, "T", 900)
    assert narrow != wide
    assert narrow.count("<td>") == wide.count("<td>")


def test_committed_artifacts_match_a_fresh_render(tmp_path):
    out = tmp_path / "page.html"
    proc = run([str(EXAMPLE), "--out", str(out)])
    assert proc.returncode == 0
    committed = (Path(__file__).resolve().parents[1]
                 / "runs/seed-variance-boxplot/boxplot.html")
    if not committed.is_file():
        pytest.skip("committed artifact not present")
    assert committed.read_text(encoding="utf-8") == out.read_text(
        encoding="utf-8")


def test_input_law_rejects_a_nan_that_float_would_accept(tmp_path):
    rows, errors = svb.read_csv(write_csv(tmp_path, [["A", "0", "nan"]]))
    assert rows == [] and "not finite" in errors[0]
    assert math.isfinite(1.0)
