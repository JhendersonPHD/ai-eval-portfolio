import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from svg_roc_curve import (  # noqa: E402
    ChartError, average_precision, compute_curve, contrast_ratio,
    pr_curve, render_pr_curve, render_roc_curve, roc_auc_score, roc_curve,
    summarise, auc)

PERFECT = ([1, 1, 0, 0], [0.9, 0.8, 0.3, 0.1])
INVERTED = ([1, 1, 0, 0], [0.3, 0.1, 0.9, 0.8])
ALLTIED = ([1, 1, 0, 0], [0.5, 0.5, 0.5, 0.5])
ONETIE = ([1, 0, 1, 0], [0.5, 0.5, 0.9, 0.1])
CURVES = [
    {"label": "model-a", "labels": PERFECT[0], "scores": PERFECT[1]},
    {"label": "model-b", "labels": ONETIE[0], "scores": ONETIE[1]},
]

DARK_PALETTE = ("#79c0ff", "#56d364", "#e3b341", "#f778ba")


# ------------------------------------------------------------------ math ---
def test_roc_auc_perfect_and_inverted():
    assert roc_auc_score(*PERFECT) == 1.0
    assert roc_auc_score(*INVERTED) == 0.0


def test_roc_auc_all_ties_is_half():
    assert roc_auc_score(*ALLTIED) == 0.5


def test_roc_auc_ties_match_mann_whitney():
    # pairs: (0.9,0.5)+(0.9,0.1)+(0.5,0.1) win, (0.5pos,0.5neg) tie
    # -> (3 + 0.5) / 4 = 0.875
    assert roc_auc_score(*ONETIE) == 0.875


def test_roc_curve_points_and_thresholds():
    fpr, tpr, th = roc_curve(*PERFECT)
    assert fpr == [0.0, 0.0, 0.0, 0.5, 1.0]
    assert tpr == [0.0, 0.5, 1.0, 1.0, 1.0]
    assert th == [0.9, 0.8, 0.3, 0.1]


def test_roc_curve_endpoints():
    fpr, tpr, _ = roc_curve(*INVERTED)
    assert (fpr[0], tpr[0]) == (0.0, 0.0)
    assert (fpr[-1], tpr[-1]) == (1.0, 1.0)


def test_roc_curve_ties_emit_one_point():
    fpr, tpr, th = roc_curve([1, 0, 1, 0], [0.5, 0.5, 0.9, 0.1])
    # thresholds: 0.9, 0.5 (both tied samples), 0.1 -> 3 + origin
    assert th == [0.9, 0.5, 0.1]
    assert len(fpr) == len(tpr) == 4
    assert fpr == [0.0, 0.0, 0.5, 1.0]


def test_roc_monotone_transform_invariant():
    assert roc_auc_score([1, 0, 1, 0], [5, 2, 9, 1]) == \
        roc_auc_score([1, 0, 1, 0], [0.5, 0.2, 0.9, 0.1]) == 1.0


def test_pr_curve_shape_and_endpoint():
    prec, rec, _ = pr_curve(*PERFECT)
    assert rec[-1] == 0.0 and prec[-1] == 1.0  # display endpoint
    assert prec[0] == 1.0 and rec[0] == 0.5


def test_average_precision_values():
    assert average_precision(*PERFECT) == 1.0
    assert average_precision(*INVERTED) == 0.25 + 1 / 6  # 0.5*0.5 + 0.5*1/3
    assert average_precision(*ALLTIED) == 0.5      # positives/n = 2/4
    # sklearn reference for ONETIE: recall [.5,1,1], precision [1,2/3,1/2]
    assert abs(average_precision(*ONETIE) - (0.5 * 1.0 + 0.5 * (2 / 3))) \
        < 1e-12


def test_average_precision_no_extrapolation():
    # AP must NOT include the (0,1)->(first recall) rectangle
    labels, scores = [1, 0, 0, 0], [0.9, 0.8, 0.2, 0.1]
    assert average_precision(labels, scores) == 1.0
    labels2, scores2 = [1, 0, 0, 0], [0.2, 0.9, 0.8, 0.1]
    # first positive hit at recall 1.0 with precision 1/3
    assert average_precision(labels2, scores2) == 1 / 3


