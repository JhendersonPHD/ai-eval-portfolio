"""Targeted tests for font_preload_pick — critical WOFF2 hint picker."""
import copy
import unittest
from typing import Any

import font_preload_pick as fp


def face(family: Any = "Sans", url: Any = "/f/sans-400.woff2",
         weight: Any = 400, style: Any = "normal", **extra):
    d = {"family": family, "url": url, "weight": weight, "style": style}
    d.update(extra)
    return d


class TestSelection(unittest.TestCase):
    def test_only_woff2_qualifies(self):
        fonts = [face(url="/f/a.woff"), face(url="/f/b.ttf"),
                 face(url="/f/c.otf"), face(url="/f/d.woff2")]
        picks = fp.pick_font_preloads(fonts, max_hints=4)
        self.assertEqual([p["url"] for p in picks], ["/f/d.woff2"])

    def test_woff2_query_string_tolerated(self):
        picks = fp.pick_font_preloads([face(url="/f/a.woff2?v=2&x=1")])
        self.assertEqual(picks[0]["url"], "/f/a.woff2?v=2&x=1")

    def test_woff2_case_insensitive_ext(self):
        picks = fp.pick_font_preloads([face(url="/f/A.WOFF2")])
        self.assertEqual(len(picks), 1)

    def test_above_fold_outranks_weight(self):
        fonts = [face(url="/f/300.woff2", weight=300),
                 face(url="/f/700.woff2", weight=700, above_fold=3)]
        picks = fp.pick_font_preloads(fonts, max_hints=1)
        self.assertEqual(picks[0]["url"], "/f/700.woff2")

    def test_above_fold_bool_counts_as_one(self):
        fonts = [face(url="/f/regular.woff2", weight=400),
                 face(url="/f/bold.woff2", weight=700, above_fold=True)]
        picks = fp.pick_font_preloads(fonts, max_hints=1)
        self.assertEqual(picks[0]["url"], "/f/bold.woff2")
        # bool True == above_fold 1 beats absent (0); weight is only the
        # tie-breaker WITHIN equal usage
        picks2 = fp.pick_font_preloads(fonts, max_hints=2)
        self.assertEqual([p["url"] for p in picks2],
                         ["/f/bold.woff2", "/f/regular.woff2"])

    def test_weight_tiebreaks_within_equal_usage(self):
        fonts = [face(url="/f/700.woff2", weight=700),
                 face(url="/f/400.woff2", weight=400),
                 face(url="/f/100.woff2", weight=100)]
        picks = fp.pick_font_preloads(fonts, max_hints=3)
        self.assertEqual([p["weight"] for p in picks], [100, 400, 700])

    def test_family_then_url_break_rest(self):
        fonts = [face(family="Zeta", url="/f/z1.woff2"),
                 face(family="Alpha", url="/f/a2.woff2"),
                 face(family="Alpha", url="/f/a1.woff2")]
        picks = fp.pick_font_preloads(fonts, max_hints=3)
        self.assertEqual([p["url"] for p in picks],
                         ["/f/a1.woff2", "/f/a2.woff2", "/f/z1.woff2"])

    def test_family_case_insensitive(self):
        fonts = [face(family="sans", url="/f/s.woff2"),
                 face(family="Mono", url="/f/m.woff2")]
        picks = fp.pick_font_preloads(fonts, max_hints=2)
        self.assertEqual([p["family"] for p in picks], ["Mono", "sans"])

    def test_dedupe_keeps_first_occurrence(self):
        fonts = [face(url="/F/A.WOFF2"), face(url="/f/a.woff2", weight=700)]
        picks = fp.pick_font_preloads(fonts, max_hints=2)
        self.assertEqual(len(picks), 1)
        self.assertEqual(picks[0]["url"], "/F/A.WOFF2")
        self.assertEqual(picks[0]["weight"], 400)  # FIRST occurrence wins

    def test_empty_and_all_filtered(self):
        self.assertEqual(fp.pick_font_preloads([]), [])
        self.assertEqual(fp.pick_font_preloads([face(url="/f/a.woff")]), [])


