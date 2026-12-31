#!/usr/bin/env python3
"""Pins for tools/metric_strip_svg.py (schema l3-portfolio/metric-strip/v1).

13 law pins + 15 parametrized fail-closed kinds = 28 items.
"""

import importlib.util
import json
import pathlib

import pytest

_HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "metric_strip_svg", _HERE / "metric_strip_svg.py"
)
ms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ms)

EX_PATH = _HERE / "metric_strip_example.json"


def example_spec():
    return json.loads(EX_PATH.read_text(encoding="utf-8"))


def render(spec, title=None):
    svg, payload = ms.render(spec, title)
    return svg, payload


def _kpi(name="m", value=1.0, unit="", tone="default"):
    return {"name": name, "value": value, "unit": unit, "tone": tone}


def base(**over):
    spec = {
        "schema": ms.SCHEMA,
        "title": "T",
        "metrics": [_kpi("a", 1.0), _kpi("b", 2.0), _kpi("c", 3.0)],
    }
    spec.update(over)
    return spec


# --- laws -------------------------------------------------------------------


def test_order_law():
    spec = base(
        metrics=[_kpi("zebra", 1), _kpi("alpha", 2), _kpi("middle", 3)]
    )
    svg, payload = render(spec)
    assert svg.index("zebra") < svg.index("alpha")
    assert svg.index("alpha") < svg.index("middle")
    assert [m["name"] for m in payload["metrics"]] == ["zebra", "alpha", "middle"]


def test_value_format_law():
    assert ms.fmt(128) == "128"
    assert ms.fmt(128.0) == "128"
    assert ms.fmt(0.861) == "0.861"
    assert ms.fmt(-2.5) == "-2.5"
    spec = base(metrics=[_kpi("a", 128), _kpi("b", 0.861), _kpi("c", -2.5)])
    svg, _ = render(spec)
    assert ">128<" in svg
    assert ">0.861<" in svg
    assert ">-2.5<" in svg


def test_unit_law():
    spec = base(
        metrics=[_kpi("a", 128, "tests"), _kpi("b", 9), _kpi("c", 3)]
    )
    svg, _ = render(spec)
    assert ">128 tests<" in svg  # single space, unit inline
    assert ">9<" in svg  # empty unit: no trailing-space artifact


def test_tone_color_law():
    spec = base(
        metrics=[
            _kpi("a", 1, tone="good"),
            _kpi("b", 2, tone="warn"),
            _kpi("c", 3, tone="bad"),
        ]
    )
    svg, _ = render(spec)
    assert ms.TONES["good"] == "#3fb950"
    assert ms.TONES["warn"] == "#d29922"
    assert ms.TONES["bad"] == "#f85149"
    assert 'fill="#3fb950"' in svg
    assert 'fill="#d29922"' in svg
    assert 'fill="#f85149"' in svg
    # default tone uses the plain value color, never an accent
    assert ms.TONES["default"] == ms.C_VALUE
    spec2 = base(metrics=[_kpi("a", 1), _kpi("b", 2), _kpi("c", 3)])
    svg2, _ = render(spec2)
    for accent in ("#3fb950", "#d29922", "#f85149"):
        assert accent not in svg2


def test_count_bounds_law():
    for n in (3, 5):
        spec = base(metrics=[_kpi("k%d" % i, i) for i in range(n)])
        svg, payload = render(spec)
        assert len(payload["metrics"]) == n
    for n in (2, 6):
        spec = base(metrics=[_kpi("k%d" % i, i) for i in range(n)])
        with pytest.raises(ms.Fail) as ei:
            render(spec)
        assert ei.value.kind == "metric-count"


def test_accessibility_law():
    svg, _ = render(example_spec())
    assert 'role="img"' in svg
    assert 'aria-labelledby="ms-t ms-d"' in svg
    assert '<title id="ms-t">Portfolio at a glance</title>' in svg
    assert '<desc id="ms-d">' in svg
    desc = svg.split('<desc id="ms-d">')[1].split("</desc>")[0]
    for m in example_spec()["metrics"]:
        assert m["name"] in desc
    assert "128" in desc


