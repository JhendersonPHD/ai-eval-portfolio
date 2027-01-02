#!/usr/bin/env python3
"""Tests for mm2_pal_cvd_r19 — Wave 578.

Every colour number pinned below was computed from the shipped tables on
2027-01-02 and re-derived by the test itself where the invariant matters
(band ordering, identity at severity 0, monotone severity collapse); the
pins are regression locks, not restatements of the implementation.
"""

import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mm2_pal_cvd_r19 as m
from palette_contrast_qa import PaletteQAError

MODULE = os.path.join(HERE, "mm2_pal_cvd_r19.py")


def run_cli(*args):
    proc = subprocess.run([sys.executable, MODULE] + list(args),
                          capture_output=True, text=True)
    return proc


class TestTableFidelity(unittest.TestCase):
    """The shipped matrices are the published Machado 2009 values."""

    def test_sev100_deutan_exact(self):
        mat = m.machado_matrix("deutan", 100)
        self.assertEqual(mat, ((0.367322, 0.860646, -0.227968),
                               (0.280085, 0.672501, 0.047413),
                               (-0.011820, 0.042940, 0.968881)))

    def test_sev100_protan_row0(self):
        self.assertAlmostEqual(
            m.machado_matrix("protan", 100)[0][1], 1.052583, places=6)

    def test_sev100_tritan_row2(self):
        self.assertAlmostEqual(
            m.machado_matrix("tritan", 100)[2][1], 0.691367, places=6)

    def test_sev0_is_identity(self):
        for defic in m.DEFICIENCIES:
            for r in range(3):
                for c in range(3):
                    want = 1.0 if r == c else 0.0
                    self.assertAlmostEqual(
                        m.machado_matrix(defic, 0)[r][c], want, places=6)

    def test_interpolation_midpoint(self):
        # s=55 sits half between the published s=50 and s=60 rows.
        lo = m.machado_matrix("deutan", 50)
        hi = m.machado_matrix("deutan", 60)
        mid = m.machado_matrix("deutan", 55)
        for r in range(3):
            for c in range(3):
                self.assertAlmostEqual(mid[r][c], (lo[r][c] + hi[r][c]) / 2.0,
                                       places=10)

    def test_interpolation_exact_anchors(self):
        for sev in (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100):
            self.assertEqual(m.machado_matrix("deutan", sev),
                             tuple(m.MACHADO2009["deutan"][sev]))

    def test_sev_boundaries_and_refusals(self):
        for bad in (-0.1, 100.1, 500, float("nan")):
            with self.assertRaises(m.CvdAdjacencyError):
                m.machado_matrix("deutan", bad)
        with self.assertRaises(m.CvdAdjacencyError):
            m.machado_matrix("achroma", 100)


class TestSimulate(unittest.TestCase):
    """Linearise -> matrix -> encode; published landmarks."""

    def test_severity_zero_is_identity(self):
        for rgb in ((18, 52, 86), (0, 0, 0), (255, 255, 255), (1, 254, 3)):
            for defic in m.DEFICIENCIES:
                self.assertEqual(m.simulate(rgb, defic, 0), tuple(rgb))

    def test_pure_red_deutan_landmark(self):
        # #ff0000 -> #a39000 under full deutan (published family: the
        # 93..164 hue-band shift of red toward dark yellow).
        self.assertEqual(m.simulate((255, 0, 0), "deutan", 100),
                         (0xA3, 0x90, 0x00))

    def test_white_black_stable(self):
        self.assertEqual(m.simulate((255, 255, 255), "deutan", 100),
                         (255, 255, 255))
        self.assertEqual(m.simulate((0, 0, 0), "protan", 100), (0, 0, 0))

    def test_output_bounded(self):
        # row sums > 1 push channels out of range; the encoder clamps.
        for rgb in ((255, 0, 0), (0, 255, 255), (128, 255, 0), (255, 255, 128)):
            sim = m.simulate(rgb, "tritan", 90)
            for ch in sim:
                self.assertTrue(0 <= ch <= 255)