def test_auc_trapezoid_sorts():
    assert auc([0, 0.5, 1], [0, 1, 1]) == 0.75
    assert auc([1, 0, 0.5], [1, 0, 1]) == 0.75  # unsorted input fine
    with pytest.raises(ChartError):
        auc([0], [1])
    with pytest.raises(ChartError):
        auc([0, 1], [1])


# ------------------------------------------------------------ validation ---
def test_roc_curve_requires_both_classes():
    with pytest.raises(ChartError, match="positive"):
        roc_curve([1, 1], [0.9, 0.8])
    with pytest.raises(ChartError, match="positive"):
        roc_curve([0, 0], [0.9, 0.8])


def test_validation_length_mismatch_and_shapes():
    with pytest.raises(ChartError, match="labels"):
        roc_curve([1, 0], [0.5])
    with pytest.raises(ChartError, match="lists"):
        roc_curve("10", [0.5, 0.5])


def test_non_binary_label_rejected():
    with pytest.raises(ChartError, match="0/1"):
        roc_curve([1, 2, 0], [0.9, 0.5, 0.1])


def test_bool_labels_accepted_int_rejected_out_of_range():
    assert roc_auc_score([True, False], [0.9, 0.1]) == 1.0
    with pytest.raises(ChartError):
        roc_curve([1, 0, 3], [0.9, 0.5, 0.1])


def test_nonfinite_scores_rejected():
    for bad in (math.nan, math.inf, "0.5", None):
        with pytest.raises(ChartError, match="finite"):
            roc_curve([1, 0], [bad, 0.1])


def test_bool_score_rejected():
    with pytest.raises(ChartError, match="finite"):
        roc_curve([1, 0], [True, False])




def test_compute_curve_and_mode_error():
    c = compute_curve("roc", *PERFECT)
    assert c["auc"] == 1.0 and c["n"] == 4 and c["positives"] == 2
    assert c["points"][0] == (0.0, 0.0)
    c2 = compute_curve("pr", *PERFECT)
    assert c2["auc"] == 1.0
    with pytest.raises(ChartError, match="mode"):
        compute_curve("bogus", *PERFECT)


def test_summarise_rows():
    rows = summarise(CURVES, mode="roc")
    assert [r["label"] for r in rows] == ["model-a", "model-b"]
    assert rows[0]["metric"] == "AUROC" and rows[0]["auc"] == 1.0
    assert rows[1]["auc"] == 0.875
    pr = summarise(CURVES, mode="pr")
    assert pr[0]["metric"] == "AP"


def test_summarise_rejects_bad_curves():
    with pytest.raises(ChartError, match="non-empty"):
        summarise([])
    with pytest.raises(ChartError, match="object"):
        summarise(["nope"])
    with pytest.raises(ChartError, match="duplicate"):
        summarise([CURVES[0], dict(CURVES[0], scores=ONETIE[1])])
    with pytest.raises(ChartError, match="label"):
        summarise([{"label": " ", "labels": PERFECT[0], "scores": PERFECT[1]}])


def test_air_gap_enforced():
    with pytest.raises(ChartError, match="air-gap"):
        render_roc_curve(CURVES, title="L2 benchmark ROC")
    with pytest.raises(ChartError, match="air-gap"):
        render_roc_curve(CURVES, title="GlassThorn run")
    with pytest.raises(ChartError, match="air-gap"):
        render_roc_curve([{"label": "glassThorn-x", "labels": PERFECT[0],
                           "scores": PERFECT[1]}], title="Fine")


def test_background_and_width_validation():
    with pytest.raises(ChartError, match="hex"):
        render_roc_curve(CURVES, title="t", background="#fff")
    with pytest.raises(ChartError, match="width"):
        render_roc_curve(CURVES, title="t", width=200)
    with pytest.raises(ChartError, match="width"):
        render_roc_curve(CURVES, title="t", width="480")
    with pytest.raises(ChartError, match="title"):
        render_roc_curve(CURVES, title="  ")
    with pytest.raises(ChartError, match="mode"):
        render_roc_curve(CURVES, title="t", mode="xy")


