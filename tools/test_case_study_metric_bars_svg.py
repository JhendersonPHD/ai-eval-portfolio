"""Targeted tests for tools/case_study_metric_bars_svg.py (schema l3-portfolio/case-study-metric-bars/v1).

Law pins (schema/title/subtitle/count/order/row/numeric/unit/lib/delta/scale/
escape/palette/no-CDN/no-JS/a11y/print/document/determinism/payload/CLI rc/
example-render/dogfood-drift) + 15 parametrized fail-closed kinds.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import case_study_metric_bars_svg as cli  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def metric(label: str = "M0", before: float = 10.0, after: float = 5.0,
           unit: str = "", **kw) -> dict:
    m = {"label": label, "before": before, "after": after, "unit": unit}
    m.update(kw)
    return m


def spec(n: int = 3, **kw) -> dict:
    s = {
        "schema": cli.SCHEMA,
        "title": "Metric bars",
        "metrics": [metric("M%d" % i, 10.0 - i, 5.0 + i) for i in range(n)],
    }
    s.update(kw)
    return s


def html_of(n: int = 3) -> str:
    return cli.render(spec(n))[0]


# --- law pins -----------------------------------------------------------------


def test_schema_law():
    s = spec(1)
    s["schema"] = "l3-portfolio/other/v1"
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-schema"
    with pytest.raises(cli.Fail):
        cli.render(["not", "a", "dict"])


def test_title_and_override_law():
    s = spec(1)
    del s["title"]
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-title"
    out, payload = cli.render(spec(1), title_override="  Custom Title  ")
    assert "<h1>Custom Title</h1>" in out
    assert payload["title"] == "Custom Title"


def test_subtitle_optional_law():
    out = html_of(1)
    assert '<p class="cmb-sub">' not in out
    s = spec(1, subtitle="  spaced.com  ")
    out2 = cli.render(s)[0]
    assert '<p class="cmb-sub">spaced.com</p>' in out2


def test_metric_count_law():
    for n, ok in ((0, False), (1, True), (8, True), (9, False)):
        s = spec(n)
        if ok:
            assert cli.render(s)[0].count("<g>") == n
        else:
            with pytest.raises(cli.Fail) as ei:
                cli.render(s)
            assert ei.value.kind == "metric-count"


def test_metric_order_law():
    s = spec(3)
    s["metrics"] = [metric("M2"), metric("M0"), metric("M1")]
    out = cli.render(s)[0]
    p2, p0, p1 = (out.index(">%s</text>" % lab) for lab in ("M2", "M0", "M1"))
    assert p2 < p0 < p1  # input order, never sorted


def test_metric_row_law():
    s = spec(1)
    s["metrics"] = ["nope"]
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-metric-entry"
    s = spec(1)
    s["metrics"][0]["label"] = "   "
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-metric-label"


def test_before_after_numeric_law():
    for key, t, f, neg in (
        ("before", "bad-before-type", "bad-before-finite", "bad-before-negative"),
        ("after", "bad-after-type", "bad-after-finite", "bad-after-negative"),
    ):
        for bad, kind in ((True, t), ("5", t), (float("inf"), f),
                          (float("nan"), f), (-1.0, neg)):
            s = spec(1)
            s["metrics"][0][key] = bad
            with pytest.raises(cli.Fail) as ei:
                cli.render(s)
            assert ei.value.kind == kind


def test_unit_optional_law():
    s = spec(1)
    del s["metrics"][0]["unit"]
    out = cli.render(s)[0]
    assert ">10</text>" in out
    s = spec(1, metrics=[metric(unit="  ms  ")])
    assert "10 ms" in cli.render(s)[0]


def test_lower_is_better_law():
    s = spec(1)
    s["metrics"][0]["lower_is_better"] = "yes"
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-lower-is-better"
    # default false: 10 -> 5 is a regression
    out, _ = cli.render(spec(1))
    assert "WORSE -50.0%" in out
    # explicit true: 10 -> 5 is an improvement
    s = spec(1)
    s["metrics"][0]["lower_is_better"] = True
    out2, _ = cli.render(s)
    assert "BETTER -50.0%" in out2


def test_delta_verdict_law():
    # equal -> FLAT (boundary law)
    s = spec(1, metrics=[metric(before=7.0, after=7.0)])
    out, payload = cli.render(s)
    assert "FLAT" in out
    assert payload["flat"] == 1 and payload["better"] == 0
    # before == 0 -> verdict WITHOUT a percentage (no divide-by-zero)
    s = spec(1, metrics=[metric(before=0.0, after=2.0)])
    out2, _ = cli.render(s)
    assert "BETTER" in out2
    assert "BETTER +" not in out2 and "BETTER %" not in out2
    # pct formatting: +%.1f%%
    s = spec(1, metrics=[metric(before=10.0, after=5.0, lower_is_better=True)])
    assert "BETTER -50.0%" in cli.render(s)[0]


def test_scale_law():
    # per-row normalization: after == max -> full width, before == half -> 180
    s = spec(1, metrics=[metric(before=10.0, after=20.0)])
    out = cli.render(s)[0]
    assert 'width="180"' in out and 'width="360"' in out
    assert 'width="400"' not in out  # nothing exceeds MAX_W
    # both zero -> zero-width bars
    s = spec(1, metrics=[metric(before=0.0, after=0.0)])
    out2 = cli.render(s)[0]
    assert 'width="0"' in out2


def test_escape_law():
    s = spec(1, metrics=[metric(label="a <b> & c")])
    out = cli.render(s)[0]
    assert "a &lt;b&gt; &amp; c" in out
    assert "<b>" not in out


def test_palette_law():
    out = html_of(1)
    for hex_ in ("#070b13", "#101828", "#e6edf7", "#a882ff",
                 "#38bdf8", "#fb7185", "#64748b"):
        assert hex_ in out


def test_no_cdn_law():
    out = html_of(1)
    assert 'src="http' not in out
    assert 'href="http' not in out
    assert "@import" not in out
    assert "url(http" not in out


def test_no_js_law():
    assert "<script" not in html_of(1)


def test_svg_a11y_law():
    out = html_of(2)
    assert 'role="img"' in out
    assert 'aria-labelledby="cmb-t cmb-d"' in out
    assert '<title id="cmb-t">' in out
    assert '<desc id="cmb-d">' in out
    assert out.count("<g>") == 2 and out.count("<title>") == 3  # 2 rows + desc title
    assert "M0: 10 before to 5 after" in out  # desc enumerates rows


def test_print_css_law():
    out = html_of(1)
    assert "@media print" in out
    assert "print-color-adjust:exact" in out


def test_document_law():
    out = html_of(1)
    assert out.startswith("<!doctype html>\n<html lang=\"en\">")
    assert '<meta charset="utf-8">' in out
    assert 'name="viewport"' in out
    assert out.rstrip().endswith("</html>")


def test_determinism_law():
    assert html_of() == html_of()


def test_payload_law():
    _, payload = cli.render(spec(3))
    assert payload["schema"] == cli.SCHEMA
    assert payload["metrics"] == 3
    assert payload["better"] + payload["worse"] + payload["flat"] == 3
    assert payload["bytes"] > 500
    assert json.dumps(payload)


def test_cli_rc_law(tmp_path):
    p = tmp_path / "bars.json"
    p.write_text(json.dumps(spec(2)))
    r0 = subprocess.run(
        [sys.executable, str(REPO / "tools" / "case_study_metric_bars_svg.py"),
         str(p)], capture_output=True, text=True)
    assert r0.returncode == 0 and "<svg" in r0.stdout
    rj = subprocess.run(
        [sys.executable, str(REPO / "tools" / "case_study_metric_bars_svg.py"),
         str(p), "--json"], capture_output=True, text=True)
    assert rj.returncode == 0
    pl = json.loads(rj.stdout)
    assert pl["schema"] == cli.SCHEMA and pl["metrics"] == 2
    bad = tmp_path / "bad.json"
    bad.write_text("not json {")
    r2 = subprocess.run(
        [sys.executable, str(REPO / "tools" / "case_study_metric_bars_svg.py"),
         str(bad)], capture_output=True, text=True)
    assert r2.returncode == 2 and "bad-spec-json" in r2.stderr
    r3 = subprocess.run(
        [sys.executable, str(REPO / "tools" / "case_study_metric_bars_svg.py")],
        capture_output=True, text=True)
    assert r3.returncode == 2 and "usage" in r3.stderr
    mc = tmp_path / "mc.json"
    mc.write_text(json.dumps(spec(0)))
    r4 = subprocess.run(
        [sys.executable, str(REPO / "tools" / "case_study_metric_bars_svg.py"),
         str(mc)], capture_output=True, text=True)
    assert r4.returncode == 2 and "metric-count" in r4.stderr


def test_example_render_law():
    ex = REPO / "tools" / "case_study_metric_bars_example.json"
    out, payload = cli.render(json.loads(ex.read_text()))
    assert payload["metrics"] == 6
    assert payload["better"] == 4 and payload["worse"] == 1 and payload["flat"] == 1
    assert "<script" not in out
    assert "WORSE +58.3%" in out  # cold-start p95 1.2 -> 1.9, lower_is_better


def test_example_dogfood_law():
    dog = REPO / "runs" / "case-study-metric-bars" / "bars.html"
    if not dog.exists():
        pytest.skip("dogfood render not produced yet")
    ex = REPO / "tools" / "case_study_metric_bars_example.json"
    out, _ = cli.render(json.loads(ex.read_text()))
    assert dog.read_text() == out  # byte-identical drift pin


# --- parametrized fail-closed kinds (15) --------------------------------------


def _mut(kind: str, mutate) -> dict:
    s = spec(1)
    mutate(s)
    return s


def _pop_title(s):
    del s["title"]


def _set_metrics(v):
    def f(s):
        s["metrics"] = v
    return f


def _first_field(field, value):
    def f(s):
        s["metrics"][0][field] = value
    return f


KIND_CASES = [
    ("bad-schema", lambda s: s.update(schema="l3-portfolio/other/v1")),
    ("bad-title", _pop_title),
    ("bad-subtitle", lambda s: s.update(subtitle=5)),
    ("metrics-not-list", _set_metrics("x")),
    ("metric-count", _set_metrics([])),
    ("bad-metric-entry", _set_metrics(["nope"])),
    ("bad-metric-label", _first_field("label", "   ")),
    ("bad-before-type", _first_field("before", True)),
    ("bad-before-finite", _first_field("before", float("inf"))),
    ("bad-before-negative", _first_field("before", -1.0)),
    ("bad-after-type", _first_field("after", "5")),
    ("bad-after-finite", _first_field("after", float("nan"))),
    ("bad-after-negative", _first_field("after", -0.5)),
    ("bad-unit", _first_field("unit", 7)),
    ("bad-lower-is-better", _first_field("lower_is_better", "yes")),
]


@pytest.mark.parametrize("kind,mutate", KIND_CASES, ids=[k for k, _ in KIND_CASES])
def test_fail_closed_kinds(kind, mutate):
    with pytest.raises(cli.Fail) as ei:
        cli.render(_mut(kind, mutate))
    assert ei.value.kind == kind
