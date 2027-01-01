#!/usr/bin/env python3
"""Unit tests for tools/confusion_cost_matrix.py — standard library only.

Every numeric expectation is hand-computed from the pinned fixtures below
(no second implementation of the same algebra), per the file's laws L1-L12.
Run: python3 tools/test_confusion_cost_matrix.py
"""

import gzip
import importlib.util
import json
import math
import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "confusion_cost_matrix.py")

_spec = importlib.util.spec_from_file_location(
    "confusion_cost_matrix", CLI)
ccm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ccm)

COSTS_FN2 = {"fp": 1.0, "fn": 2.0, "tp": 0.0, "tn": 0.0}
COSTS_FLAT = {"fp": 1.0, "fn": 1.0, "tp": 0.0, "tn": 0.0}


def items(scores, labels, slices=None):
    if slices is None:
        slices = [None] * len(scores)
    return list(zip(["i%d" % i for i in range(len(scores))], scores,
                    labels, slices))

# Pin 1: scores [0.1,0.2,0.4,0.6,0.9], labels [0,1,0,1,1], fp=1 fn=2.
#   t=0.1 -> tp3 fp2 fn0 tn0 cost 2
#   t=0.2 -> tp3 fp1 fn0 tn1 cost 1   <- global minimum
#   t=0.4 -> tp2 fp1 fn1 tn1 cost 3
#   t=0.6 -> tp2 fp0 fn1 tn2 cost 2
#   t=0.9 -> tp1 fp0 fn2 tn2 cost 4
#   t=1.3 -> tp0 fp0 fn3 tn2 cost 6   (max + (0.9-0.1)/2)
PIN_S = [0.1, 0.2, 0.4, 0.6, 0.9]
PIN_Y = [0, 1, 0, 1, 1]

# Pin 2 (flat fp=fn=1): t=0.1 -> 2, t=0.2 -> 1, t=0.4 -> 2, t=0.6 -> 1,
#   t=0.9 -> 3, t=1.3 -> 3. Ties at cost 1; bayes t*=0.5 is equidistant
#   from 0.2 and 0.6, so the third criterion (lower t) picks 0.2.


