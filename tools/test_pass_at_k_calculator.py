#!/usr/bin/env python3
"""Unit tests for tools/pass_at_k_calculator.py (stdlib unittest, run under
pytest). Synthetic mini-records in temp dirs only: no network, no clock, no
reads of the real site/ tree."""
from __future__ import annotations

import doctest
import io
import json
import math
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))

import pass_at_k_calculator as m  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "pass_at_k_calculator.py")
EXAMPLE = os.path.join(HERE, "pass_at_k_calculator_example.json")


def _write_json(path, doc):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    return path


class EstimatorLaw(unittest.TestCase):
    def test_pass_at_k_exact_values(self):
        self.assertEqual(m.pass_at_k(4, 1, 2), 0.5)          # 1 - C(3,2)/C(4,2)
        self.assertEqual(m.pass_at_k(10, 1, 10), 1.0)        # C(9,10)=0 -> exactly 1
        self.assertEqual(m.pass_at_k(10, 0, 5), 0.0)         # never solved -> 0
        self.assertAlmostEqual(m.pass_at_k(10, 7, 2), 14 / 15)

    def test_pass_at_k_k1_collapses_to_rate(self):
        for n, c in ((4, 1), (10, 3), (7, 7), (9, 0)):
            self.assertAlmostEqual(m.pass_at_k(n, c, 1), c / n)

    def test_pass_at_k_matches_brute_force_binomial_identity(self):
        # P(at least one pass in k draws without replacement of trial index)
        # == 1 - prod((n-c-i)/(n-i)) — independent restatement.
        for n in (5, 8):
            for c in range(n + 1):
                for k in range(1, n + 1):
                    prod = 1.0
                    for i in range(k):
                        prod *= (n - c - i) / (n - i)
                    self.assertAlmostEqual(m.pass_at_k(n, c, k), 1.0 - prod, places=12)

    def test_pass_hat_k_exact_values(self):
        self.assertEqual(m.pass_hat_k(4, 2, 3), 0.125)
        self.assertEqual(m.pass_hat_k(5, 0, 3), 0.0)
        self.assertEqual(m.pass_hat_k(10, 10, 5), 1.0)
        self.assertAlmostEqual(m.pass_hat_k(10, 1, 5), 1e-5)

    def test_pass_hat_k_k1_collapses_to_rate(self):
        self.assertAlmostEqual(m.pass_hat_k(8, 3, 1), 3 / 8)

    def test_estimators_domain_law(self):
        for fn in (m.pass_at_k, m.pass_hat_k):
            with self.assertRaises(ValueError):
                fn(4, 2, 0)
            with self.assertRaises(ValueError):
                fn(4, 2, 5)

    def test_monotonicity_and_ordering(self):
        for n, c in ((10, 1), (10, 4), (6, 6), (9, 2)):
            relaxed = [m.pass_at_k(n, c, k) for k in range(1, n + 1)]
            strict = [m.pass_hat_k(n, c, k) for k in range(1, n + 1)]
            self.assertTrue(all(b >= a for a, b in zip(relaxed, relaxed[1:])))
            self.assertTrue(all(b <= a for a, b in zip(strict, strict[1:])))
            rate = c / n
            for k in range(1, n + 1):
                self.assertLessEqual(strict[k - 1], rate + 1e-12)
                self.assertGreaterEqual(relaxed[k - 1], rate - 1e-12)

    def test_binom_zero_when_k_exceeds_a(self):
        self.assertEqual(m._binom(3, 4), 0)
        self.assertEqual(m._binom(5, 2), math.comb(5, 2))


