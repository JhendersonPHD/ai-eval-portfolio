#!/usr/bin/env python3
"""Tests for tools/svg_spark_chart.py (W479)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import svg_spark_chart as sc  # noqa: E402

TOOLS = HERE
RUN = [sys.executable, str(TOOLS / "svg_spark_chart.py")]
NS = "{http://www.w3.org/2000/svg}"
VALS = [0.62, 0.58, 0.71, 0.66, 0.8, 0.74]


def build(spec, **kw):
    return sc.build_svg(spec, **kw)


def cli(*args, stdin=None):
    proc = subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


class TestA11yLaw(unittest.TestCase):
    def test_root_role_and_labelledby(self):
        svg, v = build(VALS)
        self.assertEqual(v, [])
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, f"{NS}svg")
        self.assertEqual(root.get("role"), "img")
        t_id, d_id = "spark-t", "spark-d"
        self.assertEqual(root.get("aria-labelledby"), f"{t_id} {d_id}")
        self.assertEqual(root.get("viewBox"), "0 0 240 48")
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg)

    def test_title_and_desc_present_nonempty(self):
        svg, _ = build({"name": "pass@1", "values": VALS})
        root = ET.fromstring(svg)
        t = root.find(f"{NS}title")
        d = root.find(f"{NS}desc")
        self.assertIsNotNone(t)
        self.assertIsNotNone(d)
        self.assertEqual(t.get("id"), "spark-t")
        self.assertEqual(d.get("id"), "spark-d")
        self.assertEqual(t.text, "pass@1")
        self.assertTrue(d.text.strip())

    def test_desc_is_complete_text_alternative(self):
        svg, _ = build({"name": "latency", "unit": "ms",
                        "values": [120, 90, 90],
                        "labels": ["run1", "run2", "run3"]},
                       target=100, lower_is_better=True)
        d = ET.fromstring(svg).find(f"{NS}desc").text
        for needle in ("3 values", "unit ms", "maximum 120ms at run1",
                       "minimum 90ms at run2", "first 120ms", "last 90ms",
                       "trend down", "target 100ms", "2 of 3 bars at or below",
                       "green bars meet the target"):
            self.assertIn(needle, d)

    def test_never_colour_alone(self):
        # with a target, meeting/misser state is stated in words in desc,
        # not only via fill colour.
        svg, _ = build({"values": [1, 2, 3]}, target=2)
        d = ET.fromstring(svg).find(f"{NS}desc").text
        self.assertIn("green bars meet the target, blue bars do not", d)

    def test_ids_follow_prefix(self):
        svg, _ = build([1, 2], ident="wk7", title="x")
        self.assertIn('aria-labelledby="wk7-t wk7-d"', svg)
        self.assertIn('<title id="wk7-t">', svg)
        self.assertIn('<desc id="wk7-d">', svg)

    def test_xss_escaped(self):
        evil = '<script>alert("x&y")</script>'
        svg, _ = build({"name": evil, "values": [1, 2]})
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)
        ET.fromstring(svg)  # still well-formed


class TestGeometryLaw(unittest.TestCase):
    def test_zero_baseline_all_positive(self):
        svg, _ = build([1, 2, 4])
        bars = ET.fromstring(svg).findall(f"{NS}rect")
        # all bars share the y(0) bottom (tolerant: _px rounds to 3 sig figs)
        bottoms = [float(r.get("y")) + float(r.get("height")) for r in bars]
        self.assertLess(max(bottoms) - min(bottoms), 0.75)

    def test_negative_values_grow_down(self):
        svg, _ = build([-2, 3])
        rects = ET.fromstring(svg).findall(f"{NS}rect")
        self.assertEqual(len(rects), 2)
        neg, pos = rects[0], rects[1]
        # negative bar hangs BELOW the zero line: its top == y0 > pos top
        self.assertGreater(float(neg.get("y")), float(pos.get("y")))
        self.assertIn(f'stroke="{sc.GRID}"', svg)  # zero line drawn
        self.assertNotIn('stroke-dasharray', svg)  # no target -> no dashed line

    def test_flat_zero_series_scales_to_full(self):
        svg, _ = build([0, 0, 0])
        rects = ET.fromstring(svg).findall(f"{NS}rect")
        self.assertEqual(len(rects), 3)
        for r in rects:
            self.assertGreaterEqual(float(r.get("height")), sc.MIN_BAR_H)
        d = ET.fromstring(svg).find(f"{NS}desc").text
        self.assertIn("constant 0", d)

    def test_bins_when_over_max(self):
        vals = list(range(1, 122))  # 121 > 60
        svg, _ = build(vals)
        rects = ET.fromstring(svg).findall(f"{NS}rect")
        self.assertEqual(len(rects), sc.MAX_BARS)
        d = ET.fromstring(svg).find(f"{NS}desc").text
        self.assertIn("mean-binned into 60 bars", d)
        self.assertIn("121 values", d)

    def test_no_bins_at_boundary(self):
        svg, _ = build(list(range(60)))
        self.assertEqual(len(ET.fromstring(svg).findall(f"{NS}rect")), 60)
        self.assertNotIn("mean-binned", svg)

    def test_value_tags_on_max_min(self):
        svg, _ = build([5, 1, 9])
        tags = ET.fromstring(svg).findall(f"{NS}text")
        self.assertEqual({t.text for t in tags}, {"1", "9"})

    def test_target_adds_last_tag_and_dashed_line(self):
        # last bar is neither max nor min here, so its tag is target-only
        base = {t.text for t in
                ET.fromstring(build([5, 9, 1, 7])[0]).findall(f"{NS}text")}
        self.assertEqual(base, {"9", "1"})
        svg, _ = build([5, 9, 1, 7], target=4)
        self.assertIn('stroke-dasharray="3 2"', svg)
        tags = {t.text for t in ET.fromstring(svg).findall(f"{NS}text")}
        self.assertEqual(tags, {"9", "1", "7"})

    def test_bar_count_matches_input_1(self):
        svg, _ = build([3])
        self.assertEqual(len(ET.fromstring(svg).findall(f"{NS}rect")), 1)


class TestColourLaw(unittest.TestCase):
    def test_all_accent_without_target(self):
        svg, _ = build([1, 2, 3])
        fills = {r.get("fill") for r in ET.fromstring(svg).findall(f"{NS}rect")}
        self.assertEqual(fills, {sc.ACCENT})

    def test_target_higher_is_better(self):
        svg, _ = build([5, 1, 9], target=4)
        fills = [r.get("fill") for r in ET.fromstring(svg).findall(f"{NS}rect")]
        self.assertEqual(fills, [sc.GOOD, sc.ACCENT, sc.GOOD])

    def test_target_lower_is_better(self):
        svg, _ = build([5, 1, 9], target=4, lower_is_better=True)
        fills = [r.get("fill") for r in ET.fromstring(svg).findall(f"{NS}rect")]
        self.assertEqual(fills, [sc.ACCENT, sc.GOOD, sc.ACCENT])


class TestDeterminism(unittest.TestCase):
    def test_byte_identical(self):
        a, _ = build({"name": "z", "values": VALS, "target": 0.6}, opaque=True)
        b, _ = build({"name": "z", "values": VALS, "target": 0.6}, opaque=True)
        self.assertEqual(a, b)

    def test_end_to_end_bytes(self):
        payload = json.dumps({"name": "pass", "values": VALS})
        r1, o1, _ = cli("--input", "-", stdin=payload)
        r2, o2, _ = cli("--input", "-", stdin=payload)
        self.assertEqual((r1, r2), (0, 0))
        self.assertEqual(o1, o2)


class TestInputContract(unittest.TestCase):
    def test_bare_array_accepted(self):
        svg, v = build(VALS)
        self.assertEqual(v, [])
        self.assertTrue(svg.startswith("<svg"))

    def test_object_missing_values(self):
        svg, v = build({"name": "x"})
        self.assertEqual(svg, "")
        self.assertEqual(v[0]["kind"], "values_missing")
        self.assertEqual(v[0]["row"], -1)

    def test_empty_values(self):
        _, v = build([])
        self.assertEqual(v[0]["kind"], "empty_values")

    def test_non_numeric_value(self):
        _, v = build([1, "x", 3])
        self.assertEqual((v[0]["row"], v[0]["kind"]), (1, "value_not_numeric"))

    def test_nan_inf_rejected(self):
        _, v = build([1, float("nan")])
        self.assertEqual(v[0]["kind"], "value_not_finite")

    def test_bool_value_rejected(self):
        _, v = build([True, False])
        self.assertEqual(v[0]["kind"], "value_not_numeric")

    def test_label_count_mismatch(self):
        _, v = build({"values": [1, 2], "labels": ["a"]})
        self.assertEqual(v[0]["kind"], "label_count_mismatch")

    def test_labels_shape_errors(self):
        _, v = build({"values": [1, 2], "labels": {"a": 1}})
        self.assertEqual(v[0]["kind"], "labels_not_list")
        _, v = build({"values": [1, 2], "labels": [1, 2]})
        self.assertEqual(v[0]["kind"], "label_not_string")

    def test_bad_input_scalar(self):
        _, v = build(42)
        self.assertEqual(v[0]["kind"], "bad_input")

    def test_id_not_identifier(self):
        _, v = build([1, 2], ident="9bad!")
        self.assertEqual(v[0]["kind"], "id_not_identifier")

    def test_bad_size(self):
        _, v = build([1, 2], width=10)
        self.assertEqual(v[0]["kind"], "bad_size")

    def test_target_not_finite(self):
        _, v = build([1, 2], target=float("inf"))
        self.assertEqual(v[0]["kind"], "target_not_finite")

    def test_name_types(self):
        _, v = build({"values": [1], "name": 5})
        self.assertEqual(v[0]["kind"], "name_not_string")


class TestCli(unittest.TestCase):
    def test_stdout_default(self):
        rc, out, err = cli("--input", "-", stdin=json.dumps([1, 2]))
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.endswith("</svg>\n"))

    def test_out_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "s.svg"
            rc, _, err = cli("--input", "-", "--out", str(p), stdin="[1,2,3]")
            self.assertEqual((rc, err), (0, ""))
            self.assertIn("<svg", p.read_text())

    def test_read_error_rc1(self):
        rc, _, err = cli("--input", "/nonexistent-z/spark.json")
        self.assertEqual(rc, 1)
        self.assertIn("read_error", err)

    def test_bad_json_rc2(self):
        rc, _, err = cli("--input", "-", stdin="{oops")
        self.assertEqual(rc, 2)
        self.assertIn("bad_json", err)

    def test_violation_rc2(self):
        rc, _, err = cli("--input", "-", stdin='{"values": []}')
        self.assertEqual(rc, 2)
        self.assertIn("empty_values", err)

    def test_title_flag(self):
        rc, out, _ = cli("--input", "-", "--title", "My Runs", stdin="[1,2]")
        self.assertEqual(rc, 0)
        self.assertIn("<title id=\"spark-t\">My Runs</title>", out)

    def test_opaque_adds_bg(self):
        rc, out, _ = cli("--input", "-", "--opaque", stdin="[1,2]")
        self.assertIn(f'fill="{sc.BG}"', out)

    def test_write_error_rc1(self):
        rc, _, err = cli("--input", "-", "--out", "/nonexistent-dir-z/s.svg",
                         stdin="[1,2]")
        self.assertEqual(rc, 1)
        self.assertIn("write_error", err)

    def test_no_required_input_usage_rc2(self):
        rc, _, err = cli()
        self.assertEqual(rc, 2)
        self.assertIn("--input", err)


class TestRepoValidators(unittest.TestCase):
    """Output must satisfy the repo's own a11y / viewBox audits."""

    def _svg(self):
        svg, _ = build({"name": "pass@1 weekly", "values": VALS, "target": 0.7,
                        "labels": ["w1", "w2", "w3", "w4", "w5", "w6"]})
        return svg

    def test_check_svg_a11y_passes(self):
        checker = TOOLS / "check_svg_a11y.py"
        if not checker.exists():
            self.skipTest("no checker")
        svg = self._svg()
        with tempfile.TemporaryDirectory() as td:
            page = Path(td) / "p.html"
            page.write_text(f"<html><body><div>{svg}</div></body></html>")
            proc = subprocess.run(
                [sys.executable, str(checker), str(page), "--json"],
                capture_output=True, text=True, timeout=120)
            # rc 0 clean, rc 2 findings -> must be clean
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_viewbox_declared_and_ratio(self):
        svg = self._svg()
        m = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
        self.assertIsNotNone(m)
        self.assertEqual((int(m.group(1)), int(m.group(2))), (240, 48))

    def test_wellformed_xml(self):
        ET.fromstring(self._svg())  # raises on malformed


class TestTrendWords(unittest.TestCase):
    def test_flat_trend(self):
        svg, _ = build([2, 2, 2])
        self.assertIn("constant 2", ET.fromstring(svg).find(f"{NS}desc").text)

    def test_down_trend(self):
        svg, _ = build([5, 4, 1])
        self.assertIn("trend down", ET.fromstring(svg).find(f"{NS}desc").text)

    def test_up_trend(self):
        svg, _ = build([1, 4, 5])
        self.assertIn("trend up", ET.fromstring(svg).find(f"{NS}desc").text)


if __name__ == "__main__":
    unittest.main()