def test_palette_contrast_gate():
    # #1d4ed8 fails 3:1 against near-black -> default palette is light-only
    with pytest.raises(ChartError, match="3.0:1"):
        render_roc_curve(CURVES, title="t", background="#0d1117")
    with pytest.raises(ChartError, match="palette"):
        render_roc_curve(CURVES, title="t", palette=())


def test_max_points_validation():
    with pytest.raises(ChartError, match="max_points"):
        render_roc_curve(CURVES, title="t", max_points=2)
    with pytest.raises(ChartError, match="max_points"):
        render_roc_curve(CURVES, title="t", max_points=True)


# ------------------------------------------------------------ contrast ----
def test_contrast_ratio_known_values():
    assert abs(contrast_ratio("#000000", "#ffffff") - 21.0) < 1e-9
    assert contrast_ratio("#777777", "#777777") == 1.0
    assert contrast_ratio("#ffffff", "#000000") == 21.0  # symmetric


def test_default_palette_clears_31_on_white():
    from svg_roc_curve import DEFAULT_PALETTE
    for colour in DEFAULT_PALETTE:
        assert contrast_ratio(colour, "#ffffff") >= 3.0


def test_dark_palette_clears_31_on_github_dark():
    for colour in DARK_PALETTE:
        assert contrast_ratio(colour, "#0d1117") >= 3.0


# ------------------------------------------------------------------ svg ----
def test_svg_is_wellformed_and_accessible():
    svg = render_roc_curve(CURVES, title="Eval suite ROC")
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg" or root.tag == "svg"
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "eval-suite-roc-title eval-suite-roc-desc"
    assert root.get("data-schema") == "l3-portfolio/svg-roc-curve/v1"
    assert svg.startswith("<svg ") and svg.rstrip().endswith("</svg>")


def test_title_desc_present():
    svg = render_roc_curve(CURVES, title="My ROC")
    assert '<title id="my-roc-title">My ROC</title>' in svg
    assert "AUROC 1.000" in svg and "AUROC 0.875" in svg


def test_description_default_mentions_auc():
    svg = render_roc_curve(CURVES, title="t")
    desc = [l for l in svg.splitlines() if 'id="t-desc"' in l][0]
    assert "model-a AUROC 1.000" in desc and "model-b AUROC 0.875" in desc
    custom = render_roc_curve(CURVES, title="t", description="Custom & clear")
    assert "Custom &amp; clear" in custom


def test_chance_line_only_in_roc():
    assert 'class="chance"' in render_roc_curve(CURVES, title="t")
    assert 'class="chance"' not in render_pr_curve(CURVES, title="t")


def test_axes_labels_switch_with_mode():
    roc = render_roc_curve(CURVES, title="t")
    pr = render_pr_curve(CURVES, title="t")
    assert "False positive rate" in roc and "True positive rate" in roc
    assert "Recall" in pr and "Precision" in pr
    assert "False positive rate" not in pr


def test_legend_metric_text():
    roc = render_roc_curve(CURVES, title="t")
    assert "AUROC 0.875" in roc
    pr = render_pr_curve(CURVES, title="t")
    assert "AP " in pr and "AUROC" not in pr


def test_curve_groups_and_data_attrs():
    svg = render_roc_curve(CURVES, title="t")
    assert svg.count('class="roc-curve"') == 2
    assert 'data-label="model-a"' in svg and 'data-auroc="1.000"' in svg
    assert 'data-auroc="0.875"' in svg
    pr = render_pr_curve(CURVES, title="t")
    assert 'data-ap="' in pr


def test_per_curve_tooltip():
    svg = render_roc_curve(CURVES, title="t")
    assert "model-b: AUROC 0.875, n=4, positives=2" in svg


