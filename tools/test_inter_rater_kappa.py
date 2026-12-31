#!/usr/bin/env python3
"""Tests for tools/inter_rater_kappa.py (W488).

Behaviour only: the laws L1-L10 from the module docstring - input shape,
exclusion floors, the Fleiss/Cohen math pinned to the published worked
example, degeneracy handling, Landis-Koch band boundaries, nearest-rank
intervals with Bonferroni pair correction, determinism, the self-audit and
every gate/exit code. No source-text assertions, no mock echoes.
"""
from __future__ import annotations

import gzip
import json
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inter_rater_kappa as k  # noqa: E402

RUN = [sys.executable, str(HERE / "inter_rater_kappa.py")]

WIKI_ROWS = [[0, 0, 0, 0, 14], [0, 2, 6, 4, 2], [0, 0, 3, 5, 6],
             [0, 3, 9, 2, 0], [2, 2, 8, 1, 1], [7, 7, 0, 0, 0],
             [3, 2, 6, 3, 0], [2, 5, 3, 2, 2], [6, 5, 2, 1, 0],
             [0, 2, 2, 3, 7]]
WIKI_CATS = ["c1", "c2", "c3", "c4", "c5"]


def wiki_items() -> dict:
    """The Fleiss worked example as long records: 10 subjects x 14 raters."""
    items: dict = {}
    for i, counts in enumerate(WIKI_ROWS):
        rid = 0
        for j, c in enumerate(counts):
            for _ in range(c):
                rid += 1
                items.setdefault(f"subj{i + 1}", {})[f"rat{rid:02d}"] = \
                    WIKI_CATS[j]
    return items


def rows_text(records) -> str:
    return "\n".join(json.dumps(r, sort_keys=True) for r in records) + "\n"


def cli(*args, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=60)


def cli_json(*args, stdin: str = "") -> dict:
    proc = cli(*args, "--json", stdin=stdin)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise AssertionError(
            f"no json on stdout (rc={proc.returncode}): "
            f"stderr={proc.stderr[:400]!r}") from None


def fixture(stdin: str = "", **flags) -> str:
    gen = cli("--generate", str(flags.pop("n", "12")), "--seed",
              str(flags.pop("seed", "5")))
    assert gen.returncode == 0, gen.stderr
    return gen.stdout


# ---------------------------------------------------------------------------
# L1 shape
# ---------------------------------------------------------------------------

