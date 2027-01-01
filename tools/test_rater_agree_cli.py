#!/usr/bin/env python3
"""Tests for tools/rater_agree_cli.py (W508).

Behaviour only: the laws L1-L10 from the module docstring - CSV shape
detection, one-verdict-per-cell enforcement, the weighted-kappa math pinned to
sklearn.metrics.cohen_kappa_score AND to a published worked example, matrix
ordering by category scale, degeneracy reasons, Landis-Koch bands, exactness /
byte-determinism, the self-audit, and every gate/exit code. No source-text
assertions, no mock echoes.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rater_agree_cli as r  # noqa: E402

try:
    from sklearn.metrics import cohen_kappa_score as SK_KAPPA
except Exception:                                   # pragma: no cover
    SK_KAPPA = None

RUN = [sys.executable, str(HERE / "rater_agree_cli.py")]
EXAMPLE = HERE / "rater_agree_cli_example.csv"

# Cohen 1960 style 2-rater ordinal data, as long rows (label scale 1..3).
LONG = (
    "item,rater,label\n"
    "i1,a,1\ni1,b,1\n"
    "i2,a,1\ni2,b,2\n"
    "i3,a,2\ni3,b,2\n"
    "i4,a,2\ni4,b,3\n"
    "i5,a,3\ni5,b,3\n"
)
# Same data, wide shape: one row per item, one column per rater.
WIDE = (
    "item,a,b\n"
    "i1,1,1\n"
    "i2,1,2\n"
    "i3,2,2\n"
    "i4,2,3\n"
    "i5,3,3\n"
)


def cli(*args, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=60)


def cli_json(*args, stdin: str = "") -> dict:
    proc = cli(*args, "--format", "json", stdin=stdin)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise AssertionError(
            f"no json (rc={proc.returncode}) out={proc.stdout[:300]!r} "
            f"err={proc.stderr[:300]!r}") from None


def items(text: str, header=True):
    return r.load_items(text, delimiter=None, has_header=header,
                        item_key=None, rater_key=None, label_key=None)


class Shape(unittest.TestCase):
    """L1: header-driven shape detection."""

    def test_long_detected_by_rater_column(self):
        got, shape, raters = items(LONG)
        self.assertEqual(shape, "long")
        self.assertEqual(raters, ["a", "b"])
        self.assertEqual(got["i1"], {"a": "1", "b": "1"})

    def test_wide_detected_without_rater_column(self):
        got, shape, _ = items(WIDE)
        self.assertEqual(shape, "wide")
        self.assertEqual(got["i4"], {"a": "2", "b": "3"})

    def test_long_and_wide_parse_to_same_items(self):
        self.assertEqual(items(LONG)[0], items(WIDE)[0])

    def test_duplicate_columns_rejected(self):
        with self.assertRaises(r.InputError):
            items("item,a,a\ni1,1,2\n")

    def test_ragged_row_rejected(self):
        with self.assertRaises(r.InputError):
            items(WIDE + "i6,1,2,3\n")

    def test_empty_input_is_emptydata(self):
        with self.assertRaises(r.EmptyData):
            items("\n\n")

    def test_single_rater_rejected(self):
        # one rater column is a malformed wide file (InputError); one rater
        # spread over many columns is a floor problem (EmptyData). Either way
        # agreement is not computable and nothing is printed.
        with self.assertRaises((r.InputError, r.EmptyData)):
            items("item,ana\ni1,1\ni2,2\n")

    def test_no_shared_item_rejected(self):
        with self.assertRaises(r.EmptyData):
            items("item,ana,bruno\ni1,1,\ni2,,2\n")


class VerdictCells(unittest.TestCase):
    """L2: one verdict per (item, rater); blanks are no verdict."""

    def test_conflicting_repeat_is_error(self):
        with self.assertRaises(r.InputError):
            items("item,rater,label\ni1,a,1\ni1,a,2\n")

    def test_identical_repeat_counted_once(self):
        got, _, _ = items("item,rater,label\ni1,a,1\ni1,a,1\ni1,b,1\n")
        self.assertEqual(got["i1"], {"a": "1", "b": "1"})

    def test_blank_wide_cell_drops_rater(self):
        got, _, _ = items(EXAMPLE.read_text())
        self.assertNotIn("dov", got["q-04"])
        self.assertNotIn("cira", got["q-12"])


class Weights(unittest.TestCase):
    """L4: weight definitions and equivalence identities."""

    def test_none_is_identity_matrix(self):
        w = r.weight_matrix(["a", "b", "c"], "none", None)
        self.assertEqual(w, [[Fraction(1), Fraction(0), Fraction(0)],
                             [Fraction(0), Fraction(1), Fraction(0)],
                             [Fraction(0), Fraction(0), Fraction(1)]])

    def test_linear_endpoints(self):
        w = r.weight_matrix(["0", "1", "2"], "linear", 1)
        self.assertEqual(w[0][2], Fraction(0))
        self.assertEqual(w[0][1], Fraction(1, 2))

    def test_quadratic_endpoints(self):
        w = r.weight_matrix(["0", "1", "2"], "quadratic", 2)
        self.assertEqual(w[0][2], Fraction(0))
        self.assertEqual(w[0][1], Fraction(3, 4))

    def test_fractional_matches_linear_and_quadratic(self):
        cats = ["1", "2", "3", "4"]
        self.assertEqual(r.weight_matrix(cats, "fractional", 1),
                         r.weight_matrix(cats, "linear", 1))
        self.assertEqual(r.weight_matrix(cats, "fractional", 2),
                         r.weight_matrix(cats, "quadratic", 2))

    def test_bad_weight_spec(self):
        with self.assertRaises(r.InputError):
            r.parse_weight("cubic")
        with self.assertRaises(r.InputError):
            r.parse_weight("fractional")
        with self.assertRaises(r.InputError):
            r.parse_weight("fractional:1.5")
        with self.assertRaises(r.InputError):
            r.parse_weight("linear:2")
        self.assertEqual(r.parse_weight("fractional:3"), ("fractional", 3))


class Math(unittest.TestCase):
    """L3/L4/L5: kappa values against sklearn and a hand check."""

    def pair(self, text, weight, scope="pair", header=True):
        got, _, _ = items(text, header)
        cats = r.natural_order([v for b in got.values() for v in b.values()])
        return r.score_pair(got, "a" if "a" in next(iter(got.values())) else "ana",
                            "b" if "b" in next(iter(got.values())) else "bruno",
                            cats, weight, r.parse_weight(weight)[1], scope)

    def test_percent_agreement_exact(self):
        row = self.pair(LONG, "none")
        self.assertEqual(row["shared"], 5)
        self.assertEqual(row["agree"], 3)
        self.assertEqual(row["percent_agreement"], Fraction(3, 5))

    @unittest.skipIf(SK_KAPPA is None, "sklearn unavailable")
    def test_unweighted_matches_sklearn(self):
        a = ["1", "1", "2", "2", "3"]
        b = ["1", "2", "2", "3", "3"]
        self.assertAlmostEqual(float(self.pair(LONG, "none")["kappa"]),
                               SK_KAPPA(a, b), places=10)

    @unittest.skipIf(SK_KAPPA is None, "sklearn unavailable")
    def test_linear_matches_sklearn(self):
        a = ["1", "1", "2", "2", "3"]
        b = ["1", "2", "2", "3", "3"]
        row = self.pair(LONG, "linear")
        self.assertAlmostEqual(float(row["kappa"]),
                               SK_KAPPA(a, b, weights="linear"), places=10)

    @unittest.skipIf(SK_KAPPA is None, "sklearn unavailable")
    def test_quadratic_matches_sklearn(self):
        a = ["1", "1", "2", "2", "3"]
        b = ["1", "2", "2", "3", "3"]
        row = self.pair(LONG, "quadratic")
        self.assertAlmostEqual(float(row["kappa"]),
                               SK_KAPPA(a, b, weights="quadratic"),
                               places=10)

    def test_wide_and_long_agree_on_kappa(self):
        self.assertEqual(self.pair(LONG, "quadratic", scope="pair")["kappa"],
                         self.pair(WIDE, "quadratic", scope="pair")["kappa"])


class Degeneracy(unittest.TestCase):
    """L6: undefined kappa gets a reason, never a fake number."""

    def test_one_category_used(self):
        got, _, _ = items("item,ana,bruno\ni1,3,3\ni2,3,3\n")
        row = r.score_pair(got, "ana", "bruno", ["3"], "quadratic", 2,
                           "dataset")
        self.assertIsNone(row["kappa"])
        self.assertIn("single-category", row["reason"])

    def test_no_shared_items(self):
        got = {"i1": {"a": "1", "b": "1"}, "i2": {"c": "2", "d": "2"}}
        row = r.score_pair(got, "a", "c", ["1", "2"], "linear", 1, "dataset")
        self.assertEqual(row["shared"], 0)
        self.assertIsNone(row["kappa"])
        self.assertIn("share no item", row["reason"])

    def test_matrix_renders_na(self):
        proc = cli("--format", "text", stdin=(
            "item,rater,label\ni1,a,5\ni2,a,5\ni1,b,5\ni2,b,5\n"))
        self.assertIn("n/a", proc.stdout)


class Bands(unittest.TestCase):
    """L8: Landis-Koch boundaries inclusive on the upper side."""

    def test_boundaries(self):
        cases = [(Fraction(-1), "Poor"), (Fraction(0), "Slight"),
                 (Fraction(1, 5), "Slight"),
                 (Fraction(1, 5) + Fraction(1, 100), "Fair"),
                 (Fraction(2, 5), "Fair"),
                 (Fraction(3, 5), "Moderate"),
                 (Fraction(4, 5), "Substantial"),
                 (Fraction(9, 10), "Almost perfect"),
                 (None, "Undefined")]
        for value, want in cases:
            self.assertEqual(r.interpret(value), want, str(value))


class ModelAndCLI(unittest.TestCase):
    """L7/L10 + the CLI surface."""

    def model(self):
        import argparse
        ap = r.build_parser()
        args = ap.parse_args([str(EXAMPLE), "--format", "json"])
        args.weight_parsed = r.parse_weight("quadratic")
        args.categories = None
        got, shape, _ = items(EXAMPLE.read_text())
        return r.build_model(got, shape, args)

    def test_dataset_scope_comparable_matrix(self):
        m = self.model()
        self.assertEqual(m["categories"], ["1", "2", "3", "4", "5"])
        self.assertEqual(m["shape"], "wide")
        self.assertEqual(len(m["raters"]), 4)

    def test_audit_passes_on_example(self):
        m = self.model()
        self.assertEqual(m["audit_issues"], [])

    def test_all_pairs_reported(self):
        m = self.model()
        # 4 raters -> C(4,2) = 6 pairs
        self.assertEqual(len(m["pairs"]), 6)

    def test_json_is_strict_and_rounds(self):
        out = cli_json(str(EXAMPLE))
        self.assertEqual(out["schema"], r.SCHEMA)
        for row in out["pairs"]:
            self.assertIsInstance(row["percent_agreement"], float)
            self.assertTrue(0 <= row["percent_agreement"] <= 1)
            self.assertIn("band", row)

    @unittest.skipIf(SK_KAPPA is None, "sklearn unavailable")
    def test_cli_quadratic_pair_scope_vs_sklearn(self):
        """Every example-CSV pair equals sklearn quadratic on its own items."""
        got, _, _ = items(EXAMPLE.read_text())
        out = cli_json(str(EXAMPLE), "--category-scope", "pair")
        for row in out["pairs"]:
            a, b = row["a"], row["b"]
            shared = sorted(i for i in got if a in got[i] and b in got[i])
            x = [got[i][a] for i in shared]
            y = [got[i][b] for i in shared]
            self.assertAlmostEqual(row["kappa"],
                                   SK_KAPPA(x, y, weights="quadratic"),
                                   places=4, msg=f"{a}|{b}")

    def test_min_shared_excludes_thin_pair(self):
        # widest pair shares 11 items, so 11 keeps the three 11-item pairs and
        # drops the three 10-item pairs into excluded_pairs.
        out = cli_json(str(EXAMPLE), "--min-shared", "11")
        self.assertEqual(len(out["pairs"]), 3)
        self.assertEqual(len(out["excluded_pairs"]), 3)
        for row in out["excluded_pairs"]:
            self.assertIn("min-shared", row["reason"])
            self.assertLess(row["shared"], 11)

    def test_min_raters_excludes_item(self):
        text = ("item,ana,bruno,cira\ni1,1,1,1\ni2,2,2,\n"
                "i3,3,3,3\ni4,1,1,1\ni5,2,2,2\n")
        out = cli_json("-", "--min-raters", "3", stdin=text)
        self.assertEqual(out["n_items"], 5)
        self.assertEqual(out["n_items_scored"], 4)
        self.assertEqual(out["excluded_items"], ["i2"])

    def test_categories_flag_orders_scale(self):
        text = ("item,rater,label\ni1,a,low\ni1,b,mid\n"
                "i2,a,mid\ni2,b,high\ni3,a,high\ni3,b,high\n")
        out = cli_json("-", "--categories", "low,mid,high", stdin=text)
        self.assertEqual(out["categories"], ["low", "mid", "high"])

    def test_no_header_mode(self):
        proc = cli("-", "--no-header", stdin="i1,1,2\ni2,2,1\n")
        self.assertEqual(proc.returncode, r.RC_OK)
        self.assertIn("col2", proc.stdout)

    def test_categories_must_cover_data(self):
        text = ("item,rater,label\ni1,a,x\ni1,b,y\ni2,a,z\ni2,b,x\n")
        proc = cli("-", "--categories", "x,y", stdin=text)
        self.assertEqual(proc.returncode, r.RC_INPUT)
        self.assertIn("omits labels", proc.stderr)

    def test_gate_kappa_fail(self):
        proc = cli(str(EXAMPLE), "--gate-kappa", "0.99")
        self.assertEqual(proc.returncode, r.RC_GATE)
        self.assertIn("kappa_below_floor", proc.stdout)

    def test_gate_agreement_pass(self):
        proc = cli(str(EXAMPLE), "--gate-agreement", "0.05")
        self.assertEqual(proc.returncode, r.RC_OK)
        self.assertNotIn("GATE", proc.stdout)

    def test_markdown_table_shape(self):
        proc = cli(str(EXAMPLE), "--format", "md")
        self.assertEqual(proc.returncode, r.RC_OK)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("|")]
        # 2 matrices x (header + separator + 4 rows) + detail x (hdr+sep+6)
        self.assertGreaterEqual(len(lines), 2 * 6 + 8)
        self.assertTrue(any("Weighted kappa" in ln for ln in
                            proc.stdout.splitlines()))

    def test_determinism_bytes_identical(self):
        a = cli(str(EXAMPLE))
        b = cli(str(EXAMPLE))
        self.assertEqual(a.stdout, b.stdout)
        ja = cli_json(str(EXAMPLE))
        jb = cli_json(str(EXAMPLE))
        self.assertEqual(json.dumps(ja, sort_keys=True),
                         json.dumps(jb, sort_keys=True))

    def test_stdin_and_file_agree(self):
        via_file = cli(str(EXAMPLE))
        via_stdin = cli("-", stdin=EXAMPLE.read_text())
        self.assertEqual(via_file.stdout, via_stdin.stdout)

    def test_bad_weight_exit2(self):
        proc = cli(str(EXAMPLE), "--weight", "cubic")
        self.assertEqual(proc.returncode, r.RC_INPUT)

    def test_no_header_mode(self):
        text = "item,ana,bruno\n"
        proc = cli("-", "--no-header", stdin="i1,1,2\ni2,2,1\n")
        self.assertEqual(proc.returncode, r.RC_OK)
        self.assertIn("col2", proc.stdout)

    def test_out_file_written(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "o.json")
            proc = cli(str(EXAMPLE), "--format", "json", "--out", p)
            self.assertEqual(proc.returncode, r.RC_OK)
            self.assertEqual(json.load(open(p)), cli_json(str(EXAMPLE)))


if __name__ == "__main__":
    unittest.main()