class TestSweep(unittest.TestCase):
    def test_curve_matches_hand_table(self):
        curve, n_pos, n_neg = ccm.sweep(items(PIN_S, PIN_Y), COSTS_FN2)
        self.assertEqual((n_pos, n_neg), (3, 2))
        want = [(0.1, 3, 2, 0, 0, 2.0), (0.2, 3, 1, 0, 1, 1.0),
                (0.4, 2, 1, 1, 1, 3.0), (0.6, 2, 0, 1, 2, 2.0),
                (0.9, 1, 0, 2, 2, 4.0), (1.3, 0, 0, 3, 2, 6.0)]
        self.assertEqual(len(curve), len(want))
        for got, exp in zip(curve, want):
            self.assertTrue(math.isclose(got["threshold"], exp[0],
                                         rel_tol=0, abs_tol=1e-12))
            self.assertEqual((got["tp"], got["fp"], got["fn"], got["tn"]),
                             exp[1:5])
            self.assertTrue(math.isclose(got["cost"], exp[5],
                                         rel_tol=0, abs_tol=1e-12))

    def test_law4_counts_sum_to_n(self):
        curve, _, _ = ccm.sweep(items(PIN_S, PIN_Y), COSTS_FN2)
        for c in curve:
            self.assertEqual(c["tp"] + c["fp"] + c["fn"] + c["tn"],
                             len(PIN_S))

    def test_candidates_complete(self):
        cands = ccm.candidates_for(items(PIN_S, PIN_Y))
        self.assertEqual(len(cands), len(set(PIN_S)) + 1)
        self.assertEqual(sorted(set(PIN_S)), cands[:-1])
        self.assertGreater(cands[-1], max(PIN_S))

    def test_sweep_agrees_with_naive_recount_fuzz(self):
        rng = random.Random(99)
        for trial in range(20):
            n = rng.randint(1, 40)
            scores = [round(rng.random(), 3) for _ in range(n)]
            if trial % 3 == 0:  # heavy ties
                scores = [round(rng.choice([0.2, 0.5, 0.8]), 6)
                          for _ in range(n)]
            labels = [rng.randint(0, 1) for _ in range(n)]
            its = items(scores, labels)
            costs = {"fp": rng.choice([0.5, 1.0, 3.0]),
                     "fn": rng.choice([1.0, 2.0, 7.0]),
                     "tp": rng.choice([0.0, -0.2]),
                     "tn": 0.0}
            costs["tp"] = max(0.0, costs["tp"])
            curve, _, _ = ccm.sweep(its, costs)
            for c in curve:
                tp, fp, fn, tn = ccm.confusion_at(its, c["threshold"])
                self.assertEqual((tp, fp, fn, tn),
                                 (c["tp"], c["fp"], c["fn"], c["tn"]))
                self.assertTrue(
                    math.isclose(ccm.cost_of(tp, fp, fn, tn, costs),
                                 c["cost"], rel_tol=0, abs_tol=1e-9))

    def test_optimal_pin_fn_heavy(self):
        curve, _, _ = ccm.sweep(items(PIN_S, PIN_Y), COSTS_FN2)
        best = ccm.pick_optimal(curve, ccm.bayes_threshold(COSTS_FN2))
        self.assertTrue(math.isclose(best["threshold"], 0.2,
                                     rel_tol=0, abs_tol=1e-12))
        self.assertTrue(math.isclose(best["cost"], 1.0))

    def test_tie_break_closest_to_bayes(self):
        curve, _, _ = ccm.sweep(items(PIN_S, PIN_Y), COSTS_FLAT)
        best = ccm.pick_optimal(curve, ccm.bayes_threshold(COSTS_FLAT))
        self.assertTrue(math.isclose(best["cost"], 1.0))
        self.assertTrue(math.isclose(best["threshold"], 0.6,
                                     rel_tol=0, abs_tol=1e-12))

    def test_tie_break_smaller_t_when_bayes_absent(self):
        curve, _, _ = ccm.sweep(items([0.2, 0.8], [1, 0]),
                                {"fp": 0.0, "fn": 0.0, "tp": 0.0,
                                 "tn": 0.0})
        best = ccm.pick_optimal(curve, None)
        self.assertTrue(math.isclose(best["threshold"], 0.2,
                                     rel_tol=0, abs_tol=1e-12))

    def test_single_tied_score(self):
        curve, n_pos, n_neg = ccm.sweep(items([0.5, 0.5], [1, 0]),
                                        COSTS_FLAT)
        self.assertEqual(len(curve), 2)  # t=0.5 and t=1.0
        self.assertEqual((n_pos, n_neg), (1, 1))
        self.assertEqual((curve[0]["tp"], curve[0]["fp"]), (1, 1))
        self.assertEqual((curve[1]["fn"], curve[1]["tn"]), (1, 1))


class TestBayes(unittest.TestCase):
    def test_ratio(self):
        self.assertAlmostEqual(ccm.bayes_threshold(COSTS_FN2), 1.0 / 3.0)
        self.assertAlmostEqual(ccm.bayes_threshold(COSTS_FLAT), 0.5)

    def test_degenerate_is_null(self):
        self.assertIsNone(ccm.bayes_threshold(
            {"fp": 0.0, "fn": 0.0, "tp": 1.0, "tn": 0.0}))

    def test_fp_heavy_raises_threshold(self):
        self.assertAlmostEqual(
            ccm.bayes_threshold({"fp": 9.0, "fn": 1.0, "tp": 0.0,
                                 "tn": 0.0}), 0.9)