class TestShape(unittest.TestCase):
    def test_minimal_valid(self):
        items = k.parse_records(rows_text([
            {"item_id": "q1", "rater": "a", "label": "yes"},
            {"item_id": "q1", "rater": "b", "label": "no"}]))
        self.assertEqual(items["q1"], {"a": "yes", "b": "no"})

    def test_missing_item_key(self):
        with self.assertRaises(k.InputError):
            k.parse_records(rows_text([{"rater": "a", "label": "yes"}]))

    def test_missing_rater_key(self):
        with self.assertRaises(k.InputError):
            k.parse_records(rows_text([{"item_id": "q", "label": "yes"}]))

    def test_missing_label_key(self):
        with self.assertRaises(k.InputError):
            k.parse_records(rows_text([{"item_id": "q", "rater": "a"}]))

    def test_empty_label_rejected(self):
        with self.assertRaises(k.InputError):
            k.parse_records(rows_text([{"item_id": "q", "rater": "a",
                                         "label": "   "}]))

    def test_null_label_rejected(self):
        with self.assertRaises(k.InputError):
            k.parse_records(rows_text([{"item_id": "q", "rater": "a",
                                         "label": None}]))

    def test_bool_label_rejected(self):
        with self.assertRaises(k.InputError):
            k.parse_records(rows_text([{"item_id": "q", "rater": "a",
                                         "label": True}]))

    def test_numeric_labels_coerced(self):
        items = k.parse_records(rows_text([
            {"item_id": 1, "rater": "a", "label": 0},
            {"item_id": 1, "rater": "b", "label": 1}]))
        self.assertEqual(items["1"], {"a": "0", "b": "1"})

    def test_duplicate_verdict_rejected(self):
        raw = rows_text([{"item_id": "q1", "rater": "a", "label": "yes"},
                         {"item_id": "q1", "rater": "a", "label": "no"}])
        with self.assertRaises(k.InputError) as ctx:
            k.parse_records(raw)
        self.assertIn("duplicate", str(ctx.exception))

    def test_duplicate_same_label_also_rejected(self):
        raw = rows_text([{"item_id": "q1", "rater": "a", "label": "yes"},
                         {"item_id": "q1", "rater": "a", "label": "yes"}])
        with self.assertRaises(k.InputError):
            k.parse_records(raw)

    def test_alias_scan_order(self):
        items = k.parse_records(rows_text([
            {"task": "t1", "judge": "j", "verdict": "ok"},
            {"task": "t1", "annotator": "j2", "rating": "bad"}]))
        self.assertEqual(items["t1"], {"j": "ok", "j2": "bad"})

    def test_custom_keys_win(self):
        raw = rows_text([{"x": "1", "y": "a", "z": "hi"},
                         {"x": "1", "y": "b", "z": "lo"}])
        items = k.parse_records(raw, "x", "y", "z")
        self.assertEqual(items["1"], {"a": "hi", "b": "lo"})

    def test_missing_custom_key_errors(self):
        raw = rows_text([{"item_id": "1", "y": "a", "label": "hi"}])
        with self.assertRaises(k.InputError):
            k.parse_records(raw, None, "y", "z")

    def test_wrapper_and_array_and_jsonl(self):
        recs = [{"item_id": "q", "rater": "a", "label": "1"},
                {"item_id": "q", "rater": "b", "label": "1"}]
        for doc in (recs, {"labels": recs}, {"rows": recs}):
            items = k.parse_records(json.dumps(doc))
            self.assertEqual(len(items["q"]), 2)

    def test_bare_single_record(self):
        items = k.parse_records(json.dumps(
            {"item_id": "q", "rater": "a", "label": "x"}))
        self.assertEqual(items, {"q": {"a": "x"}})

    def test_object_without_rows_errors(self):
        with self.assertRaises(k.InputError):
            k.parse_records('{"meta": "notes"}')

    def test_non_object_row_errors(self):
        with self.assertRaises(k.InputError):
            k.parse_records('["just a string"]')

    def test_garbage_jsonl_line_errors(self):
        raw = '{"item_id":"q","rater":"a","label":"x"}\nnot json\n'
        with self.assertRaises(k.InputError) as ctx:
            k.parse_records(raw)
        self.assertIn("line 2", str(ctx.exception))


# ---------------------------------------------------------------------------
# L2 floors, exclusions
# ---------------------------------------------------------------------------