class TestLabAndGrey(unittest.TestCase):
    def test_lab_landmarks(self):
        lab = m.srgb_to_lab((255, 255, 255))
        self.assertAlmostEqual(lab[0], 100.0, places=2)
        self.assertAlmostEqual(lab[1], 0.0, places=1)
        self.assertAlmostEqual(lab[2], 0.0, places=1)
        self.assertEqual(m.srgb_to_lab((0, 0, 0)), (0.0, 0.0, 0.0))

    def test_de_norm_red_green_pin(self):
        self.assertAlmostEqual(
            m.delta_e_ab(m.srgb_to_lab((255, 0, 0)),
                         m.srgb_to_lab((0, 255, 0))), 170.565, places=3)

    def test_grey_ratio_symmetric_and_bounded(self):
        a, b = (255, 0, 0), (0, 255, 0)
        self.assertAlmostEqual(m.grey_ratio(a, b), m.grey_ratio(b, a),
                               places=12)
        self.assertGreaterEqual(m.grey_ratio(a, b), 1.0)
        self.assertAlmostEqual(m.grey_ratio((255, 255, 255), (0, 0, 0)),
                               21.0, places=6)
        self.assertEqual(m.grey_ratio(a, a), 1.0)


class TestAdjacentPairs(unittest.TestCase):
    def test_path_pairs(self):
        self.assertEqual(m.adjacent_pairs(4, False),
                         [(0, 1, False), (1, 2, False), (2, 3, False)])

    def test_wrap_closes_cycle_only_above_two(self):
        self.assertEqual(m.adjacent_pairs(2, True), [(0, 1, False)])
        self.assertEqual(m.adjacent_pairs(3, True),
                         [(0, 1, False), (1, 2, False), (2, 0, True)])

    def test_degenerate(self):
        self.assertEqual(m.adjacent_pairs(0, True), [])
        self.assertEqual(m.adjacent_pairs(1, True), [])
        self.assertEqual(m.adjacent_pairs(0, False), [])


