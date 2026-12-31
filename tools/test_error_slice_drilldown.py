#!/usr/bin/env python3
"""Tests for tools/error_slice_drilldown.py (W489).

Behaviour only: the laws L1-L10 from the module docstring - row
validation, membership vs partition semantics, exact Wilson/lift/excess
math pinned by hand, the thin floor, top-fix order, determinism, the
self-audit (model and SVG), every gate and exit code, and the three
renderers. No source-text assertions, no mock echoes.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import error_slice_drilldown as d  # noqa: E402

TOOL = HERE / "error_slice_drilldown.py"


def rows(*specs: tuple) -> list[dict]:
    """(id, passed, category, tags, length) tuples -> record dicts."""
    out = []
    for rid, ok, cat, tags, length in specs:
        out.append({"rid": str(rid), "passed": ok,
                    "row": {"id": str(rid), "passed": ok, "category": cat,
                            "tags": list(tags), "prompt_chars": length}})
    return out


def write_jsonl(tmp: Path, docs: list[dict]) -> Path:
    p = tmp / "in.jsonl"
    p.write_text("".join(json.dumps(x) + "\n" for x in docs),
                 encoding="utf-8")
    return p


def cli(args: list[str], stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          input=stdin, capture_output=True, text=True)


# ------------------------------------------------------------------ L1/L2

class TestInputShape(unittest.TestCase):
    def test_alias_scan_finds_ok_without_flag(self):
        # no --passed-field: the scanner must pick `ok` as the pass field
        p = write_jsonl(self._tmp, [{"id": "1", "ok": False},
                                    {"id": "2", "ok": True},
                                    {"id": "3", "ok": True}])
        r = cli([str(p), "--dims", "id", "--quiet"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fails=1", r.stdout)


    def test_dup_ids_rejected(self):
        p = write_jsonl(Path(self._tmp), [
            {"id": "a", "passed": True}, {"id": "a", "passed": False}])
        r = cli([str(p), "--dims", "id"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("duplicate item id", r.stderr)

    def _tmp_dir(self) -> Path:
        import tempfile
        td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(td, True))
        return td

    def setUp(self):
        self._tmp = self._tmp_dir()

    def test_bad_json_names_the_line(self):
        p = self._tmp / "bad.jsonl"
        p.write_text('{"id":"a","passed":true}\nnope\n', encoding="utf-8")
        r = cli([str(p), "--dims", "id"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("line 2", r.stderr)

    def test_missing_pass_field_errors(self):
        p = write_jsonl(self._tmp, [{"id": "a", "score": 1}])
        r = cli([str(p), "--dims", "id"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("no pass field", r.stderr)

    def test_nonbool_pass_never_coerced(self):
        p = write_jsonl(self._tmp, [{"id": "a", "passed": "yes"}])
        r = cli([str(p), "--dims", "id"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("no coercion", r.stderr)

    def test_custom_passed_field(self):
        p = write_jsonl(self._tmp, [{"id": "a", "ok": False},
                                    {"id": "b", "ok": True}])
        r = cli([str(p), "--dims", "id", "--passed-field", "ok", "--quiet"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("fails=1", r.stdout)

    def test_wrapper_object_accepted(self):
        p = self._tmp / "w.json"
        p.write_text(json.dumps({"results": [
            {"id": "a", "passed": False}, {"id": "b", "passed": True}]}),
            encoding="utf-8")
        r = cli([str(p), "--dims", "id", "--quiet"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("items=2 fails=1", r.stdout)

    def test_unknown_dim_field_errors(self):
        p = write_jsonl(self._tmp, [{"id": "a", "passed": True}])
        r = cli([str(p), "--dims", "nosuch"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("absent from data", r.stderr)

    def test_empty_and_missing_file_rcs(self):
        p = self._tmp / "e.jsonl"
        p.write_text("\n\n", encoding="utf-8")
        self.assertEqual(cli([str(p), "--dims", "id"]).returncode, 3)
        r = cli([str(self._tmp / "nope.jsonl"), "--dims", "id"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr)


# ------------------------------------------------------------------ L3

class TestMembershipVsPartition(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))

    def test_list_members_double_count_but_partition_flag_off(self):
        docs = [
            {"id": "1", "passed": False, "tags": ["math", "long"]},
            {"id": "2", "passed": True, "tags": ["math"]},
            {"id": "3", "passed": True, "tags": []},
        ]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "tags", "--json", "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout)["report"]
        tags = rep["dimensions"][0]
        self.assertFalse(tags["partition"])
        math = next(s for s in tags["strata"] if s["label"] == "math")
        self.assertEqual(math["n"], 2)
        self.assertEqual(math["fails"], 1)
        # empty list -> (none) stratum
        self.assertTrue(any(s["label"] == "(none)" for s in tags["strata"]))

    def test_scalar_dim_partitions(self):
        docs = [{"id": str(i), "passed": i % 2 == 0, "cat": f"c{i % 3}"}
                for i in range(9)]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--json", "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        cat = json.loads(r.stdout)["report"]["dimensions"][0]
        self.assertTrue(cat["partition"])
        self.assertEqual(sum(s["n"] for s in cat["strata"]), 9)

    def test_none_values_bucket_to_none_label(self):
        docs = [{"id": "1", "passed": False, "cat": None},
                {"id": "2", "passed": True, "cat": None}]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--json", "--check"])
        rep = json.loads(r.stdout)["report"]
        labels = {s["label"] for s in rep["dimensions"][0]["strata"]}
        self.assertEqual(labels, {"(none)"})

    def test_bool_strata_render_true_false(self):
        docs = [{"id": "1", "passed": False, "hard": True},
                {"id": "2", "passed": True, "hard": False}]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "hard", "--json", "--check"])
        labels = {s["label"] for s in
                  json.loads(r.stdout)["report"]["dimensions"][0]["strata"]}
        self.assertEqual(labels, {"true", "false"})


# ------------------------------------------------------------------ L4

class TestSliceMath(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))

    def test_wilson_hand_pinned(self):
        # k=1,n=10,z=1.96: centre (p+z2/2n)/(1+z2/n)=0.21101,
        # half-width z*sqrt(p(1-p)/n+z2/4n2)/(1+z2/n)=0.19314
        # -> [0.01788, 0.40416] (Wilson 1927; NOT Clopper-Pearson)
        lo, hi = d.wilson_ci(1, 10, 1.96)
        self.assertAlmostEqual(lo, 0.01788, places=4)
        self.assertAlmostEqual(hi, 0.40416, places=4)
        lo, hi = d.wilson_ci(0, 5, 1.96)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.43449, places=4)  # never zero-width
        lo, hi = d.wilson_ci(5, 5, 1.96)
        self.assertEqual(hi, 1.0)

    def test_rate_lift_excess_exact(self):
        # 10 items, 3 fail overall (p=0.3); cat x: 5 items 3 fail
        docs = ([{"id": f"t{i}", "passed": True, "cat": "y"}
                 for i in range(5)]
                + [{"id": f"a{i}", "passed": False, "cat": "x"}
                   for i in range(3)]
                + [{"id": f"b{i}", "passed": True, "cat": "x"}
                   for i in range(2)])
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--min-n", "3",
                 "--json", "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        x = next(s for s in json.loads(r.stdout)["report"]["dimensions"][0]
                 ["strata"] if s["label"] == "x")
        self.assertAlmostEqual(x["rate"], 0.6)
        self.assertAlmostEqual(x["lift"], 2.0)          # 0.6 / 0.3
        self.assertAlmostEqual(x["excess"], 1.5)       # 3 - 5*0.3
        self.assertAlmostEqual(x["fail_share"], 1.0)   # 3 / 3
        self.assertAlmostEqual(x["item_share"], 0.5)

    def test_zero_baseline_lift_none(self):
        docs = [{"id": str(i), "passed": True, "cat": "c"} for i in range(8)]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--json", "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout)["report"]
        self.assertEqual(rep["baseline_rate"], 0.0)
        self.assertIsNone(rep["dimensions"][0]["strata"][0]["lift"])
        self.assertEqual(rep["top_fix"], [])

    def test_all_fail_zero_excess(self):
        docs = [{"id": str(i), "passed": False, "cat": "c"} for i in range(8)]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--json", "--check", "--min-n", "3"])
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout)["report"]
        self.assertEqual(rep["top_fix"], [])
        s = rep["dimensions"][0]["strata"][0]
        self.assertAlmostEqual(s["excess"], 0.0)
        self.assertAlmostEqual(s["lift"], 1.0)

    def test_length_buckets(self):
        self.assertEqual(
            d.bucket_names("L", [100, 500]),
            ["L <100", "L 100-500", "L >=500"])
        self.assertEqual(d.bucket_of(99.9, [100, 500],
                                     d.bucket_names("L", [100, 500])),
                         "L <100")
        self.assertEqual(d.bucket_of(500, [100, 500],
                                     d.bucket_names("L", [100, 500])),
                         "L >=500")

    def test_length_dimension_via_cli(self):
        docs = [{"id": str(i), "passed": i % 2 == 0, "n": v}
                for i, v in enumerate([10, 60, 150, 900, 40, 500, 60, 70])]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "id", "--length-field", "n",
                 "--bucket-edges", "100,500", "--json", "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        dims = json.loads(r.stdout)["report"]["dimensions"]
        lens = next(x for x in dims if x["name"] == "n.length")
        self.assertTrue(lens["partition"])
        labels = {s["label"] for s in lens["strata"]}
        self.assertIn("n <100", labels)
        self.assertIn("n >=500", labels)
        self.assertEqual(sum(s["n"] for s in lens["strata"]), 8)

    def test_length_missing_bucket_and_errors(self):
        docs = [{"id": "1", "passed": False, "n": 50},
                {"id": "2", "passed": True}]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "id", "--length-field", "n",
                 "--bucket-edges", "100", "--json", "--check"])
        lens = next(x for x in json.loads(r.stdout)["report"]["dimensions"]
                    if x["name"] == "n.length")
        self.assertIn("(missing)", {s["label"] for s in lens["strata"]})
        docs2 = [{"id": "1", "passed": False, "n": "big"}]
        p2 = write_jsonl(self._tmp, docs2)
        r2 = cli([str(p2), "--dims", "id", "--length-field", "n",
                  "--bucket-edges", "100"])
        self.assertEqual(r2.returncode, 2)
        self.assertIn("not numeric", r2.stderr)

    def test_bucket_edges_validated(self):
        docs = [{"id": "1", "passed": False, "n": 1},
                {"id": "2", "passed": True, "n": 2}]
        p = write_jsonl(self._tmp, docs)
        for edges in ("500,100", "100,100", "0", "-5", "abc", ""):
            r = cli([str(p), "--dims", "id", "--length-field", "n",
                     "--bucket-edges", edges])
            self.assertEqual(r.returncode, 2, f"edges {edges!r} accepted")


# ------------------------------------------------------------------ L5/L6

class TestThinFloorAndRanking(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))

    def test_thin_slices_reported_but_unranked(self):
        docs = ([{"id": f"x{i}", "passed": False, "cat": "rare"}
                 for i in range(2)]
                + [{"id": f"y{i}", "passed": i % 4 == 0, "cat": "bulk"}
                   for i in range(20)])
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--min-n", "5", "--json",
                 "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout)["report"]
        rare = next(s for s in rep["dimensions"][0]["strata"]
                    if s["label"] == "rare")
        self.assertTrue(rare["thin"])
        self.assertEqual(rare["rate"], 1.0)   # reported...
        self.assertNotIn("rare", [t["label"] for t in rep["top_fix"]])
        # ...but never ranked, despite the scariest rate

    def test_ranking_by_excess_not_rate(self):
        # A: 20 items, 8 fail (rate .40, excess 0). B: 50 items, 15 fail
        # with baseline 25/100: A rate 8/20=.40 excess 8-20*.25=3;
        # B rate 15/50=.30 excess 15-50*.25=2.5 -> A first (higher excess
        # AND higher rate here); flip: make C huge-mild vs small-bitter
        docs = ([{"id": f"a{i}", "passed": i >= 12, "cat": "A"}
                 for i in range(20)]
                + [{"id": f"b{i}", "passed": i >= 5, "cat": "B"}
                   for i in range(50)]
                + [{"id": f"c{i}", "passed": True, "cat": "C"}
                   for i in range(30)])
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--min-n", "5", "--json",
                 "--check"])
        rep = json.loads(r.stdout)["report"]
        # baseline 13/100 = .13 ; A: 8/20 r=.40 ex=5.4 ; B: 5/50 r=.10 ex=-1.5
        order = [t["label"] for t in rep["top_fix"]]
        self.assertEqual(order[0], "A")
        self.assertNotIn("B", order)   # negative excess excluded (L6)
        self.assertNotIn("C", order)   # zero excess excluded
        rates = {t["label"]: t["rate"] for t in rep["top_fix"]}
        self.assertGreater(rates["A"], 0.3)

    def test_ties_break_rate_then_label(self):
        # equal excess (2.0) -> higher rate ranks first
        # baseline: 10 fails / 40 items = 0.25
        docs = ([{"id": f"a{i}", "passed": False, "cat": "A"}
                 for i in range(4)]                    # A: n8 k4
                + [{"id": f"a{i}", "passed": True, "cat": "A"}
                   for i in range(4, 8)]
                + [{"id": f"b{i}", "passed": False, "cat": "B"}
                   for i in range(6)]                  # B: n16 k6
                + [{"id": f"b{i}", "passed": True, "cat": "B"}
                   for i in range(6, 16)]
                + [{"id": f"c{i}", "passed": True, "cat": "C"}
                   for i in range(16)])                # C: n16 k0
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--min-n", "3", "--json",
                 "--check"])
        rep = json.loads(r.stdout)["report"]
        order = [(t["label"], t["excess"], t["rate"]) for t in rep["top_fix"]]
        self.assertEqual(order[0][0], "A")   # rate .50 beats B .375
        self.assertEqual([o[0] for o in order], ["A", "B"])
        self.assertAlmostEqual(order[0][1], order[1][1])  # tie at 2.0


# ------------------------------------------------------------------ L7

class TestDeterminism(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))

    def test_generate_reproducible_and_chains(self):
        a = cli(["--generate", "60", "--seed", "3"]).stdout
        b = cli(["--generate", "60", "--seed", "3"]).stdout
        c = cli(["--generate", "60", "--seed", "4"]).stdout
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        r = cli(["-", "--dims", "auto", "--quiet"], stdin=a)
        self.assertEqual(r.returncode, 0)
        self.assertIn("items=60", r.stdout)

    def test_double_run_byte_identical(self):
        p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": i % 3 == 0, "cat": f"c{i % 2}"}
            for i in range(30)])
        a = cli([str(p), "--dims", "cat"]).stdout
        b = cli([str(p), "--dims", "cat"]).stdout
        self.assertEqual(a, b)
        ma = cli([str(p), "--dims", "cat", "--markdown"]).stdout
        mb = cli([str(p), "--dims", "cat", "--markdown"]).stdout
        self.assertEqual(ma, mb)

    def test_double_svg_byte_identical(self):
        p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": i % 3 == 0, "cat": f"c{i % 2}"}
            for i in range(30)])
        s1 = self._tmp / "a.svg"
        s2 = self._tmp / "b.svg"
        cli([str(p), "--dims", "cat", "--svg", str(s1)])
        cli([str(p), "--dims", "cat", "--svg", str(s2)])
        self.assertEqual(s1.read_text(), s2.read_text())


# ------------------------------------------------------------------ L8

class TestSvgContract(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))

    def _svg(self, args=()) -> str:
        p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": (i % 5 == 0) if i % 2 else True,
             "cat": f"c{i % 3}"} for i in range(40)])
        s = self._tmp / "out.svg"
        r = cli([str(p), "--dims", "cat", "--svg", str(s),
                 "--check", *args])
        self.assertEqual(r.returncode, 0, r.stderr)
        return s.read_text(encoding="utf-8")

    def test_a11y_skeleton(self):
        svg = self._svg()
        self.assertIn('role="img"', svg)
        self.assertIn('aria-labelledby="esd-t esd-d"', svg)
        self.assertIn("<title id=\"esd-t\">", svg)
        self.assertIn("<desc id=\"esd-d\">", svg)

    def test_per_bar_title_and_data_attrs(self):
        svg = self._svg()
        self.assertEqual(svg.count("data-rank="),
                         svg.count("<title>"))
        self.assertIn('data-dimension="cat"', svg)
        self.assertIn('data-fails=', svg)
        self.assertIn('data-lift=', svg)

    def test_palette_and_baseline_rule(self):
        svg = self._svg()
        self.assertIn(f'fill="{d.BG}"', svg)
        self.assertIn(f'stroke="{d.BASE}"', svg)
        self.assertIn('data-grid-lift="1.0"', svg)
        self.assertIn(d.SERIES[0], svg)
        self.assertNotIn("NaN", svg)

    def test_transparent_drops_bg(self):
        svg = self._svg(["--transparent"])
        self.assertNotIn(f'fill="{d.BG}"/>', svg)

    def test_escapes_label_markup(self):
        # the special-char slice must carry positive excess to be drawn
        p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": i >= 6,
             "cat": 'x<y"&z' if i < 6 else "w"} for i in range(12)])
        s = self._tmp / "esc.svg"
        r = cli([str(p), "--dims", "cat", "--svg", str(s), "--check",
                 "--min-n", "2"])
        self.assertEqual(r.returncode, 0, r.stderr)
        svg = s.read_text(encoding="utf-8")
        self.assertNotIn("<y", svg)
        self.assertIn("x&lt;y&quot;&amp;z", svg)


# ------------------------------------------------------------------ L9

class TestAudit(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))

    def _clean(self):
        docs = [{"id": str(i), "passed": i % 3 == 0, "cat": f"c{i % 2}"}
                for i in range(30)]
        recs = [{"rid": doc["id"], "passed": doc["passed"], "row": doc}
                for doc in docs]
        dims = [{"name": "cat", "kind": "scalar", "field": "cat"}]
        return d.build_model(recs, dims, 5, "95"), recs, dims

    def test_clean_model_zero_issues(self):
        model, recs, dims = self._clean()
        self.assertEqual(d.audit_model(model, recs, dims), [])

    def test_tampered_counts_caught(self):
        model, recs, dims = self._clean()
        model["dimensions"][0]["strata"][0]["fails"] += 1
        issues = d.audit_model(model, recs, dims)
        checks = {i["check"] for i in issues}
        self.assertIn("stratum_counts", checks)

    def test_tampered_n_items_caught(self):
        model, recs, dims = self._clean()
        model["n_items"] += 5
        checks = {i["check"] for i in d.audit_model(model, recs, dims)}
        self.assertIn("n_items", checks)

    def test_partition_sum_caught(self):
        model, recs, dims = self._clean()
        model["dimensions"][0]["strata"].pop()
        checks = {i["check"] for i in d.audit_model(model, recs, dims)}
        self.assertIn("partition_items", checks)

    def test_bad_top_fix_member_caught(self):
        model, recs, dims = self._clean()
        model["top_fix"].append({"label": "ghost", "dimension": "cat",
                                 "n": 1, "fails": 1, "rate": 1.0,
                                 "ci": [0, 1], "lift": 3.0,
                                 "item_share": 0.03, "fail_share": 0.1,
                                 "excess": -2.0, "thin": True})
        checks = {i["check"] for i in d.audit_model(model, recs, dims)}
        self.assertIn("top_fix_member", checks)

    def test_check_via_cli_rc(self):
        p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": i % 3 == 0, "cat": f"c{i % 2}"}
            for i in range(30)])
        r = cli([str(p), "--dims", "cat", "--check"])
        self.assertEqual(r.returncode, 0)

    def test_svg_geometry_audit_function(self):
        good = ('<svg role="img" aria-labelledby="t"><title>x</title>'
                '<desc>y</desc><rect x="1" width="2"/></svg>')
        self.assertEqual(d.audit_svg_text(good), [])
        bad = ('<svg role="img" aria-labelledby="t"><title>x</title>'
               '<desc>y</desc><rect x="NaN" width="2"/></svg>')
        checks = {i["check"] for i in d.audit_svg_text(bad)}
        self.assertIn("svg_geometry", checks)
        noRole = '<svg><title>x</title><desc>y</desc></svg>'
        checks = {i["check"] for i in d.audit_svg_text(noRole)}
        self.assertIn("svg_role", checks)
        self.assertIn("svg_labelledby", checks)


# ------------------------------------------------------------------ L10

class TestGatesAndRcs(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))
        self.docs = ([{"id": f"a{i}", "passed": False, "cat": "hard"}
                      for i in range(10)]
                     + [{"id": f"b{i}", "passed": True, "cat": "easy"}
                        for i in range(20)])
        self.p = write_jsonl(self._tmp, self.docs)

    def test_max_slice_rate(self):
        r = cli([str(self.p), "--dims", "cat", "--min-n", "5",
                 "--max-slice-rate", "0.5"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("GATE max-slice-rate", r.stderr)
        # strict >: threshold at the slice's own rate passes
        r2 = cli([str(self.p), "--dims", "cat", "--min-n", "5",
                  "--max-slice-rate", "1.0"])
        self.assertEqual(r2.returncode, 0)

    def test_max_excess_share(self):
        # hard carries 10/10 = 100% of failures
        r = cli([str(self.p), "--dims", "cat", "--min-n", "5",
                 "--max-excess-share", "0.5"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("GATE max-excess-share", r.stderr)
        r2 = cli([str(self.p), "--dims", "cat", "--min-n", "5",
                  "--max-excess-share", "1.0"])
        self.assertEqual(r2.returncode, 0)

    def test_require_dim(self):
        r = cli([str(self.p), "--dims", "cat", "--require-dim", "tags"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("require-dim", r.stderr)

    def test_top_fix_exhaustive(self):
        # TWO positive-excess slices -> top-1 cannot cover 100%
        # baseline 18/100 = .18; A excess 12-3.6 = 8.4; B excess 6-1.8 = 4.2
        docs = ([{"id": f"a{i}", "passed": i >= 12, "cat": "A"}
                 for i in range(20)]
                + [{"id": f"b{i}", "passed": i >= 6, "cat": "B"}
                   for i in range(10)]
                + [{"id": f"c{i}", "passed": True, "cat": "C"}
                   for i in range(70)])
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat", "--min-n", "5",
                 "--top-fix-exhaustive", "1",
                 "--top-fix-exhaustive-req", "1.0"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("top-fix-exhaustive", r.stderr)

    def test_gate_failures_in_json(self):
        r = cli([str(self.p), "--dims", "cat", "--min-n", "5",
                 "--max-slice-rate", "0.5", "--json"])
        # json payload reports; rc still 1
        self.assertEqual(r.returncode, 1)
        payload = json.loads(r.stdout)
        self.assertTrue(payload["gates"]["failures"])
        self.assertIn("max-slice-rate", payload["gates"]["failures"][0])

    def test_bad_flag_values_rc2(self):
        for args in (["--min-n", "0"], ["--top", "-1"],
                     ["--max-slice-rate", "1.5"],
                     ["--max-excess-share", "-0.1"],
                     ["--top-fix-exhaustive", "0"],
                     ["--generate", "0"]):
            r = cli([str(self.p)] + args) if args[0] != "--generate" \
                else cli(args)
            self.assertEqual(r.returncode, 2, f"{args} -> {r.returncode}")

    def test_high_cardinality_skipped(self):
        docs = [{"id": str(i), "passed": i % 2 == 0, "u": f"u{i}"}
                for i in range(60)]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "u", "--max-cardinality", "40"])
        self.assertEqual(r.returncode, 2)   # nothing left
        self.assertIn("absent or all high-cardinality", r.stderr)
        self.assertIn("skipped high-cardinality", r.stderr)

    def test_gz_input(self):
        import gzip
        gz = self._tmp / "in.jsonl.gz"
        with gzip.open(gz, "wt", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(x) + "\n" for x in self.docs))
        r = cli([str(gz), "--dims", "cat", "--quiet", "--min-n", "5"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("items=30 fails=10", r.stdout)


# ------------------------------------------------------------------ renders

class TestRenders(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self._tmp, True))
        self.p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": i % 3 == 0, "cat": f"c{i % 2}"}
            for i in range(30)])

    def test_text_render_shape(self):
        r = cli([str(self.p), "--dims", "cat"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("ERROR SLICE DRILLDOWN", r.stdout)
        self.assertIn("TOP FIX", r.stdout)
        self.assertIn("baseline", r.stdout)
        self.assertNotIn("nan", r.stdout.lower())

    def test_markdown_render_shape(self):
        r = cli([str(self.p), "--dims", "cat", "--markdown"])
        out = r.stdout
        self.assertIn("# Error slice drilldown", out)
        self.assertIn("## Slice: `cat`", out)
        self.assertIn("| stratum | n | fails |", out)
        self.assertIn("## What to fix first", out)
        self.assertIn("Wilson", out)

    def test_markdown_escapes_pipes(self):
        p = write_jsonl(self._tmp, [
            {"id": "1", "passed": False, "cat": "a|b"},
            {"id": "2", "passed": True, "cat": "a|b"}])
        r = cli([str(p), "--dims", "cat", "--markdown", "--min-n", "2"])
        self.assertIn("a\\|b", r.stdout)
        # escaping keeps the label ONE cell: cells split on " | "
        row = next(line for line in r.stdout.splitlines()
                   if line.startswith("| a"))
        cells = [c.strip() for c in row.strip().strip("|").split(" | ")]
        self.assertEqual(cells[0], "a\\|b")
        self.assertEqual(len(cells), 8)
        self.assertEqual(row.count("|"), 10)

    def test_json_payload_schema(self):
        r = cli([str(self.p), "--dims", "cat", "--json", "--check"])
        payload = json.loads(r.stdout)
        self.assertEqual(payload["schema"], d.SCHEMA)
        self.assertEqual(sorted(payload),
                         ["audit", "gates", "notes", "rc", "report",
                          "schema", "svg", "version"])
        rep = payload["report"]
        self.assertEqual(rep["n_items"], 30)
        self.assertEqual(sorted(rep["dimensions"][0]["strata"][0]),
                         ["ci", "excess", "fail_share", "fails", "item_share",
                          "label", "lift", "n", "rate", "thin"])

    def test_quiet_one_liner(self):
        r = cli([str(self.p), "--dims", "cat", "--quiet"])
        self.assertEqual(len(r.stdout.strip().splitlines()), 1)
        self.assertIn("items=30", r.stdout)
        self.assertIn("top=", r.stdout)

    def test_stdout_clean_of_notes_when_json(self):
        docs = [{"id": str(i), "passed": i % 2 == 0, "cat": "c",
                 "u": f"u{i}"} for i in range(60)]
        p = write_jsonl(self._tmp, docs)
        r = cli([str(p), "--dims", "cat,u", "--max-cardinality", "40",
                 "--json"])
        self.assertEqual(r.returncode, 0)
        payload = json.loads(r.stdout)   # stdout is pure JSON
        self.assertEqual(r.stderr.strip(), "")
        self.assertTrue(any("high-cardinality" in note
                            for note in payload["notes"]))

    def test_stdin_dash(self):
        text = "".join(json.dumps({"id": str(i), "passed": False,
                                   "cat": "z"}) + "\n"
                       for i in range(6))
        r = cli(["-", "--dims", "cat", "--quiet"], stdin=text)
        self.assertEqual(r.returncode, 0)
        self.assertIn("items=6", r.stdout)

    def test_top_zero_means_all(self):
        # 20 strata; default --top must cap the table, --top 0 must not
        p = write_jsonl(self._tmp, [
            {"id": str(i), "passed": i % 3 == 0, "cat": f"c{i % 20}"}
            for i in range(60)])
        common = ["--dims", "cat", "--max-cardinality", "100", "--min-n", "1"]
        n_strata = len(json.loads(
            cli([str(p)] + common + ["--top", "0", "--json"]).stdout
        )["report"]["dimensions"][0]["strata"])
        self.assertEqual(n_strata, 20)
        allrows = cli([str(p)] + common + ["--top", "0", "--markdown"]).stdout
        self.assertEqual(sum(1 for line in allrows.splitlines()
                             if line.startswith("| c")), 20)
        capped = cli([str(p)] + common + ["--top", "5", "--markdown"]).stdout
        self.assertEqual(sum(1 for line in capped.splitlines()
                             if line.startswith("| c")), 5)


# ------------------------------------------------------------------ fixture

class TestGeneratedFixture(unittest.TestCase):
    def test_fixture_rows_parse(self):
        text = cli(["--generate", "40", "--seed", "9"]).stdout
        for line in text.splitlines():
            doc = json.loads(line)
            self.assertIsInstance(doc["passed"], bool)
            self.assertIsInstance(doc["tags"], list)
            self.assertIsInstance(doc["prompt_chars"], int)

    def test_fixture_demonstrates_structure(self):
        text = cli(["--generate", "400", "--seed", "7"]).stdout
        r = cli(["-", "--dims", "auto", "--length-field", "prompt_chars",
                 "--json", "--check", "--min-n", "20"], stdin=text)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout)["report"]
        tops = [t["label"] for t in rep["top_fix"]]
        self.assertIn("cat0", tops)                    # hard category
        self.assertIn("prompt_chars >=2000", tops)     # long-input mode


if __name__ == "__main__":
    unittest.main()