class TestFloors(unittest.TestCase):
    def test_one_rater_only_empty(self):
        items = k.parse_records(rows_text([
            {"item_id": "q1", "rater": "a", "label": "x"},
            {"item_id": "q2", "rater": "a", "label": "y"}]))
        with self.assertRaises(k.EmptyData):
            k.usable(items, 2)

    def test_thin_items_excluded_not_hidden(self):
        items = k.parse_records(rows_text([
            {"item_id": "q1", "rater": "a", "label": "x"},
            {"item_id": "q1", "rater": "b", "label": "x"},
            {"item_id": "q2", "rater": "a", "label": "y"}]))
        keep, dropped = k.usable(items, 2)
        self.assertEqual(sorted(keep), ["q1"])
        self.assertEqual(dropped, ["q2"])

    def test_min_raters_4(self):
        items = {}
        for r in "abcd":
            items.setdefault("q1", {})[r] = "x"
            items.setdefault("q2", {})[r] = "x"
        items["q2"]["e"] = "x"
        for r in "abc":
            items.setdefault("q3", {})[r] = "x"
        keep, dropped = k.usable(items, 4)
        self.assertEqual(sorted(keep), ["q1", "q2"])
        self.assertEqual(dropped, ["q3"])

    def test_min_raters_below_two_refused_cli(self):
        out = cli("--min-raters", "1", "/dev/null")
        self.assertEqual(out.returncode, 2)

    def test_empty_input_rc3(self):
        out = cli("-", stdin="   \n")
        self.assertEqual(out.returncode, 3)

    def test_missing_file_rc2(self):
        out = cli("/nonexistent/path.jsonl")
        self.assertEqual(out.returncode, 2)

    def test_bad_categories_cli(self):
        raw = fixture(stdin="", n=4, seed=1)
        out = cli("-", "--categories", "pass,partial,fail", stdin=raw)
        self.assertEqual(out.returncode, 2)
        self.assertIn("not in --categories", out.stderr)


# ---------------------------------------------------------------------------
# L3 Fleiss: the published worked example, exact
# ---------------------------------------------------------------------------

class TestFleiss(unittest.TestCase):
    def setUp(self):
        self.items = wiki_items()
        self.groups = k._groups_for(self.items, WIKI_CATS)
        self.overall = k.fleiss_overall(self.groups, 5)

    def test_wiki_pbar_exact(self):
        self.assertEqual(self.overall["pbar"], Fraction(172, 455))

    def test_wiki_pe_exact(self):
        self.assertEqual(self.overall["pe"], Fraction(417, 1960))

    def test_wiki_kappa(self):
        self.assertEqual(self.overall["kappa"], Fraction(4211, 20059))
        self.assertAlmostEqual(float(self.overall["kappa"]), 0.210, places=3)

    def test_wiki_n_items(self):
        self.assertEqual(self.overall["n_items"], 10)

    def test_wiki_cli_end_to_end(self):
        raw = rows_text([{"item_id": it, "rater": r, "label": lab}
                         for it, bucket in self.items.items()
                         for r, lab in bucket.items()])
        payload = cli_json("-", stdin=raw)
        self.assertEqual(payload["rc"], 0)
        rep = payload["report"]
        self.assertEqual(rep["fleiss"]["pbar"], 0.378)
        self.assertEqual(rep["fleiss"]["pe"], 0.2128)
        self.assertEqual(rep["fleiss"]["kappa"], 0.2099)
        self.assertEqual(rep["fleiss"]["band"], "Fair")

    def test_perfect_agreement_kappa_one(self):
        groups = [[0, 0, 0], [1, 1, 1], [0, 0, 0]]
        res = k.fleiss_overall(groups, 2)
        self.assertEqual(res["kappa"], Fraction(1))

    def test_varying_group_sizes_light(self):
        # Light (1995) weighting: each item contributes equally regardless
        # of rater count; item with 4 raters is NOT given more weight.
        groups = [[0, 0], [1, 1, 1, 1]]
        res = k.fleiss_overall(groups, 2)
        self.assertEqual(res["pbar"], Fraction(1))
        self.assertEqual(res["kappa"], Fraction(1))

    def test_chance_level_zero(self):
        # Half agree, half split, balanced marginals -> Pbar == Pe -> k==0.
        groups = [[0, 0], [1, 1], [0, 1], [0, 1]]
        res = k.fleiss_overall(groups, 2)
        self.assertEqual(res["kappa"], Fraction(0))


# ---------------------------------------------------------------------------
# L4 per-category
# ---------------------------------------------------------------------------