class TestMetrics(unittest.TestCase):
    def test_undefined_are_none(self):
        m = ccm.metrics(0, 0, 2, 3)
        self.assertIsNone(m["precision"])
        self.assertEqual(m["recall"], 0.0)
        self.assertIsNone(m["f1"])
        self.assertEqual(m["fpr"], 0.0)       # 0 false positives / 3 -> 0
        self.assertEqual(m["fnr"], 1.0)
        self.assertIsNone(ccm.metrics(1, 0, 0, 0)["fpr"])   # no negatives

    def test_hand_computed(self):
        m = ccm.metrics(3, 1, 0, 1)
        self.assertAlmostEqual(m["precision"], 0.75)
        self.assertEqual(m["recall"], 1.0)
        self.assertAlmostEqual(m["f1"], 2 * 0.75 / 1.75)
        self.assertAlmostEqual(m["accuracy"], 0.8)
        self.assertAlmostEqual(m["fpr"], 0.5)
        self.assertEqual(m["fnr"], 0.0)

    def test_zero_f1_when_no_positives_predicted(self):
        m = ccm.metrics(0, 1, 2, 2)
        self.assertEqual(m["precision"], 0.0)
        self.assertEqual(m["f1"], 0.0)


class TestScoreSet(unittest.TestCase):
    def _head(self, **kw):
        opts = {"by": "none", "costs": COSTS_FN2, "default_threshold": 0.5,
                "n_boot": 0, "seed": ccm.DEFAULT_SEED,
                "confidence": 0.95}
        opts.update(kw)
        return ccm.score_set(items(PIN_S, PIN_Y), opts["by"], opts["costs"],
                             opts["default_threshold"], opts["n_boot"],
                             opts["seed"], opts["confidence"])

    def test_head_fields(self):
        h = self._head()
        self.assertEqual(h["schema"], "l3-portfolio/confusion-cost/v1")
        self.assertEqual(h["n"], 5)
        self.assertAlmostEqual(h["optimal"]["cost"], 1.0)
        self.assertAlmostEqual(h["default_rule"]["cost"], 2.0)
        self.assertAlmostEqual(h["reduction_vs_default"], 0.5)
        self.assertAlmostEqual(h["cost_random"], 4.0)
        self.assertAlmostEqual(h["normalized_cost"], 0.25)
        self.assertNotIn("divergence_saving", h)
        self.assertEqual(h["slices"], [])

    def test_slices_and_divergence(self):
        its = items([0.10, 0.11, 0.12, 0.13, 0.90, 0.91, 0.92, 0.93],
                    [0, 1, 0, 1, 1, 0, 1, 0],
                    ["a", "b", "a", "b", "a", "b", "a", "b"])
        h = ccm.score_set(its, "slice", COSTS_FLAT, 0.5, 0,
                          ccm.DEFAULT_SEED, 0.95)
        self.assertEqual([s["slice"] for s in h["slices"]], ["a", "b"])
        # Hand sweep (flat costs, 4 pos / 4 neg). Global curve over
        # t=0.10..0.93,1.345: min cost 3 at t=0.13 (pred-pos = {0.13,0.90,
        # 0.91,0.92,0.93}: tp3 fp2 fn1 tn2). Slice a = {(0.10,N),(0.12,N),
        # (0.90,P),(0.92,P)} separable upward -> cost 0 at t=0.90. Slice b =
        # {(0.11,P),(0.13,P),(0.91,N),(0.93,N)} inverted -> best
        # all-negative cost 2 at t=1.345. Divergence saving = 3-(0+2) = 1.
        self.assertAlmostEqual(h["optimal"]["cost"], 3.0)
        self.assertAlmostEqual(h["optimal"]["threshold"], 0.13, places=12)
        self.assertAlmostEqual(h["divergence_saving"], 1.0)
        self.assertAlmostEqual(h["slices"][0]["optimal"]["cost"], 0.0)
        self.assertAlmostEqual(h["slices"][1]["optimal"]["cost"], 2.0)

    def test_bootstrap_fields(self):
        its = ccm.generate_items(60, 7)
        h = ccm.score_set(its, "none", COSTS_FN2, 0.5, 200, 1234, 0.95)
        b = h["bootstrap"]
        self.assertEqual(b["reps_used"], 200)
        self.assertIsNotNone(b["ci_cost"])

    def test_bootstrap_small_disabled(self):
        h = self._head()
        self.assertIsNone(h["bootstrap"]["ci_cost"])
        self.assertEqual(h["bootstrap"]["reps_used"], 0)

    def test_deterministic_double_run(self):
        a = json.dumps(self._head(), sort_keys=True)
        b = json.dumps(self._head(), sort_keys=True)
        self.assertEqual(a, b)

    def test_curve_downsampled(self):
        its = items([round(i / 400.0, 6) for i in range(400)],
                    [i % 2 for i in range(400)])
        h = ccm.score_set(its, "none", COSTS_FLAT, 0.5, 0,
                          ccm.DEFAULT_SEED, 0.95)
        self.assertEqual(h["primary_curve_points"], 401)
        self.assertLessEqual(len(h["cost_curve"]), ccm.CURVE_MAX_POINTS)
        self.assertEqual(h["cost_curve"][0]["threshold"],
                         min(it[1] for it in its))
        self.assertEqual(h["cost_curve"][-1]["threshold"],
                         ccm.candidates_for(its)[-1])


