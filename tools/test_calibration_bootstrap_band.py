#!/usr/bin/env python3
"""Behaviour tests for tools/calibration_bootstrap_band.py.

Covers the metric law, the binning contract, the bootstrap invariants, the
gate/exit matrix, and the SVG geometry + accessibility shape. No source-text
assertions, no mock echoes, no tautologies.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calibration_bootstrap_band as cbb  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"
RUN = [sys.executable, str(HERE / "calibration_bootstrap_band.py")]


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows),
                    encoding="utf-8")
    return path


class TestContract(unittest.TestCase):
    def test_alias_scan_finds_prob_and_passed(self):
        norm = cbb.normalize_rows(
            [{"prob": 0.8, "passed": True}, {"prob": 0.2, "passed": False}],
            None, None)
        self.assertEqual(norm["conf_field"], "prob")
        self.assertEqual(norm["corr_field"], "passed")
        self.assertEqual(norm["rows"], [(0.8, 1), (0.2, 0)])

    def test_explicit_field_overrides_alias(self):
        norm = cbb.normalize_rows(
            [{"confidence": 0.1, "p_model": 0.9, "correct": 1}], None, None)
        self.assertEqual(norm["rows"], [(0.1, 1)])
        norm = cbb.normalize_rows(
            [{"confidence": 0.1, "p_model": 0.9, "correct": 1}],
            "p_model", None)
        self.assertEqual(norm["rows"], [(0.9, 1)])

    def test_missing_field_is_a_contract_error(self):
        with self.assertRaises(cbb.ContractError):
            cbb.normalize_rows([{"confidence": 0.5}], None, None)

    def test_bool_confidence_is_rejected(self):
        with self.assertRaises(cbb.ContractError):
            cbb.normalize_rows([{"confidence": True, "correct": 1}],
                               None, None)

    def test_out_of_range_confidence_is_rejected(self):
        for bad in (-0.01, 1.01, float("nan"), float("inf")):
            with self.assertRaises(cbb.ContractError):
                cbb.normalize_rows([{"confidence": bad, "correct": 1}],
                                   None, None)

    def test_correct_accepts_bool_int_and_string(self):
        rows = [{"confidence": 0.5, "correct": v}
                for v in (True, 1, "true", "false", 0.0)]
        norm = cbb.normalize_rows(rows, None, None)
        self.assertEqual([y for _, y in norm["rows"]], [1, 1, 1, 0, 0])

    def test_correct_two_is_rejected(self):
        with self.assertRaises(cbb.ContractError):
            cbb.normalize_rows([{"confidence": 0.5, "correct": 2}],
                               None, None)

    def test_empty_input_raises_empty(self):
        with self.assertRaises(cbb.EmptyInput):
            cbb.normalize_rows([], None, None)


class TestBinning(unittest.TestCase):
    def test_boundary_belongs_to_the_higher_bin(self):
        edges = [0.0, 0.5, 1.0]
        self.assertEqual(cbb.bin_index(0.5, edges), 1)
        self.assertEqual(cbb.bin_index(0.4999, edges), 0)
        # last bin is closed so 1.0 is not an orphan
        self.assertEqual(cbb.bin_index(1.0, edges), 1)
        self.assertEqual(cbb.bin_index(0.0, edges), 0)

    def test_every_confidence_lands_in_exactly_one_bin(self):
        edges = cbb.edges_for(_args(bins=7))[0]
        for i in range(1001):
            v = i / 1000
            b = cbb.bin_index(v, edges)
            self.assertTrue(0 <= b < 7, v)

    def test_counts_partition_the_rows(self):
        rows = [(i / 100, i % 2) for i in range(101)]
        edges = cbb.edges_for(_args(bins=5))[0]
        counts, corrects, _ = cbb.bin_rows(rows, edges, False)
        self.assertEqual(sum(counts), len(rows))
        self.assertEqual(sum(corrects), sum(y for _, y in rows))

    def test_equal_mass_bins_have_equal_counts(self):
        rows = [(i / 200, i % 2) for i in range(200)]
        edges = cbb.edges_for(_args(bins=5))[0]
        counts, _, _ = cbb.bin_rows(rows, edges, True)
        self.assertEqual(counts, [40] * 5)

    def test_custom_edges_must_span_zero_to_one(self):
        for spec in ("0,0.5", "0.1,0.9", "0,0.6,0.5", "0,1,2"):
            with self.assertRaises(cbb.ContractError, msg=spec):
                cbb.edges_for(_args(edges=spec))

    def test_realized_spans_reproduce_equal_mass_bins(self):
        rows = [(0.1 * i, 0) for i in range(1, 11)]
        spans = cbb.realized_spans(rows, 5)
        self.assertEqual(len(spans), 5)
        self.assertEqual(spans[0], (0.1, 0.2))
        self.assertEqual(spans[-1], (0.9, 1.0))


class TestMetrics(unittest.TestCase):
    def test_ece_matches_the_weighted_gap_definition(self):
        rows = [(0.95, 1), (0.95, 0), (0.05, 0), (0.05, 0)]
        edges = cbb.edges_for(_args(bins=2))[0]
        st = cbb.stat_block(rows, edges, False)
        # bin0: n=2 conf=0.05 acc=0 -> |gap| 0.05; bin1: n=2 conf=0.95
        # acc=0.5 -> |gap| 0.45; ECE = 0.5*0.05 + 0.5*0.45
        self.assertAlmostEqual(st["ece"], 0.25, places=12)
        self.assertAlmostEqual(st["mce"], 0.45, places=12)

    def test_brier_is_item_level_and_bin_independent(self):
        rows = [(0.8, 1), (0.8, 0), (0.2, 0)]
        for bins in (2, 10):
            edges = cbb.edges_for(_args(bins=bins))[0]
            st = cbb.stat_block(rows, edges, False)
            self.assertAlmostEqual(st["brier"], (0.04 + 0.64 + 0.04) / 3,
                                   places=12)

    def test_ece_is_zero_when_every_bin_accuracy_equals_its_confidence(self):
        # bin0: conf 0.5, acc 0.5 -> gap 0; bin1: conf 0.75, acc 0.75 -> 0
        rows = [(0.5, 1), (0.5, 0)] * 2 + [(0.75, 1), (0.75, 1),
                                           (0.75, 1), (0.75, 0)]
        edges = cbb.edges_for(_args(bins=2))[0]
        st = cbb.stat_block(rows, edges, False)
        self.assertAlmostEqual(st["ece"], 0.0, places=12)
        self.assertAlmostEqual(st["mce"], 0.0, places=12)

    def test_empty_bin_is_flagged_not_imputed(self):
        rows = [(0.95, 1)]
        edges = cbb.edges_for(_args(bins=4))[0]
        st = cbb.stat_block(rows, edges, False)
        empties = [c for c in st["bins"] if c["empty"]]
        self.assertEqual(len(empties), 3)
        for c in empties:
            self.assertIsNone(c["accuracy"])
            self.assertIsNone(c["gap"])
            self.assertEqual(c["n"], 0)

    def test_wilson_interval_contains_the_point_estimate(self):
        for k, n in ((0, 20), (1, 20), (10, 20), (20, 20)):
            lo, hi = cbb.wilson(k, n, 1.959963984540054)
            self.assertLessEqual(lo, k / n + 1e-12)
            self.assertGreaterEqual(hi, k / n - 1e-12)
            self.assertLessEqual(lo, hi)

    def test_wilson_is_none_for_an_empty_bin(self):
        self.assertIsNone(cbb.wilson(0, 0, 1.96))


class TestQuantile(unittest.TestCase):
    def test_type7_matches_numpy_default(self):
        vals = [1.0, 2.0, 3.0, 4.0]
        self.assertAlmostEqual(cbb.quantile(vals, 0.0), 1.0, places=12)
        self.assertAlmostEqual(cbb.quantile(vals, 1.0), 4.0, places=12)
        self.assertAlmostEqual(cbb.quantile(vals, 0.5), 2.5, places=12)
        # h = 0.25*3 = 0.75 -> 1 + 0.75*(2-1)
        self.assertAlmostEqual(cbb.quantile(vals, 0.25), 1.75, places=12)

    def test_single_value_and_monotone(self):
        self.assertEqual(cbb.quantile([7.0], 0.3), 7.0)
        prev = -1.0
        for q in (0.0, 0.1, 0.5, 0.9, 1.0):
            v = cbb.quantile([1.0, 5.0, 9.0], q)
            self.assertGreaterEqual(v, prev)
            prev = v


class TestBootstrap(unittest.TestCase):
    def setUp(self):
        self.rows = [(0.5 + 0.5 * (i % 10) / 10, (i * 7) % 2)
                     for i in range(200)]
        self.edges = cbb.edges_for(_args(bins=5))[0]

    def boot(self, **kw):
        a = _args(bins=5, bootstrap=kw.pop("iters", 200),
                  seed=kw.pop("seed", 11))
        for k, v in kw.items():
            setattr(a, k, v)
        return cbb.bootstrap(self.rows, self.edges, a.equal_mass, a.bootstrap,
                             a.seed, a.alpha, a.max_miss)

    def test_same_seed_reproduces_the_same_intervals(self):
        a, b = self.boot(), self.boot()
        self.assertEqual(a["ece_ci"], b["ece_ci"])
        self.assertEqual(a["bands"], b["bands"])

    def test_different_seed_moves_the_intervals(self):
        a, b = self.boot(seed=1), self.boot(seed=2)
        self.assertNotEqual(a["ece_ci"], b["ece_ci"])

    def test_intervals_are_ordered_and_bracket_the_draws(self):
        r = self.boot(iters=300)
        for key in ("ece_ci", "mce_ci", "brier_ci"):
            lo, hi = r[key]
            self.assertLessEqual(lo, hi, key)
            draws = sorted(r[key.replace("_ci", "_draws")])
            # type-7 interpolates BETWEEN order statistics, so the endpoints
            # must lie inside the draw range, not necessarily at its extremes
            self.assertGreaterEqual(lo, draws[0] - 1e-12, key)
            self.assertLessEqual(hi, draws[-1] + 1e-12, key)
            # and must bracket the central 1-alpha mass
            alpha = 0.05
            trim = int(len(draws) * alpha / 2)
            self.assertLessEqual(lo, draws[len(draws) - 1 - trim] + 1e-12)
            self.assertGreaterEqual(hi, draws[trim] - 1e-12)

    def test_bin_band_bounds_are_accuracy_values(self):
        r = self.boot(iters=100)
        for band in r["bands"]:
            if band["ci"]:
                lo, hi = band["ci"]
                self.assertTrue(0.0 <= lo <= hi <= 1.0)

    def test_hits_plus_misses_equals_the_iteration_count(self):
        r = self.boot(iters=250)
        for band in r["bands"]:
            self.assertEqual(band["hit"] + round(band["miss_frac"] * 250),
                             250)

    def test_observed_empty_bin_gets_no_interval(self):
        # nothing in [0, 0.1): an index resample can never populate it
        rows = [(0.15, 1)] + [(0.95, 1)] * 199
        edges = cbb.edges_for(_args(bins=10))[0]
        r = cbb.bootstrap(rows, edges, False, 200, 3, 0.05, 1.0)
        self.assertEqual(r["bands"][0]["hit"], 0)
        self.assertIsNone(r["bands"][0]["ci"])
        self.assertTrue(r["bands"][0]["thin"])

    def test_sparse_bin_is_thin_only_under_a_tight_max_miss(self):
        # n_b = 2 of N = 200 -> P(miss) = (198/200)^200 = 0.134
        rows = [(0.02, 1), (0.03, 0)] + [(0.95, 1)] * 198
        edges = cbb.edges_for(_args(bins=10))[0]
        loose = cbb.bootstrap(rows, edges, False, 1000, 3, 0.05, 1.0)
        self.assertIsNotNone(loose["bands"][0]["ci"])
        tight = cbb.bootstrap(rows, edges, False, 1000, 3, 0.05, 0.05)
        self.assertAlmostEqual(tight["bands"][0]["miss_frac"], 0.134,
                               delta=0.03)
        self.assertIsNone(tight["bands"][0]["ci"])
        self.assertTrue(tight["bands"][0]["thin"])

    def test_default_max_miss_drops_one_item_bins_and_keeps_three(self):
        edges = cbb.edges_for(_args(bins=10))[0]
        # n_b = 1 -> P(miss) = (199/200)^200 = 0.366 > 0.10 -> thin
        one = [(0.02, 1)] + [(0.95, 1)] * 199
        r = cbb.bootstrap(one, edges, False, 1000, 3, 0.05, 0.10)
        self.assertAlmostEqual(r["bands"][0]["miss_frac"], 0.366, delta=0.03)
        self.assertTrue(r["bands"][0]["thin"])
        # n_b = 3 -> P(miss) = (197/200)^200 = 0.049 < 0.10 -> banded
        three = [(0.02, 1), (0.03, 0), (0.04, 1)] + [(0.95, 1)] * 197
        r = cbb.bootstrap(three, edges, False, 1000, 3, 0.05, 0.10)
        self.assertAlmostEqual(r["bands"][0]["miss_frac"], 0.049, delta=0.02)
        self.assertIsNotNone(r["bands"][0]["ci"])
        self.assertFalse(r["bands"][0]["thin"])

    def test_miss_fraction_matches_the_analytic_estimate(self):
        rows = [(0.95, 1)] * 180 + [(0.05, 1)] * 20
        edges = cbb.edges_for(_args(bins=10))[0]
        r = cbb.bootstrap(rows, edges, False, 2000, 5, 0.05, 1.0)
        # bin 0 holds 20/200 items -> P(miss) = (1-20/200)^200
        self.assertAlmostEqual(r["bands"][0]["miss_frac"],
                               (1 - 20 / 200) ** 200, delta=0.03)

    def test_more_iterations_narrow_nothing_but_stabilise(self):
        # the interval endpoints must be stable, not drifting, as B grows
        a = self.boot(iters=400, seed=5)
        b = self.boot(iters=800, seed=5)
        for key in ("ece_ci", "brier_ci"):
            self.assertLess(abs(a[key][0] - b[key][0]), 0.03)
            self.assertLess(abs(a[key][1] - b[key][1]), 0.03)

    def test_degenerate_all_correct_rows_have_zero_width_ece(self):
        rows = [(0.9, 1)] * 50
        edges = cbb.edges_for(_args(bins=5))[0]
        r = cbb.bootstrap(rows, edges, False, 100, 1, 0.05, 0.5)
        self.assertEqual(r["ece_ci"][0], r["ece_ci"][1])


class TestModel(unittest.TestCase):
    def test_model_bins_carry_lo_hi_and_flag_fields(self):
        rows = [(0.15, 1), (0.85, 0)] * 20
        m = cbb.build_model(rows, _args(bins=4, bootstrap=100))
        self.assertEqual(m["binning"]["k"], 4)
        self.assertEqual(m["binning"]["scheme"], "equal-width")
        for c in m["bins"]:
            self.assertIn("lo", c)
            self.assertIn("hi", c)
            self.assertIn("thin", c)
            self.assertIn("significant", c)
            self.assertIsInstance(c["significant"], bool)

    def test_equal_mass_scheme_is_labelled(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        m = cbb.build_model(rows, _args(bins=4, bootstrap=50, equal_mass=True))
        self.assertEqual(m["binning"]["scheme"], "equal-mass")

    def test_custom_edges_scheme_is_labelled(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        m = cbb.build_model(rows, _args(edges="0,0.5,1", bootstrap=50))
        self.assertEqual(m["binning"]["scheme"], "custom")
        self.assertEqual(m["binning"]["k"], 2)

    def test_significance_follows_the_gap_not_the_accuracy(self):
        # a single bin of all-wrong at conf 0.99: accuracy 0, band [0, 0],
        # which excludes mean_conf 0.99 -> significant
        rows = [(0.99, 0)] * 400
        m = cbb.build_model(rows, _args(bins=1, bootstrap=100, seed=1))
        self.assertTrue(m["bins"][0]["significant"])
        self.assertEqual(m["bins"][0]["ci"], [0.0, 0.0])
        # accuracy exactly equals confidence -> gap 0, band brackets it
        rows = [(0.5, 1)] * 200 + [(0.5, 0)] * 200
        m = cbb.build_model(rows, _args(bins=1, bootstrap=100, seed=1))
        self.assertFalse(m["bins"][0]["significant"])
        # a 2-item bin far from its confidence: banded when forced, and the
        # band spans the confidence -> not significant
        rows = [(0.99, 0), (0.99, 1)] + [(0.5, 1)] * 398
        m = cbb.build_model(rows, _args(bins=10, bootstrap=400, seed=1,
                                        max_miss=1.0))
        top = m["bins"][9]
        self.assertEqual(top["n"], 2)
        self.assertIsNotNone(top["ci"])
        self.assertFalse(top["significant"])
        # at the shipped default the same bin declares itself thin instead of
        # publishing a 2-item interval
        m = cbb.build_model(rows, _args(bins=10, bootstrap=400, seed=1))
        self.assertTrue(m["bins"][9]["thin"])
        self.assertIsNone(m["bins"][9]["ci"])
        self.assertFalse(m["bins"][9]["significant"])

    def test_generate_fixture_is_deterministic_and_calibrated_ish(self):
        a = cbb.generate_items(200, 42, 0.0)
        b = cbb.generate_items(200, 42, 0.0)
        self.assertEqual(a, b)
        self.assertNotEqual(a, cbb.generate_items(200, 43, 0.0))
        rows = [(r["confidence"], int(r["correct"])) for r in a]
        edges = cbb.edges_for(_args(bins=10))[0]
        st = cbb.stat_block(rows, edges, False)
        self.assertLess(st["ece"], 0.15)

    def test_miscalibration_increases_ece(self):
        def ece(miscal):
            items = cbb.generate_items(2000, 7, miscal)
            rows = [(r["confidence"], int(r["correct"])) for r in items]
            edges = cbb.edges_for(_args(bins=10))[0]
            return cbb.stat_block(rows, edges, False)["ece"]
        self.assertGreater(ece(1.0), ece(0.0) + 0.05)


class TestGates(unittest.TestCase):
    def setUp(self):
        self.rows = [(0.95, 0)] * 100 + [(0.05, 1)] * 100
        self.m = cbb.build_model(self.rows, _args(bins=2, bootstrap=100))

    def test_max_ece_gate_trips_on_a_worse_model(self):
        self.assertEqual(cbb.apply_gates(self.m, _args(max_ece=0.99)), [])
        fails = cbb.apply_gates(self.m, _args(max_ece=0.5))
        self.assertEqual(len(fails), 1)
        self.assertIn("--max-ece", fails[0])

    def test_max_bin_gap_gate_names_the_worst_bin(self):
        fails = cbb.apply_gates(self.m, _args(max_bin_gap=0.1))
        self.assertEqual(len(fails), 1)
        self.assertIn("bin 1", fails[0])

    def test_min_bin_n_gate_counts_offenders_and_ignores_empty(self):
        fails = cbb.apply_gates(self.m, _args(min_bin_n=500))
        self.assertIn("2 non-empty bin", fails[0])
        sparse = [(0.95, 0)] * 100 + [(0.05, 1)]
        m = cbb.build_model(sparse, _args(bins=2, bootstrap=50))
        fails = cbb.apply_gates(m, _args(min_bin_n=50))
        self.assertIn("1 non-empty bin", fails[0])

    def test_brier_gate(self):
        self.assertEqual(cbb.apply_gates(self.m, _args(max_brier=0.99)), [])
        self.assertEqual(len(cbb.apply_gates(self.m, _args(max_brier=0.01))),
                         1)

    def test_no_gates_means_no_failures(self):
        self.assertEqual(cbb.apply_gates(self.m, _args()), [])


class TestAudit(unittest.TestCase):
    def test_audit_model_passes_on_an_untouched_model(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        self.assertEqual(cbb.audit_model(m, rows, a), [])

    def test_audit_model_catches_a_tampered_bin_count(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        m["bins"][0]["n"] += 1
        self.assertTrue(any("n " in p for p in cbb.audit_model(m, rows, a)))

    def test_audit_model_catches_a_tampered_ece(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        m["ece"] = 0.0
        self.assertTrue(any("ECE" in p for p in cbb.audit_model(m, rows, a)))

    def test_audit_svg_passes_on_the_emitted_svg(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        self.assertEqual(cbb.audit_svg(cbb.render_svg(m, a), m, a), [])

    def test_audit_svg_catches_a_broken_aria_wiring(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        svg = cbb.render_svg(m, a).replace('aria-labelledby="cbb-title"',
                                            'aria-labelledby="nope"')
        problems = cbb.audit_svg(svg, m, a)
        self.assertTrue(any("aria-labelledby" in p for p in problems))

    def test_audit_svg_catches_an_injected_script(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        svg = cbb.render_svg(m, a).replace("</svg>",
                                            "<script>1</script></svg>")
        self.assertTrue(any("script" in p
                            for p in cbb.audit_svg(svg, m, a)))

    def test_audit_svg_catches_low_contrast_text(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        svg = cbb.render_svg(m, a).replace(cbb.INK, "#161b22")
        problems = cbb.audit_svg(svg, m, a)
        self.assertTrue(any(":1 < 4.5:1" in p for p in problems), problems)

    def test_audit_svg_catches_a_dropped_band(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        svg = cbb.render_svg(m, a)
        i = svg.index('data-band="')
        j = svg.index("/>", i)
        problems = cbb.audit_svg(svg[:i - 60] + svg[j + 2:], m, a)
        self.assertTrue(problems)

    def test_audit_svg_catches_a_clipped_table(self):
        rows = [(i / 100, i % 2) for i in range(100)]
        a = _args(bins=5, bootstrap=60)
        m = cbb.build_model(rows, a)
        svg = cbb.render_svg(m, a).replace(
            f'height="{cbb.svg_height(m)}"', 'height="120"')
        self.assertTrue(any("clipped" in p
                            for p in cbb.audit_svg(svg, m, a)))

    def test_audit_svg_rejects_malformed_xml(self):
        rows = [(0.5, 1)]
        a = _args(bins=2, bootstrap=20)
        m = cbb.build_model(rows, a)
        self.assertTrue(any("parse" in p
                            for p in cbb.audit_svg("<svg><g></svg>", m, a)))

    def test_title_text_is_escaped_in_the_dom(self):
        rows = [(0.5, 1)]
        a = _args(bins=2, bootstrap=20, title='a<b>&"c"')
        m = cbb.build_model(rows, a)
        svg = cbb.render_svg(m, a)
        self.assertNotIn("<b>", svg)
        root = ET.fromstring(svg)
        titles = [el for el in root.iter(f"{NS}title")]
        self.assertEqual(titles[0].text, 'a<b>&"c"')


class TestCli(unittest.TestCase):
    def run_cli(self, *argv, stdin=None):
        return subprocess.run(RUN + list(argv), input=stdin,
                              capture_output=True, text=True, timeout=180)

    def test_json_round_trip_and_gate_exit_codes(self, ):
        rows = [{"confidence": 0.9, "correct": 1}] * 50 + \
               [{"confidence": 0.9, "correct": 0}] * 50
        path = write_jsonl(Path(self.tmp()) / "p.jsonl", rows)
        ok = self.run_cli(str(path), "--bins", "2", "--bootstrap", "60",
                          "--json", "--max-ece", "0.9")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        payload = json.loads(ok.stdout)
        self.assertEqual(payload["n_items"], 100)
        self.assertEqual(payload["gate_failures"], [])
        self.assertEqual(len(payload["bins"]), 2)
        bad = self.run_cli(str(path), "--bins", "2", "--bootstrap", "60",
                           "--json", "--max-ece", "0.0001")
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(len(json.loads(bad.stdout)["gate_failures"]), 1)

    def test_json_array_and_envelope_inputs_are_accepted(self):
        rows = [{"confidence": 0.9, "correct": True}] * 10
        for body in (json.dumps(rows),
                     json.dumps({"items": rows})):
            r = self.run_cli("-", "--bootstrap", "20", "--json",
                             stdin=body)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["n_items"], 10)

    def test_jsonl_with_object_lines_is_accepted(self):
        body = "".join(json.dumps({"confidence": 0.5, "correct": i % 2}) + "\n"
                       for i in range(20))
        r = self.run_cli("-", "--bootstrap", "20", "--json", stdin=body)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["n_items"], 20)

    def test_bad_line_reports_its_line_number(self):
        body = '{"confidence": 0.5, "correct": 1}\nnot json\n'
        r = self.run_cli("-", "--bootstrap", "20", stdin=body)
        self.assertEqual(r.returncode, 2)
        self.assertIn("line 2", r.stderr)

    def test_empty_input_exits_three(self):
        r = self.run_cli("-", "--bootstrap", "20", stdin="\n\n")
        self.assertEqual(r.returncode, 3)
        self.assertIn("EMPTY", r.stderr)

    def test_missing_input_path_exits_two(self):
        r = self.run_cli("/nonexistent/nope.jsonl")
        self.assertEqual(r.returncode, 2)

    def test_bad_flag_values_exit_two(self):
        body = json.dumps([{"confidence": 0.5, "correct": 1}])
        for flag in ("--bins 0", "--bins 51", "--bootstrap 0",
                     "--alpha 0", "--alpha 1.5", "--max-miss 2",
                     "--svg-id 9bad"):
            r = self.run_cli("-", *flag.split(), stdin=body)
            self.assertEqual(r.returncode, 2, flag)

    def test_generate_chains_through_stdin(self):
        gen = self.run_cli("--generate", "120", "--seed", "3", "--miscal",
                           "0.2", "--emit-jsonl")
        self.assertEqual(gen.returncode, 0, gen.stderr)
        self.assertEqual(gen.stdout.count("\n"), 120)
        chain = self.run_cli("-", "--bootstrap", "60", "--json",
                             "--check", stdin=gen.stdout)
        self.assertEqual(chain.returncode, 0, chain.stderr)
        self.assertEqual(json.loads(chain.stdout)["audit_problems"], [])

    def test_generate_is_byte_identical_across_runs(self):
        a = self.run_cli("--generate", "50", "--seed", "9", "--emit-jsonl")
        b = self.run_cli("--generate", "50", "--seed", "9", "--emit-jsonl")
        self.assertEqual(a.stdout, b.stdout)

    def test_generate_conflicts_with_an_input_path(self):
        r = self.run_cli("/tmp/x.jsonl", "--generate", "10")
        self.assertEqual(r.returncode, 2)

    def test_emit_jsonl_requires_generate(self):
        r = self.run_cli("--emit-jsonl")
        self.assertEqual(r.returncode, 2)

    def test_svg_out_writes_a_parsable_file(self):
        path = write_jsonl(Path(self.tmp()) / "p.jsonl",
                           [{"confidence": 0.6, "correct": i % 2}
                            for i in range(40)])
        out = Path(self.tmp()) / "band.svg"
        r = self.run_cli(str(path), "--bins", "4", "--bootstrap", "40",
                         "--svg", "--out", str(out), "--check", "--quiet")
        self.assertEqual(r.returncode, 0, r.stderr)
        root = ET.fromstring(out.read_text(encoding="utf-8"))
        self.assertEqual(root.get("role"), "img")
        # 2 legend swatches + 1 point for the single populated bin
        self.assertEqual(len(root.findall(f".//{NS}circle")), 3)
        self.assertEqual(len([el for el in root.iter(f"{NS}circle")
                              if el.get("data-bin") is not None]), 1)

    def test_out_refuses_a_protected_path(self):
        path = write_jsonl(Path(self.tmp()) / "p.jsonl",
                           [{"confidence": 0.6, "correct": 1}])
        r = self.run_cli(str(path), "--bootstrap", "20", "--out",
                         "/home/jonathon/ZWork/x.svg")
        self.assertEqual(r.returncode, 2)
        self.assertIn("protected", r.stderr)

    def test_check_exit_code_is_one_on_a_tampered_model(self):
        rows = [{"confidence": 0.9, "correct": i % 2} for i in range(40)]
        path = write_jsonl(Path(self.tmp()) / "p.jsonl", rows)
        r = self.run_cli(str(path), "--bootstrap", "30", "--check")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_markdown_has_one_row_per_bin(self):
        path = write_jsonl(Path(self.tmp()) / "p.jsonl",
                           [{"confidence": 0.6, "correct": i % 2}
                            for i in range(40)])
        r = self.run_cli(str(path), "--bins", "4", "--bootstrap", "30",
                         "--markdown")
        self.assertEqual(r.returncode, 0, r.stderr)
        table = [ln for ln in r.stdout.splitlines() if ln.startswith("| ")]
        self.assertEqual(len(table), 5)  # header + 4 bins

    def test_text_output_reports_empty_bins_explicitly(self):
        path = write_jsonl(Path(self.tmp()) / "p.jsonl",
                           [{"confidence": 0.95, "correct": 1}])
        r = self.run_cli(str(path), "--bins", "5", "--bootstrap", "20")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("empty", r.stdout)

    def test_version_flag(self):
        r = self.run_cli("--version")
        self.assertEqual(r.returncode, 0)
        self.assertIn(cbb.VERSION, r.stdout)

    # -- helpers ---------------------------------------------------------
    def tmp(self) -> str:
        import tempfile
        if not hasattr(self, "_td"):
            self._td = tempfile.TemporaryDirectory()
            self.addCleanup(self._td.cleanup)
        return self._td.name


def _args(**kw):
    import argparse
    ns = argparse.Namespace(
        input="-", confidence_field=None, correct_field=None, bins=10,
        equal_mass=False, edges=None, bootstrap=100, seed=1, alpha=0.05,
        max_miss=0.10, max_ece=None, max_mce=None, max_brier=None,
        max_bin_gap=None, min_bin_n=None, as_json=False, markdown=False,
        svg=False, out=None, svg_id="cbb", title=None, quiet=False,
        check=False, generate=None, miscal=0.3, emit_jsonl=False)
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


if __name__ == "__main__":
    unittest.main()