class TestPerCategory(unittest.TestCase):
    def setUp(self):
        self.groups = k._groups_for(wiki_items(), WIKI_CATS)

    def test_counts_sum_to_assignments(self):
        detail = [k.fleiss_category(self.groups, j) for j in range(5)]
        self.assertEqual(sum(d["n_assigned"] for d in detail), 140)

    def test_unused_category_none(self):
        groups = [[0, 0, 1], [0, 1, 1]]
        row = k.fleiss_category(groups, 2)
        self.assertIsNone(row["kappa"])
        self.assertEqual(row["reason"], "unused_category")
        self.assertEqual(row["n_assigned"], 0)

    def test_single_used_category_pe1(self):
        groups = [[1, 1], [1, 1, 1]]
        row = k.fleiss_category(groups, 0)
        self.assertIsNone(row["kappa"])
        self.assertEqual(row["reason"], "unused_category")
        row1 = k.fleiss_category(groups, 1)
        self.assertIsNone(row1["kappa"])
        self.assertEqual(row1["reason"], "pe_eq_1")

    def test_used_category_has_value(self):
        groups = [[0, 0, 1], [0, 1, 1]]
        row = k.fleiss_category(groups, 0)
        self.assertEqual(row["kappa"], Fraction(-1, 3))
        self.assertEqual(row["n_assigned"], 3)
        self.assertEqual(row["share"], Fraction(1, 2))

    def test_cli_detail_matches(self):
        raw = fixture(n=9, seed=2)
        payload = cli_json("-", stdin=raw)
        rep = payload["report"]
        used = sum(d["n_assigned"] for d in rep["categories_detail"])
        self.assertEqual(used, rep["n_assignments"])


# ---------------------------------------------------------------------------
# L5 Cohen + the 2-rater identity
# ---------------------------------------------------------------------------

class TestCohen(unittest.TestCase):
    def test_identity_two_raters_equals_fleiss(self):
        # With exactly two verdicts per item, the Fleiss form over that
        # pair's common items equals Cohen's kappa (L5 pinned).
        items = {f"q{i}": {"a": l1, "b": l2} for i, (l1, l2) in enumerate(
            [("x", "x"), ("x", "y"), ("y", "y"), ("y", "x"), ("x", "x"),
             ("y", "y"), ("x", "y"), ("x", "x"), ("y", "x"), ("y", "y")])}
        cats = ["x", "y"]
        groups = k._groups_for(items, cats, ("a", "b"))
        fl = k.fleiss_overall(groups, 2)
        co = k.cohen_pair(items, "a", "b")
        self.assertEqual(fl["kappa"], co["kappa"])

    def test_only_common_items(self):
        items = {"q1": {"a": "x", "b": "x"}, "q2": {"a": "y"}}
        co = k.cohen_pair(items, "a", "b")
        self.assertEqual(co["n"], 1)
        self.assertEqual(co["reason"], "single_common_item")

    def test_no_common_items(self):
        items = {"q1": {"a": "x"}, "q2": {"b": "y"}}
        co = k.cohen_pair(items, "a", "b")
        self.assertEqual(co["n"], 0)
        self.assertEqual(co["reason"], "no_common_items")
        self.assertIsNone(co["kappa"])

    def test_perfect_pair(self):
        items = {"q1": {"a": "x", "b": "x"}, "q2": {"a": "y", "b": "y"}}
        co = k.cohen_pair(items, "a", "b")
        self.assertEqual(co["po"], Fraction(1))
        self.assertEqual(co["kappa"], Fraction(1))

    def test_classic_textbook_pair(self):
        # Cohen 1960 style: 50/50 yes/no, 20 items, 14 agreements with
        # skewed marginals -> computed by hand via marginals.
        items = {}
        seq = ([("yes", "yes")] * 12 + [("no", "no")] * 2
               + [("yes", "no")] * 3 + [("no", "yes")] * 3)
        for i, (la, lb) in enumerate(seq):
            items[f"q{i}"] = {"a": la, "b": lb}
        co = k.cohen_pair(items, "a", "b")
        self.assertEqual(co["n"], 20)
        self.assertEqual(co["po"], Fraction(14, 20))
        # marginals: a yes 15 no 5 ; b yes 15 no 5 -> pe = 250/400
        self.assertEqual(co["pe"], Fraction(250, 400))
        self.assertEqual(co["kappa"], Fraction(1, 5))

    def test_pairwise_sorted_unique(self):
        items = {f"q{i}": {r: ("x" if (i + j) % 3 else "y")
                           for j, r in enumerate("cba")}
                 for i in range(6)}
        pairs = k.pairwise(items)
        keys = [(p["a"], p["b"]) for p in pairs]
        self.assertEqual(keys, [("a", "b"), ("a", "c"), ("b", "c")])

    def test_pairs_only_restricts(self):
        raw = fixture(n=8, seed=4)
        payload = cli_json("-", "--pairs-only", "judge_a,judge_c",
                           stdin=raw)
        pairs = payload["report"]["pairs"]
        self.assertEqual([(p["a"], p["b"]) for p in pairs],
                         [("judge_a", "judge_c")])
        self.assertEqual(payload["rc"], 0)

    def test_pairs_only_ghost_rater_rc2(self):
        raw = fixture(n=4, seed=1)
        out = cli("-", "--pairs-only", "judge_a,ghost", stdin=raw)
        self.assertEqual(out.returncode, 2)

    def test_pairs_only_disjoint_rc3(self):
        raw = rows_text([
            {"item_id": "q1", "rater": "a", "label": "x"},
            {"item_id": "q1", "rater": "b", "label": "x"},
            {"item_id": "q2", "rater": "a", "label": "y"},
            {"item_id": "q2", "rater": "c", "label": "y"}])
        out = cli("-", "--pairs-only", "b,c", stdin=raw)
        self.assertEqual(out.returncode, 3)