class TaskLoading(unittest.TestCase):
    def test_doc_shapes_accepted(self):
        with_wrapped = _write_json_fresh({"tasks": [{"outcomes": [1, 0]}]})
        bare_list = _write_json_fresh([{"n": 4, "c": 1}])
        single_obj = _write_json_fresh({"n": 2, "c": 2})
        self.assertEqual(m.load_tasks(with_wrapped), [("task 1", 1, 1)][:0] +
                         [("task 1", 2, 1)])
        self.assertEqual(m.load_tasks(bare_list), [("task 1", 4, 1)])
        self.assertEqual(m.load_tasks(single_obj), [("task 1", 2, 2)])

    def test_alias_fields(self):
        for doc, want in (
            ([{"total": 6, "passed": 2}], [("task 1", 6, 2)]),
            ([{"attempts": 3, "num_correct": 3}], [("task 1", 3, 3)]),
            ([{"n": 3, "correct": 1}], [("task 1", 3, 1)]),
            ([{"results": [0, 0, 1]}], [("task 1", 3, 1)]),
            ([{"verdicts": [True, False]}], [("task 1", 2, 1)]),
        ):
            self.assertEqual(m.load_tasks(_write_json_fresh(doc)), want)

    def test_outcomes_bool_and_int_mix(self):
        tasks = m.load_tasks(_write_json_fresh([{"outcomes": [True, 0, 1, False]}]))
        self.assertEqual(tasks, [("task 1", 4, 2)])

    def test_name_strip_and_default(self):
        tasks = m.load_tasks(_write_json_fresh(
            [{"name": "  login  ", "outcomes": [1]}, {"n": 2, "c": 1}]))
        self.assertEqual([t[0] for t in tasks], ["login", "task 2"])

    def test_outcomes_agree_with_counts(self):
        # redundant but consistent supply is accepted
        tasks = m.load_tasks(_write_json_fresh(
            [{"outcomes": [1, 0, 1], "n": 3, "c": 2}]))
        self.assertEqual(tasks, [("task 1", 3, 2)])

    def test_stdin_dash(self):
        old = sys.stdin
        sys.stdin = io.StringIO('[{"name":"x","outcomes":[1,1,0]}]')
        try:
            self.assertEqual(m.load_tasks("-"), [("x", 3, 2)])
        finally:
            sys.stdin = old

    def test_input_law_rejects(self):
        bad_docs = [
            [],                                     # empty list
            "not json {",                           # invalid JSON
            '"a string"',                           # scalar doc
            [3],                                    # non-object record
            [{"outcomes": []}],                     # empty outcomes
            [{"outcomes": 5}],                      # outcomes not a list
            [{"outcomes": [0, 2]}],                 # non-binary outcome
            [{"outcomes": ["yes"]}],                # non-numeric outcome
            [{"n": 0, "c": 0}],                     # n < 1
            [{"n": -3, "c": 1}],                    # negative n
            [{"n": 3, "c": -1}],                    # negative c
            [{"n": 3, "c": 4}],                     # c > n
            [{"n": True, "c": 1}],                  # bool count
            [{"outcomes": [1, 0], "n": 5, "c": 1}], # contradiction
            [{"c": 2}],                             # count w/o trial total
            [{}],                                   # nothing recognised
            [{"name": "   ", "outcomes": [1]}],     # blank name
        ]
        for doc in bad_docs:
            with self.subTest(doc=doc):
                with self.assertRaises(m.InputLawError):
                    m.load_tasks(_write_json_fresh(doc))

    def test_contradiction_message_names_both_sides(self):
        path = _write_json_fresh([{"outcomes": [1, 0], "n": 9, "c": 1}])
        with self.assertRaises(m.InputLawError) as ctx:
            m.load_tasks(path)
        self.assertIn("9/1", str(ctx.exception))


class Compute(unittest.TestCase):
    def test_per_task_maps_and_skip_rule(self):
        report = m.compute([("small", 2, 1), ("big", 5, 2)], [1, 3])
        small = report["per_task"][0]
        self.assertEqual(small["skipped_ks"], [3])
        self.assertNotIn("3", small["pass_at_k"])
        self.assertEqual(small["pass_at_k"]["1"], 0.5)
        big = report["per_task"][1]
        self.assertEqual(big["skipped_ks"], [])
        self.assertAlmostEqual(big["pass_hat_k"]["3"], (2 / 5) ** 3)

    def test_aggregate_only_over_contributors(self):
        report = m.compute([("s", 2, 1), ("b", 5, 2)], [1, 3])
        agg3 = report["aggregate"]["3"]
        self.assertEqual(agg3["n_ge_k"], 1)
        self.assertAlmostEqual(agg3["pass_at_k_mean"], m.pass_at_k(5, 2, 3))
        self.assertAlmostEqual(agg3["pass_hat_k_mean"], m.pass_hat_k(5, 2, 3))
        # gap is never negative (ordering law)
        for k in ("1", "3"):
            self.assertGreaterEqual(report["aggregate"][k]["reliability_gap"], 0.0)

    def test_k1_gap_is_zero(self):
        report = m.compute([("a", 4, 2), ("b", 7, 3)], [1, 2])
        self.assertAlmostEqual(report["aggregate"]["1"]["reliability_gap"], 0.0)

    def test_all_tasks_skip_a_k_is_input_law(self):
        with self.assertRaises(m.InputLawError):
            m.compute([("a", 2, 1)], [1, 5])

    def test_ks_validation(self):
        for ks in ([], [0], [-1], [1.5], ["2"]):
            with self.subTest(ks=ks):
                with self.assertRaises(m.InputLawError):
                    m.compute([("a", 4, 2)], ks)

    def test_no_tasks(self):
        with self.assertRaises(m.InputLawError):
            m.compute([], [1])

    def test_schema_key(self):
        report = m.compute([("a", 3, 1)], [1])
        self.assertEqual(report["schema"], "l3-portfolio/pass-at-k-reliability/v1")
        self.assertEqual(report["tasks"], 1)
        self.assertEqual(report["ks"], [1])

