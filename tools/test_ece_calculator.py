#!/usr/bin/env python3
"""Unit tests for tools/ece_calculator.py (stdlib unittest, run under pytest).

Synthetic mini-records in temp dirs only: no network, no clock, no reads of
the real site/ tree. Every LAW in the module docstring is pinned here, plus
the rc contract and a subprocess cross-check of the equal-width ECE against
the shipped scripts/ece_calibration.py.
"""
from __future__ import annotations

import doctest
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

sys.path.insert(0, os.path.dirname(__file__))

import ece_calculator as m  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "ece_calculator.py")
REPO = os.path.dirname(HERE)
CROSS = os.path.join(REPO, "scripts", "ece_calibration.py")

# N=6, mixed: two 0.9 (1 pass/1 fail), one 0.3 (fail), one 0.7 (pass),
# one 1.0 (pass), one 0.0 (fail). Hand-checkable everywhere.
SAMPLE = [
    {"confidence": 0.9, "correct": True},
    {"confidence": 0.9, "correct": False},
    {"confidence": 0.3, "correct": False},
    {"confidence": 0.7, "correct": True},
    {"confidence": 1.0, "correct": True},
    {"confidence": 0.0, "correct": False},
]


def rows_of(records):
    """Parse exactly as the CLI does (decimal-normalised Fractions)."""
    return [m._parse_record(r, i + 1) for i, r in enumerate(records)]


def _write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")
    return path


def _run_cli(args, stdin=None):
    return subprocess.run([sys.executable, CLI, *args], input=stdin,
                          capture_output=True, text=True, timeout=30)


def _tmp_jsonl(records):
    d = tempfile.TemporaryDirectory()
    path = _write_jsonl(os.path.join(d.name, "a.jsonl"), records)
    return d, path


class ExactLaw(unittest.TestCase):
    """LAW 1: every aggregate is a Fraction from exact rational sums."""

    def test_bin_aggregates_are_fractions(self):
        t = m.table(rows_of(SAMPLE), M=5)
        for scheme in t:
            for b in t[scheme]:
                if b["n"]:
                    self.assertIsInstance(b["conf"], Fraction)
                    self.assertIsInstance(b["acc"], Fraction)
                    self.assertIsInstance(b["gap"], Fraction)
                    self.assertIsInstance(b["contribution"], Fraction)
        self.assertIsInstance(m.ece(t, "equal_width"), Fraction)
        self.assertIsInstance(m.mce(t, "equal_width"), Fraction)
        self.assertIsInstance(m.brier(rows_of(SAMPLE)), Fraction)

    def test_ece_equals_sum_of_contributions(self):
        t = m.table(rows_of(SAMPLE), M=5)
        for scheme in t:
            total = sum((b["contribution"] for b in t[scheme]), Fraction(0))
            self.assertEqual(m.ece(t, scheme), total)

    def test_equal_width_ece_matches_hand_number(self):
        # M=5, N=6: [0,.2) n=1 gap=.2; [.2,.4) n=1 gap=.3; [.4,.6) empty;
        # [.6,.8) n=1 gap=.3; [.8,1.0] n=3 conf=13/15 acc=2/3 gap=1/5.
        # ECE = (1+3+3+3)/60 = 1/4? No — recompute exactly: contributions
        # .2/6 + .3/6 + .3/6 + (3*(1/5))/6 = (0.2+0.3+0.3+0.6)/6 = 1.4/6.
        t = m.table(rows_of(SAMPLE), M=5)
        self.assertEqual(m.ece(t, "equal_width"), Fraction(14, 60))
        self.assertEqual(m.ece(t, "equal_width"), Fraction(7, 30))


