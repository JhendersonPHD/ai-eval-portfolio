#!/usr/bin/env python3
"""Tests for tools/check_img_lazy_policy.py — W365 signal fold laws F1-F5.

Pins: hero-signal lazy-load, ordinal-vs-signal fold conflict both
directions, duplicate heroes, contradictory hero priority stacks,
JS-native lazy framework clashes, the three advisories, W100-parity
exclusions, census accuracy, determinism, InputLaw rc 2. Zero fixtures
outside pytest tmp_path.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import check_img_lazy_policy as clp  # noqa: E402

CLI = TOOLS / "check_img_lazy_policy.py"


def lint(html: str, fold: int = 3):
    return clp.lint_html(html, "t.html", fold)


def kinds(findings):
    return [f["kind"] for f in findings]


CLEAN = """<!doctype html><html><body>
<section class="hero">
  <img class="hero-shot" src="h.jpg" width="1200" height="600"
       loading="eager" fetchpriority="high" decoding="async" alt="">
</section>
<ul class="gallery">
  <li><img class="gallery-thumb" src="g1.jpg" width="300" height="200" loading="lazy" alt=""></li>
  <li><img class="gallery-thumb" src="g2.jpg" width="300" height="200" loading="lazy" alt=""></li>
</ul>
</body></html>"""


class TestCleanPage(unittest.TestCase):
    def test_zero_findings_zero_advisories(self):
        f, a, c = lint(CLEAN)
        self.assertEqual(kinds(f), [])
        self.assertEqual(kinds(a), [])
        self.assertEqual(c["imgs"], 3)
        self.assertEqual(c["heroes"], 1)

    def test_hero_token_from_id(self):
        f, a, c = lint('<img id="page-hero" src="h.jpg" fetchpriority="high" alt="">')
        self.assertEqual(kinds(f), [])          # eager default, no lazy
        self.assertEqual(c["heroes"], 1)
        self.assertEqual(kinds(a), [])   # fp high present

    def test_data_fold_above_marker(self):
        f, a, c = lint('<img data-fold="ABOVE" src="h.jpg" fetchpriority="high" alt="">')
        self.assertEqual(c["heroes"], 1)
        self.assertEqual(kinds(f), [])


class TestF1HeroLazy(unittest.TestCase):
    def test_hero_in_section_lazy_fires(self):
        html = ('<div><section class="hero"><img src="h.jpg" loading="lazy" '
                'fetchpriority="high" alt=""></section></div>')
        f, a, c = lint(html)
        self.assertIn("hero_signal_lazy", kinds(f))
        self.assertEqual(c["heroes"], 1)
        # A1 must NOT stack on a lazy hero (F1 already fires)
        self.assertNotIn("hero_missing_fetchpriority", kinds(a))

    def test_uppercase_attrs_signal(self):
        html = '<IMG CLASS="Hero-Banner" SRC="h.jpg" LOADING="LAZY" ALT="">'
        f, _, c = lint(html)
        self.assertIn("hero_signal_lazy", kinds(f))
        self.assertEqual(c["heroes"], 1)

    def test_hero_direct_marker_lazy(self):
        html = '<img class="hero" src="h.jpg" loading="lazy" alt="">'
        f, _, _ = lint(html)
        self.assertEqual(kinds(f), ["hero_signal_lazy"])


class TestF2FoldConflict(unittest.TestCase):
    def test_logo_ordinal_one_no_hero(self):
        html = ('<header><img class="site-logo" src="logo.png" alt=""></header>'
                '<div class="gallery"><img src="a.jpg" loading="lazy" alt=""></div>')
        f, _, _ = lint(html)
        self.assertIn("fold_signal_conflict", kinds(f))

    def test_detail_names_own_tokens(self):
        html = '<img id="nav-brand" src="x.png" alt="">'
        f, _, _ = lint(html)
        d = f[0]["detail"]
        self.assertIn("brand", d)
        self.assertIn("nav", d)

    def test_detail_names_ancestor_when_own_absent(self):
        html = ('<div class="footer-wrap"><span><b>'
                '<img src="x.png" alt=""></b></span></div>')
        f, _, _ = lint(html)
        self.assertIn("fold_signal_conflict", kinds(f))
        self.assertIn("ancestor marker", f[0]["detail"])

    def test_inverse_deep_hero_with_fold_hero(self):
        html = ('<img class="hero" src="h1.jpg" fetchpriority="high" alt="">'
                '<img src="b.jpg" loading="lazy" alt="">'
                '<img src="c.jpg" loading="lazy" alt="">'
                '<img src="d.jpg" loading="lazy" alt="">'
                '<section class="showcase"><img src="big.jpg" '
                'fetchpriority="high" alt=""></section>')
        f, _, _ = lint(html, fold=3)
        self.assertIn("fold_signal_conflict", kinds(f))
        # the deep hero is NOT F1 (it has no lazy), it is the F2 inverse arm
        self.assertEqual(kinds(f).count("fold_signal_conflict"), 1)

    def test_no_conflict_when_hero_is_first(self):
        f, _, _ = lint(CLEAN)
        self.assertNotIn("fold_signal_conflict", kinds(f))


class TestF3DuplicateHero(unittest.TestCase):
    def test_two_heroes(self):
        html = ('<section class="hero"><img src="a.jpg" fetchpriority="high" alt="">'
                '<img class="banner" src="b.jpg" fetchpriority="high" alt=""></section>')
        f, _, c = lint(html)
        self.assertIn("duplicate_hero_signal", kinds(f))
        self.assertEqual(c["heroes"], 2)

    def test_hero_and_logo_not_duplicate(self):
        html = ('<img class="hero" src="a.jpg" fetchpriority="high" alt="">'
                '<img class="logo" src="l.png" alt="">')
        f, _, c = lint(html)
        self.assertNotIn("duplicate_hero_signal", kinds(f))
        self.assertEqual(c["heroes"], 1)


class TestF4PriorityConflict(unittest.TestCase):
    def test_eager_low(self):
        html = '<img class="hero" src="a.jpg" loading="eager" fetchpriority="low" alt="">'
        f, _, _ = lint(html)
        self.assertIn("hero_priority_conflict", kinds(f))

    def test_eager_auto(self):
        html = '<div class="hero"><img src="a.jpg" loading="eager" fetchpriority="auto" alt=""></div>'
        f, _, _ = lint(html)
        self.assertIn("hero_priority_conflict", kinds(f))

    def test_decoding_sync(self):
        html = '<img class="hero" src="a.jpg" loading="eager" fetchpriority="high" decoding="sync" alt="">'
        f, _, _ = lint(html)
        self.assertIn("hero_priority_conflict", kinds(f))

    def test_non_hero_sync_untouched(self):
        html = ('<img class="hero" src="a.jpg" fetchpriority="high" alt="">'
                '<img src="b.jpg" loading="lazy" decoding="sync" alt="">')
        f, _, _ = lint(html)
        self.assertEqual(kinds(f), [])


class TestF5LazyFramework(unittest.TestCase):
    def test_lazyload_class_eager(self):
        html = ('<img class="hero" src="a.jpg" fetchpriority="high" alt="">'
                '<img class="lazyload" src="b.jpg" loading="eager" alt="">')
        f, _, _ = lint(html)
        self.assertIn("lazy_framework_eager", kinds(f))

    def test_lazyload_class_lazy_ok(self):
        html = ('<img class="hero" src="a.jpg" fetchpriority="high" alt="">'
                '<img class="lazyload" src="b.jpg" loading="lazy" alt="">')
        f, _, _ = lint(html)
        self.assertNotIn("lazy_framework_eager", kinds(f))

    def test_lazyload_class_absent_ok(self):
        html = ('<img class="hero" src="a.jpg" fetchpriority="high" alt="">'
                '<img class="js-lazy" src="b.jpg" alt="">')
        f, _, _ = lint(html)
        self.assertNotIn("lazy_framework_eager", kinds(f))


class TestAdvisories(unittest.TestCase):
    def test_a1_missing_fp(self):
        html = '<img class="hero" src="a.jpg" loading="eager" alt="">'
        f, a, _ = lint(html)
        self.assertEqual(kinds(f), [])
        self.assertIn("hero_missing_fetchpriority", kinds(a))

    def test_a2_no_signals(self):
        html = '<img src="a.jpg" alt=""><img src="b.jpg" loading="lazy" alt="">'
        f, a, _ = lint(html)
        self.assertEqual(kinds(f), [])
        self.assertIn("no_signal_ordinal_fallback", kinds(a))

    def test_a3_ancestor_only(self):
        html = '<section class="hero"><img src="a.jpg" fetchpriority="high" alt=""></section>'
        f, a, _ = lint(html)
        self.assertEqual(kinds(f), [])
        self.assertIn("hero_signal_ancestor_only", kinds(a))

    def test_empty_page_no_advisories(self):
        f, a, c = lint("<html><body><p>no imgs</p></body></html>")
        self.assertEqual((kinds(f), kinds(a), c["imgs"]), ([], [], 0))


class TestExclusions(unittest.TestCase):
    def test_noscript_template_data_uri_placeholder(self):
        html = ('<noscript><img class="hero" src="ns.jpg" loading="eager" alt="">'
                '</noscript>'
                '<template><img class="lazyload" src="t.jpg" loading="eager" alt="">'
                '</template>'
                '<img class="hero" src="data:image/gif;base64,R0lGOD" loading="lazy" alt="">'
                '<img class="lazyload" data-src="p.jpg" loading="eager" alt="">'
                '<img hidden class="hero" src="h.jpg" loading="lazy" alt="">'
                '<img class="hero" src="real.jpg" fetchpriority="high" alt="">'
                '<img src="b.jpg" loading="lazy" alt="">')
        f, a, c = lint(html)
        self.assertEqual(c["imgs"], 7)
        self.assertEqual(c["excluded"], 5)
        self.assertEqual(c["live"], 2)
        self.assertEqual(c["heroes"], 1)
        self.assertEqual(kinds(f), [])
        self.assertEqual(kinds(a), [])

    def test_aria_hidden_true(self):
        html = '<img aria-hidden="true" class="lazyload" src="a.jpg" loading="eager" alt="">'
        f, _, c = lint(html)
        self.assertEqual(c["excluded"], 1)
        self.assertEqual(kinds(f), [])


class TestParserEdges(unittest.TestCase):
    def test_self_closed_and_picture(self):
        html = ('<picture><source srcset="a.webp"><img class="hero"/>'
                '</picture><img class="hero" src="b.jpg"/>')
        f, _, c = lint(html)
        self.assertEqual(c["imgs"], 2)      # source is not an img
        self.assertIn("duplicate_hero_signal", kinds(f))

    def test_valueless_attrs(self):
        html = '<img class="hero" src="a.jpg" hidden alt="">'
        _, _, c = lint(html)
        self.assertEqual(c["excluded"], 1)

    def test_line_numbers(self):
        html = '<img src="a.jpg" alt="">\n<img class="hero" src="b.jpg" loading="lazy" alt="">'
        f, _, _ = lint(html)
        self.assertEqual(f[0]["line"], 2)


class TestDeterminism(unittest.TestCase):
    def test_identical_reports(self):
        r1 = json.dumps(lint(CLEAN), sort_keys=True)
        r2 = json.dumps(lint(CLEAN), sort_keys=True)
        self.assertEqual(r1, r2)


class TestCli(unittest.TestCase):
    def _run(self, args, cwd=None):
        return subprocess.run([sys.executable, str(CLI)] + args,
                              capture_output=True, text=True, cwd=cwd)

    def test_fixture_clean_rc0(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ok.html"
            p.write_text(CLEAN, encoding="utf-8")
            r = self._run(["--fixture", str(p)])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("CLEAN", r.stdout)

    def test_finding_rc1_strict_rc1(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.html"
            p.write_text('<img class="hero" src="a.jpg" loading="lazy" alt="">',
                         encoding="utf-8")
            r = self._run(["--fixture", str(p)])
            self.assertEqual(r.returncode, 1)
            self.assertIn("hero_signal_lazy", r.stdout)

    def test_advisory_rc0_then_strict_rc1(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "adv.html"
            p.write_text('<img src="a.jpg" alt="">', encoding="utf-8")
            r0 = self._run(["--fixture", str(p)])
            self.assertEqual(r0.returncode, 0, r0.stderr)
            r1 = self._run(["--fixture", str(p), "--strict-advisories"])
            self.assertEqual(r1.returncode, 1)
            self.assertIn("no_signal_ordinal_fallback", r1.stdout)

    def test_root_glob_sorted_rc(self):
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            (dd / "z.html").write_text(CLEAN, encoding="utf-8")
            (dd / "a.html").write_text(
                '<img class="hero" src="x.jpg" loading="lazy" alt="">',
                encoding="utf-8")
            r = self._run(["--root", str(dd)])
            self.assertEqual(r.returncode, 1)
            self.assertIn("hero_signal_lazy", r.stdout)

    def test_json_out(self):
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            p = dd / "ok.html"
            p.write_text(CLEAN, encoding="utf-8")
            j = dd / "rep.json"
            r = self._run(["--fixture", str(p), "--json-out", str(j)])
            self.assertEqual(r.returncode, 0, r.stderr)
            rep = json.loads(j.read_text(encoding="utf-8"))
            self.assertEqual(rep["schema"], "l3-portfolio/img-lazy-signal/v1")
            self.assertEqual(rep["census"]["fixtures"], 1)
            self.assertEqual(rep["census"]["imgs"], 3)

    def test_fold_imgs_zero_rc2(self):
        r = self._run(["--fixture", __file__, "--fold-imgs", "0"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("input-law:", r.stderr)

    def test_missing_fixture_rc2(self):
        r = self._run(["--fixture", "/nonexistent/nope.html"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("input-law:", r.stderr)

    def test_wrong_extension_rc2(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.txt"
            p.write_text(CLEAN, encoding="utf-8")
            r = self._run(["--fixture", str(p)])
            self.assertEqual(r.returncode, 2)
            self.assertIn("input-law:", r.stderr)

    def test_bad_root_rc2(self):
        r = self._run(["--root", "/nonexistent/dir"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("input-law:", r.stderr)

    def test_no_fixtures_rc2(self):
        with tempfile.TemporaryDirectory() as d:
            r = self._run(["--root", d])
            self.assertEqual(r.returncode, 2)
            self.assertIn("zero fixtures", r.stderr)


if __name__ == "__main__":
    unittest.main()