class TestIngest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join("/tmp", "w501fixtures")
        os.makedirs(self.tmp, exist_ok=True)

    def _path(self, name):
        return os.path.join(self.tmp, name)

    def _write(self, name, text):
        p = self._path(name)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return p

    def test_jsonl(self):
        p = self._write("a.jsonl",
                        '{"score": 0.1, "label": 0}\n'
                        '{"score": 0.9, "label": 1}\n')
        its = ccm.ingest([p], None, None)
        self.assertEqual(len(its), 2)
        self.assertEqual(its[0][2], 0)

    def test_json_array_and_wrapped(self):
        p1 = self._write("arr.json", '[{"score": 0.2, "label": 1}]')
        p2 = self._write("wrap.json",
                         json.dumps({"rows": [{"probability": 0.3,
                                               "y": 0}]}))
        its = ccm.ingest([p1, p2], None, None)
        self.assertEqual(len(its), 2)
        self.assertEqual(its[1][1], 0.3)

    def test_bare_object(self):
        p = self._write("one.json", '{"score": 0.5, "label": true}')
        its = ccm.ingest([p], None, None)
        self.assertEqual(its[0][2], 1)

    def test_csv_tsv(self):
        p = self._write("c.csv", "score,label,group\n0.4,1,hard\n"
                                 "0.2,0,easy\n")
        its = ccm.ingest([p], None, None)
        self.assertEqual(its[0][3], "hard")
        q = self._write("c.tsv", "score\tlabel\n0.6\t1\n0.1\t0\n")
        self.assertEqual(len(ccm.ingest([q], None, None)), 2)

    def test_gzip(self):
        p = self._path("c.jsonl.gz")
        with gzip.open(p, "wt", encoding="utf-8") as fh:
            fh.write('{"score": 0.7, "label": 1}\n')
        self.assertEqual(len(ccm.ingest([p], None, None)), 1)

    def test_id_and_slice_aliases(self):
        p = self._write("alias.json",
                        '[{"id": "x1", "probability": 0.4, "truth": "spam",'
                        ' "difficulty": "easy"}]')
        its = ccm.ingest([p], "spam", "ham")
        self.assertEqual(its[0][0], "x1")
        self.assertEqual(its[0][2], 1)
        self.assertEqual(its[0][3], "easy")

    def test_label_literals_need_names(self):
        p = self._write("lab.json", '[{"score": 0.4, "label": "cat"}]')
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)
        its = ccm.ingest([p], "cat", "dog")
        self.assertEqual(its[0][2], 1)

    def test_missing_fields(self):
        p = self._write("miss.json", '[{"score": 0.4}]')
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)

    def test_nonnumeric_score(self):
        p = self._write("bad.json", '[{"score": "high", "label": 1}]')
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)

    def test_boolean_score_rejected(self):
        p = self._write("bools.json", '[{"score": true, "label": 1}]')
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)

    def test_duplicate_id_conflict(self):
        p = self._write("dup.json",
                        '[{"id": "a", "score": 0.4, "label": 1},'
                        ' {"id": "a", "score": 0.9, "label": 0}]')
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)

    def test_identical_repeat_idempotent(self):
        p = self._write("same.json",
                        '[{"id": "a", "score": 0.4, "label": 1},'
                        ' {"id": "a", "score": 0.4, "label": 1}]')
        self.assertEqual(len(ccm.ingest([p], None, None)), 1)

    def test_ragged_csv(self):
        p = self._write("rag.csv", "score,label\n0.4,1,extra\n")
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)

    def test_dup_header(self):
        p = self._write("duph.csv", "score,score\n0.4,0.1\n")
        with self.assertRaises(ccm.InputError):
            ccm.ingest([p], None, None)

    def test_comment_lines(self):
        p = self._write("cmt.jsonl",
                        "# leading comment\n"
                        '{"score": 0.3, "label": 1}\n')
        self.assertEqual(len(ccm.ingest([p], None, None)), 1)