class PopulationLaw(unittest.TestCase):
    """LAW 2: N >= 2 and 1 <= M <= N; M > N is an input law, never shrunk."""

    def test_min_two_predictions(self):
        d, path = _tmp_jsonl([{"confidence": 0.5, "correct": True}])
        with self.assertRaises(m.InputLaw):
            m.load_jsonl(path)
        d.cleanup()

    def test_bins_greater_than_n_rejected_cli(self):
        rec = [{"confidence": 0.5, "correct": True},
               {"confidence": 0.5, "correct": False}]
        d, path = _tmp_jsonl(rec)
        p = _run_cli([path, "--bins", "3"])
        d.cleanup()
        self.assertEqual(p.returncode, 3)
        self.assertIn("could not all be filled", p.stderr)

    def test_bins_greater_than_n_rejected_api(self):
        r = [(Fraction("0.5"), 1), (Fraction("0.4"), 0)]
        with self.assertRaises(m.InputLaw):
            m.table(r, M=3)

    def test_bins_one_is_valid(self):
        rows = rows_of(SAMPLE)
        t = m.table(rows, M=1)
        acc = Fraction(3, 6)
        conf = sum((p for p, _ in rows), Fraction(0)) / 6
        self.assertEqual(t["equal_width"][0]["n"], 6)
        self.assertEqual(m.ece(t, "equal_width"), abs(acc - conf))


class TailLaw(unittest.TestCase):
    """LAW 3: equal-mass bins are floor(N/M) except the remainder tail."""

    def test_populations_floor_then_remainder(self):
        r = [(Fraction("0.1"), 0), (Fraction("0.2"), 1), (Fraction("0.3"), 0),
             (Fraction("0.4"), 1), (Fraction("0.5"), 0), (Fraction("0.6"), 1)]
        t = m.table(r, M=4)  # per=1 -> 1,1,1, remainder 3
        sizes = [b["n"] for b in t["equal_mass"]]
        self.assertEqual(sum(sizes), 6)
        self.assertEqual(sizes, [1, 1, 1, 3])

    def test_ties_broken_by_file_order(self):
        r = [(Fraction("0.5"), 1), (Fraction("0.5"), 0),
             (Fraction("0.5"), 1), (Fraction("0.5"), 0)]
        t = m.table(r, M=2)
        self.assertEqual([b["n"] for b in t["equal_mass"]], [2, 2])
        self.assertEqual(t["equal_mass"][0]["acc"], Fraction(1, 2))
        self.assertEqual(t["equal_mass"][0]["lo"], Fraction("0.5"))


class EmptyLaw(unittest.TestCase):
    """LAW 4: an empty equal-width bin is carried, contributes nothing."""

    def test_empty_bin_carried_and_zero(self):
        # N=2, M=2: both items < 0.5 -> the upper bin is empty.
        r = [(Fraction("0.05"), 0), (Fraction("0.15"), 1)]
        t = m.table(r, M=2)
        empties = [b for b in t["equal_width"] if b["n"] == 0]
        self.assertEqual(len(empties), 1)
        for b in empties:
            self.assertIsNone(b["conf"])
            self.assertIsNone(b["acc"])
            self.assertEqual(b["contribution"], Fraction(0))

    def test_single_nonempty_zero_correction(self):
        # M=1 -> k=1 non-empty bin for both schemes -> ECET == ECE (k<2).
        r = [(Fraction("0.9"), 1), (Fraction("0.9"), 1)]
        t = m.table(r, M=1)
        for scheme in t:
            self.assertEqual(len(m._nonempty(t[scheme])), 1)
            self.assertEqual(m.ecet(t, scheme), m.ece(t, scheme))


class GapLaw(unittest.TestCase):
    """LAW 5: gap = acc-conf signed; metrics use |gap|; direction by sign."""

    def test_gap_signed_and_abs(self):
        r = [(Fraction("0.9"), 0), (Fraction("0.9"), 0), (Fraction("0.9"), 0)]
        t = m.table(r, M=3)
        b = [x for x in t["equal_width"] if x["n"]][0]
        self.assertLess(b["gap"], 0)          # overconfident
        self.assertEqual(b["abs_gap"], -b["gap"])
        self.assertEqual(m.direction(t, "equal_width"), "overconfident")

    def test_underconfident_direction(self):
        r = [(Fraction("0.1"), 1), (Fraction("0.1"), 1), (Fraction("0.1"), 1)]
        t = m.table(r, M=3)
        self.assertEqual(m.direction(t, "equal_width"), "underconfident")

    def test_calibrated_direction(self):
        r = [(Fraction("0.5"), 1), (Fraction("0.5"), 0)]
        t = m.table(r, M=2)
        self.assertEqual(m.direction(t, "equal_width"), "calibrated")
        self.assertEqual(m.ece(t, "equal_width"), Fraction(0))


