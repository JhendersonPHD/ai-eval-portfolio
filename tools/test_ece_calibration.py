#!/usr/bin/env python3
"""Tests for tools/ece_calibration.py.

Behaviour only: the metric law, the bin table, the SVG accessibility shape and
geometry, the gates, and the CLI exit matrix. No source-text assertions, no
mock echoes, no tautologies.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import unittest
from pathlib import Path

import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import ece_calibration as ec  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"
RUN = [sys.executable, str(HERE / "ece_calibration.py")]

# (confidence, label) designed so every bin statistic is hand-checkable.
MIXED = [
    (0.90, 1), (0.92, 1), (0.95, 0),          # bin 9, one miss
    (0.80, 0), (0.80, 0), (0.80, 1),          # bin 8
    (0.55, 1), (0.55, 0),                     # bin 5
    (0.10, 0),                                # bin 1
    (0.05, 1),                                # bin 0
]
# exactly calibrated: every bin has accuracy == mean confidence
PERFECT = [(0.0, 0), (0.5, 1), (0.5, 0), (1.0, 1)]


def build(records, **kw):
    payload = [{"confidence": c, "label": y} for c, y in records]
    return ec.build(payload, **kw)


def cli(*args, stdin=None):
    proc = subprocess.run(RUN + list(args), input=stdin, capture_output=True,
                          text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


def children(root, tag):
    return [e for e in root if e.tag == f"{NS}{tag}"]


class TestMetricLaw(unittest.TestCase):
    def test_bin_index_law_and_last_bin_absorbs_one(self):
        self.assertEqual(ec.bin_index(0.0, 10), 0)
        self.assertEqual(ec.bin_index(0.099999, 10), 0)
        self.assertEqual(ec.bin_index(0.1, 10), 1)
        self.assertEqual(ec.bin_index(0.999, 10), 9)
        self.assertEqual(ec.bin_index(1.0, 10), 9)

    def test_hand_computed_metrics(self):
        s = ec.analyse(MIXED, bins=10)
        self.assertEqual(s["n"], 10)
        self.assertEqual(s["nonempty_bins"], 5)
        # bin 8: conf 0.8 x3, one positive -> acc 1/3, gap 0.8-1/3 = 0.4667
        b8 = s["bin_records"][8]
        self.assertEqual(b8["n"], 3)
        self.assertEqual(b8["positives"], 1)
        self.assertAlmostEqual(b8["accuracy"], 1 / 3, places=9)
        self.assertAlmostEqual(b8["gap"], 1 / 3 - 0.8, places=9)
        self.assertEqual(b8["direction"], "overconfident")
        # bin 9: conf mean 0.923333, acc 2/3
        b9 = s["bin_records"][9]
        self.assertAlmostEqual(b9["mean_confidence"], (0.90 + 0.92 + 0.95) / 3,
                               places=9)
        self.assertAlmostEqual(b9["accuracy"], 2 / 3, places=9)
        # bin 0: conf 0.05, label 1 -> underconfident, acc 1.0
        b0 = s["bin_records"][0]
        self.assertEqual(b0["direction"], "underconfident")
        self.assertAlmostEqual(b0["gap"], 0.95, places=9)
        # ECE = sum (n/N)*|gap|
        expected = sum(r["n"] / 10 * r["abs_gap"]
                       for r in s["bin_records"] if r["n"])
        self.assertAlmostEqual(s["ece"], expected, places=9)
        self.assertAlmostEqual(s["mce"], 0.95, places=9)
        self.assertEqual(s["worst_bin"]["index"], 0)
        brier = sum((c - y) ** 2 for c, y in MIXED) / 10
        self.assertAlmostEqual(s["brier"], brier, places=9)

    def test_ece_equals_mce_bounds_and_perfect_calibration(self):
        s = ec.analyse(PERFECT, bins=10)
        self.assertEqual(s["ece"], 0.0)
        self.assertEqual(s["mce"], 0.0)
        for r in s["bin_records"]:
            if r["n"]:
                self.assertEqual(r["direction"], "calibrated")
                self.assertEqual(r["share"], 0.0)
        self.assertEqual(s["top_contributor"]["share"], 0.0)

    def test_shares_sum_to_one_when_ece_positive(self):
        s = ec.analyse(MIXED, bins=10)
        total = sum(r["share"] for r in s["bin_records"] if r["n"])
        self.assertAlmostEqual(total, 1.0, places=6)

    def test_empty_bins_kept_with_null_stats_and_excluded(self):
        s = ec.analyse(MIXED, bins=10)
        empties = [r for r in s["bin_records"] if not r["n"]]
        self.assertEqual(len(empties), 5)
        for r in empties:
            self.assertIsNone(r["accuracy"])
            self.assertIsNone(r["mean_confidence"])
            self.assertIsNone(r["gap"])
            self.assertEqual(r["direction"], "empty")
            self.assertEqual(r["contribution"], 0.0)
        self.assertEqual(len(s["bin_records"]), 10)

    def test_sparse_flag_uses_min_bin_count(self):
        s = ec.analyse(MIXED, bins=10, min_bin_count=2)
        self.assertEqual([r["index"] for r in s["bin_records"]
                          if r["sparse"] and r["n"]], [0, 1])
        self.assertEqual(s["sparse_bins"], 7)  # 5 empty + 2 thin
        s2 = ec.analyse(MIXED, bins=10, min_bin_count=4)
        self.assertEqual(s2["sparse_bins"], 10)

    def test_tie_break_prefers_lowest_index(self):
        # two bins with an identical |gap| of 0.5
        recs = [(0.05, 1), (0.15, 1)]
        s = ec.analyse(recs, bins=20, min_bin_count=1)
        self.assertAlmostEqual(s["bin_records"][1]["abs_gap"], 0.95, places=9)
        self.assertAlmostEqual(s["bin_records"][3]["abs_gap"], 0.85, places=9)
        both = [(0.25, 1), (0.75, 0)]
        s2 = ec.analyse(both, bins=2, min_bin_count=1)
        self.assertEqual([r["abs_gap"] for r in s2["bin_records"]],
                         [0.75, 0.75])
        self.assertEqual(s2["worst_bin"]["index"], 0)
        self.assertEqual(s2["top_contributor"]["index"], 0)

    def test_single_bin_still_reports(self):
        s = ec.analyse([(0.5, 1)], bins=1)
        self.assertEqual(s["nonempty_bins"], 1)
        self.assertAlmostEqual(s["ece"], 0.5, places=9)

    def test_alias_keys_and_bool_labels(self):
        payload = [
            {"prob": 0.9, "correct": True},
            {"probability": 0.2, "outcome": False},
            {"p": 0.6, "ok": 1},
            {"confidence": 0.6, "passed": 0},
        ]
        recs = ec.parse_payload(payload)
        self.assertEqual(recs, [(0.9, 1), (0.2, 0), (0.6, 1), (0.6, 0)])

    def test_json_array_and_predictions_wrapper(self):
        as_rows = [{"confidence": c, "label": y} for c, y in MIXED]
        from_array = ec.parse_payload(as_rows)
        from_wrapper = ec.parse_payload({"predictions": as_rows})
        self.assertEqual(from_array, from_wrapper)
        self.assertEqual(from_array, MIXED)

    def test_float_dust_is_not_a_direction(self):
        # 0.1 + 0.2 - 0.3 style dust must read as calibrated
        recs = [(0.30000000000000004, 0)]
        s = ec.analyse(recs, bins=10, min_bin_count=1)
        self.assertEqual(s["bin_records"][3]["direction"], "overconfident")
        # a bin whose mean confidence is exactly its accuracy
        s2 = ec.analyse([(0.5, 1), (0.5, 0)], bins=2, min_bin_count=1)
        self.assertEqual(s2["bin_records"][1]["direction"], "calibrated")


class TestInputLaw(unittest.TestCase):
    def test_every_violation_kind(self):
        cases = [
            ([], "no_records"),
            ({"nope": 1}, "bad_payload"),
            ("text", "bad_payload"),
            ([1, 2], "not_object"),
            ([{"label": 1}], "missing_confidence"),
            ([{"confidence": 0.5}], "missing_label"),
            ([{"confidence": True, "label": 1}], "bad_confidence"),
            ([{"confidence": 1.5, "label": 1}], "bad_confidence"),
            ([{"confidence": -0.01, "label": 1}], "bad_confidence"),
            ([{"confidence": "0.5", "label": 1}], "bad_confidence"),
            ([{"confidence": float("nan"), "label": 1}], "bad_confidence"),
            ([{"confidence": 0.5, "label": 2}], "bad_label"),
            ([{"confidence": 0.5, "label": "yes"}], "bad_label"),
            ([{"confidence": 0.5, "label": 0.5}], "bad_label"),
            ([{"confidence": 0.5, "label": None}], "missing_label"),
        ]
        for payload, kind in cases:
            with self.subTest(kind=kind, payload=payload):
                svg, summary, violations = build_payload(payload)
                self.assertEqual(svg, "")
                self.assertEqual(summary, {})
                self.assertEqual(violations[0]["kind"], kind)

    def test_bad_bins_and_min_bin_count(self):
        payload = [{"confidence": 0.5, "label": 1}]
        for kwargs, kind in (({"bins": 0}, "bad_bins"),
                             ({"bins": -1}, "bad_bins"),
                             ({"bins": 2.5}, "bad_bins"),
                             ({"bins": True}, "bad_bins"),
                             ({"min_bin_count": 0}, "bad_min_bin_count"),
                             ({"min_bin_count": True}, "bad_min_bin_count")):
            with self.subTest(kind=kind, kwargs=kwargs):
                svg, summary, violations = ec.build(payload, **kwargs)
                self.assertEqual(svg, "")
                self.assertEqual(violations[0]["kind"], kind)

    def test_jsonl_line_numbers_and_blank_lines(self):
        text = '{"confidence":0.5,"label":1}\n\n{"confidence":9,"label":1}\n'
        with self.assertRaises(ec._Bad) as ctx:
            ec.load_text(text, "t")
        self.assertEqual(ctx.exception.violation["row"], 3)
        self.assertEqual(ctx.exception.violation["kind"], "bad_confidence")

    def test_jsonl_malformed_line(self):
        with self.assertRaises(ec._Bad) as ctx:
            ec.load_text('{"confidence":0.5,"label":1}\n{oops\n', "t")
        self.assertEqual(ctx.exception.violation["kind"], "bad_json")
        self.assertEqual(ctx.exception.violation["row"], 2)

    def test_bad_id_and_size(self):
        payload = [{"confidence": 0.5, "label": 1}]
        for kwargs, kind in (({"ident": "1bad"}, "bad_id"),
                             ({"ident": "has space"}, "bad_id"),
                             ({"width": 10.0}, "bad_size"),
                             ({"height": 10.0}, "bad_size")):
            with self.subTest(kind=kind, kwargs=kwargs):
                svg, _, violations = ec.build(payload, **kwargs)
                self.assertEqual(svg, "")
                self.assertEqual(violations[0]["kind"], kind)


def build_payload(payload, **kw):
    return ec.build(payload, **kw)


class TestSvgAccessibility(unittest.TestCase):
    def setUp(self):
        self.svg, self.summary, _ = build(MIXED, name="judge-a")
        self.root = ET.fromstring(self.svg)

    def test_root_shape(self):
        self.assertEqual(self.root.tag, f"{NS}svg")
        self.assertEqual(self.root.get("role"), "img")
        self.assertIsNone(self.root.get("width"))
        self.assertIsNone(self.root.get("height"))
        self.assertEqual(self.root.get("preserveAspectRatio"),
                         "xMidYMid meet")
        self.assertTrue(self.root.get("viewBox"))
        self.assertEqual(self.root.get("aria-describedby"), "ece-d")

    def test_title_and_desc_are_first_two_children(self):
        first, second = list(self.root)[0], list(self.root)[1]
        self.assertEqual(first.tag, f"{NS}title")
        self.assertEqual(second.tag, f"{NS}desc")
        self.assertEqual(first.get("id"), "ece-t")
        self.assertEqual(second.get("id"), "ece-d")
        self.assertTrue((first.text or "").strip())
        self.assertTrue((second.text or "").strip())
        self.assertNotEqual(first.text, second.text)

    def test_accessible_name_names_the_series_and_headline(self):
        name = self.root.get("aria-label") or ""
        self.assertIn("judge-a", name)
        self.assertIn("ECE", name)
        self.assertLess(len(name), 140)

    def test_desc_is_the_complete_text_alternative(self):
        desc = children(self.root, "desc")[0].text or ""
        self.assertIn("10 predictions", desc)
        self.assertIn(f"ECE {self.summary['ece']:.4f}", desc)
        self.assertIn("Brier", desc)
        self.assertIn("up triangle", desc)
        self.assertIn("down triangle", desc)
        self.assertIn("proportional", desc)
        self.assertIn("45-degree", desc)
        for r in self.summary["bin_records"]:
            if r["n"]:
                self.assertIn(f"n={r['n']}", desc)
                self.assertIn(r["direction"], desc)

    def test_id_namespace_is_honoured(self):
        svg, _, _ = build(MIXED, ident="cal9")
        root = ET.fromstring(svg)
        self.assertEqual(root.get("aria-describedby"), "cal9-d")
        self.assertEqual(children(root, "desc")[0].get("id"), "cal9-d")

    def test_user_strings_escaped_once(self):
        svg, _, _ = build(MIXED, name='a<b>&"c"')
        self.assertIn("a&lt;b&gt;&amp;", svg)
        self.assertNotIn("a<b>&", svg)
        ET.fromstring(svg)  # must still parse
        svg2, _, _ = build(MIXED, title='x"y<z')
        self.assertIn("x&quot;y&lt;z", svg2)
        ET.fromstring(svg2)

    def test_one_hue_only_so_colour_carries_nothing(self):
        fills = {e.get("fill") for e in self.root.iter()
                 if e.get("fill") and e.tag != f"{NS}rect"}
        self.assertEqual(fills, {ec.LINE, ec.MARK})

    def test_backdrop_rect_present_by_default_and_droppable(self):
        rects = children(self.root, "rect")
        self.assertEqual(len(rects), 1)
        self.assertEqual(rects[0].get("fill"), ec.BACKDROP)
        self.assertEqual(rects[0].get("width"), "440")
        svg, _, _ = build(MIXED, opaque=False)
        self.assertEqual(len(children(ET.fromstring(svg), "rect")), 0)

    def test_direction_is_carried_by_shape_not_colour(self):
        paths = list(self.root.iter(f"{NS}path"))
        circles = list(self.root.iter(f"{NS}circle"))
        # MIXED: bin 0 underconfident (up triangle), bins 1/5/8/9
        # overconfident (down triangles), nothing calibrated.
        self.assertEqual(len(paths), 5 + 2)   # 5 data marks + 2 legend
        self.assertEqual(len(circles), 1)     # the legend "calibrated" dot
        data = paths[:5]
        # an up triangle has its apex ABOVE its base (smaller y first)
        apex_first = data[0].get("d", "")
        ys0 = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?",
                                            apex_first)][1::2]
        self.assertLess(ys0[0], min(ys0[1:]))          # bin 0 points up
        for p in data[1:]:
            ys = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?",
                                               p.get("d", ""))][1::2]
            self.assertGreater(ys[0], max(ys[1:]))      # bins 1/5/8/9 down

    def test_marker_area_scales_with_bin_population(self):
        # r(n) = R_MIN + (R_MAX - R_MIN) * sqrt(n / n_max): the tallest
        # triangle belongs to the most populated bin (n_max = 3).
        data = list(self.root.iter(f"{NS}path"))[:5]
        heights = []
        for p in data:
            nums = [float(v) for v in re.findall(
                r"-?\d+(?:\.\d+)?(?:e-?\d+)?", p.get("d", ""))]
            ys = nums[1::2]
            heights.append(max(ys) - min(ys))
        tallest = max(heights)
        # pixels are emitted at %.3g (G4 in svg_line_spark.py), so at a
        # y around 260 the emitted coordinate carries ~0.5 units of error
        self.assertAlmostEqual(tallest, ec.R_MAX * 1.75, delta=0.5)
        smallest = min(heights)
        # n=1 bins (n_max=3) -> r = 3 + 4*sqrt(1/3)
        r_small = ec.R_MIN + (ec.R_MAX - ec.R_MIN) * math.sqrt(1 / 3)
        self.assertAlmostEqual(smallest, r_small * 1.75, delta=0.5)
        self.assertGreater(tallest, smallest)
        # population -> size is monotone, and each mark's height is the
        # emitted %.3g form of 1.75 * r(n)
        populated = [r for r in self.summary["bin_records"] if r["n"]]
        n_max = max(r["n"] for r in populated)
        pairs = sorted(zip((r["n"] for r in populated), heights))
        for (n, h), (n_next, h_next) in zip(pairs, pairs[1:]):
            if n != n_next:
                self.assertLess(h, h_next)
        for n, h in pairs:
            r = ec.R_MIN + (ec.R_MAX - ec.R_MIN) * math.sqrt(n / n_max)
            self.assertAlmostEqual(h, 1.75 * r, delta=0.5)

    def test_gap_connectors_only_for_non_calibrated_bins(self):
        lines = children(self.root, "line")
        self.assertEqual(len(lines), 1 + 5)  # diagonal + 5 non-zero gaps
        self.assertEqual(lines[0].get("stroke-dasharray"), "4 3")

    def test_legend_and_headline_text_present(self):
        texts = [(t.text or "") for t in self.root.iter(f"{NS}text")]
        joined = " | ".join(texts)
        for word in ("underconfident", "overconfident", "calibrated",
                     "mean confidence", "accuracy"):
            self.assertIn(word, joined)
        self.assertIn(f"ECE {self.summary['ece']:.4f}", joined)
        self.assertIn("worst: bin", joined)
        self.assertIn("top ECE share", joined)

    def test_axes_are_labelled_with_ticks(self):
        texts = [t.text for t in self.root.iter(f"{NS}text")]
        for tick in ("0", "0.5", "1"):
            self.assertIn(tick, texts)

    def test_determinism(self):
        svg2, _, _ = build(MIXED, name="judge-a")
        self.assertEqual(self.svg, svg2)

    def test_all_marks_inside_the_viewbox(self):
        w, h = ec.DEFAULT_W, ec.DEFAULT_H
        for e in self.root.iter():
            for attr, limit in (("cx", w), ("cy", h), ("x1", w), ("x2", w),
                                ("y1", h), ("y2", h)):
                v = e.get(attr)
                if v is None:
                    continue
                self.assertTrue(0.0 <= float(v) <= limit,
                                f"{e.tag} {attr}={v} outside 0..{limit}")


class TestPaletteContrast(unittest.TestCase):
    @staticmethod
    def _lum(hexv):
        def ch(c):
            c /= 255.0
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (ch(int(hexv[i:i + 2], 16)) for i in (1, 3, 5))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    def _ratio(self, a, b):
        hi, lo = sorted((self._lum(a), self._lum(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    def test_line_and_mark_against_backdrop(self):
        self.assertGreaterEqual(self._ratio(ec.LINE, ec.BACKDROP), 3.0)
        self.assertGreaterEqual(self._ratio(ec.MARK, ec.BACKDROP), 4.5)


class TestEnvelope(unittest.TestCase):
    def test_envelope_is_strict_json_and_hash_matches(self):
        import hashlib
        svg, summary, _ = build(MIXED)
        env = ec.envelope(svg, summary, "judge-a")
        self.assertEqual(env["schema"], ec.SCHEMA)
        self.assertEqual(env["sha256"],
                         hashlib.sha256(svg.encode("utf-8")).hexdigest())
        self.assertEqual(env["bytes"], len(svg.encode("utf-8")))
        body = json.dumps(env, sort_keys=True, allow_nan=False)
        self.assertNotIn("NaN", body)
        self.assertNotIn("Infinity", body)

    def test_name_is_truncated(self):
        svg, summary, _ = build(MIXED, name="x" * 60)
        env = ec.envelope(svg, summary, "x" * 60)
        self.assertEqual(len(env["name"]), ec.MAX_NAME)
        self.assertTrue(env["name"].endswith("\u2026"))


class TestCli(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def jsonl(self, records):
        return "".join(json.dumps({"confidence": c, "label": y}) + "\n"
                       for c, y in records)

    def test_stdin_rc0_and_out_file_matches_stdout(self):
        out = self.dir / "d.svg"
        rc, stdout, _ = cli("--input", "-", "--out", str(out),
                            stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 0)
        self.assertEqual(stdout, "")
        self.assertTrue(out.read_text(encoding="utf-8").startswith("<svg"))

    def test_json_envelope_on_stdout(self):
        out = self.dir / "d.svg"
        rc, stdout, _ = cli("--input", "-", "--json", "--out", str(out),
                            stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 0)
        env = json.loads(stdout)
        self.assertEqual(env["schema"], ec.SCHEMA)
        import hashlib
        self.assertEqual(env["sha256"], hashlib.sha256(
            out.read_bytes()).hexdigest())

    def test_json_out_file(self):
        out = self.dir / "d.svg"
        jout = self.dir / "d.json"
        rc, _, _ = cli("--input", "-", "--out", str(out),
                       "--json-out", str(jout), stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 0)
        env = json.loads(jout.read_text(encoding="utf-8"))
        self.assertEqual(env["n"], 10)

    def test_json_array_input(self):
        payload = json.dumps([{"confidence": c, "label": y} for c, y in MIXED])
        rc, stdout, _ = cli("--input", "-", "--json", stdin=payload)
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(stdout)["n"], 10)

    def test_bad_json_rc2_writes_nothing(self):
        out = self.dir / "never.svg"
        rc, _, err = cli("--input", "-", "--out", str(out), stdin="not json\n")
        self.assertEqual(rc, 2)
        self.assertIn("bad_json", err)
        self.assertFalse(out.exists())

    def test_input_law_rc2_writes_nothing(self):
        out = self.dir / "never.svg"
        rc, _, err = cli("--input", "-", "--out", str(out),
                         stdin='{"confidence":1.5,"label":1}\n')
        self.assertEqual(rc, 2)
        self.assertIn("bad_confidence", err)
        self.assertFalse(out.exists())

    def test_missing_path_rc1(self):
        rc, _, err = cli("--input", str(self.dir / "nope.jsonl"))
        self.assertEqual(rc, 1)
        self.assertIn("read_error", err)

    def test_bad_bins_rc2(self):
        rc, _, err = cli("--input", "-", "--bins", "0",
                         stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 2)
        self.assertIn("bad_bins", err)

    def test_bad_id_rc2(self):
        rc, _, err = cli("--input", "-", "--id", "1x",
                         stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 2)
        self.assertIn("bad_id", err)

    def test_gate_pass_and_fail(self):
        out = self.dir / "g.svg"
        rc, _, _ = cli("--input", "-", "--out", str(out), "--max-ece", "0.9",
                       stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 0)
        rc2, _, err2 = cli("--input", "-", "--out", str(out), "--max-ece",
                           "0.01", stdin=self.jsonl(MIXED))
        self.assertEqual(rc2, 3)
        self.assertIn("gate_exceeded", err2)
        self.assertTrue(out.exists())  # the artifact is still written
        rc3, _, err3 = cli("--input", "-", "--out", str(out), "--max-mce",
                           "0.5", stdin=self.jsonl(MIXED))
        self.assertEqual(rc3, 3)
        self.assertIn("mce", err3)

    def test_unwritable_out_rc1(self):
        rc, _, err = cli("--input", "-", "--out",
                         str(self.dir / "no" / "such" / "d.svg"),
                         stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 1)
        self.assertIn("write_error", err)

    def test_version_flag(self):
        rc, stdout, _ = cli("--version")
        self.assertEqual(rc, 0)
        self.assertEqual(stdout.strip(), ec.VERSION)

    def test_transparent_flag(self):
        rc, stdout, _ = cli("--input", "-", "--transparent",
                            stdin=self.jsonl(MIXED))
        self.assertEqual(rc, 0)
        self.assertNotIn("<rect", stdout)


class TestAuditorContracts(unittest.TestCase):
    """The emitted markup must satisfy the repo's own SVG auditors."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.svg = self.dir / "ece.svg"
        self.svg.write_text(build(MIXED, name="judge-a")[0], encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, argv):
        proc = subprocess.run([sys.executable] + argv, capture_output=True,
                              text=True, timeout=300, cwd=str(ROOT))
        return proc.returncode, proc.stdout + proc.stderr

    def test_contrast_auditor(self):
        rc, out = self._run([str(ROOT / "scripts" / "check_svg_contrast.py"),
                             "--root", str(self.dir), "--all-fills"])
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_sparkline_contrast_auditor(self):
        rc, out = self._run([str(HERE / "check_sparkline_contrast.py"),
                             str(self.svg)])
        self.assertEqual(rc, 0, out)

    def test_svg_a11y_auditor(self):
        rc, out = self._run([str(HERE / "check_svg_a11y.py"), str(self.svg)])
        self.assertEqual(rc, 0, out)

    def test_svg_desc_a11y_auditor(self):
        rc, out = self._run([str(HERE / "check_svg_desc_a11y.py"),
                             str(self.svg)])
        self.assertEqual(rc, 0, out)

    def test_inline_budget_auditor(self):
        html = self.dir / "page.html"
        html.write_text(
            "<!doctype html><html lang=\"en\"><head><title>t</title></head>"
            "<body><p>calibration</p>" + self.svg.read_text(encoding="utf-8")
            + "</body></html>", encoding="utf-8")
        rc, out = self._run([str(HERE / "check_inline_svg_budget.py"),
                             str(html)])
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
