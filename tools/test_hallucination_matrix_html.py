"""Wave 103 pins — tools/hallucination_matrix_html.py.

Behavioural laws only: conservation, completeness, band thresholds, fixed ramp
domain, direct labels, accessibility surface, zero-CDN, determinism, rc codes.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hallucination_matrix_html as hm  # noqa: E402

TOOL = Path(__file__).resolve().parent / "hallucination_matrix_html.py"
EXAMPLE = Path(__file__).resolve().parent / "hallucination_matrix_example.json"

SMALL = {
    "tasks": ["t1", "t2"],
    "models": ["m1", "m2"],
    "cells": [
        {"task": "t1", "model": "m1", "groundedness": 0.9, "hallucination": 0.1},
        {"task": "t1", "model": "m2", "groundedness": 0.5, "hallucination": 0.5},
        {"task": "t2", "model": "m1", "groundedness": 0.7, "hallucination": 0.3},
        {"task": "t2", "model": "m2", "groundedness": 1.0, "hallucination": 0.0},
    ],
}


def run(payload, metric="hallucination", **kw):
    return hm.build_report(payload, None, metric, **kw)


# ------------------------------------------------------------- clean render


def test_example_renders_clean():
    doc = json.loads(EXAMPLE.read_text())
    html, env, rc = run(doc)
    assert rc == 0 and html
    assert env["n_tasks"] == 5 and env["n_models"] == 4
    assert env["n_cells"] == 20
    assert env["rendered"] is True and env["violations"] == []


def test_conservation_identity():
    _, env, _ = run(SMALL)
    c = env["conservation"]
    assert c["ok"] is True
    assert env["grand_mean"] == pytest.approx(0.225)
    assert c["mean_of_row_means"] == pytest.approx(0.225)
    assert c["mean_of_col_means"] == pytest.approx(0.225)


def test_marginals_are_means_not_sums():
    _, env, _ = run(SMALL)
    row_means = {r["task"]: r["mean"] for r in env["rows"]}
    assert row_means == pytest.approx({"t1": 0.3, "t2": 0.15})
    assert env["col_means"] == pytest.approx([0.2, 0.25])


def test_band_counts_match_thresholds():
    _, env, _ = run(SMALL)
    # risks 0.1 moderate, 0.5 high, 0.3 high, 0.0 low
    assert env["bands"] == {"low": 1, "moderate": 1, "high": 2}


@pytest.mark.parametrize("risk,word", [
    (0.0, "low"), (0.04999, "low"), (0.05, "moderate"), (0.14999, "moderate"),
    (0.15, "high"), (1.0, "high"),
])
def test_band_thresholds_are_strict(risk, word):
    assert hm.band(risk) == word


# ------------------------------------------------------- metric / ramp laws


def test_metric_flip_changes_value_and_risk_not_domain():
    _, env_h, _ = run(SMALL, "hallucination")
    _, env_g, _ = run(SMALL, "groundedness")
    ch = env_h["rows"][0]["cells"][1]          # t1 x m2
    cg = env_g["rows"][0]["cells"][1]
    assert ch["value"] == pytest.approx(0.5) and ch["risk"] == pytest.approx(0.5)
    assert cg["value"] == pytest.approx(0.5) and cg["risk"] == pytest.approx(0.5)
    g1 = env_g["rows"][0]["cells"][0]          # t1 x m1, g=0.9 -> risk 0.1
    assert g1["value"] == pytest.approx(0.9)
    assert g1["risk"] == pytest.approx(0.1)
    assert g1["band"] == "moderate"
    assert env_g["risk_definition"] == "1 - groundedness"
    assert env_h["risk_definition"] == "hallucination"


def test_ramp_domain_is_fixed_not_data_normalised():
    """A clean dataset must not be stretched onto the same ramp as a dirty one."""
    clean = {"tasks": ["t"], "models": ["m"],
             "cells": [{"task": "t", "model": "m", "groundedness": 0.95,
                        "hallucination": 0.05}]}
    _, env, _ = run(clean)
    cell = env["rows"][0]["cells"][0]
    assert cell["fill"] == hm.heat_color(0.05)
    assert cell["risk"] == pytest.approx(0.05)
    # a max-risk cell in the same dataset would be red, proving no stretch
    assert hm.heat_color(1.0) == "#e5484d"
    assert cell["fill"] != hm.heat_color(1.0)


def test_text_flips_to_dark_on_bright_fills():
    assert hm.text_color_for(hm.heat_color(0.0)) == hm.LIGHT_TEXT
    assert hm.text_color_for(hm.heat_color(0.5)) == hm.DARK_TEXT
    assert hm.text_color_for(hm.heat_color(1.0)) == hm.LIGHT_TEXT


# ------------------------------------------------------------- violations


def test_missing_cell_is_a_violation_not_a_zero():
    payload = dict(SMALL, cells=SMALL["cells"][:3])
    html, env, rc = run(payload)
    assert rc == 2 and html is None and env["rendered"] is False
    assert [(v["kind"], v["task"], v["model"]) for v in env["violations"]] == [
        ("missing_cell", "t2", "m2")]


def test_duplicate_pair_is_refused():
    cells = SMALL["cells"] + [dict(SMALL["cells"][0], hallucination=0.99)]
    _, env, rc = run(dict(SMALL, cells=cells))
    assert rc == 2
    assert [v["kind"] for v in env["violations"]] == ["duplicate_cell"]


def test_off_axis_cell_is_refused():
    """An undeclared label must be a violation, not a silently vanished cell."""
    cells = SMALL["cells"] + [
        {"task": "typo", "model": "m1", "groundedness": 0.5,
         "hallucination": 0.5}]
    _, env, rc = run(dict(SMALL, cells=cells))
    assert rc == 2
    assert [(v["kind"], v["task"], v["model"]) for v in env["violations"]] == [
        ("off_axis", "typo", "m1")]


def test_off_axis_cell_that_breaks_the_grid_reports_both():
    cells = [c for c in SMALL["cells"] if c["model"] != "m1"] + [
        {"task": "typo", "model": "m1", "groundedness": 0.5,
         "hallucination": 0.5}]
    _, env, rc = run(dict(SMALL, cells=cells))
    assert rc == 2
    assert [(v["kind"], v["task"], v["model"]) for v in env["violations"]] == [
        ("missing_cell", "t1", "m1"), ("missing_cell", "t2", "m1"),
        ("off_axis", "typo", "m1")]


@pytest.mark.parametrize("bad", [1.5, -0.1, True, "0.5", None])
def test_bad_scores_rejected(bad):
    cells = [dict(SMALL["cells"][0], hallucination=bad)] + SMALL["cells"][1:]
    _, env, rc = run(dict(SMALL, cells=cells))
    assert rc == 2
    # the unreadable score also leaves its pair unmeasured, and BOTH are named
    assert [(v["kind"], v["task"], v["model"]) for v in env["violations"]] == [
        ("bad_score", "t1", "m1"), ("missing_cell", "t1", "m1")]


def test_nan_score_rejected():
    _, env, rc = run(json.loads(json.dumps(SMALL).replace("0.1", "NaN", 1)))
    assert rc == 2 and env["violations"][0]["kind"] == "bad_score"


def test_all_violations_reported_not_just_the_first():
    cells = [c for c in SMALL["cells"] if c["model"] != "m2"]
    _, env, rc = run(dict(SMALL, cells=cells))
    assert rc == 2
    assert [(v["task"], v["model"]) for v in env["violations"]] == [
        ("t1", "m2"), ("t2", "m2")]


def test_empty_cells_is_a_violation():
    _, env, rc = run({"tasks": [], "models": [], "cells": []})
    assert rc == 2 and env["violations"][0]["kind"] == "empty_input"


def test_duplicate_axis_label_rejected():
    _, env, rc = run(dict(SMALL, tasks=["t1", "t1"]))
    assert rc == 2 and any(v["kind"] == "bad_axis" for v in env["violations"])


# ------------------------------------------------------------------ order


def test_explicit_axis_order_wins_over_cell_order():
    cells = list(reversed(SMALL["cells"]))
    _, env, _ = run(dict(SMALL, tasks=["t2", "t1"], models=["m2", "m1"],
                         cells=cells))
    assert env["tasks"] == ["t2", "t1"] and env["models"] == ["m2", "m1"]
    assert env["rows"][0]["cells"][0]["model"] == "m2"


def test_first_appearance_order_without_axes():
    payload = {"cells": [
        {"task": "z", "model": "q", "groundedness": 0.5,
         "hallucination": 0.5},
        {"task": "a", "model": "q", "groundedness": 0.5,
         "hallucination": 0.5},
        {"task": "z", "model": "b", "groundedness": 0.5,
         "hallucination": 0.5},
        {"task": "a", "model": "b", "groundedness": 0.5,
         "hallucination": 0.5},
    ]}
    _, env, rc = run(payload)
    assert rc == 0
    assert env["tasks"] == ["z", "a"] and env["models"] == ["q", "b"]


# -------------------------------------------------------------- html laws


@pytest.fixture(scope="module")
def html():
    doc = json.loads(EXAMPLE.read_text())
    return run(doc)[0]


def test_direct_labels_on_every_cell(html):
    svg = html.split("<svg", 1)[1].split("</svg>", 1)[0]
    assert svg.count(">LOW<") + svg.count(">MODERATE<") + svg.count(">HIGH<") \
        == 20
    assert svg.count('class="hm-v"') == 20


def test_summary_names_the_highest_risk_pair():
    doc = json.loads(EXAMPLE.read_text())
    text, _, _ = run(doc)
    assert "multi-hop QA × model-d (0.44)" in text


def test_summary_tie_break_is_first_in_render_order():
    tied = {"tasks": ["t1", "t2"], "models": ["m1"],
            "cells": [{"task": "t1", "model": "m1", "groundedness": 0.5,
                       "hallucination": 0.5},
                      {"task": "t2", "model": "m1", "groundedness": 0.5,
                       "hallucination": 0.5}]}
    text, _, _ = run(tied)
    assert "t1 × m1" in text


def test_accessibility_surface(html):
    assert 'role="img"' in html and 'aria-labelledby="hm-t hm-d"' in html
    assert '<title id="hm-t">' in html and '<desc id="hm-d">' in html
    assert '<figure class="hm-fig">' in html and "<figcaption" in html
    assert 'class="hm-sr"' in html and '<caption>' in html
    assert html.count('scope="col"') == 6 and html.count('scope="row"') == 6
    assert html.count("<td>") == 30   # 20 cells + 5 row means + 4 col + grand


def test_mirror_table_carries_both_metrics(html):
    table = html.split("<table", 1)[1]
    assert table.count("groundedness 0.") == 20
    assert table.count("hallucination 0.") == 20
    assert table.count("hallucination mean") == 5 + 4 + 1
    assert "groundedness 0.96; hallucination 0.03; low risk" in table


def test_cell_tooltips_carry_both_metrics(html):
    assert html.count("<title>") == 20       # one per cell (svg title has id)
    assert "groundedness 0.96, hallucination 0.03" in html


def test_zero_cdn_and_id_prefix(html):
    for banned in ("http", "xmlns", "<script", "<link", "<img", "@import",
                   "xlink", "src="):
        assert banned not in html, banned
    for token in ('id="hm-', 'class="hm-'):
        assert token in html


def test_legend_states_fixed_domain_and_bands(html):
    assert "RISK RAMP (FIXED 0.00 – 1.00)" in html
    assert "LOW &lt; 0.05" in html and "MODERATE &lt; 0.15" in html
    assert "HIGH ≥ 0.15" in html


def test_marginal_cells_are_dashed(html):
    assert html.count('stroke-dasharray="4 3"') == 5 + 4   # 5 rows + 4 cols


def test_deterministic():
    doc = json.loads(EXAMPLE.read_text())
    assert run(doc)[0] == run(doc)[0]


def test_escaped_labels():
    payload = {"tasks": ["<b>x</b>"], "models": ["m"],
               "cells": [{"task": "<b>x</b>", "model": "m",
                          "groundedness": 0.5, "hallucination": 0.5}]}
    text, _, rc = run(payload)
    assert rc == 0 and "<b>x</b>" not in text and "&lt;b&gt;x&lt;/b&gt;" in text


# -------------------------------------------------------------------- cli


def _cli(payload, tmp_path, *extra):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    out = tmp_path / "out"
    p = subprocess.run([sys.executable, str(TOOL), str(src), "--out", str(out),
                        "--json", *extra], capture_output=True, text=True)
    return p, out


def test_cli_clean_writes_both_artefacts(tmp_path):
    p, out = _cli(SMALL, tmp_path)
    assert p.returncode == 0
    assert (out / "matrix.html").exists() and (out / "results.json").exists()
    assert json.loads(p.stdout)["n_cells"] == 4


def test_cli_violation_writes_envelope_only(tmp_path):
    p, out = _cli(dict(SMALL, cells=SMALL["cells"][:3]), tmp_path)
    assert p.returncode == 2
    assert (out / "results.json").exists()
    assert not (out / "matrix.html").exists()


def test_cli_metric_flag(tmp_path):
    p, _ = _cli(SMALL, tmp_path, "--metric", "groundedness")
    assert p.returncode == 0
    assert json.loads(p.stdout)["metric"] == "groundedness"


def test_cli_unreadable_input_is_rc1(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(tmp_path / "nope.json")],
                       capture_output=True, text=True)
    assert p.returncode == 1 and "error:" in p.stderr


def test_committed_example_is_relocatable():
    _, env, _ = run(json.loads(EXAMPLE.read_text()), source_path=EXAMPLE)
    assert env["input"] == "tools/hallucination_matrix_example.json"