class Gates(unittest.TestCase):
    def setUp(self):
        self.report = m.compute([("a", 10, 7)], [1, 2])

    def test_no_thresholds_no_failures(self):
        self.assertEqual(m.check_gates(self.report, None, None), [])

    def test_relaxed_threshold(self):
        # pass@1=0.7 < 0.9 fails; pass@2=0.9333 >= 0.9 passes
        self.assertEqual(m.check_gates(self.report, 0.5, None), [])
        fails = m.check_gates(self.report, 0.9, None)
        self.assertEqual(len(fails), 1)
        self.assertIn("pass@1", fails[0])

    def test_strict_threshold_and_boundary_equality_passes(self):
        exact = self.report["aggregate"]["2"]["pass_hat_k_mean"]
        self.assertEqual(m.check_gates(self.report, None, exact), [])
        self.assertEqual(len(m.check_gates(self.report, None, exact + 1e-9)), 1)

    def test_both_knobs_report_separate_lines(self):
        fails = m.check_gates(self.report, 0.9, 0.6)  # pass@1 + pass^2 fail
        self.assertEqual(len(fails), 2)
        self.assertTrue(any(x.startswith("pass@") for x in fails))
        self.assertTrue(any(x.startswith("pass^") for x in fails))


class MainContract(unittest.TestCase):
    def setUp(self):
        self.path = _write_json_fresh([
            {"name": "ok", "outcomes": [1, 1, 0, 1]},
            {"name": "small", "outcomes": [1, 0]},
        ])

    def _main(self, argv, out=None):
        buf, err = io.StringIO(), io.StringIO()
        o_old, e_old = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = buf, err
        if out is not None:
            argv = [*argv, "--json-out", out]
        try:
            rc = m.main(argv)
        finally:
            sys.stdout, sys.stderr = o_old, e_old
        return rc, buf.getvalue(), err.getvalue()

    def test_rc0_table_output(self):
        rc, out, err = self._main([self.path, "--ks", "1,3"])
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        self.assertIn("pass@3", out)
        self.assertIn("pass^3", out)
        self.assertIn("(skip)", out)          # small (n=2) cannot inform k=3
        self.assertIn("MEAN", out)
        self.assertIn("GAP", out)

    def test_rc1_gate_failure_with_stderr_line(self):
        rc, out, err = self._main([self.path, "--min-pass-hat-k", "0.99"])
        self.assertEqual(rc, 1)
        self.assertIn("GATE FAIL", err)

    def test_rc2_argparse_bad_ks_and_threshold(self):
        for argv in ([self.path, "--ks", "1,x"], [self.path, "--ks", "0"],
                     [self.path, "--ks", "2,2"], [self.path, "--min-pass-at-k", "1.5"],
                     [self.path, "--min-pass-hat-k", "-0.1"]):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as ctx:
                    self._main(argv)
                self.assertEqual(ctx.exception.code, 2)

    def test_rc3_missing_file(self):
        rc, out, err = self._main(["/nonexistent/dir/tasks.json"])
        self.assertEqual(rc, 3)
        self.assertIn("cannot read", err)
        self.assertEqual(out, "")

    def test_rc3_no_task_has_n_ge_k(self):
        rc, _, err = self._main([self.path, "--ks", "9"])
        self.assertEqual(rc, 3)
        self.assertIn("cannot be estimated", err)

    def test_rc3_invalid_json(self):
        bad = _write_json_fresh_raw("{oops")
        rc, _, err = self._main([bad])
        self.assertEqual(rc, 3)
        self.assertIn("invalid JSON", err)

    def test_json_flag_roundtrip(self):
        rc, out, _ = self._main([self.path, "--ks", "1,2", "--json"])
        self.assertEqual(rc, 0)
        doc = json.loads(out)
        self.assertEqual(doc["schema"], m.SCHEMA)
        self.assertEqual([t["name"] for t in doc["per_task"]], ["ok", "small"])
        self.assertEqual(doc["gate_failures"], [])

    def test_json_out_written_and_includes_gate_failures(self):
        with _tmp() as out:
            rc, _, _ = self._main([self.path, "--min-pass-at-k", "0.99",
                                   "--quiet"], out + ".json")
            self.assertEqual(rc, 1)
            doc = json.load(open(out + ".json", encoding="utf-8"))
            self.assertEqual(len(doc["gate_failures"]), 1)

    def test_quiet_suppresses_stdout(self):
        rc, out, _ = self._main([self.path, "--quiet"])
        self.assertEqual((rc, out), (0, ""))

    def test_markdown_render(self):
        rc, out, _ = self._main([self.path, "--ks", "1,2", "--markdown"])
        self.assertEqual(rc, 0)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("| task | n | c | pass@1 | pass^1 |"))
        self.assertTrue(all(x.startswith("|") for x in lines))
        self.assertEqual(len(lines), 2 + 2 + 1)  # head+sep + tasks + mean

    def test_determinism(self):
        _, a, _ = self._main([self.path, "--ks", "1,2", "--json"])
        _, b, _ = self._main([self.path, "--ks", "1,2", "--json"])
        self.assertEqual(a, b)

    def test_json_out_unwritable_dir_rc3(self):
        rc, _, err = self._main([self.path, "--json-out",
                                 "/nonexistent/dir/report.json"])
        self.assertEqual(rc, 3)
        self.assertIn("cannot write", err)