def test_html_escaping():
    evil = [{"label": 'x"><script>', "labels": PERFECT[0],
             "scores": PERFECT[1]}]
    svg = render_roc_curve(evil, title='Q&A <ok>')
    assert "<script>" not in svg
    assert "x&quot;&gt;&lt;script&gt;" in svg
    assert "Q&amp;A &lt;ok&gt;" in svg
    ET.fromstring(svg)


def test_dark_theme_uses_light_ink():
    svg = render_roc_curve(CURVES, title="t", background="#0d1117",
                           palette=DARK_PALETTE)
    assert 'fill="#f5f6f8"' in svg  # ink switches to near-white
    assert 'fill="#0d1117"' in svg  # backdrop rect


def test_gridlines_are_aria_hidden():
    svg = render_roc_curve(CURVES, title="t")
    assert svg.count('aria-hidden="true"') == 6  # 5 grid groups + chance line
    assert "stroke-dasharray=\"2 3\"" in svg


def test_tick_labels_present():
    svg = render_roc_curve(CURVES, title="t")
    for tick in ("0", "0.25", "0.5", "0.75", "1"):
        assert f">{tick}</text>" in svg


def test_polyline_coords_within_viewbox():
    svg = render_roc_curve(CURVES, title="t", width=640)
    root = ET.fromstring(svg)
    w = int(root.get("width"))
    for poly in root.iter("polyline"):
        for pair in poly.get("points").split():
            x, y = map(float, pair.split(","))
            assert 0 <= x <= w and 0 <= y <= float(root.get("height"))


def test_max_points_thins_curve_but_auc_stays_full():
    big = [1 if i % 2 else 0 for i in range(40)]
    scores = [i / 40 for i in range(40)]
    entry = [{"label": "big", "labels": big, "scores": scores}]
    full = render_roc_curve(entry, title="t")
    thin = render_roc_curve(entry, title="t", max_points=6)
    full_pts = [l for l in full.splitlines() if "polyline" in l][0]
    thin_pts = [l for l in thin.splitlines() if "polyline" in l][0]
    assert thin_pts.count(" ") < full_pts.count(" ")
    # callout computed from FULL curve, not thinned points
    import re as _re
    fa = _re.search(r'data-auroc="([\d.]+)"', full).group(1)
    ta = _re.search(r'data-auroc="([\d.]+)"', thin).group(1)
    assert fa == ta
    assert "points plotted from" in thin


def test_markers_when_sparse():
    dense = [{"label": "d", "labels": [1 if i % 2 else 0 for i in range(60)],
              "scores": [i / 60 for i in range(60)]}]
    assert "<circle" not in render_roc_curve(dense, title="t")
    assert "<circle" in render_roc_curve(CURVES, title="t")


def test_endpoints_survive_thinning():
    big = [1 if i % 2 else 0 for i in range(40)]
    entry = [{"label": "big", "labels": big,
              "scores": [i / 40 for i in range(40)]}]
    thin = render_roc_curve(entry, title="t", max_points=4)
    first = thin.split('polyline points="')[1].split('"')[0].split()
    assert first[0] == "64,432" and first[-1] == "444,52"  # (0,0),(1,1) px


def test_long_label_truncated_in_legend():
    entry = [{"label": "x" * 50, "labels": PERFECT[0], "scores": PERFECT[1]}]
    svg = render_roc_curve(entry, title="t")
    assert "\u2026" in svg
    assert 'data-label="x' * 1 in svg  # full label kept in data attr


def test_deterministic_output():
    a = render_roc_curve(CURVES, title="t")
    b = render_roc_curve(list(reversed(CURVES))[::-1], title="t")
    assert a == b


def test_more_curves_than_palette_wraps():
    three = CURVES + [{"label": "model-c", "labels": INVERTED[0],
                       "scores": INVERTED[1]}]
    svg = render_roc_curve(three, title="t", palette=("#1d4ed8", "#047857"))
    assert svg.count('class="roc-curve"') == 3
    assert svg.count("#1d4ed8") >= 2  # wrap-around reuse
