#!/usr/bin/env python3
"""Unit tests for tools/check_preload_font_budget.py (stdlib unittest)."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import check_preload_font_budget as m  # noqa: E402


def _write(path, data: bytes | str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode) as fh:
        fh.write(data)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def run_html(self, html, hero_kb=300, font_kb=150, name="p.html"):
        _write(os.path.join(self.root, name), html)
        return m.audit(self.root, hero_kb, font_kb)

    def kinds(self, payload, bucket="findings"):
        return sorted(i["kind"] for i in payload[bucket])


class TestPreloadHints(Base):
    def test_duplicate_preload_reported_once(self):
        html = (
            '<link rel="preload" as="image" href="hero.jpg">\n'
            '<link rel="preload" as="image" href="hero.jpg">\n'
            '<img src="hero.jpg">'
        )
        p = self.run_html(html)
        self.assertEqual(self.kinds(p), ["preload_duplicate"])
        dup = p["findings"][0]
        self.assertEqual(dup["line"], 2)
        self.assertIn("line 1", dup["detail"])

    def test_distinct_hrefs_not_duplicate(self):
        html = (
            '<link rel="preload" as="image" href="a.jpg">'
            '<link rel="preload" as="image" href="b.jpg">'
            '<img src="a.jpg"><img src="b.jpg">'
        )
        self.assertEqual(self.run_html(html)["findings"], [])

    def test_preload_without_as_is_finding(self):
        html = '<link rel="preload" href="x.js"><script src="x.js"></script>'
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["preload_as_missing"])

    def test_preload_unknown_as_is_finding(self):
        html = '<link rel="preload" as="sprocket" href="x.js">'
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["preload_as_missing"])

    def test_font_preload_without_crossorigin(self):
        html = ('<link rel="preload" as="font" href="f.woff2">'
                '<style>@font-face{font-family:F;src:url(f.woff2)}</style>')
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["font_display_missing", "preload_font_no_crossorigin"])

    def test_font_preload_with_crossorigin_clean(self):
        html = ('<link rel="preload" as="font" href="f.woff2" crossorigin>'
                '<style>@font-face{font-family:F;src:url(f.woff2);'
                'font-display:swap}</style>')
        self.assertEqual(self.run_html(html)["findings"], [])

    def test_crossorigin_equals_anonymous_accepted(self):
        html = ('<link rel="preload" as="font" href="f.woff2" '
                'crossorigin="anonymous">')
        self.assertNotIn("preload_font_no_crossorigin",
                         self.kinds(self.run_html(html)))

    def test_stylesheet_link_is_not_a_preload_hint(self):
        html = '<link rel="stylesheet" href="s.css">'
        p = self.run_html(html)
        self.assertEqual(p["findings"], [])
        self.assertEqual(p["pages"][0]["stats"]["preload_hints"], 0)

    def test_modulepreload_duplicate_detected(self):
        html = ('<link rel="modulepreload" href="m.js">'
                '<link rel="modulepreload" href="m.js">')
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["preload_duplicate"])

    def test_unreferenced_preload_is_advisory_only(self):
        html = '<link rel="preload" as="image" href="ghost.jpg">'
        p = self.run_html(html)
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"),
                         ["hero_budget_unknown", "preload_unreferenced"])

    def test_query_string_variants_collapse_for_dupes(self):
        html = ('<link rel="preload" as="image" href="hero.jpg?v=1">'
                '<link rel="preload" as="image" href="hero.jpg?v=2">'
                '<img src="hero.jpg?v=2">')
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["preload_duplicate"])

    def test_srcset_reference_suppresses_unreferenced(self):
        html = ('<link rel="preload" as="image" href="hero.jpg">'
                '<img srcset="hero.jpg 1x, hero@2x.jpg 2x">')
        p = self.run_html(html)
        self.assertNotIn("preload_unreferenced",
                         self.kinds(p, "advisories"))


class TestFontDisplay(Base):
    def test_missing_font_display(self):
        html = '<style>@font-face{font-family:F;src:url(f.woff2)}</style>'
        p = self.run_html(html)
        self.assertEqual(self.kinds(p), ["font_display_missing"])
        self.assertEqual(p["pages"][0]["stats"]["font_faces"], 1)

    def test_font_display_swap_clean(self):
        html = ('<style>@font-face{font-family:F;src:url(f.woff2);'
                'font-display:swap}</style>')
        self.assertEqual(self.run_html(html)["findings"], [])

    def test_font_display_block_is_blocking(self):
        html = ('<style>@font-face{font-family:F;src:url(f.woff2);'
                'font-display:block}</style>')
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["font_display_blocking"])

    def test_font_display_auto_is_advisory(self):
        html = ('<style>@font-face{font-family:F;src:url(f.woff2);'
                'font-display:auto}</style>')
        p = self.run_html(html)
        self.assertEqual(p["findings"], [])
        self.assertEqual(self.kinds(p, "advisories"), ["font_display_auto"])

    def test_optional_and_fallback_are_clean(self):
        for v in ("optional", "fallback"):
            html = ('<style>@font-face{font-family:F;src:url(f.woff2);'
                    f'font-display:{v}}}</style>')
            self.assertEqual(self.run_html(html)["findings"], [], v)

    def test_external_stylesheet_font_faces_audited(self):
        _write(os.path.join(self.root, "s.css"),
               "@font-face{font-family:F;src:url(f.woff2)}")
        html = '<link rel="stylesheet" href="s.css">'
        self.assertEqual(self.kinds(self.run_html(html)),
                         ["font_display_missing"])

    def test_missing_stylesheet_is_not_an_error(self):
        html = '<link rel="stylesheet" href="absent.css">'
        p = self.run_html(html)
        self.assertEqual(p["findings"], [])

    def test_multiple_faces_each_reported(self):
        html = ('<style>@font-face{font-family:A;src:url(a.woff2)}'
                '@font-face{font-family:B;src:url(b.woff2);'
                'font-display:swap}</style>')
        p = self.run_html(html)
        self.assertEqual(self.kinds(p), ["font_display_missing"])
        self.assertIn("A", p["findings"][0]["detail"])

    def test_case_insensitive_descriptor(self):
        html = ('<style>@FONT-FACE{FONT-FAMILY:F;src:url(f.woff2);'
                'FONT-DISPLAY:SWAP}</style>')
        self.assertEqual(self.run_html(html)["findings"], [])


class TestBudgets(Base):
    def test_hero_budget_exceeded(self):
        _write(os.path.join(self.root, "hero.jpg"), b"\0" * (40 * 1024))
        html = '<img src="hero.jpg">'
        p = self.run_html(html, hero_kb=10)
        self.assertEqual(self.kinds(p), ["hero_budget_exceeded"])
        self.assertEqual(p["pages"][0]["stats"]["hero_bytes"], 40 * 1024)

    def test_hero_within_budget(self):
        _write(os.path.join(self.root, "hero.jpg"), b"\0" * (5 * 1024))
        self.assertEqual(self.run_html('<img src="hero.jpg">',
                                       hero_kb=10)["findings"], [])

    def test_preloaded_image_and_first_img_not_double_counted(self):
        _write(os.path.join(self.root, "hero.jpg"), b"\0" * (6 * 1024))
        html = ('<link rel="preload" as="image" href="hero.jpg">'
                '<img src="hero.jpg">')
        p = self.run_html(html, hero_kb=10)
        self.assertEqual(p["pages"][0]["stats"]["hero_bytes"], 6 * 1024)
        self.assertEqual(p["findings"], [])

    def test_only_first_image_counts_as_hero(self):
        _write(os.path.join(self.root, "a.jpg"), b"\0" * 1024)
        _write(os.path.join(self.root, "b.jpg"), b"\0" * (500 * 1024))
        html = '<img src="a.jpg"><img src="b.jpg">'
        p = self.run_html(html, hero_kb=10)
        self.assertEqual(p["pages"][0]["stats"]["hero_bytes"], 1024)
        self.assertEqual(p["findings"], [])

    def test_video_poster_used_when_no_img(self):
        _write(os.path.join(self.root, "p.jpg"), b"\0" * (30 * 1024))
        html = '<video poster="p.jpg"></video>'
        self.assertEqual(self.kinds(self.run_html(html, hero_kb=10)),
                         ["hero_budget_exceeded"])

    def test_remote_hero_is_unknown_not_exceeded(self):
        html = '<img src="https://cdn.example.com/hero.jpg">'
        p = self.run_html(html, hero_kb=1)
        self.assertEqual(p["findings"], [])
        self.assertIn("hero_budget_unknown", self.kinds(p, "advisories"))

    def test_font_budget_exceeded(self):
        _write(os.path.join(self.root, "f.woff2"), b"\0" * (30 * 1024))
        html = ('<style>@font-face{font-family:F;src:url(f.woff2);'
                'font-display:swap}</style>')
        p = self.run_html(html, font_kb=10)
        self.assertEqual(self.kinds(p), ["font_budget_exceeded"])
        self.assertEqual(p["pages"][0]["stats"]["font_files"], 1)

    def test_font_counted_once_across_preload_and_face(self):
        _write(os.path.join(self.root, "f.woff2"), b"\0" * (30 * 1024))
        html = ('<link rel="preload" as="font" href="f.woff2" crossorigin>'
                '<style>@font-face{font-family:F;src:url(f.woff2);'
                'font-display:swap}</style>')
        p = self.run_html(html, font_kb=10)
        self.assertEqual(p["pages"][0]["stats"]["font_bytes"], 30 * 1024)
        self.assertEqual(p["pages"][0]["stats"]["font_files"], 1)

    def test_missing_font_file_not_counted(self):
        html = ('<style>@font-face{font-family:F;src:url(absent.woff2);'
                'font-display:swap}</style>')
        p = self.run_html(html, font_kb=1)
        self.assertEqual(p["findings"], [])
        self.assertEqual(p["pages"][0]["stats"]["font_bytes"], 0)


class TestPathSafety(Base):
    def test_escaping_href_is_not_read(self):
        outside = os.path.join(os.path.dirname(self.root), "escape.jpg")
        with open(outside, "wb") as fh:
            fh.write(b"\0" * (400 * 1024))
        try:
            html = '<img src="../escape.jpg">'
            p = self.run_html(html, hero_kb=1)
            self.assertEqual(p["findings"], [])
            self.assertIn("hero_budget_unknown", self.kinds(p, "advisories"))
        finally:
            os.unlink(outside)

    def test_root_relative_href_resolves(self):
        _write(os.path.join(self.root, "img", "h.jpg"), b"\0" * (20 * 1024))
        html = '<img src="/img/h.jpg">'
        p = self.run_html(html, hero_kb=10)
        self.assertEqual(self.kinds(p), ["hero_budget_exceeded"])


class TestPayloadAndCli(Base):
    def test_clean_page_exit_zero(self):
        _write(os.path.join(self.root, "p.html"), "<p>ok</p>")
        self.assertEqual(m.main(["--root", self.root, "--quiet"]), 0)

    def test_findings_exit_two(self):
        _write(os.path.join(self.root, "p.html"),
               '<link rel="preload" href="x.js">')
        self.assertEqual(m.main(["--root", self.root, "--quiet"]), 2)

    def test_missing_root_exit_one(self):
        self.assertEqual(m.main(["--root", self.root + "-nope", "--quiet"]), 1)

    def test_json_payload_shape(self):
        _write(os.path.join(self.root, "p.html"),
               '<link rel="preload" href="x.js">')
        p = m.audit(self.root)
        self.assertEqual(p["schema"], m.SCHEMA)
        self.assertEqual(p["counts"]["pages"], 1)
        self.assertEqual(p["counts"]["findings"], 1)
        self.assertEqual(p["by_kind"]["preload_as_missing"], 1)

    def test_md_renders_tables(self):
        _write(os.path.join(self.root, "p.html"),
               '<link rel="preload" href="x.js">')
        md = m.render_md(m.audit(self.root))
        self.assertIn("| file | line | kind | detail |", md)
        self.assertIn("preload_as_missing", md)

    def test_md_renders_none_sections_when_clean(self):
        _write(os.path.join(self.root, "p.html"), "<p>ok</p>")
        md = m.render_md(m.audit(self.root))
        self.assertEqual(md.count("_none_"), 2)

    def test_deterministic_ordering(self):
        _write(os.path.join(self.root, "a.html"),
               '<link rel="preload" href="x.js">')
        _write(os.path.join(self.root, "b.html"),
               '<link rel="preload" href="y.js">')
        first = m.audit(self.root)
        second = m.audit(self.root)
        self.assertEqual(first, second)
        self.assertEqual([f["file"] for f in first["findings"]],
                         ["a.html", "b.html"])

    def test_non_html_files_ignored(self):
        _write(os.path.join(self.root, "notes.txt"),
               '<link rel="preload" href="x.js">')
        self.assertEqual(m.audit(self.root)["counts"]["pages"], 0)


if __name__ == "__main__":
    unittest.main()
