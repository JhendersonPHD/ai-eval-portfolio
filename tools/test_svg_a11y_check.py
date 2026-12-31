import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from svg_a11y_check import check_text, main  # noqa: E402

GOOD = """<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 800 400"
     aria-label="Accuracy by variant">
  <rect x="0" y="0" width="800" height="400" fill="none"/>
</svg>"""

BAR_CHART = """<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 800 400"
     aria-label="Accuracy by variant" data-chart-type="bar">
  <g class="bars">
    <rect class="bar" data-label="baseline" data-value="0.80" x="10" y="100" width="40" height="200"/>
    <rect class="bar" aria-label="full" data-value="0.90" x="60" y="50" width="40" height="250"/>
  </g>
</svg>"""


def _checks(text):
    return {check for check, _ in check_text(text)}


def test_good_svg_passes():
    assert check_text(GOOD) == []


def test_title_child_counts_as_name():
    text = GOOD.replace('aria-label="Accuracy by variant"',
                        '<title>Accuracy by variant</title>')
    # title must be a child, not an attribute: rebuild properly
    text = ('<svg xmlns="http://www.w3.org/2000/svg" role="img" '
            'viewBox="0 0 800 400"><title>Accuracy by variant</title>'
            '<rect x="0" y="0" width="10" height="10"/></svg>')
    assert check_text(text) == []


def test_missing_role_viewbox_and_name_flagged():
    text = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
    assert _checks(text) == {"role", "viewBox", "name"}


def test_bad_viewbox_values_flagged():
    for vb in ("0 0 800", "0 0 0 400", "0 0 -1 400", "0 0 nan 400", "a b c d"):
        assert "viewBox" in _checks(GOOD.replace('viewBox="0 0 800 400"',
                                                 f'viewBox="{vb}"')), vb


def test_script_and_malformed_xml_flagged():
    assert "script" in _checks(GOOD.replace("</svg>", "<script>x</script></svg>"))
    assert check_text("<svg><unclosed>")[0][0] == "xml"
    assert "root" in _checks('<div xmlns="http://www.w3.org/2000/svg"/>')


def test_good_bar_chart_passes():
    assert check_text(BAR_CHART) == []


def test_bar_missing_name_and_value_flagged():
    text = BAR_CHART.replace(' data-label="baseline" data-value="0.80"', '')
    checks = _checks(text)
    assert "bar-name" in checks and "bar-value" in checks


def test_duplicate_bar_names_flagged():
    text = BAR_CHART.replace('aria-label="full"', 'data-label="baseline"')
    assert "bar-name" in _checks(text)


def test_plain_rects_are_not_bars():
    # Background panels without bar markers need no data-value.
    assert check_text(GOOD) == []


def test_cli_exit_codes_and_json(tmp_path, capsys):
    good = tmp_path / "good.svg"
    good.write_text(GOOD)
    assert main([str(good)]) == 0
    capsys.readouterr()
    bad = tmp_path / "bad.svg"
    bad.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    assert main([str(bad), "--json"]) == 1
    rows = json.loads(capsys.readouterr().out)
    assert {r["check"] for r in rows} == {"role", "viewBox", "name"}
    assert main([str(tmp_path / "missing.svg")]) == 2