class TestCaps(unittest.TestCase):
    def test_default_cap_is_two(self):
        fonts = [face(url=f"/f/w{w}.woff2", weight=w)
                 for w in (300, 400, 700)]
        self.assertEqual(len(fp.pick_font_preloads(fonts)), 2)

    def test_zero_hints(self):
        self.assertEqual(fp.pick_font_preloads([face()], max_hints=0), [])

    def test_ceiling_five(self):
        fonts = [face(url=f"/f/w{w}.woff2", weight=w)
                 for w in (100, 200, 300, 400, 500, 600, 700)]
        self.assertEqual(len(fp.pick_font_preloads(fonts, max_hints=5)), 5)

    def test_bytes_budget_skips_oversized_next_gets_slot(self):
        fonts = [face(url="/f/big.woff2", weight=100, bytes=500_000),
                 face(url="/f/small.woff2", weight=200, bytes=40_000)]
        picks = fp.pick_font_preloads(fonts, max_hints=2, max_bytes=100_000)
        self.assertEqual([p["url"] for p in picks], ["/f/small.woff2"])

    def test_bytes_budget_cumulative(self):
        fonts = [face(url="/f/a.woff2", bytes=60_000),
                 face(url="/f/b.woff2", weight=500, bytes=60_000)]
        picks = fp.pick_font_preloads(fonts, max_hints=2, max_bytes=100_000)
        self.assertEqual([p["url"] for p in picks], ["/f/a.woff2"])

    def test_unknown_bytes_never_blocks(self):
        fonts = [face(url="/f/a.woff2"), face(url="/f/b.woff2", weight=500)]
        picks = fp.pick_font_preloads(fonts, max_hints=2, max_bytes=1)
        self.assertEqual(len(picks), 2)

    def test_bad_max_hints_or_bytes(self):
        for bad in (-1, 6, "2", 2.0, True):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad)):
                fp.pick_font_preloads([face()], max_hints=bad)
        for bad in (-1, "1k", True):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad)):
                fp.pick_font_preloads([face()], max_bytes=bad)


class TestHintShape(unittest.TestCase):
    def test_hint_fields(self):
        p = fp.pick_font_preloads([face()])[0]
        self.assertEqual(p["as"], "font")
        self.assertEqual(p["family"], "Sans")
        self.assertEqual(p["style"], "normal")
        self.assertNotIn("order", p)
        self.assertNotIn("above_fold", p)

    def test_render_links(self):
        picks = fp.pick_font_preloads(
            [face(url="/f/a.woff2"), face(url="/f/b.woff2", weight=700)])
        out = fp.render_preload_links(picks)
        self.assertEqual(out.count('<link rel="preload"'), 2)
        self.assertIn('href="/f/a.woff2" as="font" type="font/woff2" '
                      'crossorigin="anonymous" fetchpriority="high">', out)
        self.assertLess(out.index("/f/a.woff2"), out.index("/f/b.woff2"))

    def test_render_escapes_entities(self):
        picks = fp.pick_font_preloads(
            [face(url="/f/a.woff2?sans&subset=latin")])
        out = fp.render_preload_links(picks)
        self.assertIn("&amp;subset=latin", out)
        self.assertNotIn('" &', out)

    def test_render_empty(self):
        self.assertEqual(fp.render_preload_links([]), "")


