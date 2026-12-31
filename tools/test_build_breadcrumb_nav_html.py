#!/usr/bin/env python3
"""test_build_breadcrumb_nav_html.py — wave 332 pins."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "build_breadcrumb_nav_html.py"
FIXTURE = HERE / "breadcrumb_nav_example.json"

_spec = importlib.util.spec_from_file_location(
    "breadcrumb_nav_mod", TOOL)
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

FIXTURE_TEXT = FIXTURE.read_text(encoding="utf-8")
FIXTURE_MANIFEST = json.loads(FIXTURE_TEXT)


def compute(text=FIXTURE_TEXT, title="T", source="t.json"):
    return MOD.compute(text, source, title)


def render(manifest=None, title="T", source="t.json"):
    if manifest is None:
        manifest = FIXTURE_MANIFEST
    return MOD.render(MOD.validate(manifest, source, title))


def run(argv):
    return subprocess.run(
        [sys.executable, str(TOOL)] + argv,
        capture_output=True, text=True, check=False)


def one_route(**over):
    m = {"schema": MOD.SCHEMA, "title": "T",
         "routes": [{"label": "L", "chain": [{"name": "A", "url": "/a/"}]}]}
    m.update(over)
    return m


class TestBreadcrumbNavHtml(unittest.TestCase):
    # ---------------------------------------------------------- fixture
    def test_fixture_rc0_clean(self):
        self.assertEqual(compute()["rc"], 0)

    def test_cli_rc0_on_fixture(self):
        r = run([str(FIXTURE)])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_page_basics(self):
        page = render()
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("<title>T</title>", page)
        self.assertIn('name="generator" content="build_breadcrumb_nav_html"',
                      page)
        self.assertIn('name="source" content="t.json"', page)

    def test_cli_default_title_from_manifest(self):
        r = run([str(FIXTURE)])
        self.assertIn("<title>VexPivot portfolio navigation</title>",
                      r.stdout)

    def test_cli_stem_title_when_manifest_lacks_title(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "my_nav.json"
            p.write_text(json.dumps(
                {"schema": MOD.SCHEMA,
                 "routes": [{"label": "L",
                             "chain": [{"name": "A", "url": "/a/"}]}]}),
                encoding="utf-8")
            r = run([str(p)])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("<title>my_nav</title>", r.stdout)

    def test_title_override_and_bad_title(self):
        self.assertIn("<title>Custom</title>",
                      MOD.render(MOD.validate(FIXTURE_MANIFEST, "t.json",
                                              "Custom")))
        self.assertEqual(compute(title="  ")["rc"], 2)
        self.assertIn("bad_title", compute(title=" ")["findings"])

    def test_sub_stats(self):
        page = render()
        self.assertIn("3 route groups", page)
        self.assertIn("BreadcrumbList JSON-LD", page)

    def test_nav_semantics(self):
        page = render()
        self.assertEqual(page.count("<nav "), 3)
        self.assertEqual(page.count("<ol class=\"bc\">"), 3)
        for lbl in ("Case studies", "Evals", "About"):
            self.assertIn(f'aria-label="{lbl}"', page)
        self.assertEqual(page.count("<li>"), 9)  # 3+4+2 crumbs incl. home

    def test_current_last_law(self):
        page = render()
        self.assertEqual(page.count('<span aria-current="page"'), 3)
        self.assertEqual(page.count("<a href="), 6)
        # each nav's final crumb is a span, not a link
        self.assertRegex(page, r'(?s)<span aria-current="page">H3 overview')
        self.assertRegex(page, r'(?s)<span aria-current="page">Wave 330')
        self.assertRegex(page, r'(?s)<span aria-current="page">About')

    def test_separator_css(self):
        page = render()
        self.assertIn(".bc li+li::before{content:'\\203A'", page)

    def test_jsonld_blocks(self):
        page = render()
        self.assertEqual(page.count("<script"), 3)
        self.assertEqual(
            page.count('<script type="application/ld+json">'), 3)
        for i in (1, 2, 3):
            self.assertIn(f'"position": {i}', page)

    def test_jsonld_shape_route1(self):
        page = render()
        doc = json.loads(
            page.split('<script type="application/ld+json">')[1]
               .split("</script>")[0].replace("<\\/", "</"))
        self.assertEqual(doc["@context"], "https://schema.org")
        self.assertEqual(doc["@type"], "BreadcrumbList")
        els = doc["itemListElement"]
        self.assertEqual([e["position"] for e in els], [1, 2, 3])
        self.assertEqual(els[0]["item"], {"@id": "/", "name": "Home"})
        self.assertEqual(els[1]["item"],
                         {"@id": "/cases/", "name": "Cases"})
        self.assertEqual(els[2]["item"]["@id"], "/cases/h3/")

    def test_jsonld_escaping(self):
        m = one_route()
        m["routes"][0]["chain"][0]["name"] = "a</b>"
        page = render(m)
        self.assertNotIn("</b></script>", page)
        self.assertIn("<\\/b>", page)

    def test_jsonld_parse_all_blocks(self):
        page = render()
        blocks = page.split('<script type="application/ld+json">')[1:]
        self.assertEqual(len(blocks), 3)
        for b in blocks:
            doc = json.loads(b.split("</script>")[0].replace("<\\/", "</"))
            self.assertEqual(doc["@type"], "BreadcrumbList")
            self.assertGreaterEqual(len(doc["itemListElement"]), 2)

    # ------------------------------------------------------------ laws
    def test_bad_schema(self):
        st = MOD.validate({"schema": "other/v1", "routes": []}, "t", "T")
        self.assertEqual(st["rc"], 2)
        self.assertIn("bad_schema", st["findings"])
        self.assertEqual(MOD.compute("{not json", "t", "T")["rc"], 2)
        self.assertEqual(MOD.compute("[]", "t", "T")["rc"], 2)

    def test_home_default_and_override(self):
        st = MOD.validate(one_route(), "t", "T")
        self.assertEqual(st["home"], {"name": "Home", "url": "/"})
        m = one_route(home={"name": "Root", "url": "/root/"})
        st = MOD.validate(m, "t", "T")
        self.assertEqual(st["home"]["name"], "Root")
        self.assertIn('<span aria-current="page">A', render(m))
        m2 = one_route(home={"name": "", "url": "/x/"})
        st2 = MOD.validate(m2, "t", "T")
        self.assertIn("bad_home", st2["findings"])
        self.assertEqual(st2["home"], {"name": "Home", "url": "/"})
        m3 = one_route(home={"name": "R", "url": "cases/"})
        self.assertIn("bad_home", MOD.validate(m3, "t", "T")["findings"])

    def test_routes_not_list_and_count(self):
        st = MOD.validate(one_route(routes={}), "t", "T")
        self.assertIn("routes_not_list", st["findings"])
        self.assertEqual(st["rc"], 2)
        many = {"schema": MOD.SCHEMA, "title": "T",
                "routes": [{"label": f"L{i}",
                            "chain": [{"name": "A", "url": "/a/"}]}
                           for i in range(20)]}
        self.assertEqual(MOD.validate(many, "t", "T")["rc"], 0)
        many["routes"].append({"label": "L20",
                               "chain": [{"name": "A", "url": "/a/"}]})
        st = MOD.validate(many, "t", "T")
        self.assertEqual(st["rc"], 2)
        self.assertIn("route_count", st["findings"])

    def test_bad_route_entry(self):
        m = one_route()
        m["routes"] = ["not-a-dict"]
        st = MOD.validate(m, "t", "T")
        self.assertEqual(st["rc"], 1)
        self.assertIn("row[1].bad_route_entry", st["findings"])

    def test_bad_label(self):
        m = one_route()
        m["routes"][0]["label"] = "   "
        st = MOD.validate(m, "t", "T")
        self.assertIn("row[1].bad_label", st["findings"])
        self.assertEqual(st["routes"][0]["label"], "")
        long_label = one_route()
        long_label["routes"][0]["label"] = "x" * 81
        self.assertIn("row[1].bad_label",
                      MOD.validate(long_label, "t", "T")["findings"])

    def test_bad_chain(self):
        m = one_route()
        m["routes"][0]["chain"] = "not-a-list"
        st = MOD.validate(m, "t", "T")
        self.assertIn("row[1].bad_chain", st["findings"])
        m["routes"][0]["chain"] = []
        self.assertIn("row[1].bad_chain", MOD.validate(m, "t", "T")["findings"])

    def test_chain_too_long_truncates(self):
        m = one_route()
        m["routes"][0]["chain"] = [
            {"name": f"C{i}", "url": f"/c{i}/"} for i in range(9)]
        st = MOD.validate(m, "t", "T")
        self.assertIn("row[1].chain_too_long", st["findings"])
        self.assertEqual(len(st["routes"][0]["items"]), 8)

    def test_bad_chain_item_fields(self):
        m = one_route()
        m["routes"][0]["chain"] = [
            {"name": "", "url": "cases/"},   # bad_name + bad_url
            "not-a-dict",                    # bad_chain_item
        ]
        st = MOD.validate(m, "t", "T")
        f = st["findings"]
        self.assertIn("row[1].item[1].bad_name", f)
        self.assertIn("row[1].item[1].bad_url", f)
        self.assertIn("row[1].item[2].bad_chain_item", f)
        self.assertEqual(st["rc"], 1)

    def test_escape(self):
        m = one_route()
        m["routes"][0]["label"] = "<b>L</b>"
        m["routes"][0]["chain"][0]["name"] = "A & B"
        page = render(m)
        self.assertIn("&lt;b&gt;L&lt;/b&gt;", page)
        self.assertIn("A &amp; B", page)
        self.assertIn('aria-label="&lt;b&gt;L&lt;/b&gt;"', page)

    def test_no_cdn_no_exec_js(self):
        page = render()
        for token in ("<link", "@import", "url(http", "src="):
            self.assertNotIn(token, page)
        self.assertEqual(page.count("<script"),
                         page.count('<script type="application/ld+json">'))

    def test_findings_section(self):
        m = one_route()
        m["routes"][0]["chain"] = [{"name": "A", "url": "x/"}]
        page = render(m)
        self.assertIn('<section class="bc-findings">', page)
        self.assertIn("<li>row[1].item[1].bad_url</li>", page)

    def test_no_findings_section_when_clean(self):
        self.assertNotIn('<section class="bc-findings">', render())

    def test_print_css_and_palette(self):
        page = render()
        self.assertIn("@media print", page)
        self.assertIn("print-color-adjust:exact", page)
        for c in (MOD.C_BG, MOD.C_CARD, MOD.C_TEXT, MOD.C_OBSIDIAN,
                  MOD.C_PASS, MOD.C_WARN):
            self.assertIn(c, page)

    def test_determinism(self):
        self.assertEqual(render(), render())

    def test_document_order(self):
        page = render()
        pos = [page.index(m) for m in
               ("Case studies", "Evals", "About")]
        self.assertEqual(pos, sorted(pos))

    # ------------------------------------------------------------- CLI
    def test_out_parity(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "b.html")
            r = run([str(FIXTURE), "--out", p])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, open(p, encoding="utf-8").read())

    def test_format_json(self):
        r = run([str(FIXTURE), "--format", "json"])
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.loads(r.stdout)
        self.assertEqual(env["rc"], 0)
        self.assertEqual(env["counts"], {"routes": 3, "crumbs": 9})
        self.assertEqual(env["home"], {"name": "Home", "url": "/"})
        self.assertEqual(len(env["routes"]), 3)

    def test_format_both_splits(self):
        r = run([str(FIXTURE), "--format", "both"])
        self.assertEqual(r.returncode, 0, r.stderr)
        head, tail = r.stdout.split("</html>\n", 1)
        self.assertTrue(head.startswith("<!DOCTYPE html>"))
        json.loads(tail)

    def test_report_to_stderr(self):
        r = run([str(FIXTURE), "--report"])
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.loads(r.stderr)
        self.assertEqual(env["counts"]["crumbs"], 9)

    def test_file_unreadable_rc2(self):
        r = run(["/nope/missing.json"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("file_unreadable", r.stderr)

    def test_bom_tolerated(self):
        st = MOD.compute("\ufeff" + FIXTURE_TEXT, "t", "T")
        self.assertEqual(st["rc"], 0)


if __name__ == "__main__":
    unittest.main()