# ---------------------------------------------------------------------------
# L6 degeneracy: never a fake number
# ---------------------------------------------------------------------------

class TestDegeneracy(unittest.TestCase):
    def test_single_category_pe1(self):
        raw = rows_text([{"item_id": f"q{i}", "rater": r, "label": "yes"}
                         for i in range(4) for r in "ab"])
        payload = cli_json("-", stdin=raw)
        fleiss = payload["report"]["fleiss"]
        self.assertIsNone(fleiss["kappa"])
        self.assertEqual(fleiss["reason"], "pe_eq_1")
        self.assertEqual(fleiss["band"], "Undefined")
        self.assertEqual(payload["report"]["pairs"][0]["kappa"], None)

    def test_pe1_pair(self):
        items = {"q1": {"a": "x", "b": "x"}, "q2": {"a": "x", "b": "x"}}
        co = k.cohen_pair(items, "a", "b")
        self.assertIsNone(co["kappa"])
        self.assertEqual(co["reason"], "pe_eq_1")
        self.assertEqual(co["po"], Fraction(1))

    def test_gate_on_undefined_kappa_fails(self):
        raw = rows_text([{"item_id": f"q{i}", "rater": r, "label": "yes"}
                         for i in range(4) for r in "ab"])
        out = cli("-", "--min-kappa", "0.5", stdin=raw)
        self.assertEqual(out.returncode, 1)
        self.assertIn("kappa_undefined", out.stderr)

    def test_no_fleiss_and_no_pairs(self):
        raw = fixture(n=5, seed=1)
        payload = cli_json("-", "--no-fleiss", "--no-pairs", stdin=raw)
        self.assertNotIn("fleiss", payload["report"])
        self.assertEqual(payload["report"]["pairs"], [])


# ---------------------------------------------------------------------------
# L7 determinism / exactness
# ---------------------------------------------------------------------------

