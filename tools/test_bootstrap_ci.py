#!/usr/bin/env python3
"""Pins for tools/bootstrap_ci.py — one class per documented law.

Stdlib unittest (runs under pytest): offline, tmp dirs only, no clock or
network dependence, no fixtures outside tempfile.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "bootstrap_ci.py"
sys.path.insert(0, str(HERE))

import bootstrap_ci as bc  # noqa: E402

A5 = [0.5, 0.7, 0.9, 0.4, 0.6]
B5 = [0.6, 0.8, 0.95, 0.55, 0.7]  # == A5 + 0.1 elementwise
PAIRS = "0.5 0.7\n0.7 0.9\n0.9 0.95\n0.4 0.55\n0.6 0.7\n"


def run_cli(*argv: str, stdin: str = "") -> tuple[int, str, str]:
    proc = subprocess.run([sys.executable, str(TOOL), *argv],
                          input=stdin, capture_output=True, text=True,
                          timeout=180)
    return proc.returncode, proc.stdout, proc.stderr


def stdin_json(*argv: str, stdin: str = PAIRS) -> dict:
    rc, out, err = run_cli("-", "--stdin-pairs", "--json", *argv, stdin=stdin)
    assert rc == 0, (rc, err)
    return json.loads(out)


class TestLaw1Pairing(unittest.TestCase):
    """b = a + c  =>  every replicate equals c: SE 0, both CIs collapse."""

    def test_shifted_replicates_constant(self):
        b = [x + 0.25 for x in A5]
        for kind in ("mean", "median", "trimmed", "winrate"):
            reps, obs = bc.paired_bootstrap(A5, b, kind, len(A5), 7, 400)
            self.assertTrue(all(abs(v - reps[0]) < 1e-12 for v in reps), kind)
            lo, hi = bc.percentile_bounds(reps, 0.95)
            self.assertAlmostEqual(lo, hi, places=12)
            self.assertAlmostEqual(lo, obs, places=12)

    def test_constant_shift_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a", Path(td) / "b"
            pa.write_text("\n".join(map(str, A5)))
            pb.write_text("\n".join(f"{x + 0.1:.10g}" for x in A5))
            rc, out, err = run_cli(str(pa), str(pb), "--json", "--interval", "bca")
            self.assertEqual(rc, 0, err)
            d = json.loads(out)
            self.assertEqual(d["observed"], 0.1)
            self.assertEqual(d["bootstrap"]["se"], 0.0)
            self.assertEqual(d["bootstrap"]["percentile"]["lo"], 0.1)
            self.assertEqual(d["bootstrap"]["percentile"]["hi"], 0.1)
            self.assertTrue(d["bootstrap"]["bca"]["fallback"])
            self.assertEqual(d["bootstrap"]["bca"]["lo"], 0.1)

    def test_winrate_ci_collapses_on_one(self):
        d = stdin_json("--statistic", "winrate")
        self.assertEqual(d["observed"], 1.0)
        self.assertTrue(d["decision"]["ci_excludes_half"])

    def test_observed_inside_selected_ci(self):
        d = stdin_json("--interval", "bca")
        lo, hi = d["bootstrap"]["bca"]["lo"], d["bootstrap"]["bca"]["hi"]
        self.assertLessEqual(lo, d["observed"])
        self.assertLessEqual(d["observed"], hi)

    def test_unpaired_shuffle_would_widen(self):
        # pairing is what buys the tight CI: permuted B has same marginals,
        # wildly different (wider) interval
        tight = stdin_json()["bootstrap"]["percentile"]["width"]
        shuffled = stdin_json(stdin="0.5 0.95\n0.7 0.55\n0.9 0.7\n0.4 0.8\n0.6 0.6\n",
                              )["bootstrap"]["percentile"]["width"]
        self.assertLess(tight, shuffled)


class TestLaw2Alignment(unittest.TestCase):
    def test_single_column_pairs_rejected(self):
        rc, _, err = run_cli("-", "--stdin-pairs", stdin="0.1\n0.2\n0.3\n")
        self.assertEqual(rc, 3)
        self.assertIn("expected two numbers (a then b), got 1 token(s)", err)

    def test_unequal_files_rc3_never_truncates(self):
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a", Path(td) / "b"
            pa.write_text("0.1\n0.2\n0.3\n")
            pb.write_text("0.2\n0.3\n")
            rc, _, err = run_cli(str(pa), str(pb))
            self.assertEqual(rc, 3)
            self.assertIn("different item counts (3 vs 2)", err)

    def test_n_lt_2_rc3(self):
        rc, _, err = run_cli("-", "--stdin-pairs", stdin="0.1 0.2\n")
        self.assertEqual(rc, 3)
        self.assertIn("need at least 2 paired items, got 1", err)


class TestLaw3Statistics(unittest.TestCase):
    def test_mean_contrast(self):
        self.assertAlmostEqual(bc.contrast(A5, B5, "mean"), 0.1, places=12)

    def test_median_contrast(self):
        a = [0.1, 0.2, 0.3, 0.4]
        b = [0.2, 0.4, 0.6, 0.8]
        self.assertAlmostEqual(bc.contrast(a, b, "median"), 0.25, places=12)

    def test_trimmed_equals_mean_below_ten_items(self):
        self.assertAlmostEqual(bc.contrast(A5, B5, "trimmed"),
                               bc.contrast(A5, B5, "mean"), places=12)

    def test_trimmed_drops_one_each_side_at_ten(self):
        a = [float(i) for i in range(10)]          # keep 1..8
        b = [x + 1.0 for x in a]                   # keep 2..9
        self.assertAlmostEqual(bc.trimmed_mean(a), 4.5, places=12)
        self.assertAlmostEqual(bc.trimmed_mean(b), 5.5, places=12)
        self.assertAlmostEqual(bc.contrast(a, b, "trimmed"), 1.0, places=12)

    def test_trimmed_never_empties(self):
        self.assertAlmostEqual(bc.trimmed_mean([0.0, 5.0, 10.0]), 5.0, places=12)

    def test_winrate_ties_get_half(self):
        a = [1.0, 2.0, 3.0, 4.0]
        b = [2.0, 2.0, 2.0, 1.0]  # win, tie, loss, loss
        self.assertAlmostEqual(bc.winrate(a, b), 1.5 / 4, places=12)

    def test_winrate_scale_free(self):
        d = stdin_json("--statistic", "winrate",
                       stdin="0.5 0.6\n0.5 0.6\n0.9 0.9\n0.1 0.0\n")
        self.assertAlmostEqual(d["observed"], 2.5 / 4, places=12)

    def test_unknown_statistic_rejected(self):
        rc, _, _ = run_cli("-", "--stdin-pairs", "--statistic", "nope",
                           stdin=PAIRS)
        self.assertEqual(rc, 2)


class TestLaw4Determinism(unittest.TestCase):
    def test_same_seed_bytes_identical(self):
        one = run_cli("-", "--stdin-pairs", "--json", "--iterations", "500",
                      stdin=PAIRS)
        two = run_cli("-", "--stdin-pairs", "--json", "--iterations", "500",
                      stdin=PAIRS)
        self.assertEqual(one, two)

    def test_different_seed_changes_wide_bounds_not_observed(self):
        payload = ("0.1 0.7\n0.9 0.2\n0.3 0.8\n0.7 0.1\n0.5 0.6\n"
                   "0.2 0.3\n0.8 0.9\n0.4 0.5\n")
        s1 = stdin_json("--seed", "11", "--iterations", "997", stdin=payload)
        s2 = stdin_json("--seed", "22", "--iterations", "997", stdin=payload)
        self.assertNotEqual(
            (s1["bootstrap"]["percentile"]["lo"], s1["bootstrap"]["percentile"]["hi"]),
            (s2["bootstrap"]["percentile"]["lo"], s2["bootstrap"]["percentile"]["hi"]))
        self.assertEqual(s1["observed"], s2["observed"])

    def test_exact_permutation_seed_free(self):
        p1 = bc.permutation_test([1.0, 2.0, 3.0, 4.0], -1, 1)
        p2 = bc.permutation_test([1.0, 2.0, 3.0, 4.0], -1, 999)
        self.assertEqual(p1, p2)

    def test_sampled_permutation_seed_dependent(self):
        diffs = [1.0, -1.0, 2.0, -0.5, 0.25, 3.0, -2.0, 1.5]
        p1 = bc.permutation_test(diffs, 977, 1)
        p2 = bc.permutation_test(diffs, 977, 2)
        self.assertNotEqual(p1["p_value"], p2["p_value"])


class TestLaw5Percentile(unittest.TestCase):
    def test_nearest_rank_ranks(self):
        big = [float(i) for i in range(1, 101)]  # B = 100
        # 95%: lo rank ceil(0.025*100)-1=2 -> 3 ; hi ceil(0.975*100)-1=97 -> 98
        self.assertEqual(bc.percentile_bounds(big, 0.95), (3.0, 98.0))
        # 50%: lo ceil(0.25*100)-1=24 -> 25 ; hi ceil(0.75*100)-1=74 -> 75
        self.assertEqual(bc.percentile_bounds(big, 0.5), (25.0, 75.0))
        # wider confidence never narrows the interval
        wide = bc.percentile_bounds(big, 0.99)
        self.assertLessEqual(wide[0], 3.0)
        self.assertGreaterEqual(wide[1], 98.0)

    def test_clamped_into_range(self):
        reps = [0.0] * 5 + [1.0] * 5
        lo, hi = bc.percentile_bounds(reps, 0.999)
        self.assertLessEqual(lo, hi)
        self.assertIn(lo, (0.0, 1.0))
        self.assertIn(hi, (0.0, 1.0))

    def test_unsorted_input_handled(self):
        # sorted 1..4, 50%: lo ceil(0.25*4)-1=0 -> 1 ; hi ceil(0.75*4)-1=2 -> 3
        self.assertEqual(bc.percentile_bounds([3.0, 1.0, 2.0, 4.0], 0.5),
                         (1.0, 3.0))


class TestLaw6Bca(unittest.TestCase):
    def test_norm_ppf_hand_pinned(self):
        self.assertAlmostEqual(bc.norm_ppf(0.975), 1.959963985, places=6)
        self.assertAlmostEqual(bc.norm_ppf(0.5), 0.0, places=9)
        self.assertAlmostEqual(bc.norm_ppf(0.841344746), 1.0, places=5)
        self.assertLess(bc.norm_ppf(0.9), bc.norm_ppf(0.95))
        with self.assertRaises(ValueError):
            bc.norm_ppf(0.0)
        with self.assertRaises(ValueError):
            bc.norm_ppf(1.0)

    def test_symmetric_case_close_to_percentile(self):
        a = [0.2, 0.4, 0.6, 0.8, 0.1, 0.5, 0.3, 0.9, 0.7, 0.0]
        b = [x + 0.1 * ((i % 3) - 1) for i, x in enumerate(a)]
        reps, obs = bc.paired_bootstrap(a, b, "mean", len(a), 5, 3000)
        accel, degen = bc.jackknife_accel(a, b, "mean", len(a))
        self.assertFalse(degen)
        p = bc.percentile_bounds(reps, 0.95)
        c = bc.bca_bounds(reps, obs, 0.95, accel)
        self.assertLess(abs(p[0] - c[0]), 0.05)
        self.assertLess(abs(p[1] - c[1]), 0.05)

    def test_degenerate_jackknife(self):
        a = [1.0, 2.0, 3.0, 4.0, 5.0]
        accel, degen = bc.jackknife_accel(a, [x + 0.5 for x in a], "mean", 5)
        self.assertTrue(degen)  # exact +0.5 shift: every LOO contrast == 0.5
        self.assertEqual(accel, 0.0)

    def test_bca_selected_and_reported(self):
        d = stdin_json("--interval", "bca")
        self.assertEqual(d["interval"], "bca")
        self.assertFalse(d["bootstrap"]["bca"]["fallback"])
        self.assertNotEqual(
            (d["bootstrap"]["bca"]["lo"], d["bootstrap"]["bca"]["hi"]),
            (d["bootstrap"]["percentile"]["lo"], d["bootstrap"]["percentile"]["hi"]))


class TestLaw7Permutation(unittest.TestCase):
    def test_exact_counts_sign_patterns_two_pow_n(self):
        res = bc.permutation_test([1.0, 2.0, 3.0, 4.0], -1, 7)
        self.assertEqual(res["mode"], "exact")
        self.assertEqual(res["permutations"], 16)
        self.assertTrue(res["two_sided"])

    def test_exact_matches_itertools_brute_force(self):
        import itertools
        for diffs in ([0.1] * 5, [1.0, -1.0, 2.0, -0.5], [0.3, 0.1, -0.2, 0.4, -0.1, 0.2]):
            n = len(diffs)
            obs = sum(diffs) / n
            count = 0
            for signs in itertools.product((1, -1), repeat=n):
                t = sum(s * d for s, d in zip(signs, diffs)) / n
                if abs(t) >= abs(obs) - 1e-12:
                    count += 1
            res = bc.permutation_test(list(diffs), -1, 0)
            self.assertAlmostEqual(res["p_value"], (1 + count) / (1 + 2 ** n), places=12)

    def test_perfect_separation_p_small_not_subset_sum(self):
        # 5 items all +0.1: only the two all-same-sign patterns beat obs=0.5/n
        res = bc.permutation_test([0.1] * 5, -1, 0)
        self.assertEqual(res["permutations"], 32)
        self.assertAlmostEqual(res["p_value"], 3 / 33, places=12)

    def test_all_zero_diffs_p_one(self):
        res = bc.permutation_test([0.0] * 4, -1, 0)
        self.assertAlmostEqual(res["p_value"], 1.0, places=12)

    def test_exact_refuses_big_n(self):
        with self.assertRaises(bc.InputLaw) as ctx:
            bc.permutation_test([1.0] * (bc.EXACT_MAX_N + 1), -1, 0)
        self.assertIn("permutations=exact needs n <= 15", str(ctx.exception))

    def test_sampled_mode_counts(self):
        res = bc.permutation_test([1.0, 1.0, -1.0, 1.0], 500, 42)
        self.assertEqual(res["mode"], "sampled")
        self.assertEqual(res["permutations"], 500)

    def test_zero_skips(self):
        res = bc.permutation_test([1.0, 2.0], 0, 0)
        self.assertEqual(res["mode"], "none")
        self.assertIsNone(res["p_value"])

    def test_cli_exact_reports_patterns(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--permutations", "exact",
                             stdin=PAIRS)
        self.assertEqual(rc, 0)
        self.assertIn("over 32 sign patterns", out)


class TestLaw8NeverZero(unittest.TestCase):
    def test_perfect_separation_floor_sampled(self):
        res = bc.permutation_test([1.0] * 8, 2000, 3)
        self.assertGreater(res["p_value"], 0.0)
        self.assertGreaterEqual(res["p_value"], 1 / 2001)

    def test_floor_over_exact(self):
        res = bc.permutation_test([2.0, 1.0, 3.0, -0.5, 4.0], -1, 0)
        self.assertGreaterEqual(res["p_value"], 1 / 33)

    def test_strongest_data_still_positive(self):
        d = stdin_json("--permutations", "exact",
                       stdin="\n".join(f"{0.01 * i:.2f} 1.0" for i in range(12)))
        self.assertGreater(d["permutation"]["p_value"], 0.0)


class TestLaw9Decision(unittest.TestCase):
    def test_b_better_fields_and_labels(self):
        d = stdin_json("--labels", "m1,m2")
        self.assertEqual(d["labels"], ["m1", "m2"])
        self.assertEqual(d["decision"]["direction"], "b_better")
        self.assertTrue(d["decision"]["ci_excludes_zero"])
        self.assertFalse(d["decision"]["includes_zero"])

    def test_a_better(self):
        d = stdin_json(stdin="0.9 0.1\n0.8 0.2\n0.85 0.15\n0.75 0.25\n")
        self.assertEqual(d["decision"]["direction"], "a_better")
        self.assertTrue(d["decision"]["ci_excludes_zero"])

    def test_tie_direction(self):
        d = stdin_json(stdin="0.5 0.5\n0.6 0.6\n0.4 0.4\n")
        self.assertEqual(d["decision"]["direction"], "tie")
        self.assertTrue(d["decision"]["includes_zero"])

    def test_zero_crossing_ci(self):
        d = stdin_json(stdin="0.5 0.9\n0.2 0.1\n0.6 0.7\n0.3 0.3\n0.4 0.4\n")
        self.assertIn(d["decision"]["direction"], ("b_better", "a_better"))
        self.assertFalse(d["decision"]["ci_excludes_zero"])
        self.assertTrue(d["decision"]["includes_zero"])

    def test_diff_counts_and_ci_excludes_half_null(self):
        d = stdin_json("--statistic", "winrate",
                       stdin="0.1 0.9\n0.9 0.1\n0.2 0.8\n0.8 0.2\n")
        self.assertAlmostEqual(d["observed"], 0.5, places=6)
        self.assertFalse(d["decision"]["ci_excludes_half"])
        self.assertIsNone(stdin_json()["decision"]["ci_excludes_half"])

    def test_diff_block_fields(self):
        d = stdin_json()
        self.assertEqual(sorted(d["diff"]), sorted(
            ["mean", "sd", "median", "min", "max", "n_positive", "n_negative",
             "n_ties", "winrate"]))
        self.assertEqual(d["diff"]["n_positive"], 5)
        self.assertEqual(d["diff"]["n_negative"], 0)


class TestLaw10Gates(unittest.TestCase):
    SRC = "0.5 0.9\n0.6 0.95\n0.4 0.8\n0.55 0.9\n0.5 0.85\n"

    def test_min_delta_pass_quiet(self):
        rc, out, err = run_cli("-", "--stdin-pairs", "--min-delta", "0.2",
                               "--quiet", stdin=self.SRC)
        self.assertEqual((rc, out, err), (0, "", ""))

    def test_min_delta_fail_rc1(self):
        rc, _, err = run_cli("-", "--stdin-pairs", "--min-delta", "0.9",
                             "--quiet", stdin=self.SRC)
        self.assertEqual(rc, 1)
        self.assertIn("ci: GATE FAIL", err)
        self.assertIn("--min-delta 0.9000", err)

    def test_ci_positive_pass_then_fail(self):
        rc1, _, _ = run_cli("-", "--stdin-pairs", "--ci-positive", "--quiet",
                            stdin=self.SRC)
        self.assertEqual(rc1, 0)
        rc2, _, err2 = run_cli("-", "--stdin-pairs", "--ci-positive", "--quiet",
                               stdin="0.5 0.9\n0.6 0.2\n0.4 0.8\n0.55 0.4\n0.5 0.6\n")
        self.assertEqual(rc2, 1)
        self.assertIn("is not > 0", err2)

    def test_quiet_still_gates(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--quiet", "--min-delta", "5",
                             stdin=self.SRC)
        self.assertEqual((rc, out), (1, ""))

    def test_json_still_gates(self):
        rc, out, err = run_cli("-", "--stdin-pairs", "--json", "--min-delta", "5",
                               stdin=self.SRC)
        self.assertEqual(rc, 1)
        self.assertIn("GATE FAIL", err)
        self.assertIn('"observed"', out)  # payload printed before the gate

    def test_arg_errors_rc2(self):
        for argv in (["--iterations", "1"], ["--confidence", "1.5"],
                     ["--confidence", "0"], ["--permutations", "-5"],
                     ["--permutations", "wat"], ["--labels", "only"],
                     ["--labels", "a,b,c"], ["--labels", ","],
                     ["--statistic", "nope"], ["--interval", "nope"]):
            rc, _, _ = run_cli("-", "--stdin-pairs", *argv, stdin=PAIRS)
            self.assertEqual(rc, 2, argv)

    def test_missing_source_b_rc2(self):
        rc, _, _ = run_cli("a.txt", stdin="")
        self.assertEqual(rc, 2)

    def test_stdin_pairs_with_file_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x"
            p.write_text("0.1 0.2\n")
            rc, _, err = run_cli(str(p), str(p), "--stdin-pairs")
            self.assertEqual(rc, 2)
            self.assertIn("--stdin-pairs reads both", err)

    def test_exact_too_many_items_rc3(self):
        payload = "\n".join(f"{0.01 * i:.2f} {0.5 + 0.01 * i:.2f}" for i in range(16))
        rc, _, err = run_cli("-", "--stdin-pairs", "--permutations", "exact",
                             stdin=payload)
        self.assertEqual(rc, 3)
        self.assertIn("needs n <= 15", err)


class TestLaw11FloatContract(unittest.TestCase):
    def test_nan_inf_rejected(self):
        for token in ("nan", "inf", "-inf"):
            rc, _, err = run_cli("-", "--stdin-pairs",
                                 stdin=f"0.1 {token}\n0.2 0.3\n")
            self.assertEqual(rc, 3, token)
            self.assertIn("score must be finite", err)

    def test_non_numeric_rejected(self):
        rc, _, err = run_cli("-", "--stdin-pairs", stdin="0.1 hello\n0.2 0.3\n")
        self.assertEqual(rc, 3)
        self.assertIn("not a number: 'hello'", err)

    def test_bools_coerce_to_zero_one(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--json",
                             stdin="true false\nfalse false\ntrue true\n")
        self.assertEqual(rc, 0)
        d = json.loads(out)
        self.assertAlmostEqual(d["observed"], -1 / 3, places=6)
        self.assertAlmostEqual(d["diff"]["winrate"], 1 / 3, places=12)

    def test_pass_fail_words_coerce(self):
        d = stdin_json(stdin="pass fail\nfail fail\npass pass\n")
        self.assertAlmostEqual(d["observed"], -1 / 3, places=6)

    def test_rounding_dp(self):
        d = stdin_json("--iterations", "777")
        for value in (d["observed"], d["bootstrap"]["se"]):
            self.assertEqual(value, round(value, bc.ROUND_DP))


class TestParseContract(unittest.TestCase):
    def test_two_numbers_per_line_and_commas(self):
        for payload in ("0.5 0.6\n0.7 0.8\n", "0.5,0.6\n0.7,0.8\n",
                        "0.5\t0.6\n0.7\t0.8\n"):
            d = stdin_json(stdin=payload)
            self.assertEqual(d["n"], 2)
            self.assertAlmostEqual(d["observed"], 0.1, places=12)

    def test_comments_and_blanks_skipped(self):
        d = stdin_json(stdin="# header\n\n0.5 0.6\n\n0.7 0.8\n")
        self.assertEqual(d["n"], 2)

    def test_json_array_files(self):
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a.json", Path(td) / "b.json"
            pa.write_text("[0.5, 0.7]")
            pb.write_text(json.dumps([0.6, 0.9]))
            rc, out, err = run_cli(str(pa), str(pb), "--json")
            self.assertEqual(rc, 0, err)
            self.assertEqual(json.loads(out)["observed"], 0.15)

    def test_jsonl_default_score_keys(self):
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a", Path(td) / "b"
            pa.write_text('{"score": 0.5}\n{"score": 0.5}\n')
            pb.write_text('{"value": 0.7}\n{"correct": true}\n')
            rc, out, _ = run_cli(str(pa), str(pb), "--json")
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["observed"], 0.35)

    def test_custom_key_required_when_defaults_absent(self):
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a", Path(td) / "b"
            pa.write_text('{"acc": 0.5}\n{"acc": 0.5}\n')
            pb.write_text('{"acc": 0.7}\n{"acc": 0.7}\n')
            rc_bad, _, err = run_cli(str(pa), str(pb))
            self.assertEqual(rc_bad, 3)
            self.assertIn("no score under", err)
            rc, out, _ = run_cli(str(pa), str(pb), "--key", "acc", "--json")
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["observed"], 0.2)

    def test_stdin_pairs_alias_keys(self):
        payload = "\n".join(json.dumps({"a_score": x, "b_score": y})
                            for x, y in zip(A5, B5))
        d = stdin_json(stdin=payload)
        self.assertEqual(d["observed"], 0.1)

    def test_stdin_pairs_custom_keys(self):
        payload = "\n".join(json.dumps({"a": x, "b": y, "extra": 1})
                            for x, y in zip(A5, B5))
        d = stdin_json(stdin=payload)
        self.assertEqual(d["observed"], 0.1)

    def test_stdin_pairs_missing_key_rc3(self):
        rc, _, err = run_cli("-", "--stdin-pairs",
                             stdin='{"x": 0.1, "y": 0.2}\n{"x": 0.2, "y": 0.3}\n')
        self.assertEqual(rc, 3)
        self.assertIn("no score for 'a'", err)

    def test_bad_json_object_rc3(self):
        rc, _, err = run_cli("-", "--stdin-pairs",
                             stdin='{"a": 0.1,, "b": 0.2}\n0.2 0.3\n')
        self.assertEqual(rc, 3)
        self.assertIn("invalid JSON", err)

    def test_object_stream_file_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ok.jsonl"
            p.write_text('{"score": 0.5}\n{"score": 0.5}\n')
            rc, out, _ = run_cli(str(p), str(p), "--json")
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["n"], 2)

    def test_unreadable_source_rc3(self):
        rc, _, err = run_cli("/nonexistent/dir/a.jsonl", "x.jsonl", stdin="")
        self.assertEqual(rc, 3)
        self.assertIn("cannot read", err)


class TestCliReportShapes(unittest.TestCase):
    def test_text_report_shape(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", stdin=PAIRS)
        self.assertEqual(rc, 0)
        self.assertIn("paired bootstrap mean - B minus A over n=5 items", out)
        for needle in ("  observed", "  percentile", "  bca", "  selected",
                       "permutation none", "direction   b_better"):
            self.assertIn(needle, out)

    def test_text_permutation_line_exact(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--permutations", "exact",
                             stdin=PAIRS)
        self.assertEqual(rc, 0)
        self.assertIn("permutation exact p=", out)
        self.assertIn("over 32 sign patterns", out)

    def test_json_schema_shape(self):
        d = stdin_json("--permutations", "200")
        self.assertEqual(d["schema"], "l3-portfolio/bootstrap-ci/v1")
        for key in ("n", "labels", "sources", "statistic", "interval", "seed",
                    "iterations", "confidence", "observed", "a", "b", "diff",
                    "bootstrap", "permutation", "decision"):
            self.assertIn(key, d)
        self.assertEqual(d["permutation"]["mode"], "sampled")
        self.assertEqual(d["sources"], ["<stdin>", "<stdin>"])
        self.assertEqual(d["iterations"], bc.DEFAULT_ITERS)
        self.assertEqual(d["seed"], bc.DEFAULT_SEED)

    def test_json_out_roundtrip_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "rep.json"
            rc, out, err = run_cli("-", "--stdin-pairs", "--json-out", str(p),
                                   "--quiet", stdin=PAIRS)
            self.assertEqual((rc, out), (0, ""), err)
            d = json.loads(p.read_text())
            self.assertEqual(d["n"], 5)

    def test_json_out_and_stdout_match(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "rep.json"
            rc, out, _ = run_cli("-", "--stdin-pairs", "--json", "--json-out",
                                 str(p), stdin=PAIRS)
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(p.read_text()), json.loads(out))

    def test_json_out_bad_dir_rc3(self):
        rc, _, err = run_cli("-", "--stdin-pairs", "--json-out",
                             "/nonexistent-dir-x/rep.json", "--quiet", stdin=PAIRS)
        self.assertEqual(rc, 3)
        self.assertIn("cannot write", err)

    def test_markdown_shape(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--markdown",
                             "--permutations", "exact", stdin=PAIRS)
        self.assertEqual(rc, 0)
        self.assertIn("# Paired bootstrap CI (mean, B = 5000, seed = 20261231)", out)
        self.assertIn("| Quantity | Value |", out)
        self.assertIn("percentile CI (selected)", out)
        self.assertIn("| BCa CI |", out)
        self.assertIn("sign-flip p (exact, 32)", out)
        self.assertNotIn("| BCa note |", out)
        self.assertTrue(out.endswith("\n"))

    def test_markdown_bca_selected(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--markdown", "--interval",
                             "bca", stdin=PAIRS)
        self.assertIn("| BCa CI (selected)", out)
        self.assertNotIn("| percentile CI (selected)", out)

    def test_markdown_no_permutation_row_when_skipped(self):
        rc, out, _ = run_cli("-", "--stdin-pairs", "--markdown", stdin=PAIRS)
        self.assertIn("| sign-flip p | not requested |", out)

    def test_markdown_fallback_note_present(self):
        # constant +0.5 shift on power-of-two scores: LOO contrasts are
        # exactly 0.0 -> BCa degenerate -> table falls back to percentile
        a = [0.5, 0.75, 1.0, 1.25, 1.5]
        payload = "\n".join(f"{x} {x + 0.5}" for x in a)
        rc, out, _ = run_cli("-", "--stdin-pairs", "--markdown", "--interval",
                             "bca", stdin=payload)
        self.assertEqual(rc, 0)
        self.assertIn("| BCa note |", out)
        d = json.loads(run_cli("-", "--stdin-pairs", "--json", "--interval",
                               "bca", stdin=payload)[1])
        self.assertTrue(d["bootstrap"]["bca"]["fallback"])
        self.assertEqual(d["bootstrap"]["bca"]["lo"],
                         d["bootstrap"]["percentile"]["lo"])

    def test_broken_pipe_survives(self):
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a", Path(td) / "b"
            pa.write_text("\n".join(f"{0.01 * i:.2f}" for i in range(400)))
            pb.write_text("\n".join(f"{0.02 * i:.2f}" for i in range(400)))
            proc = subprocess.run(
                f"{sys.executable} {TOOL} {pa} {pb} --json | head -c 40",
                shell=True, capture_output=True, text=True, timeout=180)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(proc.stdout.startswith("{"))

    def test_inprocess_main_returns_rc(self):
        buf, ebuf = io.StringIO(), io.StringIO()
        old = sys.stdin
        sys.stdin = io.StringIO("0.5 0.7\n0.7 0.9\n0.6 0.8\n")
        try:
            with redirect_stdout(buf), redirect_stderr(ebuf):
                rc = bc.main(["-", "--stdin-pairs", "--min-delta", "5"])
        finally:
            sys.stdin = old
        self.assertEqual(rc, 1)
        self.assertIn("GATE FAIL", ebuf.getvalue())


class TestCrossCheckVsBootstrapDelta(unittest.TestCase):
    """scripts/bootstrap_delta.py computes the same mean-delta percentile CI a
    different way; identical data must give identical observed delta."""

    def setUp(self):
        self.delta = HERE.parent / "scripts" / "bootstrap_delta.py"
        if not self.delta.exists():
            self.skipTest("scripts/bootstrap_delta.py absent")

    def test_observed_means_agree(self):
        payload = "\n".join(json.dumps({"a_score": x, "b_score": y})
                            for x, y in zip(A5, B5))
        mine = stdin_json(stdin=payload)
        proc = subprocess.run(
            [sys.executable, str(self.delta), "--input", "-", "--resamples", "5000",
             "--seed", "20261231", "--json"],
            input=payload, capture_output=True, text=True, timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        theirs = json.loads(proc.stdout)
        self.assertAlmostEqual(mine["observed"], theirs["observed_delta_b_minus_a"],
                               places=9)


if __name__ == "__main__":
    unittest.main()
