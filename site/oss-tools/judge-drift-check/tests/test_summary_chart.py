"""Wave 444: zero-CDN inter-rater agreement summary chart exporter."""

from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from judge_drift_check import (  # noqa: E402
    evaluate,
    load_fixture_parsed,
    load_tutor_fixture_parsed,
    render_summary_html,
)
from judge_drift_check.cli import run  # noqa: E402


def _tutor_report():
    items, judgments = load_tutor_fixture_parsed()
    return evaluate(items, judgments, bootstraps=200)


def test_summary_chart_is_zero_cdn_and_static():
    doc = render_summary_html(_tutor_report())
    assert doc.startswith("<!doctype html>")
    assert "<svg" in doc
    # zero CDN, zero scripts: no remote refs, no <link>, no <script> at all
    assert "<script" not in doc
    assert "<link" not in doc
    assert "https://" not in doc
    assert "http://" not in doc


def test_summary_chart_pins_pairs_and_ci():
    doc = render_summary_html(_tutor_report())
    for name in ("judge-lincoln", "judge-lucas", "parent-dana"):
        assert name in doc
    # the tutor-panel alpha CI pins, formatted to 3 decimals
    assert "-0.250" in doc
    assert "1.000" in doc
    assert "BLOCK" in doc  # tutor panel decision banner


def test_summary_chart_is_deterministic():
    report = _tutor_report()
    assert render_summary_html(report) == render_summary_html(report)


def test_summary_chart_without_ci_says_so():
    items, judgments = load_tutor_fixture_parsed()
    doc = render_summary_html(evaluate(items, judgments))
    assert "no ci" in doc.lower()
    assert "<svg" in doc  # point estimates still charted


def test_summary_chart_single_rater_panel():
    items, judgments = load_tutor_fixture_parsed()
    single = [j for j in judgments if j.rater == "judge-lincoln"]
    doc = render_summary_html(evaluate(items, single))
    assert "fewer than two raters" in doc.lower()


def test_cli_summary_out_writes_file(tmp_path):
    out = tmp_path / "summary.html"
    code = run(["--fixture", "--summary-out", str(out)])
    assert code == 2  # bundled demo fixture is BLOCK
    text = out.read_text(encoding="utf-8")
    assert "<svg" in text
    items, judgments = load_fixture_parsed()
    assert text == render_summary_html(evaluate(items, judgments))