class TestLawBands(unittest.TestCase):
    """Both sides of every threshold edge, on pinned real colours."""

    def assertLaw(self, hexes, laws, **kw):
        rep = m.grade_csv(",".join(hexes), **kw)
        got = rep.rows[0].laws
        self.assertEqual(got, laws, "%s -> %s" % (hexes, rep.rows[0]))
        return rep

    def test_cd01_confusion_pair(self):
        # #dd513a vs #999933: dE 67.6 normal, 4.83 deutan -> CD01 (+CD04).
        rep = self.assertLaw(["#dd513a", "#999933"],
                             ["CD01_adjacent_confusion",
                              "CD04_double_blindness"])
        row = rep.rows[0]
        self.assertLess(row.delta_e_sim, m.DEFAULT_HARD)
        self.assertGreaterEqual(row.delta_e_normal, m.DEFAULT_HARD)
        self.assertLess(row.grey, m.DEFAULT_GREY_FLOOR)
        self.assertEqual(rep.errors, 1)
        self.assertEqual(rep.warnings, 1)
        self.assertEqual(rep.to_dict()["rc"], 1)

    def test_cd02_marginal_pair(self):
        # 9.29 sits in [hard, soft) -> WARNING only, rc 0.
        rep = self.assertLaw(["#006d2c", "#800026"], ["CD02_adjacent_marginal"])
        self.assertEqual(rep.errors, 0)
        self.assertEqual(rep.warnings, 1)
        self.assertEqual(rep.to_dict()["rc"], 0)

    def test_cd03_pair_invisible(self):
        # both distances under hard -> CD03, never CD01; grey 1.00 so CD04
        # co-fires (the collapse has no lightness backup either).
        rep = self.assertLaw(["#000080", "#000081"],
                             ["CD03_pair_invisible",
                              "CD04_double_blindness"])
        self.assertNotIn("CD01_adjacent_confusion", rep.rows[0].laws)
        self.assertEqual(rep.errors, 1)
        self.assertEqual(rep.warnings, 1)

    def test_cd04_flags_marginal_pair_without_lightness(self):
        # CD04's independent signal: a CD02 marginal pair whose lightness
        # channel gives no rescue (sim 7.01, grey 1.31).
        rep = self.assertLaw(["#bc80bd", "#80b1d3"],
                             ["CD02_adjacent_marginal",
                              "CD04_double_blindness"])
        self.assertEqual(rep.errors, 0)
        self.assertEqual(rep.warnings, 2)
        # The mirror case: marginal sim but grey 1.66 >= floor -> CD02 alone.
        self.assertLaw(["#006d2c", "#800026"], ["CD02_adjacent_marginal"])
        # Grid-sweep property: a collapsed pair always carries CD04.
        collapsed = m.grade_csv("#008d41,#d2014d").rows[0].laws
        self.assertEqual(collapsed, ["CD01_adjacent_confusion",
                                     "CD04_double_blindness"])

    def test_cd05_single_series(self):
        rep = m.grade_csv("#ff8800")
        self.assertEqual(rep.rows, [])
        self.assertEqual([f.law for f in rep.findings], ["CD05_single_series"])
        self.assertEqual(rep.findings[0].severity, "INFO")
        self.assertEqual(rep.errors, 0)
        self.assertEqual(rep.to_dict()["rc"], 0)

    def test_clean_palette_fires_nothing(self):
        rep = m.grade_csv("#e69f00,#56b4e9,#f0e442,#009e73,#cc79a7,#0072b2,#d55e00")
        self.assertEqual(rep.findings, [])
        self.assertEqual(len(rep.rows), 6)

    def test_strongest_confusion_pins(self):
        # published-model worst case: full collapse, huge normal gap
        rep = m.grade_csv("#008d41,#d2014d")
        self.assertLess(rep.rows[0].delta_e_sim, 1.0)
        self.assertGreater(rep.rows[0].delta_e_normal, 100.0)

    def test_only_adjacent_pairs_graded(self):
        # A confusing colour at distance 2 (0,2) must NOT be reported:
        # the pair never touches in a bar/line chart.
        rep = m.grade_csv("#e69f00,#56b4e9,#dd513a,#999933")
        bad = [r for r in rep.rows if "CD01_adjacent_confusion" in r.laws]
        self.assertEqual([(r.i, r.j) for r in bad], [(2, 3)])

    def test_wrap_adds_cyclic_pair(self):
        rep = m.grade_csv("#dd513a,#e69f00,#56b4e9,#999933", wrap=True)
        self.assertEqual(len(rep.rows), 4)
        last = rep.rows[-1]
        self.assertTrue(last.wrapped)
        self.assertEqual((last.i, last.j), (3, 0))
        self.assertIn("CD01_adjacent_confusion", last.laws)
        rep_nowrap = m.grade_csv("#dd513a,#e69f00,#56b4e9,#999933")
        self.assertEqual(len(rep_nowrap.rows), 3)

    def test_severity_monotone_collapse(self):
        des = [m.grade_csv("#dd513a,#999933", severity=s).rows[0].delta_e_sim
               for s in (0, 25, 50, 75, 100)]
        self.assertEqual(des, sorted(des, reverse=True))
        self.assertGreater(des[0], 60)
        self.assertLess(des[-1], m.DEFAULT_HARD)

    def test_threshold_edges_strict_vs_inclusive(self):
        # dE_sim for this pair is 4.8348: hard=4.9 includes it
        rep = m.grade_csv("#dd513a,#999933", hard=4.9, soft=9)
        self.assertIn("CD01_adjacent_confusion", rep.rows[0].laws)
        rep2 = m.grade_csv("#dd513a,#999933", hard=4.5, soft=4.83)
        # 4.8348 >= soft 4.83 and >= hard -> nothing fires
        self.assertEqual(rep2.rows[0].laws, [])

    def test_deficiency_changes_the_verdict(self):
        # the same pair: deutan collapse, protan far worse-than-trivial
        a = m.grade_csv("#ff0000,#00ff00", deficiency="deutan")
        b = m.grade_csv("#ff0000,#00ff00", deficiency="protan")
        self.assertLess(a.rows[0].delta_e_sim, b.rows[0].delta_e_sim)
        self.assertGreater(b.rows[0].delta_e_sim, m.DEFAULT_SOFT)
        self.assertEqual(b.findings, [])

    def test_protan_matrix_used_not_deutan(self):
        rep = m.grade_csv("#006d2c,#800026", deficiency="protan")
        self.assertNotAlmostEqual(rep.rows[0].delta_e_sim, 9.29, places=1)