class TestDeterminism(unittest.TestCase):
    def test_cli_identical_bytes(self):
        raw = fixture(n=10, seed=5)
        a = cli("-", "--bootstrap", "80", "--json", stdin=raw)
        b = cli("-", "--bootstrap", "80", "--json", stdin=raw)
        self.assertEqual(a.stdout, b.stdout)

    def test_seed_changes_interval(self):
        raw = fixture(n=10, seed=5)
        a = cli_json("-", "--bootstrap", "80", "--seed", "1", stdin=raw)
        b = cli_json("-", "--bootstrap", "80", "--seed", "2", stdin=raw)
        self.assertNotEqual(a["report"]["bootstrap"]["fleiss"],
                            b["report"]["bootstrap"]["fleiss"])

    def test_fixture_generator_deterministic(self):
        one = cli("--generate", "6", "--seed", "9")
        two = cli("--generate", "6", "--seed", "9")
        self.assertEqual(one.stdout, two.stdout)
        self.assertEqual(len(one.stdout.strip().splitlines()), 18)

    def test_fixture_generator_custom_cats(self):
        out = cli("--generate", "3", "--seed", "2", "--raters", "2",
                  "--categories", "x,y,z")
        self.assertEqual(out.returncode, 0)
        labels = {json.loads(line)["label"] for line in
                  out.stdout.strip().splitlines()}
        self.assertTrue(labels <= {"x", "y", "z"})
        self.assertEqual(out.returncode, 0)

    def test_disagree_rate_zero_perfect(self):
        out = cli("--generate", "5", "--seed", "3", "--disagree-rate", "0")
        payload = cli_json("-", stdin=out.stdout)
        self.assertEqual(payload["report"]["fleiss"]["kappa"], 1.0)

    def test_disagree_rate_invalid_rc2(self):
        out = cli("--generate", "5", "--disagree-rate", "1.5")
        self.assertEqual(out.returncode, 2)

    def test_fractions_internally(self):
        groups = [[0, 1, 1], [0, 0, 1]]
        res = k.fleiss_overall(groups, 2)
        self.assertIsInstance(res["kappa"], Fraction)


# ---------------------------------------------------------------------------
# L8 bands (boundary inclusive-upper per the docstring)
# ---------------------------------------------------------------------------

class TestBands(unittest.TestCase):
    def test_boundaries(self):
        cases = [
            (Fraction(-1, 100), "Poor"),
            (Fraction(0), "Slight"),
            (Fraction(20, 100), "Slight"),
            (Fraction(2001, 10000), "Fair"),
            (Fraction(40, 100), "Fair"),
            (Fraction(60, 100), "Moderate"),
            (Fraction(80, 100), "Substantial"),
            (Fraction(8001, 10000), "Almost perfect"),
            (Fraction(1), "Almost perfect"),
        ]
        for value, want in cases:
            self.assertEqual(k.interpret(value), want, str(value))

    def test_undefined(self):
        self.assertEqual(k.interpret(None), "Undefined")

    def test_require_band_gate(self):
        raw = fixture(n=12, seed=5)
        good = cli("-", "--require-band", "Substantial", stdin=raw)
        self.assertEqual(good.returncode, 0)
        bad = cli("-", "--require-band", "Almost perfect", stdin=raw)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("gate:band", bad.stderr)

    def test_min_kappa_pass_fail(self):
        raw = fixture(n=12, seed=5)
        self.assertEqual(cli("-", "--min-kappa", "0.6",
                             stdin=raw).returncode, 0)
        self.assertEqual(cli("-", "--min-kappa", "0.99",
                             stdin=raw).returncode, 1)


# ---------------------------------------------------------------------------
# L9/L10 intervals
# ---------------------------------------------------------------------------

