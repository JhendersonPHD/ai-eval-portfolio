#!/usr/bin/env python3
"""Pins for tools/benchmark_delta_badge_svg.py (schema l3-portfolio/benchmark-delta-badge/v1).

18 law pins + 12 parametrized fail-closed kinds = 30 items.
"""

import importlib.util
import json
import pathlib

import pytest

_HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "benchmark_delta_badge_svg", _HERE / "benchmark_delta_badge_svg.py"
)
bdb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bdb)

EX_PATH = _HERE / "benchmark_delta_badge_example.json"


def example_spec():
    return json.loads(EX_PATH.read_text(encoding="utf-8"))


def render(spec, title=None):
    svg, payload = bdb.render(spec, title)
    return svg, payload


BASE = {
    "schema": bdb.SCHEMA,
    "title": "T",
    "metrics": [{"name": "m", "before": 2.0, "after": 3.0, "higher_is_better": True}],
}


def base(**over):
    spec = json.loads(json.dumps(BASE))
    spec.update(over)
    return spec


# --- laws -------------------------------------------------------------------


def test_order_law():
    spec = base(
        metrics=[
            {"name": "zebra", "before": 1, "after": 2},
            {"name": "alpha", "before": 1, "after": 2},
        ]
    )
    svg, payload = render(spec)
    assert svg.index("zebra") < svg.index("alpha")
    assert [m["name"] for m in payload["metrics"]] == ["zebra", "alpha"]


def test_delta_math():
    svg, payload = render(example_spec())
    assert payload["metrics"][0]["delta_pct"] == pytest.approx(-22.580645161290328)
    assert "-22.6%" in svg


def test_higher_is_better_improvement():
    svg, payload = render(example_spec())
    assert payload["metrics"][1]["direction"] == "improvement"
    assert 'fill="#3fb950"' in svg
    assert '<use href="#bd-up"' in svg


def test_lower_is_better_improvement_arrow_follows_delta():
    svg, payload = render(example_spec())
    assert payload["metrics"][0]["direction"] == "improvement"
    # arrow shows CHANGE (delta<0 -> down); color shows GOODNESS (improvement).
    assert '<use href="#bd-down"' in svg
    assert 'fill="#3fb950"' in svg


def test_regression_law():
    svg, payload = render(example_spec())
    assert payload["metrics"][3]["direction"] == "regression"
    assert 'fill="#f85149"' in svg


def test_tie_law():
    svg, payload = render(example_spec())
    assert payload["metrics"][2]["direction"] == "tie"
    assert "+0.0%" in svg
    assert 'fill="#8b949e"' in svg
    assert '<use href="#bd-dash"' in svg


def test_color_law():
    svg, _ = render(example_spec())
    for c in ("#3fb950", "#f85149", "#8b949e"):
        assert c in svg
    # badge glyph+text are dark on every badge color
    assert 'fill="#0d1117"' in svg


def test_arrow_glyph_law():
    svg, _ = render(example_spec())
    assert '<path id="bd-up" d="M6 1 L11 9 L1 9 Z"/>' in svg
    assert '<path id="bd-down" d="M6 11 L1 3 L11 3 Z"/>' in svg
    assert '<path id="bd-dash" d="M1 5 L11 5 L11 7 L1 7 Z"/>' in svg


def test_sign_format_law():
    svg, _ = render(example_spec())
    assert "+6.0%" in svg
    assert "-22.6%" in svg
    assert "+16.7%" in svg


def test_number_format_g_law():
    svg, _ = render(example_spec())
    assert "3.1s → 2.4s" in svg
    assert "0.0042USD → 0.0042USD" in svg
    assert "0.18s → 0.21s" in svg


def test_a11y_law():
    svg, _ = render(example_spec())
    assert 'role="img"' in svg
    assert 'aria-labelledby="bd-t bd-d"' in svg
    assert '<title id="bd-t">' in svg
    assert '<desc id="bd-d">' in svg
    assert (
        "Benchmark delta badges — LCP p75: 3.1s → 2.4s (-22.6%, improvement); "
        "judge accuracy: 0.812 → 0.861 (+6.0%, improvement); "
        "cost / 1k calls: 0.0042USD → 0.0042USD (+0.0%, tie); "
        "INP p75: 0.18s → 0.21s (+16.7%, regression)." in svg
    )


def test_geometry_law():
    svg, _ = render(example_spec())
    # H = 64 + 4*44 + 16 = 256; badge x = 640-16-96 = 528; row0 badge_y = 64+8 = 72
    assert 'height="256"' in svg
    assert '<rect x="528" y="72" width="96" height="28" rx="8"' in svg
    assert 'transform="translate(540,80)"' in svg