class TestAudit(unittest.TestCase):
    def _full(self, its, costs, t_bayes, n_boot=50):
        h = ccm.score_set(its, "none", costs, 0.5, n_boot, 11, 0.95)
        return ccm.audit_maths(h, its, costs, t_bayes)

    def test_clean_pins(self):
        findings, detail = self._full(items(PIN_S, PIN_Y), COSTS_FN2,
                                      ccm.bayes_threshold(COSTS_FN2))
        self.assertEqual(findings, [])
        self.assertIn("full recount", detail["recount"])

    def test_clean_generated(self):
        its = ccm.generate_items(120, 5)
        findings, _ = self._full(its, {"fp": 1.0, "fn": 4.0, "tp": 0.0,
                                       "tn": 0.0}, 0.2)
        self.assertEqual(findings, [])

    def test_catches_wrong_cost(self):
        its = items(PIN_S, PIN_Y)
        h = ccm.score_set(its, "none", COSTS_FN2, 0.5, 0, 11, 0.95)
        h["optimal"]["cost"] += 0.5
        findings, _ = ccm.audit_maths(h, its, COSTS_FN2,
                                      ccm.bayes_threshold(COSTS_FN2))
        self.assertTrue(any("Fraction" in f for f in findings))

    def test_catches_wrong_counts(self):
        its = items(PIN_S, PIN_Y)
        h = ccm.score_set(its, "none", COSTS_FN2, 0.5, 0, 11, 0.95)
        h["optimal"]["confusion"]["fp"] += 1
        h["optimal"]["cost"] += 1.0
        findings, _ = ccm.audit_maths(h, its, COSTS_FN2,
                                      ccm.bayes_threshold(COSTS_FN2))
        self.assertTrue(any("recount" in f for f in findings))

    def test_catches_inverted_ci(self):
        its = ccm.generate_items(60, 3)
        h = ccm.score_set(its, "none", COSTS_FN2, 0.5, 40, 11, 0.95)
        h["bootstrap"]["ci_cost"] = [9.0, 1.0]
        findings, _ = ccm.audit_maths(h, its, COSTS_FN2,
                                      ccm.bayes_threshold(COSTS_FN2))
        self.assertTrue(any("CI inverted" in f for f in findings))

    def test_degenerate_no_crash(self):
        its = items([0.5, 0.5], [1, 0])
        costs = {"fp": 0.0, "fn": 0.0, "tp": 0.0, "tn": 0.0}
        findings, _ = self._full(its, costs, None, n_boot=0)
        self.assertEqual(findings, [])


class TestSvg(unittest.TestCase):
    def test_svg_audit_roundtrip(self):
        its = ccm.generate_items(80, 7)
        h = ccm.score_set(its, "slice", COSTS_FN2, 0.5, 100, 11, 0.95)
        svg = ccm.render_svg(h, "Test chart")
        self.assertTrue(ccm.audit_svg(svg))
        self.assertIn("role=\"img\"", svg)
        self.assertIn("t=%.4f" % h["optimal"]["threshold"], svg)

    def test_broken_svg_rejected(self):
        its = items(PIN_S, PIN_Y)
        h = ccm.score_set(its, "none", COSTS_FN2, 0.5, 0, 11, 0.95)
        svg = ccm.render_svg(h, "chart")
        self.assertFalse(ccm.audit_svg(svg.replace("</svg>", "")))
        self.assertFalse(ccm.audit_svg(svg.replace("<polyline",
                                                   "<polygon")))