class TestIntervals(unittest.TestCase):
    def test_point_inside_interval(self):
        raw = fixture(n=14, seed=6)
        payload = cli_json("-", "--bootstrap", "300", "--check", stdin=raw)
        self.assertEqual(payload["rc"], 0, payload["audit"]["issues"])
        rep = payload["report"]
        ci = rep["bootstrap"]["fleiss"]
        self.assertLessEqual(ci["ci_low"], rep["fleiss"]["kappa"])
        self.assertGreaterEqual(ci["ci_high"], rep["fleiss"]["kappa"])

    def test_nearest_rank_law(self):
        groups = [[i % 2, (i + 1) % 2, i % 2] for i in range(8)]
        res = k.bootstrap_interval(groups, 2, 40, 11, Fraction(5, 100))
        self.assertIsNotNone(res)
        self.assertEqual(res["method"],
                         "item_resample_bootstrap_nearest_rank")
        self.assertLessEqual(res["ci_low"], res["ci_high"])

    def test_bonferroni_pair_alpha(self):
        raw = fixture(n=10, seed=5)
        payload = cli_json("-", "--bootstrap", "60", stdin=raw)
        boot = payload["report"]["bootstrap"]
        m = sum(1 for p in payload["report"]["pairs"]
                if p["kappa"] is not None)
        self.assertGreater(m, 1)
        expected = round(float(Fraction(5, 100) / m), 4)
        self.assertEqual(boot["pair_alpha"], expected)

    def test_bootstrap_off_by_default(self):
        raw = fixture(n=6, seed=5)
        payload = cli_json("-", stdin=raw)
        self.assertNotIn("bootstrap", payload["report"])

    def test_alpha_rejects_out_of_range(self):
        raw = fixture(n=4, seed=1)
        for bad in ("0", "1", "-0.5", "abc"):
            out = cli("-", "--bootstrap", "10", "--alpha", bad, stdin=raw)
            self.assertEqual(out.returncode, 2, bad)

    def test_single_item_no_interval(self):
        groups = [[0, 1]]
        self.assertIsNone(k.bootstrap_interval(groups, 2, 50, 1,
                                               Fraction(5, 100)))

    def test_ci_attached_to_pair_entries(self):
        raw = fixture(n=10, seed=5)
        payload = cli_json("-", "--bootstrap", "50", stdin=raw)
        scored = [p for p in payload["report"]["pairs"]
                  if p["kappa"] is not None]
        self.assertTrue(scored)
        for p in scored:
            self.assertIn("ci", p)
            self.assertLessEqual(p["ci"]["ci_low"], p["kappa"])


# ---------------------------------------------------------------------------
# audit (self-check)
# ---------------------------------------------------------------------------

class TestAudit(unittest.TestCase):
    def build(self, raw: str):
        items = k.parse_records(raw)
        keep, dropped = k.usable(items, 2)
        cats = k.category_order(keep)
        return keep, dropped, cats, k.build_model(keep, dropped, cats,
                                                  n_iter=50, seed=3)

    def test_clean_data_no_issues(self):
        raw = fixture(n=9, seed=5)
        keep, dropped, cats, model = self.build(raw)
        self.assertEqual(k.audit_model(model, keep, cats), [])

    def test_tampered_kappa_caught(self):
        raw = fixture(n=9, seed=5)
        keep, dropped, cats, model = self.build(raw)
        model["fleiss"]["kappa"] = 0.999
        issues = k.audit_model(model, keep, cats)
        self.assertTrue(any("fleiss.kappa" in x for x in issues))

    def test_tampered_pair_caught(self):
        raw = fixture(n=9, seed=5)
        keep, dropped, cats, model = self.build(raw)
        model["pairs"][0]["n"] += 1
        issues = k.audit_model(model, keep, cats)
        self.assertTrue(any("does not match restatement" in x
                            for x in issues))

    def test_duplicate_pair_caught(self):
        raw = fixture(n=6, seed=5)
        keep, dropped, cats, model = self.build(raw)
        model["pairs"].append(dict(model["pairs"][0]))
        issues = k.audit_model(model, keep, cats)
        self.assertTrue(any("reported twice" in x for x in issues))

    def test_out_of_range_ci_caught(self):
        raw = fixture(n=8, seed=5)
        keep, dropped, cats, model = self.build(raw)
        model["bootstrap"]["fleiss"] = {"ci_low": 0.9, "ci_high": 0.95,
                                        "n_iterations": 50,
                                        "method": "x"}
        issues = k.audit_model(model, keep, cats)
        self.assertTrue(any("outside its bootstrap interval" in x
                            for x in issues))

    def test_check_flag_exit(self):
        raw = fixture(n=8, seed=5)
        out = cli("-", "--check", "--bootstrap", "40", stdin=raw)
        self.assertEqual(out.returncode, 0)


