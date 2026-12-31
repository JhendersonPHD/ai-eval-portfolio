#!/usr/bin/env python3
"""Tests for tools/pairwise_winrate.py — law-by-law pins (L1-L10), CLI matrix."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pairwise_winrate as pw  # noqa: E402

CLI = [sys.executable, str(HERE / "pairwise_winrate.py")]

ROWS = [
    ("alpha", "beta", "a"),
    ("alpha", "beta", "a"),
    ("alpha", "beta", "b"),
    ("alpha", "beta", "tie"),
]


def _run(argv, stdin=None):
    return subprocess.run(CLI + argv, input=stdin, capture_output=True,
                          text=True, timeout=60)


def _jsonl(rows):
    return "\n".join(
        json.dumps({"a": a, "b": b, "winner": w}) for a, b, w in rows) + "\n"


# ------------------------------------------------------------------ L1 stats

class TestWilson(unittest.TestCase):
    def test_z_95(self):
        self.assertAlmostEqual(pw.z_from_confidence(0.95), 1.959964, places=5)

    def test_z_monotone(self):
        zs = [pw.z_from_confidence(c) for c in (0.6, 0.8, 0.9, 0.95, 0.99)]
        self.assertEqual(zs, sorted(zs))
        self.assertTrue(all(b > a for a, b in zip(zs, zs[1:])))

    def test_wikipedia_worked_example(self):
        # Wikipedia's 7/10 example is (0.3968, 0.8922) at z=1.96; this tool
        # uses the exact bisection z, so the true bounds are pinned here.
        lo, hi = pw.wilson_ci(7, 10, pw.z_from_confidence(0.95))
        self.assertAlmostEqual(lo, 0.396778, places=5)
        self.assertAlmostEqual(hi, 0.892209, places=5)
        # z=1.96 (the rounded figure the example is usually quoted with):
        lo96, hi96 = pw.wilson_ci(7, 10, 1.96)
        self.assertEqual((round(lo96, 6), round(hi96, 6)),
                         (0.396773, 0.892211))

    def test_endpoints_clamped(self):
        z = pw.z_from_confidence(0.95)
        lo, hi = pw.wilson_ci(0, 5, z)
        self.assertEqual(lo, 0.0)
        self.assertLess(hi, 0.6)
        lo, hi = pw.wilson_ci(5, 5, z)
        self.assertEqual(hi, 1.0)
        self.assertGreater(lo, 0.4)

    def test_n_zero_is_none(self):
        self.assertEqual(pw.wilson_ci(0, 0, 1.96), (None, None))

    def test_fractional_successes(self):
        # 1 win + 2 ties of 4 games -> 2.0 successes, the tie-split MLE view
        lo, hi = pw.wilson_ci(2.0, 4, pw.z_from_confidence(0.95))
        self.assertTrue(0.0 <= lo < 0.5 < hi <= 1.0)


class TestConfidenceLaws(unittest.TestCase):
    def test_bad_confidence_rc3(self):
        for c in ("0.5", "1.0", "0.2", "1.5"):
            r = _run(["--confidence", c, "-"], stdin=_jsonl(ROWS))
            self.assertEqual(r.returncode, 3, r.stderr)
            self.assertIn("ERROR:", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_confidence_changes_interval(self):
        wide = json.loads(_run(["--confidence", "0.99", "--json", "-"],
                               stdin=_jsonl(ROWS)).stdout)["models"][0]
        narrow = json.loads(_run(["--confidence", "0.6", "--json", "-"],
                                 stdin=_jsonl(ROWS)).stdout)["models"][0]
        w, n = wide["tie_adjusted_wilson"], narrow["tie_adjusted_wilson"]
        self.assertGreater(w["high"] - w["low"], n["high"] - n["low"])


# ---------------------------------------------------------------- L2/L3 rates

class TestRates(unittest.TestCase):
    def setUp(self):
        self.res = pw.analyze(ROWS)

    def test_head_to_head_rates(self):
        pair = self.res["pairs"][0]
        self.assertEqual((pair["a"], pair["b"]), ("alpha", "beta"))
        self.assertEqual(pair["games"], 4)
        self.assertAlmostEqual(pair["win_rate"], 0.5)
        self.assertAlmostEqual(pair["tie_rate"], 0.25)
        self.assertAlmostEqual(pair["loss_rate"], 0.25)
        # tie-adjusted: (2 + 0.5) / 4
        self.assertAlmostEqual(pair["tie_adjusted_rate"], 0.625)
        # decisive: 2 / 3
        self.assertAlmostEqual(pair["decisive_rate"], 2.0 / 3.0)
        self.assertEqual(pair["decisive_games"], 3)

    def test_pct_fields_are_100_scaled(self):
        pair = self.res["pairs"][0]
        self.assertAlmostEqual(pair["tie_adjusted_pct"], 62.5)
        self.assertAlmostEqual(pair["decisive_pct"], 200.0 / 3.0)

    def test_model_rows_aggregate(self):
        alpha = next(r for r in self.res["models"] if r["model"] == "alpha")
        self.assertEqual(alpha["games"], 4)
        self.assertAlmostEqual(alpha["tie_adjusted_rate"], 0.625)

    def test_all_ties_decisive_is_none(self):
        res = pw.analyze([("x", "y", "tie"), ("x", "y", "tie")])
        pair = res["pairs"][0]
        self.assertIsNone(pair["decisive_rate"])
        self.assertIsNone(pair["decisive_wilson"]["low"])
        self.assertAlmostEqual(pair["tie_adjusted_rate"], 0.5)

    def test_draw_alias_maps_to_tie(self):
        rec = pw.parse_record({"a": "p", "b": "q", "winner": "draw"}, 1)
        self.assertEqual(rec, ("p", "q", "tie"))


# ------------------------------------------------------------------- L4 pairs

class TestPairIdentity(unittest.TestCase):
    def test_field_order_cannot_flip_pair(self):
        one = pw.analyze([("alpha", "beta", "a")])
        two = pw.analyze([("beta", "alpha", "b")])
        self.assertEqual(one["pairs"], two["pairs"])
        self.assertEqual(one["pairs"][0]["a"], "alpha")
        self.assertAlmostEqual(one["pairs"][0]["win_rate"], 1.0)

    def test_winner_by_model_id(self):
        rec = pw.parse_record(
            {"model_a": "x", "model_b": "y", "winner": "y"}, 7)
        self.assertEqual(rec, ("x", "y", "b"))

    def test_winner_loser_shape(self):
        rec = pw.parse_record({"winner": "m", "loser": "n"}, 1)
        self.assertEqual(rec, ("m", "n", "a"))

    def test_sorted_output_order(self):
        res = pw.analyze([("b1", "a1", "a"), ("c1", "a1", "tie")])
        keys = [(p["a"], p["b"]) for p in res["pairs"]]
        self.assertEqual(keys, sorted(keys))


# ---------------------------------------------------------------- L6 min-games

class TestFiltersAndEmpty(unittest.TestCase):
    def test_empty_input_rc3(self):
        r = _run(["-"], stdin="")
        self.assertEqual(r.returncode, 3)
        self.assertIn("empty input", r.stderr)

    def test_min_games_filters_report_not_totals(self):
        rows = [("a", "b", "a")] + [("x", "y", "tie")] * 5
        res = pw.analyze(rows, min_games=2)
        self.assertEqual(res["n_pairs"], 2)          # totals keep counting
        self.assertEqual(res["pairs_reported"], 1)   # report filtered
        self.assertEqual(res["models_reported"], 2)  # x,y only (a,b filtered)
        self.assertEqual({m["model"] for m in res["models"]}, {"x", "y"})

    def test_negative_min_games_rejected(self):
        with self.assertRaises(pw.InputLaw):
            pw.analyze(ROWS, min_games=-1)


# ------------------------------------------------------------------- L8 input

class TestInputLaws(unittest.TestCase):
    def _rc3(self, line):
        r = _run(["-"], stdin=line + "\n")
        self.assertEqual(r.returncode, 3, line)
        self.assertIn("ERROR:", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_non_json(self):
        self._rc3("not json")

    def test_non_object(self):
        self._rc3("[1,2]")

    def test_missing_winner(self):
        self._rc3('{"a": "x", "b": "y"}')

    def test_unknown_winner(self):
        self._rc3('{"a": "x", "b": "y", "winner": "z"}')

    def test_same_models(self):
        self._rc3('{"a": "x", "b": "x", "winner": "a"}')

    def test_blank_line_skipped(self):
        r = _run(["--json", "-"], stdin=_jsonl(ROWS) + "\n")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_missing_file_rc3(self):
        r = _run(["/nonexistent/path/pairwise.jsonl"])
        self.assertEqual(r.returncode, 3)
        self.assertIn("ERROR:", r.stderr)

    def test_line_number_in_errors(self):
        r = _run(["-"], stdin=_jsonl(ROWS) + "garbage\n")
        self.assertIn("line 5", r.stderr)


# -------------------------------------------------------------------- gates

class TestGates(unittest.TestCase):
    def test_gate_pass(self):
        r = _run(["--gate", "alpha=0.6", "-"], stdin=_jsonl(ROWS))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_gate_fail_rc1(self):
        r = _run(["--gate", "alpha=0.9", "-"], stdin=_jsonl(ROWS))
        self.assertEqual(r.returncode, 1)
        self.assertIn("GATE FAIL", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_multiple_gates_all_reported(self):
        rows = [("a", "b", "a"), ("b", "a", "a")]
        r = _run(["--gate", "a=0.99", "--gate", "b=0.99", "-"],
                 stdin=_jsonl(rows))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.count("GATE FAIL"), 2)

    def test_gate_unknown_model_rc3(self):
        r = _run(["--gate", "ghost=0.5", "-"], stdin=_jsonl(ROWS))
        self.assertEqual(r.returncode, 3)
        self.assertIn("not present", r.stderr)

    def test_gate_bad_syntax_rc3(self):
        r = _run(["--gate", "noequals", "-"], stdin=_jsonl(ROWS))
        self.assertEqual(r.returncode, 3)

    def test_quiet_one_liner(self):
        r = _run(["--quiet", "-"], stdin=_jsonl(ROWS))
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.startswith("WINRATE CLEAN rc=0"), r.stdout)
        r2 = _run(["--quiet", "--gate", "alpha=0.99", "-"], stdin=_jsonl(ROWS))
        self.assertTrue(r2.stdout.startswith("WINRATE GATE rc=1"), r2.stdout)
        self.assertIn("GATE FAIL", r2.stderr)


# ----------------------------------------------------------------- L9 generate

class TestGenerate(unittest.TestCase):
    def test_seed_determinism(self):
        a = _run(["--generate", "200", "--seed", "42"])
        b = _run(["--generate", "200", "--seed", "42"])
        self.assertEqual(a.stdout, b.stdout)
        c = _run(["--generate", "200", "--seed", "43"])
        self.assertNotEqual(a.stdout, c.stdout)

    def test_rows_reparse(self):
        gen = _run(["--generate", "300", "--seed", "7", "--tie-rate", "0.25"])
        self.assertEqual(gen.returncode, 0)
        rows = [pw.parse_record(json.loads(line), i)
                for i, line in enumerate(gen.stdout.splitlines(), 1)]
        self.assertEqual(len(rows), 300)
        res = pw.analyze(rows)
        self.assertEqual(res["n_comparisons"], 300)

    def test_tie_rate_bounds(self):
        r = _run(["--generate", "5", "--tie-rate", "1.0"])
        self.assertEqual(r.returncode, 3)
        r = _run(["--generate", "0"])
        self.assertEqual(r.returncode, 3)


# ------------------------------------------------------------------- L7 render

class TestRendering(unittest.TestCase):
    def test_table_shape(self):
        res = pw.analyze(ROWS)
        table = pw.render_table(res)
        self.assertIn("alpha vs beta", table)
        self.assertIn("62.5%", table)
        self.assertIn("n/a", pw.render_table(
            pw.analyze([("p", "q", "tie"), ("p", "q", "tie")])))

    def test_markdown_tables(self):
        md = pw.render_markdown(pw.analyze(ROWS))
        self.assertIn("| Model | Games |", md)
        self.assertIn("| alpha vs beta | 4 | 62.5% |", md)

    def test_cli_markdown_and_json(self):
        r = _run(["--markdown", "-"], stdin=_jsonl(ROWS))
        self.assertEqual(r.returncode, 0)
        self.assertIn("## Pairwise win rates", r.stdout)
        j = _run(["--json", "-"], stdin=_jsonl(ROWS))
        doc = json.loads(j.stdout)
        self.assertEqual(doc["schema"], "l3-portfolio/pairwise-winrate/v1")
        self.assertEqual(doc["n_comparisons"], 4)

    def test_json_out_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "res.json"
            r = _run(["--json-out", str(out), "-"], stdin=_jsonl(ROWS))
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.loads(out.read_text())
            self.assertEqual(doc["schema"], pw.SCHEMA)

    def test_json_out_with_gate_still_fails(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "res.json"
            r = _run(["--json-out", str(out), "--gate", "alpha=0.99", "-"],
                     stdin=_jsonl(ROWS))
            self.assertEqual(r.returncode, 1)
            self.assertTrue(out.exists())  # report still written

    def test_rc2_usage(self):
        r = _run(["--wat"], stdin="")
        self.assertEqual(r.returncode, 2)

    def test_file_input_not_only_stdin(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "cmp.jsonl"
            src.write_text(_jsonl(ROWS))
            r = _run([str(src)])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("alpha vs beta", r.stdout)


# ------------------------------------------------------------- L10 determinism

class TestDeterminism(unittest.TestCase):
    def test_byte_identical_runs(self):
        a = _run(["-"], stdin=_jsonl(ROWS)).stdout
        b = _run(["-"], stdin=_jsonl(ROWS)).stdout
        self.assertEqual(a, b)
        ja = _run(["--json", "-"], stdin=_jsonl(ROWS)).stdout
        jb = _run(["--json", "-"], stdin=_jsonl(ROWS)).stdout
        self.assertEqual(ja, jb)

    def test_input_order_invariance(self):
        fwd = _jsonl(ROWS)
        rev = _jsonl(list(reversed(ROWS)))
        self.assertEqual(_run(["--json", "-"], stdin=fwd).stdout,
                         _run(["--json", "-"], stdin=rev).stdout)


# ----------------------------------------------------------------- cross-check

class TestCrossChecks(unittest.TestCase):
    def test_bt_ties_half_agreement(self):
        # scripts/pairwise_elo.py counts ties as 0.5 wins; its per-model
        # win_rate must equal this tool's tie-adjusted rate for 'alpha'.
        res = pw.analyze(ROWS)
        alpha = next(r for r in res["models"] if r["model"] == "alpha")
        elo = subprocess.run(
            [sys.executable, str(HERE.parent / "scripts" / "pairwise_elo.py"),
             "--json", "-"], input=_jsonl(ROWS), capture_output=True,
            text=True, timeout=60)
        self.assertEqual(elo.returncode, 0, elo.stderr)
        board = json.loads(elo.stdout)["leaderboard"]
        row = next(r for r in board if r["model"] == "alpha")
        self.assertAlmostEqual(row["win_rate"], alpha["tie_adjusted_rate"])

    def test_wilson_matches_neighbour_convention(self):
        # Same score-interval law as tools/wilson_bootstrap_ci.py; pin this
        # tool's exact-z 7/10 bounds and the endpoint clamps at 0/n, n/n.
        lo, hi = pw.wilson_ci(7, 10, pw.z_from_confidence(0.95))
        self.assertEqual((round(lo, 5), round(hi, 5)), (0.39678, 0.89221))
        lo0, _ = pw.wilson_ci(0, 8, pw.z_from_confidence(0.95))
        _, hi1 = pw.wilson_ci(8, 8, pw.z_from_confidence(0.95))
        self.assertEqual(lo0, 0.0)
        self.assertEqual(hi1, 1.0)

    def test_generated_rows_end_to_end(self):
        """--generate output feeds the same CLI via stdin, rc 0."""
        gen = subprocess.run(
            CLI + ["--generate", "150", "--seed", "3"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(gen.returncode, 0)
        run = subprocess.run(CLI + ["--json", "-"], input=gen.stdout,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        doc = json.loads(run.stdout)
        self.assertEqual(doc["n_models"], 3)


class TestDoctests(unittest.TestCase):
    def test_doctests(self):
        import doctest
        fails = doctest.testmod(pw, verbose=False)[0]
        self.assertEqual(fails, 0)


if __name__ == "__main__":
    unittest.main()
