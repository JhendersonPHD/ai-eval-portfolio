"""End-to-end tests: session laws, scoring laws, report laws, CLI laws."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cua_ruler_bench import (  # noqa: E402
    STRATEGIES,
    SessionError,
    __version__,
    evaluate,
    load_fixture,
    render_html,
    render_json,
)
from cua_ruler_bench.cli import run  # noqa: E402

SOM_ORDER = ["t-som-01", "t-som-02", "t-som-03", "t-som-04", "t-som-05", "t-som-06"]
RUL_ORDER = ["t-rul-01", "t-rul-02", "t-rul-03", "t-rul-04", "t-rul-05", "t-rul-06"]


def fixture_report(**kwargs):
    return evaluate(load_fixture(), **kwargs)


def results(report):
    return {t.trial_id: t for t in report.trials}


# -- fixture + headline numbers ------------------------------------------


def test_fixture_loads_and_evaluates():
    raw = load_fixture()
    assert raw["suite"] == "checkout-page-demo"
    report = fixture_report()
    assert report.total_trials == 12
    assert report.total_hits == 8
    assert report.hit_rate == "66.67"  # 8/12 HALF_UP
    assert report.decision == "block"  # 66.67 < warn 70
    assert report.stats["som"].trials == 6
    assert report.stats["som"].hits == 4
    assert report.stats["ruler"].trials == 6
    assert report.stats["ruler"].hits == 4


def test_trial_order_is_deterministic():
    report = fixture_report()
    assert [t.trial_id for t in report.trials] == SOM_ORDER + RUL_ORDER
    assert [el.id for el in report.elements] == sorted(el.id for el in report.elements)


def test_permutation_invariance():
    raw = load_fixture()
    flipped = dict(raw, elements=list(reversed(raw["elements"])), trials=list(reversed(raw["trials"])))
    assert render_html(evaluate(flipped)) == render_html(fixture_report())


# -- Set-of-Marks laws ----------------------------------------------------


def test_som_label_hit_has_zero_margin():
    r = results(fixture_report())
    for tid in ("t-som-01", "t-som-02", "t-som-03", "t-som-04"):
        assert r[tid].hit is True
        assert r[tid].margin == 0.0
        assert r[tid].orphan is False


def test_som_wrong_mark_margin_is_distance_from_selected_center():
    # selected C center (1000, 644); target D bbox [880, 560, 120, 28] -> dy = 644 - 588 = 56
    r = results(fixture_report())["t-som-05"]
    assert r.hit is False
    assert r.margin == pytest.approx(56.0)
    assert r.point == pytest.approx((1000.0, 644.0))


def test_som_marks_are_case_sensitive_orphan():
    r = results(fixture_report())["t-som-06"]  # predicted "b", overlay has "B"
    assert r.hit is False
    assert r.orphan is True
    assert r.margin is None
    assert r.point is None


def test_som_stats_exclude_orphan_margins():
    som = fixture_report().stats["som"]
    assert som.mean_miss_margin == "56.00"
    assert som.median_miss_margin == "56.00"
    assert som.worst_miss_margin == "56.00"


# -- coordinate-ruler laws --------------------------------------------------


def test_ruler_inside_clicks_have_zero_margin():
    r = results(fixture_report())
    for tid in ("t-rul-01", "t-rul-02", "t-rul-03"):
        assert r[tid].hit is True
        assert r[tid].margin == 0.0


def test_ruler_near_miss_is_a_hit_within_tolerance():
    # click (222, 128) vs bbox x-range ending at 216 -> margin exactly 6.0 <= 10
    assert results(fixture_report())["t-rul-04"].hit is True


def test_tolerance_boundary_is_inclusive():
    assert results(fixture_report(tolerance=6))["t-rul-04"].hit is True
    assert results(fixture_report(tolerance=5))["t-rul-04"].hit is False


def test_ruler_far_miss_and_offscreen_point():
    r = results(fixture_report())["t-rul-05"]
    assert r.hit is False
    assert r.margin == pytest.approx((400.0**2 + 260.0**2) ** 0.5)
    ruler = fixture_report().stats["ruler"]
    assert ruler.mean_miss_margin == "470.94"
    assert ruler.median_miss_margin == "470.94"
    assert ruler.worst_miss_margin == "477.07"


# -- decision ladder ---------------------------------------------------------


def test_decision_ladder_follows_thresholds():
    assert fixture_report(pass_threshold=60.0, warn_threshold=50.0).decision == "pass"
    assert fixture_report(pass_threshold=67.0, warn_threshold=50.0).decision == "warn"
    assert fixture_report().decision == "block"


def test_threshold_and_tolerance_laws():
    with pytest.raises(SessionError):
        fixture_report(pass_threshold=50.0, warn_threshold=60.0)
    with pytest.raises(SessionError):
        fixture_report(pass_threshold=101.0)
    with pytest.raises(SessionError):
        fixture_report(warn_threshold=-1.0)
    with pytest.raises(SessionError):
        fixture_report(tolerance=-1)
    with pytest.raises(SessionError):
        fixture_report(tolerance=True)


def test_zero_state():
    raw = load_fixture()
    raw["trials"] = []
    report = evaluate(raw)
    assert report.total_trials == 0
    assert report.hit_rate == "0.00"
    assert report.decision == "block"
    assert all(st.trials == 0 for st in report.stats.values())
    html = render_html(report)
    assert "_(no trials)_" in html


# -- validation battery -------------------------------------------------------


MUTATIONS = {
    "no-suite": lambda raw: raw.pop("suite"),
    "blank-suite": lambda raw: raw.update(suite="  "),
    "no-viewport": lambda raw: raw.pop("viewport"),
    "viewport-zero-width": lambda raw: raw["viewport"].update(width=0),
    "viewport-bool": lambda raw: raw["viewport"].update(width=True),
    "no-elements": lambda raw: raw.pop("elements"),
    "empty-elements": lambda raw: raw.update(elements=[]),
    "dup-element-id": lambda raw: raw["elements"].append(dict(raw["elements"][0])),
    "dup-mark": lambda raw: raw["elements"].append(
        dict(raw["elements"][0], id="el-dup", bbox=[0, 0, 10, 10])
    ),
    "bbox-three": lambda raw: raw["elements"][0].update(bbox=[1, 2, 3]),
    "bbox-float": lambda raw: raw["elements"][0].update(bbox=[1.5, 2, 3, 4]),
    "bbox-bool": lambda raw: raw["elements"][0].update(bbox=[True, 2, 3, 4]),
    "bbox-negative": lambda raw: raw["elements"][0].update(bbox=[-1, 2, 3, 4]),
    "bbox-zero-width": lambda raw: raw["elements"][0].update(bbox=[1, 2, 0, 4]),
    "label-not-string": lambda raw: raw["elements"][0].update(label=5),
    "trials-not-list": lambda raw: raw.update(trials={}),
    "dup-trial-id": lambda raw: raw["trials"].append(dict(raw["trials"][0])),
    "blank-trial-id": lambda raw: raw["trials"][0].update(trial_id=" "),
    "bad-strategy": lambda raw: raw["trials"][0].update(strategy="pixel"),
    "som-prediction-list": lambda raw: next(
        t for t in raw["trials"] if t["strategy"] == "som"
    ).update(prediction=["A"]),
    "ruler-prediction-string": lambda raw: next(
        t for t in raw["trials"] if t["strategy"] == "ruler"
    ).update(prediction="A"),
    "ruler-prediction-short": lambda raw: next(
        t for t in raw["trials"] if t["strategy"] == "ruler"
    ).update(prediction=[1]),
    "ruler-prediction-bool": lambda raw: next(
        t for t in raw["trials"] if t["strategy"] == "ruler"
    ).update(prediction=[True, 2]),
    "unknown-target": lambda raw: raw["trials"][0].update(target="el-ghost"),
    "missing-prediction": lambda raw: raw["trials"][0].pop("prediction"),
}

@pytest.mark.parametrize("name", sorted(MUTATIONS) + ["not-a-dict"])
def test_validation_battery(name):
    if name == "not-a-dict":
        with pytest.raises(SessionError):
            evaluate("scalar")
        return
    raw = load_fixture()
    MUTATIONS[name](raw)
    with pytest.raises(SessionError):
        evaluate(raw)


def test_valid_document_ignores_extras():
    raw = load_fixture()  # carries `agent` + per-trial `screenshot` extras
    report = evaluate(raw)
    assert report.total_trials == 12


# -- report laws ---------------------------------------------------------------


def test_report_is_zero_cdn():
    html = render_html(fixture_report())
    assert "<link" not in html
    assert 'src="http' not in html
    assert 'href="http' not in html
    assert "<style>" in html
    assert "<svg" in html
    assert "data-filter" in html


def test_report_is_deterministic_and_escapes():
    html = render_html(fixture_report())
    assert html == render_html(fixture_report())
    assert "Price &amp; shipping" in html
    assert "Skip link &lt;main&gt;" in html


def test_report_contains_marks_dots_and_vectors():
    html = render_html(fixture_report())
    for mark in "ABCDEF":
        assert f">{mark}<" in html
    assert html.count("<circle") == 12  # one dot per trial
    assert html.count("miss-vector") == 4  # one vector per positioned miss
    assert "orphan" in html  # the unknown-mark dot is flagged
    assert "Set-of-Marks target overlay" in html
    assert "Click-miss heatmap" in html


def test_json_summary_is_stable_and_complete():
    payload = json.loads(render_json(fixture_report()))
    assert payload["decision"] == "block"
    assert payload["strategies"]["som"]["hit_rate"] == "66.67"
    assert payload["strategies"]["som"]["mean_miss_margin"] == "56.00"
    assert payload["totals"] == {"trials": 12, "hits": 8, "hit_rate": "66.67"}
    assert [t["trial_id"] for t in payload["trials"]] == SOM_ORDER + RUL_ORDER
    assert render_json(fixture_report()) == render_json(fixture_report())


# -- CLI laws --------------------------------------------------------------------


def test_cli_fixture_exit_code_is_decision():
    assert run(["--fixture"]) == 2  # block at default thresholds


def test_cli_thresholds_flip_the_exit_code(capsys):
    assert run(["--fixture", "--pass-threshold", "60", "--warn-threshold", "50"]) == 0
    assert "PASS" in capsys.readouterr().out


def test_cli_writes_out_files(tmp_path):
    html_path = tmp_path / "report.html"
    json_path = tmp_path / "summary.json"
    code = run(["--fixture", "--out", str(html_path), "--json-out", str(json_path)])
    assert code == 2
    assert "<svg" in html_path.read_text(encoding="utf-8")
    assert json.loads(json_path.read_text(encoding="utf-8"))["decision"] == "block"


def test_cli_usage_errors_and_version(capsys):
    assert run([]) == 64
    assert run(["missing-file.json"]) == 64
    assert run(["--fixture", "extra.json"]) == 64
    bad = capsys.readouterr()
    assert "cua-ruler-bench:" in bad.err
    assert run(["--version"]) == 0
    assert capsys.readouterr().out.strip() == __version__


def test_cli_stdin_session(capsys):
    import io

    raw = json.dumps(load_fixture())
    original = sys.stdin
    sys.stdin = io.StringIO(raw)
    try:
        assert run(["-"]) == 2
    finally:
        sys.stdin = original
    assert "checkout-page-demo" in capsys.readouterr().out


def test_package_surface():
    assert __version__ == "0.1.0"
    assert STRATEGIES == ("som", "ruler")
    report = fixture_report()
    assert isinstance(report.trials[0].status, str)