class TestCandidateValidation(unittest.TestCase):
    def test_scheme_rejected(self):
        for bad in ("data:font/woff2;base64,AAAA", "javascript:alert(1)",
                    "ftp://h/f.woff2", "file:///f.woff2"):
            with self.assertRaises(fp.FontPreloadError, msg=bad):
                fp.pick_font_preloads([face(url=bad)])

    def test_http_https_relative_accepted(self):
        for ok in ("https://cdn.example.com/f.woff2", "HTTP://ex.com/f.woff2",
                   "/f/f.woff2", "f.woff2", "//cdn/f.woff2"):
            self.assertEqual(len(fp.pick_font_preloads([face(url=ok)])), 1,
                             ok)

    def test_weight_forms(self):
        for good, want in ((400, 400), ("400", 400), (" 700 ", 700),
                           (700.0, 700), (1, 1), (1000, 1000)):
            p = fp.pick_font_preloads([face(weight=good)])[0]
            self.assertEqual(p["weight"], want, repr(good))

    def test_weight_rejected(self):
        for bad in (0, 1001, -5, True, "bold", "4 00", "", 400.5, None,
                    [400]):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad)):
                fp.pick_font_preloads([face(weight=bad)])

    def test_style_normalised_and_checked(self):
        p = fp.pick_font_preloads([face(style="Italic")])[0]
        self.assertEqual(p["style"], "italic")
        for bad in ("oblique", "", None, 1):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad)):
                fp.pick_font_preloads([face(style=bad)])

    def test_family_required(self):
        for bad in ("", "   ", None, 5):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad)):
                fp.pick_font_preloads([face(family=bad)])

    def test_url_required_str(self):
        for bad in ("", "  ", None, 42):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad)):
                fp.pick_font_preloads([face(url=bad)])

    def test_above_fold_and_bytes_types(self):
        for bad_af in ("3", -1, 1.5):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad_af)):
                fp.pick_font_preloads([face(above_fold=bad_af)])
        for bad_b in ("1k", -1, True, 1.0):
            with self.assertRaises(fp.FontPreloadError, msg=repr(bad_b)):
                fp.pick_font_preloads([face(bytes=bad_b)])

    def test_non_dict_candidate_or_fonts(self):
        with self.assertRaises(fp.FontPreloadError):
            fp.pick_font_preloads(["/f/a.woff2"])
        with self.assertRaises(fp.FontPreloadError):
            fp.pick_font_preloads("/f/a.woff2")
        with self.assertRaises(fp.FontPreloadError):
            fp.pick_font_preloads([face()], max_hints=None)


class TestDeterminism(unittest.TestCase):
    def test_repeat_runs_identical(self):
        fonts = [face(family="Mono", url="/f/m7.woff2", weight=700,
                      above_fold=2),
                 face(url="/f/r.woff2"),
                 face(family="Mono", url="/f/m4.woff2", weight=400,
                      above_fold=2),
                 face(family="serif", url="/f/s.woff2", weight=400)]
        first = fp.pick_font_preloads(fonts, max_hints=4)
        for _ in range(3):
            self.assertEqual(fp.pick_font_preloads(fonts, max_hints=4),
                             first)
        self.assertEqual([p["url"] for p in first],
                         ["/f/m4.woff2", "/f/m7.woff2", "/f/r.woff2",
                          "/f/s.woff2"])

    def test_input_never_mutated(self):
        fonts = [face(above_fold=2, bytes=10), face(weight=900)]
        before = copy.deepcopy(fonts)
        fp.pick_font_preloads(fonts, max_hints=1)
        self.assertEqual(fonts, before)

    def test_result_is_fresh(self):
        fonts = [face()]
        p1 = fp.pick_font_preloads(fonts)
        p2 = fp.pick_font_preloads(fonts)
        self.assertEqual(p1, p2)
        self.assertIsNot(p1[0], p2[0])


class TestEndToEnd(unittest.TestCase):
    def test_benchmark_page_font_set(self):
        fonts = [
            face(family="Inter", url="/fonts/inter-400.woff2", weight=400,
                 above_fold=9, bytes=48_000),
            face(family="Inter", url="/fonts/inter-600.woff2", weight=600,
                 above_fold=4, bytes=49_000),
            face(family="Inter", url="/fonts/inter-400.woff", weight=400,
                 above_fold=9),
            face(family="JetBrains Mono", url="/fonts/jbm-400.woff2",
                 weight=400, bytes=61_000),
        ]
        picks = fp.pick_font_preloads(fonts, max_hints=2, max_bytes=150_000)
        self.assertEqual([p["url"] for p in picks],
                         ["/fonts/inter-400.woff2",
                          "/fonts/inter-600.woff2"])
        out = fp.render_preload_links(picks)
        self.assertIn('href="/fonts/inter-400.woff2"', out)
        self.assertNotIn(".woff\"", out)
        self.assertNotIn("jbm", out)


if __name__ == "__main__":
    unittest.main()
