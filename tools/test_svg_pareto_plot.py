#!/usr/bin/env python3
"""Tests for tools/svg_pareto_plot.py (W487).

Behaviour only: the dominance laws, layer assignment, knee geometry,
aggregation-before-dominance, axis scaling, the accessibility shape the
repo's own auditors check, determinism, the gate matrix and the CLI exit
codes. No source-text assertions, no mock echoes.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import svg_pareto_plot as pp  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"
RUN = [sys.executable, str(HERE / "svg_pareto_plot.py")]

# A hand-built set that exercises every relation at once:
#   fast-good (a) dominates slow-bad (d); b/c tie-free frontier corners;
#   e duplicates a's quality at higher latency (dominated by a only).
PTS = [
    {"label": "a", "latency_ms": 40.0, "quality": 0.90, "family": "x",
     "n_runs": 1},
    {"label": "b", "latency_ms": 90.0, "quality": 0.95, "family": "y",
     "n_runs": 1},
    {"label": "c", "latency_ms": 300.0, "quality": 0.97, "family": "x",
     "n_runs": 1},
    {"label": "d", "latency_ms": 200.0, "quality": 0.60, "family": "z",
     "n_runs": 1},
    {"label": "e", "latency_ms": 120.0, "quality": 0.55, "family": None,
     "n_runs": 1},
]


def cli(*args, stdin=None):
    proc = subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


def model_of(points, **kw):
    filled = [{"family": None, "n_runs": 1, **p} for p in points]
    return pp.build_model(filled, **kw)


def bsvg(m, **kw):
    kw.setdefault("title", "t")
    kw.setdefault("id_prefix", "tt")
    kw.setdefault("width", 900)
    kw.setdefault("height", 560)
    kw.setdefault("x_scale", "log")
    return pp.build_svg(m, **kw)


def svg_of(points, **kw):
    return bsvg(model_of(points), **kw)


# ------------------------------------------------------------------ laws L1-L3


class TestDominance(unittest.TestCase):
    def test_strictly_better_dominatea(self):
        a = {"latency_ms": 10.0, "quality": 0.9}
        b = {"latency_ms": 20.0, "quality": 0.5}
        self.assertTrue(pp.dominates(a, b))
        self.assertFalse(pp.dominates(b, a))

    def test_equal_on_one_axis_still_dominates(self):
        a = {"latency_ms": 10.0, "quality": 0.9}
        b = {"latency_ms": 10.0, "quality": 0.5}
        self.assertTrue(pp.dominates(a, b))

    def test_l2_identical_pair_never_dominates(self):
        p = {"latency_ms": 10.0, "quality": 0.9}
        q = {"latency_ms": 10.0, "quality": 0.9}
        self.assertFalse(pp.dominates(p, q))
        self.assertFalse(pp.dominates(q, p))

    def test_tradeoff_neither_way(self):
        fast = {"latency_ms": 10.0, "quality": 0.5}
        good = {"latency_ms": 90.0, "quality": 0.9}
        self.assertFalse(pp.dominates(fast, good))
        self.assertFalse(pp.dominates(good, fast))

    def test_dominance_is_transitive_on_the_sample(self):
        recs = [{"latency_ms": ms, "quality": q, "label": lbl}
                for lbl, ms, q in (("p", 5, .99), ("q", 15, .8),
                                   ("r", 30, .4))]
        self.assertTrue(pp.dominates(recs[0], recs[2]))
        self.assertTrue(pp.dominates(recs[1], recs[2]))

    def test_best_dominator_prefers_lowest_latency(self):
        target = {"latency_ms": 500.0, "quality": 0.1}
        pool = [{"label": "slowish", "latency_ms": 300.0, "quality": 0.5},
                {"label": "fastest", "latency_ms": 12.0, "quality": 0.6},
                {"label": "mid", "latency_ms": 90.0, "quality": 0.4}]
        self.assertEqual(pp.best_dominator(target, pool), "fastest")

    def test_best_dominator_none_when_frontier_only(self):
        target = {"label": "t", "latency_ms": 1.0, "quality": 0.99}
        self.assertIsNone(pp.best_dominator(target, PTS))


class TestLayers(unittest.TestCase):
    def test_layer_one_matches_manual_frontier(self):
        m = model_of(PTS)
        self.assertEqual(sorted(m["frontier"]), ["a", "b", "c"])
        self.assertEqual(m["n_layers"], 2)
        self.assertEqual(m["layer_sizes"][0], 3)

    def test_every_point_gets_exactly_one_layer(self):
        m = model_of(PTS, layer_limit=0)
        by_layer = {}
        for r in m["rows"]:
            self.assertIsInstance(r["layer"], int)
            self.assertGreaterEqual(r["layer"], 1)
            by_layer.setdefault(r["layer"], []).append(r["label"])
        self.assertEqual(sorted(by_layer), list(range(1, m["n_layers"] + 1)))
        self.assertEqual(sum(len(v) for v in by_layer.values()), len(PTS))
    def test_layer_k_point_is_dominated_by_layer_k_minus_one(self):
        # LAW L3: iterated dominance — every non-frontier row names a real
        # strictly-better dominator from some earlier layer.
        m = model_of(PTS)
        by_label = {r["label"]: r for r in m["rows"]}
        for r in m["rows"]:
            if r["on_frontier"]:
                continue
            dom = by_label[r["dominated_by"]]
            self.assertLess(dom["layer"], r["layer"])
            self.assertLessEqual(dom["latency_ms"], r["latency_ms"])
            self.assertGreaterEqual(dom["quality"], r["quality"])

    def test_ties_share_one_layer(self):
        twinned = [
            {"label": "t1", "latency_ms": 50.0, "quality": 0.8},
            {"label": "t2", "latency_ms": 50.0, "quality": 0.8},
        ]
        m = model_of(twinned)
        self.assertEqual(m["n_layers"], 1)
        self.assertEqual(sorted(m["frontier"]), ["t1", "t2"])

    def test_three_layers_from_nested_pareto(self):
        stair = [{"label": "L1", "latency_ms": 10.0, "quality": 0.9},
                 {"label": "L2", "latency_ms": 20.0, "quality": 0.8},
                 {"label": "L3", "latency_ms": 30.0, "quality": 0.7},
                 {"label": "L4", "latency_ms": 40.0, "quality": 0.6}]
        m = model_of(stair)
        self.assertEqual(m["n_layers"], 4)
        self.assertEqual(m["layer_sizes"], [1, 1, 1, 1])

    def test_dominated_by_field_never_points_to_frontier_row(self):
        m = model_of(PTS)
        for r in m["rows"]:
            if r["on_frontier"]:
                self.assertIsNone(r["dominated_by"])

    def test_layer_numbers_match_iterated_removal(self):
        m = model_of([
            {"label": "L1", "latency_ms": 10.0, "quality": 0.9},
            {"label": "L2", "latency_ms": 20.0, "quality": 0.8}])
        rows = {r["label"]: r["layer"] for r in m["rows"]}
        self.assertEqual(rows, {"L1": 1, "L2": 2})

    def test_frontier_rows_listed_latency_ascending(self):
        m = model_of(PTS)
        front = {r["label"]: r for r in m["rows"] if r["on_frontier"]}
        lats = [front[name]["latency_ms"] for name in m["frontier"]]
        self.assertEqual(lats, sorted(lats))
        self.assertEqual(sorted(front), sorted(m["frontier"]))


# ------------------------------------------------------------------ law L4


class TestKnee(unittest.TestCase):
    FRONT = [{"label": "f1", "latency_ms": 10.0, "quality": 0.50},
             {"label": "f2", "latency_ms": 50.0, "quality": 0.55},
             {"label": "f3", "latency_ms": 100.0, "quality": 0.85},
             {"label": "f4", "latency_ms": 400.0, "quality": 0.90}]

    def test_interior_only(self):
        k = pp.knee_point(self.FRONT)
        self.assertIn(k["label"], {"f2", "f3"})

    def test_max_perpendicular_distance_raw(self):
        # Hand math in raw space: u,v normalisation then |u-v|/sqrt(2).
        k = pp.knee_point(self.FRONT, space="raw")
        u = (50.0 - 10.0) / (400.0 - 10.0)
        v = (0.55 - 0.50) / (0.90 - 0.50)
        d2 = abs(u - v) / math.sqrt(2)
        u3 = (100.0 - 10.0) / (400.0 - 10.0)
        v3 = (0.85 - 0.50) / (0.90 - 0.50)
        d3 = abs(u3 - v3) / math.sqrt(2)
        self.assertGreater(d3, d2)
        self.assertEqual(k["label"], "f3")
        self.assertAlmostEqual(k["distance"], d3)
        self.assertAlmostEqual(k["u"], u3)
        self.assertAlmostEqual(k["v"], v3)

    def test_log_space_can_move_the_knee(self):
        # g2 is a near-vertical jump at almost g1's speed: far off the chord
        # in log space, closer to the diagonal in raw ms. g3 is the reverse.
        front = [{"label": "g1", "latency_ms": 10.0, "quality": 0.10},
                 {"label": "g2", "latency_ms": 11.0, "quality": 0.60},
                 {"label": "g3", "latency_ms": 150.0, "quality": 0.71},
                 {"label": "g4", "latency_ms": 2000.0, "quality": 0.73}]
        self.assertEqual(pp.knee_point(front, space="raw")["label"], "g3")
        self.assertEqual(pp.knee_point(front, space="log")["label"], "g2")

    def test_two_points_null(self):
        self.assertIsNone(pp.knee_point(self.FRONT[:2]))

    def test_flat_quality_span_null(self):
        flat = [{"label": f"p{i}", "latency_ms": 10.0 * (i + 1),
                 "quality": 0.5} for i in range(4)]
        self.assertIsNone(pp.knee_point(flat))

    def test_log_space_needs_positive_spread(self):
        # identical endpoint latencies -> no log span
        same = [{"label": "s1", "latency_ms": 10.0, "quality": 0.2},
                {"label": "s2", "latency_ms": 10.0, "quality": 0.5},
                {"label": "s3", "latency_ms": 10.0, "quality": 0.9}]
        self.assertIsNone(pp.knee_point(same, space="log"))

    def test_model_carries_space_matching_axis_choice(self):
        m = model_of(PTS, knee_space="raw")
        self.assertEqual(m["knee"]["space"], "raw")
        m2 = model_of(PTS, knee_space="log")
        self.assertEqual(m2["knee"]["space"], "log")

    def test_distance_bounded_by_half_diagonal(self):
        k = pp.knee_point(self.FRONT)
        self.assertLessEqual(k["distance"], math.sqrt(2) / 2 + 1e-12)


# ------------------------------------------------------------------ law L5


class TestAggregate(unittest.TestCase):
    REPS = [
        {"label": "m", "latency_ms": 10.0, "quality": 0.5, "family": "f"},
        {"label": "m", "latency_ms": 20.0, "quality": 0.7, "family": "f"},
        {"label": "m", "latency_ms": 30.0, "quality": 0.6, "family": "f"},
        {"label": "o", "latency_ms": 25.0, "quality": 0.9, "family": "g"},
    ]

    def _agg(self, how):
        pts, runs = pp.aggregate([dict(r) for r in self.REPS], how)
        return {p["label"]: p for p in pts}, runs

    def test_median_default(self):
        by, runs = self._agg("median")
        self.assertEqual(by["m"]["latency_ms"], 20.0)
        self.assertEqual(by["m"]["quality"], 0.6)
        self.assertEqual(runs["m"], 3)
        self.assertEqual(runs["o"], 1)

    def test_min_and_maxReducers(self):
        lo, _ = self._agg("min")
        hi, _ = self._agg("max")
        self.assertEqual(lo["m"]["latency_ms"], 10.0)
        self.assertEqual(hi["m"]["latency_ms"], 30.0)

    def test_mean(self):
        by, _ = self._agg("mean")
        self.assertAlmostEqual(by["m"]["latency_ms"], 20.0)

    def test_even_count_median_interpolates(self):
        by, _ = self._agg("median")
        self.assertIn("o", by)
        self.assertEqual(by["o"]["latency_ms"], 25.0)
        pair, _ = pp.aggregate(
            [{"label": "z", "latency_ms": 4.0, "quality": 0.1, "family": None},
             {"label": "z", "latency_ms": 9.0, "quality": 0.2, "family": None}],
            "median")
        self.assertEqual(pair[0]["latency_ms"], 6.5)

    def test_aggregation_happens_before_dominance(self):
        # One 3-run model must be a single competitor, not three.
        pts, _ = self._agg("median")
        pts = sorted(pts.values(), key=lambda p: p["label"])
        m = model_of(pts)
        self.assertEqual(m["n_records"], 2)
        self.assertEqual(sorted(m["frontier"]), ["m", "o"])

    def test_family_first_non_null(self):
        by, _ = self._agg("median")
        self.assertEqual(by["m"]["family"], "f")
        self.assertEqual(by["o"]["family"], "g")

    def test_n_runs_survives_into_rows(self):
        pts, runs = pp.aggregate([dict(r) for r in self.REPS], "median")
        m = pp.build_model(pts, runs=runs)
        row = next(r for r in m["rows"] if r["label"] == "m")
        self.assertEqual(row["n_runs"], 3)


# ------------------------------------------------------------- law L6 axes


class TestAxes(unittest.TestCase):
    def test_log_span_padding(self):
        lo, hi = pp._span_log(100.0, 100.0)
        self.assertLess(lo, 100.0)
        self.assertGreater(hi, 100.0)

    def test_log_span_orders_wide_range(self):
        lo, hi = pp._span_log(30.0, 1200.0)
        self.assertLess(lo, 30.0)
        self.assertGreater(hi, 1200.0)

    def test_linear_degenerate_pad(self):
        lo, hi = pp._span_linear(5.0, 5.0)
        self.assertAlmostEqual(lo, 4.45)
        self.assertAlmostEqual(hi, 5.55)

    def test_log_ticks_decades_and_mantissas(self):
        t = pp.log_ticks(20.0, 900.0)
        self.assertIn(100.0, t)
        self.assertIn(200.0, t)
        self.assertIn(500.0, t)
        self.assertTrue(all(x > 0 for x in t))
        self.assertTrue(min(t) <= 20.0 or math.isclose(min(t), 20.0))
        self.assertEqual(t, sorted(t))

    def test_nice_ticks_sorted_inside_span(self):
        t = pp.nice_ticks(0.1, 0.9)
        self.assertEqual(t, sorted(t))
        self.assertTrue(all(0.1 - 1e-9 <= x <= 0.9 + 1e-9 for x in t))

    def test_log_svg_positions_monotone_in_latency(self):
        svg = svg_of(PTS, x_scale="log")
        root = ET.fromstring(svg)
        marks = [(float(e.get("cx") if e.get("cx") else e.get("x")),
                  float(e.get("data-latency-ms")))
                 for e in root.iter() if e.get("data-latency-ms")]
        self.assertEqual(len(marks), len(PTS))
        marks.sort(key=lambda t: t[1])
        pxs = [x for x, _ in marks]
        self.assertEqual(pxs, sorted(pxs))

    def test_linear_mode_labels(self):
        svg = svg_of(PTS, x_scale="linear")
        self.assertIn("latency (ms) &#8594; slower", svg)
        self.assertNotIn("log)", svg)

    def test_log_mode_labels(self):
        svg = svg_of(PTS, x_scale="log")
        self.assertIn("latency (ms, log)", svg)


# ------------------------------------------------------- law L7 + palette


class TestEncoding(unittest.TestCase):
    def setUp(self):
        self.svg = svg_of(PTS)
        self.root = ET.fromstring(self.svg)

    def test_frontier_circles_dominated_rects(self):
        circles = [e.get("data-label") for e in self.root.iter(NS + "circle")
                   if e.get("data-label")]
        rects = [e.get("data-label") for e in self.root.iter(NS + "rect")
                 if e.get("data-label")]
        self.assertEqual(sorted(circles), ["a", "b", "c"])
        self.assertEqual(sorted(rects), ["d", "e"])

    def test_frontier_polyline_present(self):
        pl = [e for e in self.root.iter(NS + "polyline")
              if e.get("data-role") == "pareto-frontier"]
        self.assertEqual(len(pl), 1)
        self.assertEqual(len(pl[0].get("points").split()), 3)

    def test_legend_states_shapes_as_text(self):
        texts = "".join(e.text or "" for e in self.root.iter(NS + "text"))
        self.assertIn("frontier (layer 1)", texts)
        self.assertIn("dominated", texts)

    def test_marks_carry_layer_and_metrics_as_data(self):
        seen = set()
        for e in self.root.iter():
            if e.get("data-label") in {"a", "d"} and \
                    e.tag in (NS + "circle", NS + "rect"):
                seen.add(e.get("data-label"))
                self.assertEqual(e.get("data-layer"),
                                 "1" if e.get("data-label") == "a" else "2")
                self.assertTrue(e.get("data-latency-ms"))
                self.assertTrue(e.get("data-quality"))
        self.assertEqual(seen, {"a", "d"})

    def test_frontier_colour_token_matches_palette(self):
        # docs/chart-palette-a11y.md §2 fixed frontier hue
        self.assertEqual(pp.FRONTIER, "#3fb950")

    def test_background_contrast_above_aa_for_small_text(self):
        ratio = pp.contrast_ratio("#0d1117", "#f85149")
        self.assertGreater(ratio, 4.5)

    def test_rel_luminance_endpoints(self):
        self.assertAlmostEqual(pp.rel_luminance("#000000"), 0.0, places=9)
        self.assertAlmostEqual(pp.rel_luminance("#ffffff"), 1.0, places=9)

    def test_contrast_ratio_symmetric(self):
        self.assertAlmostEqual(
            pp.contrast_ratio("#3fb950", "#0d1117"),
            pp.contrast_ratio("#0d1117", "#3fb950"))


# ------------------------------------------------------ law L8 accessibility


class TestAccessibility(unittest.TestCase):
    def setUp(self):
        self.svg = svg_of(PTS)
        self.root = ET.fromstring(self.svg)

    def test_root_role_and_aria(self):
        self.assertEqual(self.root.get("role"), "img")
        self.assertTrue(self.root.get("aria-label").strip())
        self.assertTrue(self.root.get("aria-describedby"))

    def test_describedby_resolves_and_is_not_the_name(self):
        did = self.root.get("aria-describedby")
        desc = next(e for e in self.root.iter(NS + "desc") if e.get("id") == did)
        self.assertGreater(len("".join(desc.itertext()).strip()), 120)
        self.assertNotEqual(desc.get("id"), self.root.get("aria-labelledby"))
        self.assertIsNone(self.root.get("aria-labelledby"))

    def test_every_record_appears_as_table_text(self):
        table = next(g for g in self.root.iter(NS + "g")
                     if (g.get("class") or "").startswith("data-table"))
        blob = " ".join(e.text or "" for e in table.iter(NS + "text"))
        for p in PTS:
            self.assertIn(p["label"], blob)
            self.assertIn(pp._fmt_q(p["quality"]), blob)
        self.assertIn("FRONTIER", blob)
        self.assertIn("dominated", blob.lower())

    def test_no_script_element(self):
        self.assertEqual(list(self.root.iter(NS + "script")), [])

    def test_marks_have_title_children(self):
        for e in self.root.iter():
            if e.get("data-label") and e.tag in (NS + "circle", NS + "rect"):
                t = next(iter(e), None)
                self.assertIsNotNone(t)
                self.assertTrue((t.text or "").strip())

    def test_no_nan_or_infinity_in_markup(self):
        for bad in ("nan", "inf", "NaN"):
            self.assertNotIn(bad, self.svg)

    def test_width_height_viewbox_consistent(self):
        vb = self.root.get("viewBox").split()
        self.assertEqual(float(self.root.get("width")), float(vb[2]))
        self.assertEqual(float(self.root.get("height")), float(vb[3]))

    def test_html_escape_on_label(self):
        weird = model_of([{"label": '<b x="1">', "latency_ms": 10.0,
                           "quality": 0.5}])
        svg = bsvg(weird, title="t & co", id_prefix="e")
        self.assertNotIn("<b x=", svg)
        self.assertIn("&lt;b", svg)

    def test_knee_is_annotated_in_text(self):
        big = model_of([
            {"label": "k1", "latency_ms": 10.0, "quality": 0.30},
            {"label": "k2", "latency_ms": 60.0, "quality": 0.85},
            {"label": "k3", "latency_ms": 120.0, "quality": 0.88},
            {"label": "k4", "latency_ms": 600.0, "quality": 0.92},
        ], knee_space="raw")
        svg = bsvg(big, title="t", id_prefix="k")
        self.assertIn("knee", svg)


# ---------------------------------------------- audit_svg catches real breaks


class TestAudit(unittest.TestCase):
    def test_clean_output_passes(self):
        m = model_of(PTS)
        svg = bsvg(m, id_prefix="a")
        self.assertEqual(pp.audit_svg(svg, m), [])

    def test_detects_missing_script_ban(self):
        m = model_of(PTS)
        svg = bsvg(m, id_prefix="a")
        injected = svg.replace("<desc", '<script>alert(1)</script><desc', 1)
        self.assertTrue(any("script" in x for x in pp.audit_svg(injected, m)))

    def test_detects_dangling_describedby(self):
        m = model_of(PTS)
        svg = bsvg(m, id_prefix="a")
        broken = svg.replace('id="a-d"', 'id="elsewhere"', 1)
        self.assertTrue(any("describedby" in x for x in pp.audit_svg(broken, m)))

    def test_detects_missing_mark(self):
        m = model_of(PTS)
        svg = bsvg(m, id_prefix="a")
        gone = re.sub(r'<circle[^>]*data-label="a".*?</circle>', '',
                      svg, count=1, flags=re.S)
        self.assertNotEqual(gone, svg)
        issues = pp.audit_svg(gone, m)
        self.assertTrue(any("without a mark" in x for x in issues))

    def test_detects_viewbox_break(self):
        m = model_of(PTS)
        svg = bsvg(m, id_prefix="a")
        bad = svg.replace('viewBox="0 0 900 560"', 'viewBox="0 0 900"', 1)
        self.assertTrue(any("viewBox" in x for x in pp.audit_svg(bad, m)))

    def test_zero_origin_viewbox_still_valid(self):
        m = model_of(PTS)
        svg = bsvg(m, id_prefix="a")
        self.assertFalse(any("viewBox" in x for x in pp.audit_svg(svg, m)))


# ------------------------------------------------------------------ L9, L10


class TestDeterminism(unittest.TestCase):
    def test_bytes_identical_across_calls(self):
        a = svg_of(PTS)
        b = svg_of([dict(p) for p in reversed(PTS)])
        self.assertEqual(a, b)

    def test_json_identical(self):
        ra = json.dumps(model_of(PTS), sort_keys=False)
        rb = json.dumps(model_of([dict(p) for p in reversed(PTS)]))
        self.assertEqual(ra, rb)


class TestParseShapes(unittest.TestCase):
    def test_bare_single_record(self):
        recs = pp.parse_records({"label": "s", "latency_ms": 12.5,
                                 "quality": 88})
        self.assertEqual(recs[0]["quality"], 0.88)

    def test_wrapper_object(self):
        recs = pp.parse_records({"records": [
            {"model": "w", "p50_ms": 30, "score": 0.42}]})
        self.assertEqual(recs[0]["label"], "w")
        self.assertEqual(recs[0]["quality"], 0.42)

    def test_percent_quality_rescaled(self):
        recs = pp.parse_records([{"label": "p", "latency_ms": 5,
                                  "quality": 97.5}])
        self.assertAlmostEqual(recs[0]["quality"], 0.975)

    def test_zero_latency_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records([{"label": "z", "latency_ms": 0, "quality": 0.5}])

    def test_negative_latency_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records([{"label": "n", "latency_ms": -3, "quality": 0.5}])

    def test_out_of_range_quality_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records([{"label": "q", "latency_ms": 5, "quality": 150}])

    def test_nan_quality_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records([{"label": "v", "latency_ms": 5,
                               "quality": float("nan")}])

    def test_empty_list_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records([])

    def test_scalar_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records(42)

    def test_record_array_of_strings_rejected(self):
        with self.assertRaises(pp.InputError):
            pp.parse_records(["nope"])


class TestCli(unittest.TestCase):
    def test_svg_stdout(self):
        rc, out, err = cli("--generate", "8", "--seed", "2", "--check")
        self.assertEqual((rc, err.strip()), (0, ""))
        self.assertEqual(out.strip(), "CHECK OK")

    def test_deterministic_cli_bytes(self):
        r1 = cli("--generate", "8", "--seed", "2")[1]
        r2 = cli("--generate", "8", "--seed", "2")[1]
        self.assertEqual(r1, r2)

    def test_json_shape(self):
        rc, out, _ = cli("--generate", "9", "--seed", "4", "--json")
        self.assertEqual(rc, 0)
        d = json.loads(out)
        self.assertEqual(d["schema"], pp.SCHEMA)
        self.assertEqual(len(d["laws"]), 10)
        self.assertEqual(d["n_records"], d["n_frontier"] + d["n_dominated"])

    def test_markdown_table(self):
        rc, out, _ = cli("--generate", "12", "--seed", "5", "--markdown")
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("| layer |"))
        self.assertEqual(out.count("\n| 1 |"), len(
            json.loads(cli("--generate", "12", "--seed", "5", "--json")[1])
            ["frontier"]))

    def test_rc2_usage_errors(self):
        cases = [
            ("--generate", "0"),
            ("--generate", "5", "--width", "10"),
            ("--generate", "5", "--layer-limit", "-1"),
            ("--generate", "5", "--id", "  "),
            ("--generate", "5", "--x-scale", "sqrt"),
        ]
        for args in cases:
            rc, _, err = cli(*args)
            self.assertEqual(rc, 2, args)
            self.assertTrue("ERROR:" in err or "error:" in err, (args, err))

    def test_rc3_input_errors(self):
        rc, _, _ = cli(stdin="not json\n")
        self.assertEqual(rc, 3)
        rc, _, _ = cli(stdin="[]")
        self.assertEqual(rc, 3)

    def test_rc1_require_frontier_pass_and_fail(self):
        data = json.dumps([
            {"label": "keep", "latency_ms": 10, "quality": 0.9},
            {"label": "drop", "latency_ms": 20, "quality": 0.5}]) + "\n"
        rc, _, _ = cli("--require-frontier", "keep", "--check", stdin=data)
        self.assertEqual(rc, 0)
        rc, _, err = cli("--require-frontier", "drop", "--check", stdin=data)
        self.assertEqual(rc, 1)
        self.assertIn("gate:", err)

    def test_rc1_max_dominated(self):
        data = "\n".join(json.dumps(
            {"label": f"m{i}", "latency_ms": 10 + i, "quality": 0.9 - 0.05 * i})
            for i in range(8))
        rc, _, _ = cli("--max-dominated", "1", "--check", stdin=data)
        self.assertEqual(rc, 1)
        rc2, _, _ = cli("--max-dominated", "99", "--check", stdin=data)
        self.assertEqual(rc2, 0)

    def test_rc1_min_frontier(self):
        data = json.dumps([{"label": "a", "latency_ms": 5, "quality": 0.9},
                           {"label": "b", "latency_ms": 9, "quality": 0.5}])
        rc, _, _ = cli("--min-frontier", "5", "--check", stdin=data)
        self.assertEqual(rc, 1)

    def test_rc1_strict_duplicates(self):
        data = json.dumps([{"label": "a", "latency_ms": 5, "quality": 0.9},
                           {"label": "b", "latency_ms": 5, "quality": 0.9}])
        rc, _, _ = cli("--strict-duplicates", "--check", stdin=data)
        self.assertEqual(rc, 1)

    def test_out_file_created(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sub" / "chart.svg"
            rc, _, _ = cli("--generate", "6", "--seed", "1", "--out", str(p))
            self.assertEqual(rc, 0)
            self.assertIn("<svg", p.read_text())

    def test_input_file_jsonl(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "in.jsonl"
            f.write_text(json.dumps({"label": "a", "latency_ms": 3,
                                     "quality": 0.4}) + "\n")
            rc, out, _ = cli("--input", str(f), "--json")
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["n_records"], 1)

    def test_layer_limit_trims_plot(self):
        data = "\n".join(json.dumps(
            {"label": f"s{i}", "latency_ms": 10 * (i + 1),
             "quality": 0.9 - 0.1 * i}) for i in range(6))
        rc, out, _ = cli("--layer-limit", "2", "--json", stdin=data)
        self.assertEqual(rc, 0)
        d = json.loads(out)
        self.assertLessEqual(len(d["plotted"]), sum(d["layer_sizes"][:2]))
        self.assertEqual(d["n_records"], 6)

    def test_aggregate_min_cli(self):
        data = "\n".join(json.dumps(
            {"label": "m", "latency_ms": ms, "quality": 0.5})
            for ms in (10, 20, 30))
        rc, out, _ = cli("--aggregate", "min", "--json", stdin=data)
        self.assertEqual(rc, 0)
        d = json.loads(out)
        self.assertEqual(d["rows"][0]["latency_ms"], 10.0)

    def test_no_table_flag(self):
        rc, out, _ = cli("--generate", "6", "--no-table")
        self.assertEqual(rc, 0)
        self.assertNotIn('class="data-table"', out)

    def test_transparent_flag_drops_background(self):
        rc, opaque, _ = cli("--generate", "5", "--seed", "1")
        rc2, clear, _ = cli("--generate", "5", "--seed", "1", "--transparent")
        self.assertEqual((rc, rc2), (0, 0))
        self.assertNotEqual(opaque, clear)

    def test_version(self):
        rc, out, _ = cli("--version")
        self.assertEqual(rc, 0)
        self.assertIn(pp.VERSION, out)

    def test_check_blocks_on_gate(self):
        data = json.dumps([{"label": "a", "latency_ms": 5, "quality": 0.9},
                           {"label": "b", "latency_ms": 9, "quality": 0.5}])
        rc, out, _ = cli("--require-frontier", "ghost", "--check", stdin=data)
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