def test_dark_theme_law():
    svg, _ = render(example_spec())
    assert '<rect width="640" height="256" fill="#0d1117"/>' in svg
    assert 'font-size="14" fill="#e6edf3">LCP p75</text>' in svg
    assert 'font-size="13" fill="#8b949e">3.1s' in svg


def test_determinism_law():
    spec = example_spec()
    a, _ = render(spec)
    b, _ = render(spec)
    assert a == b


def test_json_payload_law():
    svg, payload = render(example_spec())
    assert payload["schema"] == bdb.SCHEMA
    assert payload["title"] == example_spec()["title"]
    assert payload["bytes"] == len(svg.encode("utf-8"))
    m0 = payload["metrics"][0]
    assert m0["name"] == "LCP p75"
    assert m0["delta_abs"] == pytest.approx(-0.7)
    assert m0["direction"] == "improvement"
    assert set(m0) == {
        "name",
        "before",
        "after",
        "unit",
        "higher_is_better",
        "delta_abs",
        "delta_pct",
        "direction",
    }


def test_title_and_override_law(capsys):
    svg, payload = render(example_spec(), "OVR")
    assert "<title id=\"bd-t\">OVR</title>" in svg
    assert 'fill="#e6edf3">OVR</text>' in svg
    assert payload["title"] == "OVR"
    rc = bdb.main([str(EX_PATH), "--title", "OVR2"])
    out = capsys.readouterr().out
    assert rc == 0 and "<title id=\"bd-t\">OVR2</title>" in out


def test_default_direction_and_unit_law():
    spec = base(metrics=[{"name": "x", "before": 1, "after": 2}])
    svg, payload = render(spec)
    assert payload["metrics"][0]["higher_is_better"] is True
    assert payload["metrics"][0]["direction"] == "improvement"
    assert payload["metrics"][0]["unit"] == ""
    assert ">1 → 2</text>" in svg


def test_xml_escape_law():
    spec = base(metrics=[{"name": "a & b", "before": 1, "after": 2}])
    svg, _ = render(spec)
    assert "a &amp; b" in svg


def test_rc0_stdout_law(capsys):
    rc = bdb.main([str(EX_PATH)])
    out = capsys.readouterr().out
    assert rc == 0
    assert out.startswith("<svg")


# --- fail-closed kinds -------------------------------------------------------

KIND_CASES = [
    ({"schema": "wrong", "title": "T", "metrics": []}, "bad-schema"),
    ({"schema": bdb.SCHEMA, "title": "", "metrics": []}, "bad-title"),
    ({"schema": bdb.SCHEMA, "title": "T", "metrics": []}, "bad-metrics"),
    ({"schema": bdb.SCHEMA, "title": "T", "metrics": [5]}, "bad-entry"),
    (
        {
            "schema": bdb.SCHEMA,
            "title": "T",
            "metrics": [{"name": "", "before": 1, "after": 2}],
        },
        "bad-name",
    ),
    (
        {
            "schema": bdb.SCHEMA,
            "title": "T",
            "metrics": [{"name": "m", "before": True, "after": 2}],
        },
        "bad-number",
    ),
    (
        {
            "schema": bdb.SCHEMA,
            "title": "T",
            "metrics": [{"name": "m", "before": 1, "after": 2, "higher_is_better": "yes"}],
        },
        "bad-direction",
    ),
    (
        {
            "schema": bdb.SCHEMA,
            "title": "T",
            "metrics": [{"name": "m", "before": 1, "after": 2, "unit": 3}],
        },
        "bad-unit",
    ),
    (
        {"schema": bdb.SCHEMA, "title": "T", "metrics": [{"name": "m", "before": 0, "after": 2}]},
        "zero-baseline",
    ),
    (
        {"schema": bdb.SCHEMA, "title": "T", "metrics": [{"name": "m", "before": -1, "after": 2}]},
        "negative-baseline",
    ),
]


@pytest.mark.parametrize(("spec_obj", "kind"), KIND_CASES)
def test_fail_closed_kinds(spec_obj, kind, capsys):
    with pytest.raises(bdb.Fail) as ei:
        render(spec_obj)
    assert ei.value.kind == kind


def test_bad_spec_json_and_usage(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    assert bdb.main([str(bad)]) == 2
    assert "bad-spec-json" in capsys.readouterr().err
    assert bdb.main([]) == 2
    assert "usage" in capsys.readouterr().err