# ---------------------------------------------------------------------------
# gates / exit codes / rendering
# ---------------------------------------------------------------------------

class TestGatesCli(unittest.TestCase):
    def setUp(self):
        self.raw = fixture(n=12, seed=5)

    def test_worst_pair_gate(self):
        out = cli("-", "--min-kappa", "0.9", "--gate-target", "worst",
                  stdin=self.raw)
        self.assertEqual(out.returncode, 1)
        self.assertIn("gate:min_kappa pair", out.stderr)

    def test_pairs_target(self):
        out = cli("-", "--min-kappa", "0.99", "--gate-target", "pairs",
                  stdin=self.raw)
        self.assertEqual(out.returncode, 1)
        self.assertEqual(out.stderr.count("gate:min_kappa pair"), 3)

    def test_both_target(self):
        out = cli("-", "--min-kappa", "0.99", "--gate-target", "both",
                  stdin=self.raw)
        self.assertIn("fleiss_overall", out.stderr)
        self.assertIn("pair judge_a|judge_b", out.stderr)
        self.assertEqual(out.returncode, 1)

    def test_require_complete(self):
        raw = self.raw + json.dumps(
            {"item_id": "q999", "rater": "judge_a", "label": "pass"}) + "\n"
        ok = cli("-", stdin=raw)
        self.assertEqual(ok.returncode, 0)
        gated = cli("-", "--require-complete", stdin=raw)
        self.assertEqual(gated.returncode, 1)
        self.assertIn("gate:incomplete", gated.stderr)

    def test_json_shape(self):
        payload = cli_json("-", stdin=self.raw)
        self.assertEqual(payload["schema"], k.SCHEMA)
        self.assertEqual(sorted(payload),
                         ["audit", "gates", "rc", "report", "schema",
                          "version"])
        self.assertNotIn("pairs_raw", payload["report"])
        self.assertTrue(payload["gates"]["passed"])

    def test_text_render(self):
        out = cli("-", "--bootstrap", "40", stdin=self.raw)
        self.assertIn("FLEISS kappa", out.stdout)
        self.assertIn("COHEN pairwise", out.stdout)
        self.assertIn("boot 95% CI", out.stdout)

    def test_markdown_render(self):
        out = cli("-", "--markdown", "--title", "QA board", stdin=self.raw)
        self.assertTrue(out.stdout.startswith("# QA board"))
        self.assertIn("| rater A | rater B |", out.stdout)
        self.assertIn("**Fleiss' kappa", out.stdout)

    def test_quiet_render(self):
        out = cli("-", "--quiet", stdin=self.raw)
        self.assertRegex(out.stdout.strip(),
                         r"^fleiss=[\d.]+\[\w[\w ]*\] worst=\S+=\-?[\d.]+$")

    def test_gz_input(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "f.jsonl.gz"
            with gzip.open(path, "wt", encoding="utf-8") as fh:
                fh.write(self.raw)
            out = cli(str(path), "--quiet")
            self.assertEqual(out.returncode, 0)

    def test_gate_failures_json_listed(self):
        payload = cli_json("-", "--min-kappa", "0.99", stdin=self.raw)
        self.assertFalse(payload["gates"]["passed"])
        self.assertTrue(payload["gates"]["failures"])
        self.assertEqual(payload["rc"], 1)


if __name__ == "__main__":
    unittest.main()