def run_cli(args, stdin=None):
    return subprocess.run([sys.executable, CLI] + args,
                          input=stdin, capture_output=True, text=True,
                          timeout=120)


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = "/tmp/w501fixtures"
        os.makedirs(self.tmp, exist_ok=True)
        self.pin = os.path.join(self.tmp, "pin.jsonl")
        with open(self.pin, "w", encoding="utf-8") as fh:
            fh.write('{"score": 0.1, "label": 0}\n'
                     '{"score": 0.2, "label": 1}\n'
                     '{"score": 0.4, "label": 0}\n'
                     '{"score": 0.6, "label": 1}\n'
                     '{"score": 0.9, "label": 1}\n')

    def test_stdin_ok(self):
        r = run_cli(["--cost-fp", "1", "--cost-fn", "2", "--bootstrap", "0",
                     "--by", "none"],
                    stdin=open(self.pin).read())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("optimal threshold   0.2000", r.stdout)

    def test_gate_fail_rc1(self):
        r = run_cli([self.pin, "--max-cost", "0.5", "--bootstrap", "0",
                     "--quiet"])
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.strip(), "FAIL")

    def test_min_n_gate(self):
        r = run_cli([self.pin, "--min-n", "100", "--bootstrap", "0"])
        self.assertEqual(r.returncode, 1)

    def test_require_better_than_default(self):
        r = run_cli([self.pin, "--cost-fp", "1", "--cost-fn", "2",
                     "--require-better-than-default", "--bootstrap", "0"])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_ragged_rc2(self):
        p = os.path.join(self.tmp, "ragged.csv")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("score,label\n0.1,1,extra\n")
        r = run_cli([p])
        self.assertEqual(r.returncode, 2)
        self.assertIn("has 3 fields", r.stderr)

    def test_empty_rc3(self):
        p = os.path.join(self.tmp, "empty.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("")
        r = run_cli([p])
        self.assertEqual(r.returncode, 3)

    def test_check_rc0_and_svg(self):
        out = os.path.join(self.tmp, "cli.svg")
        r = run_cli(["--generate", "80", "--check", "--svg", out,
                     "--quiet"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "PASS")
        with open(out, encoding="utf-8") as fh:
            svg = fh.read()
        self.assertTrue(ccm.audit_svg(svg))

    def test_bad_cost_rc2(self):
        r = run_cli([self.pin, "--cost-fp", "-1"])
        self.assertEqual(r.returncode, 2)

    def test_bad_confidence_rc2(self):
        r = run_cli([self.pin, "--confidence", "1.5"])
        self.assertEqual(r.returncode, 2)

    def test_json_machine_keys(self):
        r = run_cli([self.pin, "--json", "--bootstrap", "0"])
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual(d["schema"], "l3-portfolio/confusion-cost/v1")
        self.assertIn("optimal", d)
        self.assertIn("gate", d)
        self.assertIn("audits", d)
        self.assertFalse(d["audits"]["ran"])
        self.assertEqual(d["optimal"]["confusion"]["tp"]
                         + d["optimal"]["confusion"]["fp"]
                         + d["optimal"]["confusion"]["fn"]
                         + d["optimal"]["confusion"]["tn"], d["n"])
        self.assertNotIn("_audit_detail", d)

    def test_markdown_and_posneg(self):
        p = os.path.join(self.tmp, "spam.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write('{"score": 0.9, "label": "spam"}\n'
                     '{"score": 0.2, "label": "ham"}\n')
        r = run_cli([p, "--pos", "spam", "--neg", "ham", "--markdown",
                     "--bootstrap", "0", "--by", "none"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# Cost-weighted confusion matrix", r.stdout)

    def test_version(self):
        r = run_cli(["--version"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("l3-portfolio/confusion-cost/v1", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