class AbsorbLaw(unittest.TestCase):
    """LAW 6: last equal-width bin covers [.., 1.0] inclusive."""

    def test_one_absorbed_in_last_bin(self):
        # N=3, M=3: [0,1/3) 0.4? no, 0.4 in [1/3,2/3); last bin gets 0.9+1.0.
        r = [(Fraction("1.0"), 1), (Fraction("0.9"), 0), (Fraction("0.4"), 0)]
        t = m.table(r, M=3)
        self.assertEqual(t["equal_width"][-1]["n"], 2)
        self.assertEqual(t["equal_width"][-1]["acc"], Fraction(1, 2))

    def test_no_item_double_counted(self):
        for M in (1, 2, 3, 5, 6):
            t = m.table(rows_of(SAMPLE), M=M)
            self.assertEqual(sum(b["n"] for b in t["equal_width"]), len(SAMPLE))
            self.assertEqual(sum(b["n"] for b in t["equal_mass"]), len(SAMPLE))


class EcetLaw(unittest.TestCase):
    """LAW 7: ECET = ECE + sqrt(s2/k) >= ECE; k<2 -> ECET == ECE."""

    def test_correction_matches_standard_error(self):
        t = m.table(rows_of(SAMPLE), M=5)
        filled = m._nonempty(t["equal_width"])
        k = len(filled)
        e = m.ece(t, "equal_width")
        s2 = sum((b["abs_gap"] - e) ** 2 for b in filled) / Fraction(k - 1)
        expected = e + math.sqrt(float(s2) / k)
        self.assertAlmostEqual(m.ecet(t, "equal_width"), expected, places=12)

    def test_ecet_at_least_ece(self):
        for M in (3, 5, 6):
            t = m.table(rows_of(SAMPLE), M=M)
            for scheme in t:
                self.assertGreaterEqual(m.ecet(t, scheme), m.ece(t, scheme))

    def test_single_bin_zero_correction(self):
        t = m.table(rows_of(SAMPLE), M=1)
        self.assertEqual(m.ecet(t, "equal_width"), m.ece(t, "equal_width"))


class BrierLaw(unittest.TestCase):
    """LAW 8: Brier = mean (p-y)^2, binning-independent."""

    def test_brier_exact(self):
        r = rows_of(SAMPLE)
        hand = sum(((p - Fraction(y)) ** 2 for p, y in r), Fraction(0)) / len(r)
        self.assertEqual(m.brier(r), hand)
        self.assertEqual(m.brier(r), Fraction(1, 6))

    def test_brier_ignores_order(self):
        r = rows_of(SAMPLE)
        self.assertEqual(m.brier(r), m.brier(list(reversed(r))))


class BoundsLaw(unittest.TestCase):
    """LAW 9: 0 <= ECE <= MCE <= 1; ECET >= ECE; calibrated table -> zeros."""

    def test_ordering_over_grid(self):
        for M in range(1, 7):
            t = m.table(rows_of(SAMPLE), M=M)
            for scheme in t:
                e, mc = m.ece(t, scheme), m.mce(t, scheme)
                self.assertLessEqual(Fraction(0), e)
                self.assertLessEqual(e, mc)
                self.assertLessEqual(mc, Fraction(1))

    def test_perfectly_calibrated_zero(self):
        r = [(Fraction("1.0"), 1)] * 10
        t = m.table(r, M=5)
        for scheme in t:
            self.assertEqual(m.ece(t, scheme), Fraction(0))
            self.assertEqual(m.ecet(t, scheme), m.ece(t, scheme))


