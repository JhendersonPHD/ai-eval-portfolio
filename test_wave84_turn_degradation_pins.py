"""Wave 84 pins — tools/multi_turn_degradation_sparkline.py.

Behaviour pins for the offline multi-turn accuracy-degradation sparkline:
the fixture's structural laws, the derived drift / first-minus-min / worst-turn
maths, the direct-end-label and contrast contracts, the accessible HTML, the
zero-external-URL law, determinism, the golden committed bytes, and the CLI.

Each pin re-derives its expectation from the fixture or the module's own
geometry helpers — no frozen literals that a refactor would silently break.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "multi_turn_degradation_sparkline.py"
RUN_DIR = REPO / "runs" / "turn-degradation-sparkline"


def _load():
    spec = importlib.util.spec_from_file_location(
        "multi_turn_degradation_sparkline", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TD = _load()
SUMMARY = TD.build_summary()
SVG = TD.render_svg(SUMMARY)
HTML = TD.render_html(SUMMARY, SVG)


# ------------------------------------------------------------------ fixture


def test_fixture_is_structurally_valid():
    TD.validate_fixture()  # must not raise
    assert len(set(TD.MODEL_IDS)) == len(TD.MODEL_IDS)
    assert set(TD.CORRECT) == set(TD.MODEL_IDS)
    assert set(TD.TOTALS) == set(TD.MODEL_IDS)
    assert TD.TURNS == tuple(range(1, 11))


def test_validate_rejects_duplicate_model_id(monkeypatch):
    monkeypatch.setattr(TD, "MODEL_IDS", ("steady", "steady", "gradual", "cliff"))
    with pytest.raises(ValueError, match="duplicate model id"):
        TD.validate_fixture()


def test_validate_rejects_correct_missing_a_model(monkeypatch):
    monkeypatch.setattr(TD, "CORRECT",
                        {k: v for k, v in TD.CORRECT.items() if k != "cliff"})
    with pytest.raises(ValueError, match="CORRECT must cover exactly"):
        TD.validate_fixture()


def test_validate_rejects_wrong_curve_length(monkeypatch):
    monkeypatch.setattr(TD, "CORRECT",
                        {**TD.CORRECT, "cliff": (46,) * 9})
    with pytest.raises(ValueError, match="one accuracy per turn"):
        TD.validate_fixture()


def test_validate_rejects_correct_over_total(monkeypatch):
    monkeypatch.setattr(TD, "CORRECT", {**TD.CORRECT, "cliff": (46,) * 10})
    monkeypatch.setattr(TD, "TOTALS", {**TD.TOTALS, "cliff": (10,) * 10})
    with pytest.raises(ValueError, match=r"correct \(46\) > total \(10\)"):
        TD.validate_fixture()


def test_validate_rejects_nonpositive_total(monkeypatch):
    monkeypatch.setattr(TD, "TOTALS", {**TD.TOTALS, "cliff": (0,) * 10})
    with pytest.raises(ValueError, match="total must be positive"):
        TD.validate_fixture()


def test_validate_rejects_malformed_colour(monkeypatch):
    monkeypatch.setattr(TD, "MODEL_COLORS", {**TD.MODEL_COLORS, "cliff": "#fff"})
    with pytest.raises(ValueError, match="colour must be #rrggbb"):
        TD.validate_fixture()


def test_validate_rejects_non_int_correct(monkeypatch):
    monkeypatch.setattr(TD, "CORRECT", {**TD.CORRECT, "cliff": (46.0,) * 10})
    with pytest.raises(ValueError, match="non-negative int"):
        TD.validate_fixture()


# ------------------------------------------------------------------ maths


def test_accuracy_is_correct_over_total():
    for mid in TD.MODEL_IDS:
        for i, turn in enumerate(TD.TURNS):
            assert TD.accuracy(mid, turn) == pytest.approx(
                TD.CORRECT[mid][i] / TD.TOTALS[mid][i])


def test_accuracy_rejects_nonpositive_total(monkeypatch):
    monkeypatch.setattr(TD, "TOTALS", {**TD.TOTALS, "steady": (0,) * 10})
    with pytest.raises(ValueError, match="total must be positive"):
        TD.accuracy("steady", 1)


def test_accuracy_curve_is_ordered_by_turn():
    curve = TD.accuracy_curve("cliff")
    assert len(curve) == len(TD.TURNS)
    # turn 7 is the cliff: accuracy drops sharply there
    assert curve[6] < curve[5]


def test_drift_is_endpoint_to_endpoint():
    # LAW: drift = acc[turn 1] - acc[turn 10], in percentage points.
    expected = {"steady": 12.0, "gradual": 32.0, "cliff": 72.0, "recovering": 18.0}
    for mid, want in expected.items():
        assert SUMMARY["drift_points"][mid] == pytest.approx(want)
        assert TD.drift_points(mid) == pytest.approx(want)


def test_drift_equals_first_minus_last_turn():
    for mid in TD.MODEL_IDS:
        curve = TD.accuracy_curve(mid)
        assert TD.drift(mid) == pytest.approx(curve[0] - curve[-1])


def test_first_minus_min_equals_drift_unless_minimum_is_interior():
    # LAW: first_minus_min == drift when the worst turn is the last; it EXCEEDS
    # drift for a dip-and-recover model whose minimum is interior.
    for mid in TD.MODEL_IDS:
        if TD.worst_turn(mid) == TD.TURNS[-1]:
            assert SUMMARY["first_minus_min_points"][mid] == pytest.approx(
                SUMMARY["drift_points"][mid]), mid
    # recovering dips to turn 5 then recovers: 88% -> 48% -> 70%
    assert SUMMARY["first_minus_min_points"]["recovering"] == pytest.approx(40.0)
    assert SUMMARY["drift_points"]["recovering"] == pytest.approx(18.0)
    assert SUMMARY["first_minus_min_points"]["recovering"] > \
        SUMMARY["drift_points"]["recovering"]


def test_worst_turn_is_the_interior_for_recovering_only():
    for mid in ("steady", "gradual", "cliff"):
        assert TD.worst_turn(mid) == TD.TURNS[-1], mid
    assert TD.worst_turn("recovering") == 5
    assert SUMMARY["interior_minimum_models"] == ["recovering"]


def test_drift_ranking_and_extremes():
    assert SUMMARY["drift_ranking"] == ["cliff", "gradual", "recovering", "steady"]
    assert SUMMARY["steepest_degradation"] == "cliff"
    assert SUMMARY["flattest"] == "steady"
    # ranking is by descending drift, derived not hand-ordered
    drifts = [SUMMARY["drift_points"][m] for m in SUMMARY["drift_ranking"]]
    assert drifts == sorted(drifts, reverse=True)


def test_accuracy_matrix_agrees_with_counts():
    for mid in TD.MODEL_IDS:
        for i, turn in enumerate(TD.TURNS):
            assert SUMMARY["accuracy"][mid][str(turn)] == pytest.approx(
                SUMMARY["correct_counts"][mid][i] / SUMMARY["totals"][mid][i])


# ------------------------------------------------------------------ colour


def test_every_model_colour_passes_text_and_non_text_contrast():
    # end labels are painted in the model colour on BG => must clear AA (4.5),
    # and the stroke must clear the non-text threshold (3.0).
    for mid in TD.MODEL_IDS:
        ratio = TD.wcag_ratio(TD.MODEL_COLORS[mid], TD.BG)
        assert ratio >= TD.AA, (mid, ratio)
        assert ratio >= TD.NON_TEXT, (mid, ratio)


def test_axis_and_text_contrast_thresholds():
    assert TD.wcag_ratio(TD.MUTED, TD.BG) >= TD.AA
    assert TD.wcag_ratio(TD.TEXT_LIGHT, TD.BG) >= TD.AA
    assert TD.wcag_ratio(TD.BORDER, TD.BG) >= TD.NON_TEXT


def test_contrast_evidence_in_envelope():
    c = SUMMARY["contrast"]
    assert c["threshold_text"] == TD.AA
    assert c["threshold_non_text"] == TD.NON_TEXT
    assert c["min_model_color_ratio"] >= TD.AA
    for mid in TD.MODEL_IDS:
        assert c["model_color_vs_bg"][mid] == pytest.approx(
            TD.wcag_ratio(TD.MODEL_COLORS[mid], TD.BG), abs=1e-3)


def test_contrast_gate_refuses_sub_AA_end_label():
    # A mid-tone #737373 clears the 3:1 stroke gate but not the 4.5:1 end-label
    # gate, so render_svg must raise instead of emitting.
    mid_tone = "#737373"
    assert TD.wcag_ratio(mid_tone, TD.BG) >= TD.NON_TEXT
    assert TD.wcag_ratio(mid_tone, TD.BG) < TD.AA
    mutated = {**SUMMARY,
               "model_colors": {**SUMMARY["model_colors"], "cliff": mid_tone}}
    with pytest.raises(ValueError, match="end-label contrast"):
        TD.render_svg(mutated)


def test_render_svg_passes_on_real_fixture():
    out = TD.render_svg(SUMMARY)
    assert out.startswith("<svg")
    assert 'role="img"' in out


# ------------------------------------------------------------------ SVG


def test_svg_accessibility_contract():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="spark-title spark-desc"' in SVG
    assert '<title id="spark-title">' in SVG
    assert '<desc id="spark-desc">' in SVG


def test_svg_has_no_xmlns_and_no_absolute_url():
    assert "xmlns=" not in SVG
    assert "http://" not in SVG and "https://" not in SVG
    assert SVG.startswith("<svg")


def test_svg_has_one_group_per_model():
    groups = re.findall(r'<g data-model="([^"]+)">', SVG)
    assert groups == list(TD.MODEL_IDS)


def test_svg_polyline_per_model_uses_model_colour_and_every_turn():
    for mid in TD.MODEL_IDS:
        m = re.search(
            rf'<g data-model="{mid}">.*?<polyline points="([^"]+)" '
            rf'fill="none" stroke="([^"]+)"', SVG, re.DOTALL)
        assert m, mid
        points, stroke = m.group(1), m.group(2)
        assert stroke == TD.MODEL_COLORS[mid]
        coords = points.split(" ")
        assert len(coords) == len(TD.TURNS)
        # first vertex sits at turn 1's x
        assert coords[0].startswith(f"{TD._x_of(TD.TURNS[0]):.1f},")


def test_svg_has_a_vertex_circle_per_turn():
    for mid in TD.MODEL_IDS:
        assert SVG.count(f'data-vertex="{mid}"') == len(TD.TURNS), mid


def test_svg_direct_end_labels_at_the_last_vertex():
    # LAW: every line is labelled at its OWN turn-10 vertex with the model name
    # + final accuracy. Re-derive the expected position from the geometry.
    labels = re.findall(
        r'<text data-endlabel="([^"]+)" x="([^"]+)" y="([^"]+)"[^>]*'
        r'fill="([^"]+)">([^<]+)</text>', SVG)
    assert len(labels) == len(TD.MODEL_IDS)
    by_id = {mid: (x, y, fill, text) for mid, x, y, fill, text in labels}
    last_turn = TD.TURNS[-1]
    for mid in TD.MODEL_IDS:
        x, y, fill, text = by_id[mid]
        exp_x = TD._x_of(last_turn) + TD.END_DX
        last_acc = SUMMARY["accuracy"][mid][str(last_turn)]
        exp_y = TD._y_of(last_acc) + 4
        assert x == f"{exp_x:.1f}", (mid, x)
        assert y == f"{exp_y:.1f}", (mid, y)
        assert fill == TD.MODEL_COLORS[mid], mid
        assert text == f'{TD.MODEL_LABELS[mid]} · {TD.pct(last_acc)}', mid


def test_svg_line_title_reports_endpoint_drift():
    for mid in TD.MODEL_IDS:
        curve = TD.accuracy_curve(mid)
        want = (f'{TD.MODEL_LABELS[mid]}: {TD.pct(curve[0])} at turn 1 to '
                f'{TD.pct(curve[-1])} at turn 10 '
                f'({TD.pts((curve[0] - curve[-1]) * 100)} pt drift over the '
                f'conversation)')
        assert f"<title>{want}</title>" in SVG, mid


# ------------------------------------------------------------------ HTML


def test_html_document_contract():
    assert "<!doctype html>" in HTML
    assert '<html lang="en">' in HTML
    assert 'name="viewport"' in HTML
    assert "<title>" in HTML
    assert "color-scheme: dark" in HTML


def test_html_toggles_are_accessible():
    # one toggle per model; the pressed literal is NOT duplicated in CSS
    assert HTML.count('class="toggle"') == len(TD.MODEL_IDS)
    assert HTML.count('aria-pressed="true"') == len(TD.MODEL_IDS)
    for mid in TD.MODEL_IDS:
        assert f'data-toggle-model="{mid}" aria-pressed="true"' in HTML
    assert 'aria-controls="spark-region"' in HTML
    assert 'role="status"' in HTML
    assert 'aria-live="polite"' in HTML


def test_html_has_noscript_fallback():
    assert "<noscript>" in HTML
    assert "unfiltered" in HTML


def test_html_data_table_is_text_alternative():
    assert "<table>" in HTML
    assert "<caption>" in HTML
    assert '<th scope="col">Turn 1</th>' in HTML
    assert '<th scope="col">Turn 10</th>' in HTML
    assert '<th scope="col">Drift (pts)</th>' in HTML
    for mid in TD.MODEL_IDS:
        assert f'<tr data-model="{mid}">' in HTML
    # steady turn 1 = 50/50 = 100%, drift 12 pts
    assert "100%" in HTML
    assert "<strong>72</strong>" in HTML   # cliff drift


def test_html_degradation_table_exposes_interior_minimum():
    assert "Degradation" in HTML
    # recovering: worst turn 5, first-min 40 (> drift 18), interior Yes
    assert "<td>5</td>" in HTML
    assert "<td>40</td>" in HTML
    assert HTML.count(">Yes<") == 1
    assert HTML.count(">No<") == 3


def test_html_zero_external_urls():
    assert "http://" not in HTML
    assert "https://" not in HTML
    assert "<img" not in HTML
    assert "<script src" not in HTML
    assert "<link" not in HTML


def test_html_laws_are_rendered():
    for law in SUMMARY["laws"]:
        assert law in HTML


# ------------------------------------------------------------------ determinism


def test_summary_is_deterministic():
    assert TD.build_summary() == TD.build_summary()


def test_render_is_deterministic():
    assert TD.render_svg(SUMMARY) == SVG
    assert TD.render_html(SUMMARY, SVG) == HTML


def test_committed_artifacts_are_golden_bytes():
    golden_html = (RUN_DIR / "index.html").read_text(encoding="utf-8")
    golden_json = json.loads(
        (RUN_DIR / "turn_degradation_summary.json").read_text(encoding="utf-8"))
    assert golden_html == HTML
    assert golden_json == SUMMARY


# ------------------------------------------------------------------ artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = TD.write_artifacts(tmp_path, SUMMARY, HTML)
    assert paths["json"].name == "turn_degradation_summary.json"
    assert paths["html"].name == "index.html"
    assert json.loads(paths["json"].read_text(encoding="utf-8")) == SUMMARY
    assert paths["html"].read_text(encoding="utf-8") == HTML


def test_write_artifacts_creates_missing_dir(tmp_path):
    nested = tmp_path / "deep" / "nested"
    paths = TD.write_artifacts(nested, SUMMARY, HTML)
    assert paths["html"].exists()


# ------------------------------------------------------------------ CLI


def test_cli_writes_and_returns_zero(tmp_path, capsys):
    rc = TD.main(["--out-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert (tmp_path / "index.html").exists()
    assert (tmp_path / "turn_degradation_summary.json").exists()
    assert "TURN-DEGRADATION:" in out


def test_cli_json_flag_prints_envelope(tmp_path, capsys):
    rc = TD.main(["--out-dir", str(tmp_path), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["schema"] == TD.SCHEMA
    assert payload["source"] == "synthetic"
    assert payload["model_ids"] == list(TD.MODEL_IDS)
    assert payload["steepest_degradation"] == "cliff"


def test_cli_summary_line_reports_steepest_and_flattest(tmp_path, capsys):
    rc = TD.main(["--out-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "steepest cliff 72 pt" in out
    assert "flattest steady 12 pt" in out
    assert "interior-min ['recovering']" in out