def test_escape_law():
    spec = base(title="A & B <c>")
    spec["metrics"] = [_kpi("n & m <z>", 1, "u&v"), _kpi("b", 2), _kpi("c", 3)]
    svg, _ = render(spec)
    assert "A &amp; B &lt;c&gt;" in svg
    assert "n &amp; m &lt;z&gt;" in svg
    assert "1 u&amp;v" in svg
    assert "&" not in svg.replace("&amp;", "").replace("&lt;", "").replace("&gt;", "")


def test_geometry_law():
    for n in (3, 4, 5):
        spec = base(metrics=[_kpi("k%d" % i, i) for i in range(n)])
        svg, _ = render(spec)
        exp_w = 2 * ms.PAD + n * ms.TILE_W + (n - 1) * ms.GAP
        exp_h = ms.HEADER_H + ms.TILE_H + ms.PAD
        assert 'width="%d" height="%d"' % (exp_w, exp_h) in svg
        assert 'viewBox="0 0 %d %d"' % (exp_w, exp_h) in svg


def test_subtitle_law():
    spec = base(subtitle="one-liner")
    svg, _ = render(spec)
    exp_h_plain = ms.HEADER_H + ms.TILE_H + ms.PAD
    assert 'height="%d"' % (exp_h_plain + ms.SUBTITLE_H) in svg
    assert ">one-liner</text>" in svg
    plain = base()
    svg2, _ = render(plain)
    assert 'height="%d"' % exp_h_plain in svg2
    assert "<subtitle" not in svg2


def test_determinism_law():
    svg1, p1 = render(example_spec())
    svg2, p2 = render(example_spec())
    assert svg1 == svg2
    assert p1 == p2


def test_payload_law():
    svg, payload = render(example_spec())
    assert payload["schema"] == "l3-portfolio/metric-strip/v1"
    assert payload["title"] == "Portfolio at a glance"
    assert len(payload["metrics"]) == 5
    assert payload["bytes"] == len(svg.encode("utf-8"))
    for m in payload["metrics"]:
        assert set(m) == {"name", "value", "unit", "tone"}


def test_title_override_law(tmp_path):
    spec = example_spec()
    p = tmp_path / "s.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    svg, payload = render(spec, "Override")
    assert payload["title"] == "Override"
    assert ">Override</text>" in svg
    assert "Portfolio at a glance" not in svg.split("</title>")[0].split("<title")[1]


# --- fail-closed kinds -------------------------------------------------------

KIND_CASES = [
    (["not", "a", "dict"], "bad-schema"),
    ({"schema": "wrong/v1", "title": "T", "metrics": base()["metrics"]}, "bad-schema"),
    ({"schema": ms.SCHEMA, "metrics": base()["metrics"]}, "bad-title"),
    ({"schema": ms.SCHEMA, "title": "  ", "metrics": base()["metrics"]}, "bad-title"),
    (
        {"schema": ms.SCHEMA, "title": "T", "subtitle": 7, "metrics": base()["metrics"]},
        "bad-subtitle",
    ),
    ({"schema": ms.SCHEMA, "title": "T", "metrics": {}}, "bad-metrics"),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi("a"), _kpi("b")]},
        "metric-count",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi("k%d" % i) for i in range(6)]},
        "metric-count",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": ["x", _kpi("b"), _kpi("c")]},
        "bad-entry",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi(""), _kpi("b"), _kpi("c")]},
        "bad-name",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi(value="7"), _kpi("b"), _kpi("c")]},
        "bad-value",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi(value=True), _kpi("b"), _kpi("c")]},
        "bad-value",
    ),
    (
        {
            "schema": ms.SCHEMA,
            "title": "T",
            "metrics": [
                {"name": "a", "value": float("nan")},
                _kpi("b"),
                _kpi("c"),
            ],
        },
        "bad-value",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi(unit=5), _kpi("b"), _kpi("c")]},
        "bad-unit",
    ),
    (
        {"schema": ms.SCHEMA, "title": "T", "metrics": [_kpi(tone="ok"), _kpi("b"), _kpi("c")]},
        "bad-tone",
    ),
]


@pytest.mark.parametrize(("spec_obj", "kind"), KIND_CASES)
def test_fail_closed_kinds(spec_obj, kind):
    with pytest.raises(ms.Fail) as ei:
        render(spec_obj)
    assert ei.value.kind == kind


def test_bad_spec_json_and_usage(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    assert ms.main([str(bad)]) == 2
    assert "bad-spec-json" in capsys.readouterr().err
    assert ms.main([]) == 2
    assert "usage" in capsys.readouterr().err