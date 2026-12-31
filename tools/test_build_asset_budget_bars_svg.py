#!/usr/bin/env python3
"""test_build_asset_budget_bars_svg.py — wave 331 pins."""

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
TOOL = HERE / "build_asset_budget_bars_svg.py"
FIXTURE = HERE / "asset_budget_example.csv"

_spec = importlib.util.spec_from_file_location(
    "asset_budget_bars_mod", TOOL)
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

FIXTURE_TEXT = FIXTURE.read_text(encoding="utf-8")


def compute(text, budget=200000.0, title="T", source="t.csv"):
    return MOD.compute(text, source, budget, title)


def run(argv):
    return subprocess.run(
        [sys.executable, str(TOOL)] + argv,
        capture_output=True, text=True, check=False)


class TestAssetBudgetBarsSvg(unittest.TestCase):
    # ---------------------------------------------------------- fixture
    def test_fixture_rc0_clean(self):
        self.assertEqual(compute(FIXTURE_TEXT)["rc"], 0)

    def test_cli_rc0_on_fixture(self):
        r = run([str(FIXTURE)])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_page_basics(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("<title>T</title>", page)
        self.assertIn('name="generator" content="build_asset_budget_bars_svg"', page)
        self.assertIn('name="source" content="t.csv"', page)

    def test_default_title_is_csv_stem(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "my_budget.csv"
            p.write_text(FIXTURE_TEXT, encoding="utf-8")
            r = run([str(p)])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("<title>my_budget</title>", r.stdout)

    def test_title_override_and_bad_title(self):
        self.assertIn("<title>Custom</title>",
                      MOD.render(compute(FIXTURE_TEXT, title="Custom")))
        self.assertEqual(compute(FIXTURE_TEXT, title="   ")["rc"], 2)
        self.assertIn("bad_title", compute(FIXTURE_TEXT, title=" ")["findings"])

    def test_sub_stats(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertIn("8 asset rows", page)
        self.assertIn("2 over budget", page)
        self.assertIn("1164180 B total", page)

    def test_bar_geometry_counts(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertEqual(page.count("<g><title>"), 8)
        self.assertEqual(page.count("<rect"), 8)
        self.assertEqual(page.count('class="ab-tick"'), 8)

    def test_pass_warn_split(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertEqual(page.count('class="ab-pass"'), 6)
        self.assertEqual(page.count('class="ab-warn"'), 2)
        self.assertEqual(page.count('class="ab-within"'), 6)
        self.assertEqual(page.count('class="ab-over"'), 2)

    def test_boundary_equal_is_within(self):
        # home,image 250000 == budget 250000 -> WITHIN (strict > law)
        page = MOD.render(compute(FIXTURE_TEXT))
        st = compute(FIXTURE_TEXT)
        home_img = [r for r in st["rows"]
                    if r["page"] == "home" and r["asset_type"] == "image"][0]
        self.assertEqual(home_img["verdict"], "WITHIN")
        self.assertFalse(home_img["over"])
        self.assertIn('class="ab-pass"', page)

    def test_order_is_document_order(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        pos = [page.index(m) for m in
               ("home · html", "home · css", "home · js", "home · image",
                "pricing · html", "pricing · image", "pricing · font",
                "blog · js")]
        self.assertEqual(pos, sorted(pos))

    def test_scale_denom_and_tick_positions(self):
        st = compute(FIXTURE_TEXT)
        denom = MOD._denom(st)
        self.assertEqual(denom, 312400.0)  # max(bytes, budgets)
        page = MOD.render(st)
        # home,image budget tick: 250000/312400*480 = 384.1 -> x 614.1
        self.assertIn('x1="614.1"', page)
        # home,html bar width: 48210/312400*480 = 74.074 -> 74.1
        self.assertIn('width="74.1"', page)

    def test_a11y_svg_root(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertIn('role="img"', page)
        self.assertIn('aria-labelledby="ab-t ab-d"', page)
        self.assertIn('<title id="ab-t">', page)
        self.assertIn('<desc id="ab-d">', page)

    def test_per_row_tooltips(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertIn("home · html: 48210 B vs budget 200000 B (WITHIN)",
                      page)
        self.assertIn("blog · js: 260400 B vs budget 200000 B (OVER)",
                      page)

    # ------------------------------------------------------------ laws
    def test_no_cdn_no_js(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        for token in ("<script", "<link", "@import", "url(http"):
            self.assertNotIn(token, page)

    def test_escape(self):
        text = ("page,asset_type,bytes\n"
                "<b>pg</b>,html,10\n")
        page = MOD.render(compute(text))
        self.assertIn("&lt;b&gt;pg&lt;/b&gt;", page)
        self.assertNotIn("<b>pg</b>", page)

    def test_bad_asset_type_finding_and_lowercase_label(self):
        text = "page,asset_type,bytes\nhome,JS!,10\n"
        st = compute(text)
        self.assertEqual(st["rc"], 1)
        self.assertIn("row[1].bad_asset_type", st["findings"])
        self.assertIn("home · js!", MOD.render(st))

    def test_over_rows_marked(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertRegex(page,
                         r"(?s)pricing · image.*?ab-warn.*?OVER")

    def test_bad_bytes_finding_and_zero_width(self):
        text = "page,asset_type,bytes\nhome,html,abc\n"
        st = compute(text)
        self.assertIn("row[1].bad_bytes", st["findings"])
        self.assertEqual(st["rows"][0]["bytes"], 0.0)
        self.assertIn('width="0.0"', MOD.render(st))

    def test_bad_budget_falls_back_to_override(self):
        text = "page,asset_type,bytes,budget_bytes\nhome,html,10,abc\n"
        st = compute(text)
        self.assertIn("row[1].bad_budget", st["findings"])
        self.assertEqual(st["rows"][0]["budget"], 200000.0)

    def test_empty_budget_cell_is_bad_budget(self):
        text = "page,asset_type,bytes,budget_bytes\nhome,html,10,\n"
        st = compute(text)
        self.assertIn("row[1].bad_budget", st["findings"])

    def test_duplicate_row_finding(self):
        text = ("page,asset_type,bytes\n"
                "home,html,10\nhome,html,12\n")
        st = compute(text)
        self.assertEqual(st["rc"], 1)
        self.assertIn("row[2].duplicate_row", st["findings"])
        self.assertEqual(st["counts"]["rows"], 2)

    def test_bad_page_finding(self):
        text = "page,asset_type,bytes\n,html,10\n"
        st = compute(text)
        self.assertIn("row[1].bad_page", st["findings"])

    def test_bad_budget_override_rc2(self):
        st = compute(FIXTURE_TEXT, budget=0.0)
        self.assertEqual(st["rc"], 2)
        self.assertIn("bad_budget", st["findings"])
        self.assertEqual(compute(FIXTURE_TEXT, budget=-5.0)["rc"], 2)

    def test_header_variants(self):
        # reordered + uppercase header is fine
        text = ("BYTES,Page,Asset_Type,Budget_Bytes\n"
                "10,home,html,200000\n")
        self.assertEqual(compute(text)["rc"], 0)
        # missing required column
        bad = "page,asset_type\nhome,html\n"
        self.assertEqual(compute(bad)["rc"], 2)
        self.assertIn("bad_header:missing:bytes",
                      compute(bad)["findings"])
        # duplicate header cell
        dup = "page,asset_type,bytes,bytes\nhome,html,1,1\n"
        self.assertIn("bad_header:duplicate", compute(dup)["findings"])
        # empty file
        self.assertEqual(compute("")["rc"], 2)
        self.assertIn("bad_header:empty", compute("")["findings"])

    def test_bom_tolerated(self):
        st = compute("\ufeff" + FIXTURE_TEXT)
        self.assertEqual(st["rc"], 0)
        self.assertEqual(st["counts"]["rows"], 8)

    def test_blank_lines_skipped(self):
        text = ("page,asset_type,bytes\n"
                "home,html,10\n"
                "\n"
                "blog,css,20\n")
        st = compute(text)
        self.assertEqual(st["rc"], 0)
        self.assertEqual(st["counts"]["rows"], 2)

    def test_row_count_boundaries(self):
        rows = "".join(f"p{i},html,{i}\n" for i in range(60))
        st = compute("page,asset_type,bytes\n" + rows)
        self.assertEqual(st["rc"], 0)
        self.assertEqual(st["counts"]["rows"], 60)
        rows += "p60,html,60\n"
        st = compute("page,asset_type,bytes\n" + rows)
        self.assertEqual(st["rc"], 2)
        self.assertIn("row_count", st["findings"])

    def test_header_only_empty_chart_rc0(self):
        st = compute("page,asset_type,bytes\n")
        self.assertEqual(st["rc"], 0)
        self.assertEqual(st["counts"]["rows"], 0)
        self.assertIn("no data rows", MOD.render(st))

    def test_budget_override_no_column(self):
        text = "page,asset_type,bytes\nhome,html,60000\n"
        st = compute(text, budget=50000.0)
        self.assertEqual(st["rows"][0]["verdict"], "OVER")
        self.assertEqual(st["counts"]["over"], 1)
        st = compute(text, budget=60000.0)
        self.assertEqual(st["rows"][0]["verdict"], "WITHIN")

    def test_findings_section_rendered(self):
        page = MOD.render(compute(
            "page,asset_type,bytes\nhome,html,abc\n"))
        self.assertIn('<section class="ab-findings">', page)
        self.assertIn("<li>row[1].bad_bytes</li>", page)

    def test_print_css(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertIn("@media print", page)
        self.assertIn("print-color-adjust:exact", page)

    def test_palette_pinned(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        for c in (MOD.C_BG, MOD.C_CARD, MOD.C_TEXT, MOD.C_OBSIDIAN,
                  MOD.C_PASS, MOD.C_WARN):
            self.assertIn(c, page)

    def test_no_findings_section_when_clean(self):
        page = MOD.render(compute(FIXTURE_TEXT))
        self.assertNotIn('<section class="ab-findings">', page)

    def test_determinism(self):
        a = MOD.render(compute(FIXTURE_TEXT))
        b = MOD.render(compute(FIXTURE_TEXT))
        self.assertEqual(a, b)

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
        self.assertEqual(env["schema"], "l3-portfolio/asset-budget-bars/v1")
        self.assertEqual(env["rc"], 0)
        self.assertEqual(env["counts"],
                         {"rows": 8, "over": 2, "total_bytes": 1164180})
        self.assertEqual(len(env["rows"]), 8)
        self.assertEqual(env["rows"][0]["verdict"], "WITHIN")
        self.assertEqual(env["rows"][5]["verdict"], "OVER")  # pricing,image

    def test_format_both_splits(self):
        r = run([str(FIXTURE), "--format", "both"])
        self.assertEqual(r.returncode, 0, r.stderr)
        head, tail = r.stdout.split("</html>\n", 1)
        self.assertTrue(head.startswith("<!DOCTYPE html>"))
        self.assertTrue(tail.lstrip().startswith("{"))
        json.loads(tail)

    def test_report_to_stderr(self):
        r = run([str(FIXTURE), "--report"])
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.loads(r.stderr)
        self.assertEqual(env["counts"]["rows"], 8)

    def test_file_unreadable_rc2(self):
        r = run(["/nope/missing.csv"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("file_unreadable", r.stderr)

    def test_bad_budget_cli_rc2(self):
        r = run([str(FIXTURE), "--budget", "0"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("bad_budget", r.stdout)


if __name__ == "__main__":
    unittest.main()