class LiveCLI(unittest.TestCase):
    """The shipped example file must run through the real interpreter."""

    def _run(self, args, stdin=None):
        return subprocess.run([sys.executable, CLI, *args], input=stdin,
                              capture_output=True, text=True, timeout=30)

    def test_example_file_runs_clean(self):
        p = self._run(["--ks", "1,2,3,5", EXAMPLE])
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertIn("login-flow", p.stdout)
        doc = json.loads(self._run(["--ks", "1,2,10", "--json", EXAMPLE]).stdout)
        # regex-fix: c=1 of n=10 -> pass@10 exactly 1, pass^10 = 1e-10
        rx = next(t for t in doc["per_task"] if t["name"] == "regex-fix")
        self.assertEqual(rx["pass_at_k"]["10"], 1.0)
        self.assertAlmostEqual(rx["pass_hat_k"]["10"], 1e-10)

    def test_stdin_pipeline(self):
        p = self._run(["--ks", "1,2", "--json"], stdin='[{"outcomes": [1,0,0,1]}]')
        self.assertEqual(p.returncode, 0)
        agg = json.loads(p.stdout)["aggregate"]
        self.assertAlmostEqual(agg["2"]["pass_at_k_mean"], 5 / 6)
        self.assertAlmostEqual(agg["2"]["pass_hat_k_mean"], 0.25)

    def test_help_exits_zero(self):
        p = self._run(["--help"])
        self.assertEqual(p.returncode, 0)
        for flag in ("--ks", "--json-out", "--markdown", "--min-pass-at-k",
                     "--min-pass-hat-k", "--quiet"):
            self.assertIn(flag, p.stdout)

    def test_gate_failure_rc1_subprocess(self):
        p = self._run([EXAMPLE, "--min-pass-hat-k", "0.9", "--quiet"])
        self.assertEqual(p.returncode, 1)


class DocTests(unittest.TestCase):
    def test_module_doctests(self):
        results = doctest.testmod(m, verbose=False)
        self.assertEqual(results.failed, 0)
        self.assertGreaterEqual(results.attempted, 4)

    def test_doctest_examples_are_true_of_cli(self):
        # the docstring's exact numbers must also come out of compute()
        tasks = m.load_tasks(_write_json_fresh(
            [{"outcomes": [1, 0, 0, 0]},
             {"outcomes": [1, 1, 1, 1, 0]}]))
        report = m.compute(tasks, [2])
        self.assertEqual(report["per_task"][0]["pass_at_k"]["2"], 0.5)
        self.assertEqual(report["per_task"][1]["pass_at_k"]["2"], 1.0)


# ---------------------------------------------------------------- helpers

import contextlib  # noqa: E402
import tempfile    # noqa: E402

_FRESH = []


def _write_json_fresh(doc):
    return _write_json(_tmpfile(".json"), doc)


def _write_json_fresh_raw(text):
    path = _tmpfile(".json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _tmpfile(suffix=""):
    fd, path = tempfile.mkstemp(suffix=suffix, prefix="pkcalc_")
    os.close(fd)
    _FRESH.append(path)
    return path


@contextlib.contextmanager
def _tmp():
    fd, path = tempfile.mkstemp(prefix="pkcalc_dirprobe_")
    os.close(fd)
    os.unlink(path)          # we only want a free name in a real dir
    _FRESH.append(path)
    yield path


def tearDownModule():
    for path in _FRESH:
        try:
            os.unlink(path)
        except OSError:
            pass


if __name__ == "__main__":
    unittest.main()