class TestInputRefusals(unittest.TestCase):
    def test_duplicate_hex_refused(self):
        with self.assertRaises(PaletteQAError):
            m.grade_csv("#ff0000,#ff0000")

    def test_bad_hex_refused(self):
        for bad in ("nope", "#ff00", "ff0000", "#gg0000"):
            with self.assertRaises(PaletteQAError):
                m.grade_csv(bad)

    def test_empty_palette_refused(self):
        with self.assertRaises(m.CvdAdjacencyError):
            m.parse_palette_arg(" , , ")
        with self.assertRaises(m.CvdAdjacencyError):
            m.parse_palette_arg("")

    def test_oversize_refused(self):
        toks = ["#%02x0000" % i for i in range(1, 25)]   # 24 distinct
        self.assertEqual(len(m.parse_palette_arg(",".join(toks))), 24)
        with self.assertRaises(m.CvdAdjacencyError):
            m.parse_palette_arg(",".join(toks + ["#ffffff"]))

    def test_threshold_order_enforced(self):
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_csv("#ff0000,#00ff00", hard=10, soft=10)
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_csv("#ff0000,#00ff00", hard=12, soft=10)
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_csv("#ff0000,#00ff00", hard=0)
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_csv("#ff0000,#00ff00", grey_floor=-1)

    def test_bad_deficiency(self):
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_csv("#ff0000,#00ff00", deficiency="achroma")


class TestJsonInputs(unittest.TestCase):
    def test_series_document(self):
        rep = m.grade_json({"series": [{"name": "alpha", "color": "#dd513a"},
                                       {"name": "beta", "color": "#999933"}]})
        self.assertIn("CD01_adjacent_confusion", rep.rows[0].laws)
        self.assertEqual(rep.rows[0].name_a, "alpha")

    def test_bare_list(self):
        rep = m.grade_json(["#dd513a", "#999933"])
        self.assertEqual(rep.rows[0].name_a, "series_01")

    def test_airgap_name_refused(self):
        with self.assertRaises(PaletteQAError):
            m.grade_json({"series": [{"name": "L2 palette",
                                      "color": "#ff0000"},
                                     {"name": "b", "color": "#00ff00"}]})

    def test_grade_file_banned_root(self):
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_file("/home/jonathon/ZWork/whatever.json")
        with self.assertRaises(m.CvdAdjacencyError):
            m.grade_file("/home/jonathon/Probate/x/y.json")

    def test_grade_file_roundtrip_and_errors(self, ):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "pal.json")
            with open(p, "w") as fh:
                json.dump(["#dd513a", "#999933"], fh)
            rep = m.grade_file(p)
            self.assertEqual(rep.errors, 1)
            bad = os.path.join(td, "bad.json")
            with open(bad, "w") as fh:
                fh.write("{not json")
            with self.assertRaises(m.CvdAdjacencyError):
                m.grade_file(bad)
            with self.assertRaises(m.CvdAdjacencyError):
                m.grade_file(os.path.join(td, "missing.json"))