class CustomLaw(unittest.TestCase):
    """LAW 10: --edges adds a third scheme; stray p is rc 3."""

    def test_edges_add_custom_scheme(self):
        t = m.table(rows_of(SAMPLE), M=5,
                    edges=[Fraction(0), Fraction("0.5"), Fraction(1)])
        self.assertIn("custom", t)
        self.assertEqual(sum(b["n"] for b in t["custom"]), len(SAMPLE))

    def test_stray_outside_edges_is_rc3(self):
        d, path = _tmp_jsonl(SAMPLE)
        p = _run_cli([path, "--bins", "5", "--edges", "0.4,0.6"])
        d.cleanup()
        self.assertEqual(p.returncode, 3)
        self.assertIn("outside --edges coverage", p.stderr)

    def test_malformed_edges_is_rc3(self):
        d, path = _tmp_jsonl(SAMPLE)
        p_bad = _run_cli([path, "--edges", "0,abc"])
        p_rev = _run_cli([path, "--edges", "0.5,0.2"])
        p_out = _run_cli([path, "--edges", "0,1.5"])
        d.cleanup()
        self.assertEqual(p_bad.returncode, 3)
        self.assertEqual(p_rev.returncode, 3)
        self.assertEqual(p_out.returncode, 3)

    def test_edges_final_inclusive(self):
        r = [(Fraction("0.75"), 1), (Fraction("0.25"), 0)]
        t = m.table(r, M=2, edges=[Fraction(0), Fraction("0.5"), Fraction(1)])
        self.assertEqual([b["n"] for b in t["custom"]], [1, 1])
        self.assertEqual(t["custom"][-1]["acc"], Fraction(1))


