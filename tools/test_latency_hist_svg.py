#!/usr/bin/env python3
"""Tests for tools/latency_hist_svg.py (W481)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import latency_hist_svg as hs  # noqa: E402

TOOL = HERE / "latency_hist_svg.py"
RUN = [sys.executable, str(TOOL)]
NS = "{http://www.w3.org/2000/svg}"


def cli(*args, stdin=None):
    proc = subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


def doc_of(series_specs, **kw):
    d = hs.load_document({"series": series_specs},
                         kw.get("percentiles", [50.0, 95.0, 99.0]),
                         kw.get("max_value"), kw.get("max_points", 10 ** 9))
    d["series"] = hs.assign_colors(d["series"])
    return d


def chart_of(series_specs, bins=6, log2=False, edges=None, width=800.0,
             height=480.0, cid="hist", title="T"):
    d = doc_of(series_specs)
    return hs.build_chart(d, bins, log2, edges, width, height, cid, title)


def spec(name, vals, **extra):
    return {"name": name, "values": vals, **extra}


class TestNumberFormat(unittest.TestCase):
    def test_fmt_strips_trailing_zero(self):
        self.assertEqual(hs.fmt(2.0), "2")
        self.assertEqual(hs.fmt(2.5), "2.5")

    def test_fmt_normalises_exponent(self):
        self.assertEqual(hs.fmt(123456.0), "1.2346e+5")
        self.assertEqual(hs.fmt(1e-7), "1e-7")
        self.assertEqual(hs.fmt(1e10), "1e+10")

    def test_fmt_negative_zero_and_none(self):
        self.assertEqual(hs.fmt(-0.0), "0")
        self.assertEqual(hs.fmt(None), "n/a")

    def test_px_is_one_decimal(self):
        self.assertEqual(hs.px(12.349), "12.3")
        self.assertEqual(hs.px(5), "5.0")

    def test_esc_quotes_once(self):
        self.assertEqual(hs.esc('a"b<c&d'), "a&quot;b&lt;c&amp;d")


class TestContrast(unittest.TestCase):
    def test_panel_is_darkest(self):
        self.assertAlmostEqual(hs.contrast(hs.PANEL, hs.PANEL), 1.0, places=6)

    def test_okabe_ito_clears_non_text_floor(self):
        for h in hs.OKABE_ITO:
            self.assertGreaterEqual(hs.contrast(h, hs.PANEL), hs.MIN_CONTRAST,
                                    "%s fails vs panel" % h)

    def test_known_reference_ratio(self):
        # docs/chart-palette-a11y.md §4 lists #E69F00 at >= 3:1 on the panel.
        self.assertGreater(hs.contrast("#E69F00", "#0d1117"), 8.0)


class TestStats(unittest.TestCase):
    def test_nearest_rank_pins(self):
        v = list(range(1, 11))
        self.assertEqual(hs.nearest_rank(v, 50.0), 5)
        self.assertEqual(hs.nearest_rank(v, 95.0), 10)
        self.assertEqual(hs.nearest_rank(v, 99.0), 10)
        self.assertEqual(hs.nearest_rank(v, 0.0), 1)
        self.assertEqual(hs.nearest_rank(v, 100.0), 10)

    def test_nearest_rank_empty(self):
        self.assertIsNone(hs.nearest_rank([], 95.0))

    def test_series_stats(self):
        st = hs.series_stats([4.0, 1.0, 7.0, 2.0], [50.0])
        self.assertEqual(st["n"], 4)
        self.assertEqual(st["min"], 1.0)
        self.assertEqual(st["max"], 7.0)
        self.assertEqual(st["mean"], 3.5)
        self.assertEqual(st["percentiles"], [[50.0, 2.0]])

    def test_series_stats_empty(self):
        st = hs.series_stats([], [50.0])
        self.assertEqual(st["n"], 0)
        self.assertIsNone(st["min"])
        self.assertIsNone(st["mean"])


class TestBinning(unittest.TestCase):
    def test_equal_width_edges(self):
        self.assertEqual(hs.make_edges([0.0, 8.0], 4, False, None),
                         [0.0, 2.0, 4.0, 6.0, 8.0])

    def test_flat_data_gets_padded_bin(self):
        self.assertEqual(hs.make_edges([5.0, 5.0], 6, False, None), [2.5, 7.5])
        self.assertEqual(hs.make_edges([0.0, 0.0], 6, False, None), [0.0, 0.5])

    def test_log2_edges_start_at_zero_when_zero_present(self):
        e = hs.make_edges([0.0, 1.0, 300.0], 6, True, None)
        self.assertEqual(e[0], 0.0)
        self.assertEqual(e[1], 1.0)
        self.assertGreaterEqual(e[-1], 300.0)

    def test_log2_edges_powers_of_two(self):
        e = hs.make_edges([3.0, 40.0], 6, True, None)
        self.assertEqual(e[0], 2.0)
        self.assertGreaterEqual(e[-1], 64.0)

    def test_pinned_edges_win(self):
        self.assertEqual(hs.make_edges([1.0, 9.0], 6, False, "0,10,20"),
                         [0.0, 10.0, 20.0])

    def test_parse_edges_rejects_bad_input(self):
        self.assertEqual(hs.parse_edges_arg("5, 10,15"), [5.0, 10.0, 15.0])
        for bad in ("5,1", "5", "a,b", "1,nan", "inf,5"):
            with self.assertRaises(hs.InputError, msg=bad):
                hs.parse_edges_arg(bad)

    def test_bin_series_closes_max_into_last_bin(self):
        counts, lo, hi = hs.bin_series([0.0, 5.0, 10.0], [0.0, 5.0, 10.0], 0, 0)
        self.assertEqual(counts, [1, 2])
        self.assertEqual((lo, hi), (0, 0))

    def test_bin_series_counts_outside(self):
        counts, lo, hi = hs.bin_series([-1.0, 2.0, 20.0], [0.0, 10.0], 0, 0)
        self.assertEqual(counts, [1])
        self.assertEqual((lo, hi), (1, 1))

    def test_bin_series_rejects_degenerate_grid(self):
        with self.assertRaises(hs.InputError):
            hs.bin_series([1.0], [5.0, 5.0], 0, 0)

    def test_every_sample_is_accounted_for(self):
        vals = [1.0, 1.2, 3.7, 900.0, 2500.0]
        c = chart_of([spec("a", vals)], bins=8)
        r = c["series"][0]
        self.assertEqual(sum(r["counts"]) + r["outside_low"] + r["outside_high"],
                         len(vals))


class TestLoader(unittest.TestCase):
    def test_bare_array_shorthand(self):
        d = hs.load_document([1.0, 2.0], [50.0], None, 1000)
        self.assertEqual(d["series"][0]["name"], "latency")
        self.assertEqual(d["unit"], "ms")

    def test_bool_and_non_numeric_rejected(self):
        for bad in (True, "12", None, [1]):
            with self.assertRaises(hs.InputError, msg=repr(bad)):
                hs.load_document({"series": [spec("a", [bad])]}, [50.0], None, 1000)

    def test_negative_and_non_finite_rejected(self):
        for bad in (-1.0, float("nan"), float("inf")):
            with self.assertRaises(hs.InputError, msg=repr(bad)):
                hs.load_document({"series": [spec("a", [bad])]}, [50.0], None, 1000)

    def test_max_value_and_max_points(self):
        with self.assertRaises(hs.InputError):
            hs.load_document({"series": [spec("a", [5000.0])]}, [50.0], 1000.0, 1000)
        with self.assertRaises(hs.InputError):
            hs.load_document({"series": [spec("a", [1.0, 2.0, 3.0])]},
                             [50.0], None, 2)

    def test_series_shape_rules(self):
        for obj in ({"series": []}, {"series": {}}, {},
                    {"series": [{"name": " ", "values": [1]}]},
                    {"series": [{"name": "a", "values": 5}]},
                    {"series": [{"name": "a", "values": [1]},
                               {"name": "a", "values": [2]}]},
                    {"series": [spec("a", [1])], "unit": "x" * 40},
                    [1.0, "2.0"]):
            with self.assertRaises(hs.InputError, msg=repr(obj)):
                hs.load_document(obj, [50.0], None, 1000)

    def test_all_empty_series_is_an_error(self):
        with self.assertRaises(hs.InputError):
            hs.load_document({"series": [spec("a", [])]}, [50.0], None, 1000)

    def test_empty_series_warns_when_others_have_data(self):
        d = hs.load_document({"series": [spec("a", [1.0]), spec("b", [])]},
                             [50.0], None, 1000)
        self.assertEqual(len(d["warnings"]), 1)
        self.assertIn("0 samples", d["warnings"][0])

    def test_color_validation(self):
        for bad in ("red", "#GGGGGG", "#FFF", 123):
            with self.assertRaises(hs.InputError, msg=repr(bad)):
                hs.load_document({"series": [spec("a", [1.0], color=bad)]},
                                 [50.0], None, 1000)

    def test_low_contrast_color_rejected(self):
        with self.assertRaises(hs.InputError) as cm:
            hs.load_document({"series": [spec("a", [1.0], color=hs.PANEL)]},
                             [50.0], None, 1000)
        self.assertIn("WCAG 1.4.11", str(cm.exception))

    def test_more_than_five_auto_hues_refused(self):
        six = [spec("s%d" % i, [1.0]) for i in range(6)]
        with self.assertRaises(hs.InputError) as cm:
            hs.assign_colors(hs.load_document(
                {"series": six}, [50.0], None, 1000)["series"])
        self.assertIn("uncolored", str(cm.exception))

    def test_explicit_colors_unlock_a_sixth_series(self):
        six = [spec("s0", [1.0], color="#0072B2")] + \
              [spec("s%d" % i, [1.0]) for i in range(1, 6)]
        d = hs.load_document({"series": six}, [50.0], None, 1000)
        out = hs.assign_colors(d["series"])
        self.assertEqual(out[0]["color"], "#0072B2")
        self.assertEqual([o["color"] for o in out[1:]], list(hs.OKABE_ITO))


class TestColors(unittest.TestCase):
    def test_fixed_order_and_pattern_pairing(self):
        out = hs.assign_colors([{"name": "a", "values": [1.0], "color": None},
                                {"name": "b", "values": [1.0], "color": None},
                                {"name": "c", "values": [1.0], "color": None}])
        self.assertEqual([o["color"] for o in out], list(hs.OKABE_ITO[:3]))
        self.assertEqual([o["pattern"] for o in out],
                         ["solid", "diagonal", "dots"])

    def test_explicit_color_keeps_its_pattern_channel(self):
        out = hs.assign_colors([{"name": "a", "values": [1.0], "color": "#0072B2"},
                               {"name": "b", "values": [1.0], "color": None}])
        self.assertEqual(out[0]["color"], "#0072B2")
        self.assertEqual(out[0]["pattern"], "solid")
        self.assertEqual(out[1]["pattern"], "diagonal")


class TestDesc(unittest.TestCase):
    def test_every_count_appears_in_words(self):
        c = chart_of([spec("a", [1.0, 2.0, 30.0, 31.0, 32.0])], bins=3)
        d = hs.build_desc(c)
        r = c["series"][0]
        for k, n in enumerate(r["counts"]):
            self.assertIn("bin %d [%s,%s): %d"
                          % (k + 1, hs.fmt(c["edges"][k]),
                             hs.fmt(c["edges"][k + 1]), n), d)
        self.assertIn("5 samples", d)

    def test_excluded_samples_are_disclosed(self):
        c = chart_of([spec("a", [1.0, 2.0, 15.0, 300.0])],
                     edges="10,20")
        d = hs.build_desc(c)
        self.assertIn("2 below 10", d)
        self.assertIn("1 above 20", d)

    def test_shape_channel_is_named(self):
        d = hs.build_desc(chart_of([spec("a", [1.0, 2.0])]))
        self.assertIn("solid, diagonal, dots, cross or dashes", d)

    def test_two_series_both_described(self):
        c = chart_of([spec("fast", [1.0, 2.0]), spec("slow", [900.0, 950.0])])
        d = hs.build_desc(c)
        self.assertIn("2 series", d)
        for nm in ("fast", "slow"):
            self.assertIn("%s: 2 samples" % nm, d)
            self.assertIn("%s bin counts:" % nm, d)


class TestRender(unittest.TestCase):
    def test_root_aria_wiring(self):
        svg = hs.render_svg(chart_of([spec("a", [1.0, 2.0])], cid="ttft"))
        root = ET.fromstring(svg)
        self.assertEqual(root.get("role"), "img")
        self.assertEqual(root.get("aria-labelledby"), "ttft-t ttft-d")
        self.assertEqual(root[0].tag, NS + "title")
        self.assertEqual(root[0].get("id"), "ttft-t")
        self.assertEqual(root[1].tag, NS + "desc")
        self.assertEqual(root[1].get("id"), "ttft-d")
        self.assertTrue(root.get("viewBox").startswith("0 0 "))

    def test_escaping_happens_once(self):
        c = chart_of([spec('<&"q>', [1.0, 2.0])])
        svg = hs.render_svg(c)
        self.assertIn("&lt;", svg)
        self.assertNotIn("&amp;lt;", svg)
        root = ET.fromstring(svg)
        self.assertIn('<&"q>', root[1].text)

    def test_pattern_defs_for_non_solid_series(self):
        c = chart_of([spec("a", [1.0, 2.0]), spec("b", [3.0, 4.0])])
        svg = hs.render_svg(c)
        self.assertIn('id="hist-p1"', svg)
        self.assertIn('fill="hist-p1"', svg)

    def test_bar_titles_carry_counts(self):
        c = chart_of([spec("a", [1.0, 2.0, 3.0])], bins=2)
        root = ET.fromstring(hs.render_svg(c))
        titles = [t.text for t in root.iter(NS + "title")]
        self.assertTrue(any("count " in (t or "") for t in titles))

    def test_labels_dropped_when_dense(self):
        wide = hs.render_svg(chart_of([spec("a", [1.0, 2.0])], width=1200.0, bins=4))
        dense = hs.render_svg(chart_of([spec("a", [1.0, 2.0])], width=240.0, bins=40))
        self.assertLess(dense.count("text-anchor=\"middle\">1<"),
                        wide.count("text-anchor=\"middle\">1<"))
        self.assertIn("count ", dense)

    def test_bin_mode_in_axis_label(self):
        for kw, want in (({}, "equal-width bins"), ({"log2": True}, "log2 bins"),
                         ({"edges": "0,10,20"}, "pinned bins")):
            svg = hs.render_svg(chart_of([spec("a", [1.0, 9.0])], **kw))
            self.assertIn(want, svg)

    def test_opaque_paints_page_bg(self):
        c = chart_of([spec("a", [1.0, 2.0])])
        self.assertNotIn(hs.BG, hs.render_svg(c))
        c["opaque"] = True
        self.assertIn(hs.BG, hs.render_svg(c))

    def test_stats_payload_exposes_mode_and_counts(self):
        c = chart_of([spec("a", [1.0, 5.0, 9.0])], bins=3, log2=True)
        p = hs.stats_payload(c)
        self.assertEqual(p["schema"], hs.SCHEMA)
        self.assertEqual(p["version"], hs.VERSION)
        self.assertEqual(p["bin_mode"], "log2")
        self.assertEqual(p["series"][0]["counts"], p["series"][0]["counts"])
        self.assertEqual(sum(p["series"][0]["counts"]), 3)

    def test_render_is_byte_deterministic(self):
        c = chart_of([spec("a", [1.0, 5.0, 9.0, 40.0])], bins=5)
        self.assertEqual(hs.render_svg(c), hs.render_svg(c))


class TestGenerate(unittest.TestCase):
    def test_generate_is_deterministic(self):
        self.assertEqual(hs.generate_samples(300, 7), hs.generate_samples(300, 7))

    def test_seed_changes_stream(self):
        self.assertNotEqual(hs.generate_samples(300, 7), hs.generate_samples(300, 8))

    def test_samples_positive_and_sorted_shape(self):
        v = hs.generate_samples(500, 3)
        self.assertEqual(len(v), 500)
        self.assertTrue(all(x > 0 for x in v))

    def test_nonpositive_n_rejected(self):
        with self.assertRaises(hs.InputError):
            hs.generate_samples(0, 1)


class TestCli(unittest.TestCase):
    def test_generate_to_stdout(self):
        rc, out, err = cli("--generate", "400", "--seed", "5")
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))
        self.assertTrue(out.rstrip().endswith("</svg>"))

    def test_generate_is_reproducible_through_the_cli(self):
        _, a, _ = cli("--generate", "600", "--seed", "11")
        _, b, _ = cli("--generate", "600", "--seed", "11")
        _, c, _ = cli("--generate", "600", "--seed", "12")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_schema_and_version(self):
        rc, out, _ = cli("--schema")
        self.assertEqual((rc, out.strip()), (0, hs.SCHEMA))
        rc, out, _ = cli("--version")
        self.assertEqual((rc, out.strip()), (0, hs.VERSION))

    def test_input_file_two_series(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "runs.json"
            p.write_text(json.dumps({
                "name": "Model latency", "unit": "ms",
                "series": [{"name": "base", "values": [90.0, 120.0, 400.0]},
                           {"name": "quant", "values": [70.0, 95.0, 260.0]}]}))
            rc, out, err = cli("--input", str(p))
            self.assertEqual((rc, err), (0, ""))
            root = ET.fromstring(out)
            self.assertEqual(root[1].text.count("bin counts:"), 2)
            self.assertIn("Model latency", root[0].text)

    def test_stdin_input(self):
        rc, out, err = cli("--input", "-",
                           stdin=json.dumps([1.0, 2.0, 3.0, 9.0]))
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("<rect", out)

    def test_output_file_matches_stdout(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d) / "h.svg")
            rc, out, err = cli("--generate", "200", "--seed", "5", "--output", p,
                               "--quiet")
            self.assertEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertIn("HIST CLEAN rc=0", err)
            _, stdout_run, _ = cli("--generate", "200", "--seed", "5")
            self.assertEqual(Path(p).read_text(), stdout_run)

    def test_quiet_suppresses_svg(self):
        rc, out, err = cli("--generate", "120", "--seed", "1", "--quiet")
        self.assertEqual(rc, 0)
        self.assertEqual(out, "")
        self.assertIn("HIST CLEAN rc=0", err)
        self.assertIn("sha256", err)

    def test_stats_json_to_stderr(self):
        rc, out, err = cli("--generate", "150", "--seed", "4", "--stats")
        self.assertEqual((rc, out), (0, ""))
        payload = json.loads(err)
        self.assertEqual(payload["schema"], hs.SCHEMA)
        self.assertEqual(payload["nbins"], 12)
        self.assertEqual(payload["bin_mode"], "equal-width")
        self.assertEqual(sum(payload["series"][0]["counts"]), 150)

    def test_percentiles_flag(self):
        rc, _, err = cli("--generate", "100", "--seed", "2", "--stats",
                         "--percentiles", "25,75")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(err)["percentiles"], [25.0, 75.0])

    def test_unit_override(self):
        rc, out, _ = cli("--generate", "80", "--seed", "1", "--unit", "s")
        self.assertEqual(rc, 0)
        self.assertIn("latency (s)", out)

    def test_opaque_flag(self):
        _, plain, _ = cli("--generate", "80", "--seed", "1")
        rc, opaque, _ = cli("--generate", "80", "--seed", "1", "--opaque")
        self.assertEqual(rc, 0)
        self.assertNotIn(hs.BG, plain)
        self.assertIn(hs.BG, opaque)

    def test_bad_flags_are_rc3(self):
        cases = [("--generate", "50", "--id", "9bad"),
                 ("--generate", "50", "--bins", "99"),
                 ("--generate", "50", "--bins", "0"),
                 ("--generate", "50", "--width", "100"),
                 ("--generate", "50", "--height", "40"),
                 ("--generate", "50", "--edges", "5,1"),
                 ("--generate", "50", "--edges", "0,10", "--log2"),
                 ("--generate=-5",),
                 ("--input", "/nonexistent/nope.json"),
                 ("--generate", "50", "--percentiles", "150"),
                 ("--generate", "50", "--percentiles", "abc")]
        for args in cases:
            rc, out, err = cli(*args)
            self.assertEqual(rc, 3, args)
            self.assertEqual(out, "")
            self.assertTrue(err.startswith("ERROR: "), (args, err))
            self.assertNotIn("Traceback", err)

    def test_argparse_errors_are_rc2(self):
        rc, _, err = cli("--nope")
        self.assertEqual(rc, 2)
        self.assertIn("unrecognized", err)

    def test_malformed_json_names_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text('{"series": [\n{"name": "a", "values": [1,}\n]}\n')
            rc, _, err = cli("--input", str(p))
            self.assertEqual(rc, 3)
            self.assertIn("malformed JSON", err)
            self.assertIn("line 2", err)

    def test_unwritable_output_is_rc4(self):
        rc, out, err = cli("--generate", "50", "--seed", "1",
                           "--output", "/nonexistent-dir-xyz/out.svg")
        self.assertEqual(rc, 4)
        self.assertEqual(out, "")
        self.assertIn("cannot write", err)

    def test_empty_grid_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "oob.json"
            p.write_text(json.dumps({"series": [{"name": "a",
                                                 "values": [1.0, 2.0]}]}))
            rc, _, err = cli("--input", str(p), "--edges", "100,200,300")
            self.assertEqual(rc, 3)
            self.assertIn("no values fall inside", err)

    def test_output_passes_the_contrast_checker(self):
        check = HERE.parent / "scripts" / "check_svg_contrast.py"
        if not check.exists():
            self.skipTest("contrast checker absent")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h.svg"
            rc, _, _ = cli("--generate", "500", "--seed", "7", "--output", str(p))
            self.assertEqual(rc, 0)
            proc = subprocess.run([sys.executable, str(check), "--root", d],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