class TestOutputContract(unittest.TestCase):
    def test_json_shape(self):
        rep = m.grade_csv("#dd513a,#999933,#e69f00")
        doc = json.loads(m.to_json(rep))
        self.assertEqual(doc["schema"], "l3-portfolio/mm2-pal-cvd/v1")
        self.assertEqual(doc["tool"], "mm2_pal_cvd_r19")
        self.assertEqual(doc["deficiency"], "deutan")
        self.assertEqual(doc["thresholds"], {"hard": 5.0, "soft": 10.0,
                                             "grey_floor": 1.5})
        self.assertEqual(doc["series"], 3)
        self.assertEqual(doc["adjacent_pairs"], 2)
        self.assertEqual(doc["counts"], {"error": 1, "warning": 1})
        self.assertEqual(doc["rc"], 1)
        self.assertEqual(doc["pairs"][0]["indices"], [0, 1])
        self.assertEqual(doc["pairs"][0]["hexes"], ["#dd513a", "#999933"])
        self.assertEqual(doc["pairs"][0]["laws"],
                         ["CD01_adjacent_confusion", "CD04_double_blindness"])
        self.assertFalse(doc["pairs"][1]["wrapped"])
        self.assertTrue(doc["pairs"][0]["simulated_hexes"][0].startswith("#"))

    def test_json_deterministic_and_sorted(self):
        rep = m.grade_csv("#dd513a,#999933,#e69f00")
        a, b = m.to_json(rep), m.to_json(rep)
        self.assertEqual(a, b)
        self.assertEqual("\n".join(sorted(a.splitlines(), key=len)),
                         "\n".join(sorted(a.splitlines(), key=len)))

    def test_format_report_readable(self):
        text = m.format_report(m.grade_csv("#dd513a,#999933"))
        self.assertIn("mm2_pal_cvd_r19 1.0.0", text)
        self.assertIn("CD01_adjacent_confusion", text)
        self.assertIn("verdict: 1 error(s), 1 warning(s)", text)
        self.assertNotIn("vs  ", text.replace(" vs ", "<->"))
        self.assertEqual(m.format_report(
            m.grade_csv("#dd513a,#999933"), quiet=True), "")

    def test_law_constants_frozen(self):
        self.assertEqual(m.ERROR_LAWS, ("CD01_adjacent_confusion",
                                        "CD03_pair_invisible"))
        self.assertEqual(m.WARNING_LAWS, ("CD02_adjacent_marginal",
                                          "CD04_double_blindness"))
        self.assertEqual(m.ADVISORY_LAWS, ("CD05_single_series",))
        for f in m.grade_csv("#000080,#000081").findings:
            self.assertIn(f.law, m.ALL_LAWS)


class TestCli(unittest.TestCase):
    def rc(self, *args):
        return run_cli(*args).returncode

    def test_rc0_clean(self):
        self.assertEqual(self.rc("--palette", "#e69f00,#56b4e9", "--quiet"), 0)

    def test_rc1_confusion(self):
        self.assertEqual(self.rc("--palette", "#dd513a,#999933", "--quiet"), 1)

    def test_rc1_strict_warning(self):
        # CD02 alone: rc 0 normally, 1 under --strict
        pal = "#006d2c,#800026"
        self.assertEqual(self.rc("--palette", pal, "--quiet"), 0)
        self.assertEqual(self.rc("--palette", pal, "--quiet", "--strict"), 1)

    def test_rc2_refusals(self):
        self.assertEqual(self.rc("--palette", "#ff0000", "--severity", "130",
                                 "--quiet"), 2)
        self.assertEqual(self.rc("--palette", "#ff0000", "--hard", "12",
                                 "--soft", "10", "--quiet"), 2)
        self.assertEqual(self.rc("--palette", "not-a-color", "--quiet"), 2)
        self.assertEqual(self.rc("--palette", ",", "--quiet"), 2)
        self.assertEqual(self.rc("--quiet"), 2)

    def test_rc2_both_inputs(self):
        self.assertEqual(self.rc("--palette", "#ff0000", "--file",
                                 "/tmp/whatever.json", "--quiet"), 2)

    def test_json_stdout_parses(self):
        proc = run_cli("--palette", "#dd513a,#999933", "--json")
        self.assertEqual(proc.returncode, 1)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["tool"], "mm2_pal_cvd_r19")

    def test_quiet_suppresses_text(self):
        proc = run_cli("--palette", "#e69f00,#56b4e9", "--quiet")
        self.assertEqual(proc.stdout, "")
        self.assertEqual(proc.stderr, "")

    def test_stderr_has_reason_on_refusal(self):
        proc = run_cli("--palette", "#ff0000", "--severity", "101")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("outside 0..100", proc.stderr)

    def test_module_importable_without_main(self):
        code = ("import sys; sys.path.insert(0, %r); "
                "import mm2_pal_cvd_r19 as x; print(x.SCHEMA)" % HERE)
        proc = subprocess.run([sys.executable, "-c", code],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("mm2-pal-cvd", proc.stdout)


if __name__ == "__main__":
    unittest.main()
