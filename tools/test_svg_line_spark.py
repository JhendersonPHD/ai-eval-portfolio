#!/usr/bin/env python3
"""Tests for tools/svg_line_spark.py (W483).

Behaviour only: accessibility shape, geometry laws, decimation fidelity,
the disclosed scale, the auditor contracts the output must satisfy, and the
CLI exit matrix. No source-text assertions, no mock echoes.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import svg_line_spark as ls  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"
VALS = [0.62, 0.58, 0.71, 0.49, 0.66, 0.83, 0.55]
RUN = [sys.executable, str(HERE / "svg_line_spark.py")]


def build(spec, **kw):
    return ls.build_svg(spec, **kw)


def cli(*args, stdin=None):
    proc = subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


def child(root, tag):
    return [e for e in root if e.tag == f"{NS}{tag}"]


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lum(hexv):
    h = hexv.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class TestA11yShape(unittest.TestCase):
    def test_root_names_itself_and_wires_desc(self):
        svg, v = build(VALS)
        self.assertEqual(v, [])
        root = ET.fromstring(svg)
        self.assertEqual(root.get("role"), "img")
        self.assertTrue(root.get("aria-label"))
        did = root.get("aria-describedby")
        self.assertTrue(did)
        descs = [e for e in root.iter(f"{NS}desc") if e.get("id") == did]
        self.assertEqual(len(descs), 1)
        self.assertTrue(descs[0].text.strip())

    def test_title_and_desc_are_first_two_children(self):
        root = ET.fromstring(build(VALS)[0])
        self.assertEqual([e.tag for e in list(root)[:2]],
                         [f"{NS}title", f"{NS}desc"])
        self.assertTrue(root[0].text.strip())
        self.assertNotEqual(root[0].text.strip().lower(),
                            root[1].text.strip().lower())

    def test_no_width_or_height_so_it_is_responsive(self):
        root = ET.fromstring(build(VALS)[0])
        self.assertIsNone(root.get("width"))
        self.assertIsNone(root.get("height"))
        self.assertEqual(root.get("preserveAspectRatio"), "xMidYMid meet")
        vb = [float(x) for x in root.get("viewBox").split()]
        self.assertEqual(len(vb), 4)
        self.assertGreater(vb[2], 0)
        self.assertGreater(vb[3], 0)

    def test_ids_are_namespaced_by_ident(self):
        svg, _ = build(VALS, ident="row7")
        self.assertIn('id="row7-t"', svg)
        self.assertIn('id="row7-d"', svg)
        self.assertIn('aria-describedby="row7-d"', svg)
        self.assertNotIn("linespark-", svg)

    def test_every_string_is_escaped_once(self):
        svg, v = build({"name": '<b>&"x"</b>', "values": [1, 2]})
        self.assertEqual(v, [])
        ET.fromstring(svg)  # raises if escaping is broken
        self.assertIn("&lt;b&gt;&amp;&quot;x&quot;&lt;/b&gt;", svg)
        self.assertNotIn("<b>", svg)

    def test_label_is_overridden_by_title(self):
        root = ET.fromstring(build({"name": "raw", "values": VALS},
                                   title="Eval pass rate")[0])
        self.assertIn("Eval pass rate", root.get("aria-label"))
        self.assertEqual(root[0].text, "Eval pass rate")


class TestMarkersAndScale(unittest.TestCase):
    def test_extremes_are_marked_with_opposite_triangles(self):
        """Shape, not colour, says which extreme is which."""
        root = ET.fromstring(build(VALS)[0])
        polys = child(root, "polygon")
        self.assertEqual(len(polys), 2)
        seen = {}
        for p in polys:
            pts = [tuple(float(c) for c in q.split(","))
                   for q in p.get("points").split()]
            ys = [q[1] for q in pts]
            apex = [y for y in ys if ys.count(y) == 1][0]
            base = [y for y in ys if ys.count(y) == 2][0]
            word = (p[0].text or "").split()[0]
            seen[word] = "up" if apex < base else "down"
        self.assertEqual(seen, {"max": "up", "min": "down"})
        text = " ".join(t.text or "" for t in root.iter(f"{NS}text"))
        self.assertIn("max 0.83", text)
        self.assertIn("min 0.49", text)

    def test_markers_sit_at_the_true_extreme_values(self):
        """The marker apex must be the plotted point of the real extreme."""
        root = ET.fromstring(build(VALS)[0])
        n = len(VALS)
        plot_w = 240 - ls.PAD_L - ls.PAD_R
        plot_h = 48 - ls.PAD_T - ls.PAD_B
        span = max(VALS) - min(VALS)
        expected = {}
        for word, val in (("max", max(VALS)), ("min", min(VALS))):
            i = VALS.index(val)
            x = ls.PAD_L + (i / (n - 1)) * plot_w
            y = ls.PAD_T + (max(VALS) - val) / span * plot_h
            expected[word] = (round(x, 2), round(y, 2))
        for p in child(root, "polygon"):
            word = (p[0].text or "").split()[0]
            pts = [tuple(float(c) for c in q.split(","))
                   for q in p.get("points").split()]
            ys = [q[1] for q in pts]
            apex = [q for q in pts if ys.count(q[1]) == 1][0]
            ex, ey = expected[word]
            # pixels are emitted at 3 significant figures (G4), so compare to
            # half a user unit rather than to an exact decimal
            self.assertAlmostEqual(apex[0], ex, delta=0.5)
            # up apex is 4 above the point, down apex is 4 below it
            self.assertAlmostEqual(apex[1], ey - 4 if word == "max" else ey + 4,
                                   delta=0.5)

    def test_last_point_gets_a_ring_at_the_last_vertex(self):
        root = ET.fromstring(build(VALS)[0])
        circles = child(root, "circle")
        self.assertEqual(len(circles), 1)
        n = len(VALS)
        plot_w = 240 - ls.PAD_L - ls.PAD_R
        plot_h = 48 - ls.PAD_T - ls.PAD_B
        x = ls.PAD_L + ((n - 1) / (n - 1)) * plot_w
        y = ls.PAD_T + (max(VALS) - VALS[-1]) / (max(VALS) - min(VALS)) * plot_h
        self.assertAlmostEqual(float(circles[0].get("cx")), x, delta=0.5)
        self.assertAlmostEqual(float(circles[0].get("cy")), y, delta=0.5)
        self.assertIn("last", circles[0][0].text)

    def test_scale_is_data_spanned_and_disclosed(self):
        svg, _ = build(VALS)
        root = ET.fromstring(svg)
        desc = root[1].text
        self.assertIn("not zero-based", desc)
        # the polyline never dips below the minimum or above the maximum
        pts = re.search(r'points="([^"]+)"', svg).group(1).split()
        ys = [float(p.split(",")[1]) for p in pts]
        self.assertGreaterEqual(min(ys), ls.PAD_T - 0.01)
        self.assertLessEqual(max(ys), ls.PAD_T + (48 - ls.PAD_T - ls.PAD_B)
                             + 0.01)

    def test_desc_carries_every_number_a_reader_needs(self):
        root = ET.fromstring(build({"values": VALS, "unit": "%",
                                    "labels": ["w1", "w2", "w3", "w4", "w5",
                                               "w6", "w7"]})[0])
        desc = root[1].text
        for token in ("0.83", "w6", "0.49", "w4", "first 0.62", "last 0.55",
                      "trend down", "7 values", "%"):
            self.assertIn(token, desc)

    def test_constant_series_has_no_markers_and_no_div_by_zero(self):
        svg, v = build([2.0, 2.0, 2.0])
        self.assertEqual(v, [])
        root = ET.fromstring(svg)
        self.assertEqual(child(root, "polygon"), [])
        self.assertIn("constant", " ".join(t.text or "" for t in
                                           root.iter(f"{NS}text")))
        ys = {p.split(",")[1] for p in
              re.search(r'points="([^"]+)"', svg).group(1).split()}
        self.assertEqual(len(ys), 1)

    def test_trend_words(self):
        for vals, word in (([1, 2, 3], "up"), ([3, 2, 1], "down"),
                           ([1, 1], "flat")):
            root = ET.fromstring(build(vals)[0])
            self.assertIn(f"trend {word}", root.get("aria-label"))


class TestDecimation(unittest.TestCase):
    def setUp(self):
        self.vals = [float((i * 37) % 101) for i in range(1000)]

    def test_long_series_keeps_global_extremes_as_vertices(self):
        svg, v = build({"values": self.vals})
        self.assertEqual(v, [])
        pts = re.search(r'points="([^"]+)"', svg).group(1).split()
        self.assertLessEqual(len(pts), ls.MAX_POINTS)
        st = ls.stats(svg, {"values": self.vals})
        self.assertTrue(st["decimated"])
        self.assertEqual(st["min"], min(self.vals))
        self.assertEqual(st["max"], max(self.vals))
        text = " ".join(t.text or "" for t in ET.fromstring(svg).iter(
            f"{NS}text"))
        self.assertIn(f"max {ls._fmt(max(self.vals))}", text)
        self.assertIn(f"min {ls._fmt(min(self.vals))}", text)

    def test_decimation_is_disclosed_in_the_desc(self):
        root = ET.fromstring(build({"values": self.vals})[0])
        self.assertIn("envelope-decimated", root[1].text)

    def test_short_series_is_not_decimated(self):
        svg, _ = build(VALS)
        pts = re.search(r'points="([^"]+)"', svg).group(1).split()
        self.assertEqual(len(pts), len(VALS))
        self.assertNotIn("decimated", svg)

    def test_x_positions_stay_on_the_original_index_axis(self):
        svg, _ = build({"values": self.vals})
        pts = re.search(r'points="([^"]+)"', svg).group(1).split()
        xs = [float(p.split(",")[0]) for p in pts]
        self.assertEqual(xs, sorted(xs))
        self.assertGreaterEqual(min(xs), ls.PAD_L - 0.01)
        self.assertLessEqual(max(xs), 240 - ls.PAD_R + 0.01)

    def test_markers_keep_their_true_index_under_decimation(self):
        svg, _ = build({"values": self.vals})
        n = len(self.vals)
        imax = self.vals.index(max(self.vals))
        root = ET.fromstring(svg)
        polys = child(root, "polygon")
        # the max polygon's x must equal the x of the original max index
        expected = ls.PAD_L + (imax / (n - 1)) * (240 - ls.PAD_L - ls.PAD_R)
        xs = [float(p.get("points").split()[0].split(",")[0]) for p in polys]
        self.assertTrue(any(abs(x - expected) < 0.05 for x in xs), xs)


class TestDeterminism(unittest.TestCase):
    def test_same_input_same_bytes(self):
        a, _ = build({"values": VALS, "name": "x"})
        b, _ = build({"values": VALS, "name": "x"})
        self.assertEqual(a, b)

    def test_stats_sha_tracks_the_svg(self):
        import hashlib
        svg, _ = build(VALS)
        st = ls.stats(svg, {"values": VALS})
        self.assertEqual(st["sha256"],
                         hashlib.sha256(svg.encode()).hexdigest())
        self.assertEqual(st["bytes"], len(svg.encode()))


class TestContrastContract(unittest.TestCase):
    def test_palette_clears_wcag_against_the_painted_backdrop(self):
        self.assertGreaterEqual(ratio(ls.LINE, ls.BACKDROP), 3.0)
        self.assertGreaterEqual(ratio(ls.MARK, ls.BACKDROP), 4.5)

    def test_backdrop_covers_the_whole_viewbox_by_default(self):
        root = ET.fromstring(build(VALS)[0])
        rects = child(root, "rect")
        self.assertEqual(len(rects), 1)
        r = rects[0]
        self.assertEqual(r.get("fill"), ls.BACKDROP)
        vb = [float(x) for x in root.get("viewBox").split()]
        self.assertEqual(float(r.get("x")), vb[0])
        self.assertEqual(float(r.get("y")), vb[1])
        self.assertGreaterEqual(float(r.get("width")), vb[2] - 0.01)
        self.assertGreaterEqual(float(r.get("height")), vb[3] - 0.01)

    def test_transparent_drops_the_backdrop(self):
        root = ET.fromstring(build(VALS, opaque=False)[0])
        self.assertEqual(child(root, "rect"), [])


class TestViolations(unittest.TestCase):
    def cases(self):
        return [
            ([1], "too_few_values"),
            ([], "empty_values"),
            ("nope", "bad_input"),
            (5, "bad_input"),
            ({"unit": "%"}, "values_missing"),
            ({"values": "abc"}, "values_not_list"),
            ({"values": [1, "a"]}, "value_not_numeric"),
            ({"values": [1, True]}, "value_not_numeric"),
            ({"values": [1, float("inf")]}, "value_not_finite"),
            ({"values": [1, float("nan")]}, "value_not_finite"),
            ({"values": [1, 2], "name": 5}, "name_not_string"),
            ({"values": [1, 2], "unit": 5}, "unit_not_string"),
            ({"values": [1, 2], "caption": 5}, "caption_not_string"),
            ({"values": [1, 2], "labels": "x"}, "labels_not_list"),
            ({"values": [1, 2], "labels": ["a"]}, "label_count_mismatch"),
            ({"values": [1, 2], "labels": ["a", 5]}, "label_not_string"),
        ]

    def test_each_payload_failure_reports_its_kind_and_no_svg(self):
        for spec, kind in self.cases():
            svg, v = build(spec)
            self.assertEqual(svg, "", spec)
            self.assertEqual([x["kind"] for x in v], [kind], spec)

    def test_row_points_at_the_offending_value(self):
        _, v = build({"values": [1, 2, "x", 4]})
        self.assertEqual(v[0]["row"], 2)

    def test_bad_ident_and_size_are_payload_level(self):
        self.assertEqual(build(VALS, ident="9bad")[1][0]["kind"],
                         "id_not_identifier")
        self.assertEqual(build(VALS, ident="a b")[1][0]["kind"],
                         "id_not_identifier")
        self.assertEqual(build(VALS, width=10)[1][0]["kind"], "bad_size")
        self.assertEqual(build(VALS, height=4)[1][0]["kind"], "bad_size")


class TestCli(unittest.TestCase):
    def test_bare_array_on_stdin_emits_svg_rc0(self):
        rc, out, err = cli("--input", "-", "--id", "s", stdin="[1,2,3]")
        self.assertEqual(rc, 0, err)
        self.assertTrue(out.startswith("<svg "))
        self.assertIn('aria-describedby="s-d"', out)

    def test_out_file_and_json_envelope(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            spec = Path(td) / "spec.json"
            spec.write_text(json.dumps({"name": "acc", "values": VALS}))
            out = Path(td) / "o.svg"
            rc, stdout, err = cli("--input", str(spec), "--out", str(out),
                                  "--json")
            self.assertEqual(rc, 0, err)
            env = json.loads(stdout)
            self.assertEqual(env["schema"], ls.SCHEMA)
            self.assertEqual(env["values"], len(VALS))
            self.assertEqual(env["trend"], "down")
            self.assertEqual(out.read_text().count("<svg "), 1)

    def test_violation_exits_2_and_writes_no_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.svg"
            rc, _, err = cli("--input", "-", "--out", str(out),
                             stdin='{"values":[1]}')
            self.assertEqual(rc, 2)
            self.assertIn("too_few_values", err)
            self.assertFalse(out.exists())

    def test_bad_json_exits_2(self):
        rc, _, err = cli("--input", "-", stdin="{not json")
        self.assertEqual(rc, 2)
        self.assertIn("bad_json", err)

    def test_missing_file_exits_1(self):
        rc, _, err = cli("--input", "/nonexistent/spec.json")
        self.assertEqual(rc, 1)
        self.assertIn("read_error", err)

    def test_title_and_size_flags_reach_the_markup(self):
        rc, out, _ = cli("--input", "-", "--title", "Latency p95",
                         "--width", "320", "--height", "64", "--transparent",
                         stdin="[5,3,9]")
        self.assertEqual(rc, 0)
        self.assertIn('viewBox="0 0 320 64"', out)
        self.assertIn("Latency p95", out)
        self.assertNotIn("<rect", out)


class TestAuditorContracts(unittest.TestCase):
    """The output must satisfy the repo's own SVG auditors, not just itself."""

    def _files(self, td):
        svg, _ = build({"name": "acc", "values": VALS})
        p = Path(td) / "spark.svg"
        p.write_text(svg)
        page = Path(td) / "page.html"
        page.write_text("<!doctype html><html><body>\n" + svg +
                        "\n</body></html>\n")
        return p, page

    def _run(self, argv):
        proc = subprocess.run([sys.executable] + argv, capture_output=True,
                              text=True, timeout=120)
        return proc.returncode, proc.stdout + proc.stderr

    def test_contrast_auditor_passes_on_the_painted_backdrop(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p, _ = self._files(td)
            rc, out = self._run([str(ROOT / "scripts" / "check_svg_contrast.py"),
                                 "--root", td, "--all-fills"])
            self.assertEqual(rc, 0, out)

    def test_sparkline_contrast_auditor_is_clean(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p, page = self._files(td)
            rc, out = self._run([str(HERE / "check_sparkline_contrast.py"),
                                 str(page), str(p)])
            self.assertEqual(rc, 0, out)
            self.assertIn("CLEAN", out)

    def test_svg_a11y_auditor_has_no_findings(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _, page = self._files(td)
            rc, out = self._run([str(HERE / "check_svg_a11y.py"), str(page)])
            self.assertEqual(rc, 0, out)
            self.assertIn("S2 svg_missing_accessible_name: 0", out)

    def test_desc_auditor_finds_every_desc_wired(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            self._files(td)
            rc, out = self._run([str(HERE / "check_svg_desc_a11y.py"), td])
            self.assertEqual(rc, 0, out)
            self.assertIn("D1 orphan desc | 0", out)
            self.assertIn("D2 dangling describedby | 0", out)

    def test_inline_budget_auditor_has_no_findings(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _, page = self._files(td)
            rc, out = self._run([str(HERE / "check_inline_svg_budget.py"),
                                 str(page)])
            self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