class DeterminismLaw(unittest.TestCase):
    """LAW 11: two runs on the same input are byte-identical."""

    def test_two_runs_identical(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        a = _run_cli(["-", "--bins", "4"], stdin=stdin)
        b = _run_cli(["-", "--bins", "4"], stdin=stdin)
        self.assertEqual((a.returncode, a.stdout, a.stderr),
                         (b.returncode, b.stdout, b.stderr))

    def test_json_runs_identical(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        a = _run_cli(["-", "--bins", "4", "--json"], stdin=stdin)
        b = _run_cli(["-", "--bins", "4", "--json"], stdin=stdin)
        self.assertEqual(a.stdout, b.stdout)


class ParseContract(unittest.TestCase):
    """Input law: confidence number in [0,1]; correct bool or exactly 0/1."""

    def test_rejects_bool_confidence(self):
        with self.assertRaises(m.InputLaw):
            m._parse_record({"confidence": True, "correct": 1}, 1)

    def test_rejects_out_of_range(self):
        with self.assertRaises(m.InputLaw):
            m._parse_record({"confidence": 1.5, "correct": 1}, 1)

    def test_rejects_nonfinite(self):
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(m.InputLaw):
                m._parse_record({"confidence": bad, "correct": 1}, 1)

    def test_rejects_correct_two(self):
        with self.assertRaises(m.InputLaw):
            m._parse_record({"confidence": 0.5, "correct": 2}, 1)

    def test_rejects_missing_key(self):
        with self.assertRaises(m.InputLaw):
            m._parse_record({"confidence": 0.5}, 1)

    def test_accepts_zero_one_int(self):
        p, y = m._parse_record({"confidence": 0.5, "correct": 1}, 1)
        self.assertEqual((p, y), (Fraction("0.5"), 1))

    def test_decimal_normalisation(self):
        # 0.1 float must normalise to exact 1/10, not the binary repr.
        p, _ = m._parse_record({"confidence": 0.1, "correct": 1}, 1)
        self.assertEqual(p, Fraction(1, 10))


class CliContract(unittest.TestCase):
    def test_stdin_ok_rc_zero(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--bins", "5"], stdin=stdin)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertIn("equal_width", p.stdout)
        self.assertIn("equal_mass", p.stdout)
        self.assertIn("worst bin", p.stdout)

    def test_json_envelope_shape(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--bins", "5", "--json"], stdin=stdin)
        self.assertEqual(p.returncode, 0)
        doc = json.loads(p.stdout)
        self.assertEqual(doc["schema"], "l3-portfolio/ece-calculator/v1")
        self.assertEqual(doc["n"], 6)
        self.assertEqual(doc["bins"], 5)
        for scheme in ("equal_width", "equal_mass"):
            s = doc["schemes"][scheme]
            for key in ("ece", "mce", "ecet", "ecet_correction",
                        "direction", "worst_bin", "bins"):
                self.assertIn(key, s)
            self.assertEqual(len(s["bins"]), 5)

    def test_markdown_tables(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--bins", "5", "--markdown"], stdin=stdin)
        self.assertEqual(p.returncode, 0)
        self.assertIn("### equal_width reliability bins", p.stdout)
        self.assertIn("### equal_mass reliability bins", p.stdout)
        self.assertIn("| scheme | ECE | MCE | ECET |", p.stdout)

    def test_quiet_suppresses_body(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--bins", "5", "--quiet"], stdin=stdin)
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_json_out_writes_file(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "env.json")
            p = _run_cli(["-", "--bins", "5", "--quiet", "--json-out", out],
                         stdin=stdin)
            self.assertEqual(p.returncode, 0)
            with open(out, encoding="utf-8") as fh:
                doc = json.load(fh)
            self.assertEqual(doc["schema"], "l3-portfolio/ece-calculator/v1")

    def test_gate_violation_rc_one(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--bins", "5", "--quiet", "--max-ece", "0.05"],
                     stdin=stdin)
        self.assertEqual(p.returncode, 1)
        self.assertIn("GATE FAIL", p.stderr)

    def test_gate_pass_rc_zero(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--bins", "5", "--quiet", "--max-ece", "0.9"],
                     stdin=stdin)
        self.assertEqual(p.returncode, 0)

    def test_gate_ace_and_ecet(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p_ace = _run_cli(["-", "--bins", "5", "--quiet", "--max-ace", "0.01"],
                         stdin=stdin)
        p_ecet = _run_cli(["-", "--bins", "5", "--quiet", "--max-ecet", "0.01"],
                          stdin=stdin)
        self.assertEqual(p_ace.returncode, 1)
        self.assertIn("equal-mass ACE", p_ace.stderr)
        self.assertEqual(p_ecet.returncode, 1)
        self.assertIn("ECET", p_ecet.stderr)

    def test_bad_json_rc_three(self):
        p = _run_cli(["-"], stdin="not json\n{}\n")
        self.assertEqual(p.returncode, 3)

    def test_missing_file_rc_three(self):
        p = _run_cli(["/nonexistent/path/ece-input.jsonl"])
        self.assertEqual(p.returncode, 3)

    def test_unknown_flag_rc_two(self):
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        p = _run_cli(["-", "--nope"], stdin=stdin)
        self.assertEqual(p.returncode, 2)


class CrossCheckAgainstShippedScript(unittest.TestCase):
    """Equal-width ECE must agree with scripts/ece_calibration.py (float)."""

    def test_equal_width_ece_matches(self):
        if not os.path.exists(CROSS):
            self.skipTest("scripts/ece_calibration.py not present")
        stdin = "".join(json.dumps(r) + "\n" for r in SAMPLE)
        # M=6 = N: legal for both schemes here and for the cross script.
        mine_raw = _run_cli(["-", "--bins", "6", "--json"], stdin=stdin)
        theirs_raw = subprocess.run(
            [sys.executable, CROSS, "--input", "-", "--bins", "6", "--json"],
            input=stdin, capture_output=True, text=True, timeout=30)
        self.assertEqual(mine_raw.returncode, 0, mine_raw.stderr)
        self.assertEqual(theirs_raw.returncode, 0, theirs_raw.stderr)
        mine = json.loads(mine_raw.stdout)
        theirs = json.loads(theirs_raw.stdout)
        self.assertAlmostEqual(mine["schemes"]["equal_width"]["ece"],
                               theirs["ece"], places=9)
        self.assertAlmostEqual(mine["schemes"]["equal_width"]["mce"],
                               theirs["mce"], places=9)
        self.assertAlmostEqual(mine["brier"], theirs["brier_score"], places=9)

    def test_equal_mass_differs_from_equal_width(self):
        # The new axis must actually be a new number on this input.
        t = m.table(rows_of(SAMPLE), M=3)
        self.assertNotEqual(m.ece(t, "equal_width"), m.ece(t, "equal_mass"))


class Doctests(unittest.TestCase):
    def test_module_doctests(self):
        results = doctest.testmod(m, verbose=False)
        self.assertEqual(results.failed, 0)


if __name__ == "__main__":
    unittest.main()
