#!/usr/bin/env python3
"""Unit tests for tools/check_site_size_budget.py (stdlib unittest, run
under pytest). Synthetic mini-sites in temp dirs only: no network, no
clock, no reads of the real site/ tree."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import check_site_size_budget as m  # noqa: E402


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode) as fh:
        fh.write(data)
    return path


def page(html, refs=(), scripts=()):
    links = "".join(f'<link rel="stylesheet" href="{r}">' for r in refs)
    srcs = "".join(f'<script src="{s}"></script>' for s in scripts)
    return f"<!doctype html><html><head>{links}{srcs}</head><body>{html}</body></html>"


class Base(unittest.TestCase):
    def setUp(self):
        m.reset_budgets()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def kinds(self, payload, bucket="findings"):
        return sorted(i["kind"] for i in payload[bucket])

    def scan(self, **kw):
        return m.scan(m.Path(self.root), **kw)


class TestClassification(Base):
    def test_family_per_suffix(self):
        for name, group in (("a.html", "html"), ("a.htm", "html"),
                            ("a.css", "css"), ("a.js", "js"),
                            ("a.mjs", "js"), ("a.svg", "svg"),
                            ("a.json", "json"), ("a.png", None),
                            ("a.txt", None), ("a.pyc", None)):
            _write(os.path.join(self.root, name), "x")
        payload = self.scan()
        got = {os.path.basename(f["path"]): f["group"]
               for f in payload["largest_files"]}
        for name, group in (("a.html", "html"), ("a.htm", "html"),
                            ("a.css", "css"), ("a.js", "js"),
                            ("a.mjs", "js"), ("a.svg", "svg"),
                            ("a.json", "json")):
            self.assertEqual(got.get(name), group, name)
        for name in ("a.png", "a.txt", "a.pyc"):
            self.assertIsNone(got.get(name), name)

    def test_pycache_excluded_by_default_and_flagged_in(self):
        # only files of a TEXT family matter: a .pyc is never counted,
        # but a data.json inside __pycache__ is the real exclusion case
        _write(os.path.join(self.root, "pkg", "__pycache__", "data.json"),
               b"{}" * 50)
        _write(os.path.join(self.root, "lib.pyc"), b"z" * 5000)
        _write(os.path.join(self.root, "keep.html"), page("hi"))
        self.assertEqual(self.scan()["files_scanned"], 1)
        self.assertEqual(
            self.scan(include_pycache=True)["files_scanned"], 2)

    def test_dot_git_and_node_modules_excluded(self):
        _write(os.path.join(self.root, ".git", "hooks", "x.js"), "z" * 10)
        _write(os.path.join(self.root, "node_modules", "p", "i.js"), "z" * 10)
        _write(os.path.join(self.root, "app.js"), "z" * 10)
        self.assertEqual(self.scan()["groups"]["js"]["files"], 1)

    def test_bytes_raw_and_gzip_proxy(self):
        body = "abcdefgh" * 100  # highly compressible
        _write(os.path.join(self.root, "d.js"), body)
        g = self.scan()["groups"]["js"]
        self.assertEqual(g["raw_bytes"], len(body))
        self.assertEqual(g["gz_bytes"], len(zlib.compress(body.encode(), 9)))
        self.assertLess(g["gz_bytes"], g["raw_bytes"])

    def test_deterministic_across_runs(self):
        _write(os.path.join(self.root, "p.html"), page("x", ["s.css"]))
        _write(os.path.join(self.root, "s.css"), "a{color:red}" * 10)
        a = json.dumps(self.scan(), sort_keys=True)
        b = json.dumps(self.scan(), sort_keys=True)
        self.assertEqual(a, b)

    def test_scan_is_read_only(self):
        _write(os.path.join(self.root, "p.html"), page("x", ["s.css"]))
        _write(os.path.join(self.root, "s.css"), "a{}")
        before = {f: os.stat(os.path.join(self.root, f)).st_mtime_ns
                  for f in os.listdir(self.root)}
        self.scan()
        after = {f: os.stat(os.path.join(self.root, f)).st_mtime_ns
                 for f in os.listdir(self.root)}
        self.assertEqual(before, after)
        self.assertEqual(sorted(after), ["p.html", "s.css"])


class TestFileBands(Base):
    def test_file_over_error_and_warn_bands(self):
        _write(os.path.join(self.root, "big.js"), "a" * (m.FILE_ERROR + 1))
        _write(os.path.join(self.root, "mid.js"), "a" * (m.FILE_WARN + 1))
        _write(os.path.join(self.root, "ok.js"), "a" * m.FILE_WARN)
        payload = self.scan()
        by = {f["path"]: f["kind"] for f in payload["findings"]
              if f["kind"].startswith("F")}
        self.assertEqual(by, {"big.js": "F1_file_over_error",
                              "mid.js": "F2_file_over_warn"})
        self.assertEqual(m.resolve_exit(payload), 2)

    def test_bands_are_strict_inequalities(self):
        _write(os.path.join(self.root, "warn_edge.js"), "a" * m.FILE_WARN)
        _write(os.path.join(self.root, "err_edge.js"),
               "a" * (m.FILE_ERROR + 1))
        by = {f["path"]: f["kind"] for f in self.scan()["findings"]
              if f["kind"].startswith("F")}
        self.assertEqual(by, {"err_edge.js": "F1_file_over_error"})
        # a file exactly on the error line is warn, not error
        _write(os.path.join(self.root, "err_edge.js"), "a" * m.FILE_ERROR)
        by = {f["path"]: f["kind"] for f in self.scan()["findings"]
              if f["kind"].startswith("F")}
        self.assertEqual(by, {"err_edge.js": "F2_file_over_warn"})

    def test_zero_byte_is_advisory_rc_neutral(self):
        _write(os.path.join(self.root, "empty.css"), "")
        payload = self.scan()
        self.assertEqual(self.kinds(payload, "advisories"),
                         ["Z1_zero_byte_text_asset"])
        self.assertEqual(self.kinds(payload, "findings"), [])
        self.assertEqual(m.resolve_exit(payload), 0)


class TestGroupBands(Base):
    def _site_at(self, fraction_of_budget):
        # css raw budget is 2 MiB; spread the total over files small
        # enough that no per-file band fires either
        target = int(m.GROUP_BUDGETS["css"][0] * fraction_of_budget)
        n = 12
        for i in range(n):
            _write(os.path.join(self.root, f"c{i}.css"), "a" * (target // n))

    def test_group_over_warn_between_75_and_100_percent(self):
        self._site_at(0.80)
        payload = self.scan()
        self.assertEqual(self.kinds(payload), ["G2_group_raw_over_warn"])
        self.assertEqual(m.resolve_exit(payload), 1)
        f = payload["findings"][0]
        self.assertEqual(f["budget_bytes"],
                         int(m.GROUP_BUDGETS["css"][0] * 0.75))
        self.assertEqual(f["error_bytes"], m.GROUP_BUDGETS["css"][0])

    def test_group_over_error(self):
        self._site_at(1.05)
        payload = self.scan()
        self.assertIn("G1_group_raw_over_error", self.kinds(payload))
        self.assertEqual(m.resolve_exit(payload), 2)

    def test_group_under_warn_is_clean(self):
        self._site_at(0.50)
        payload = self.scan()
        self.assertEqual(self.kinds(payload), [])
        self.assertEqual(m.resolve_exit(payload), 0)


class TestPageChain(Base):
    def test_chain_counts_local_stylesheet_and_script(self):
        _write(os.path.join(self.root, "p.html"),
               page("hi", ["s.css"], ["a.js"]))
        _write(os.path.join(self.root, "s.css"), "x" * 100)
        _write(os.path.join(self.root, "a.js"), "y" * 200)
        payload = self.scan()
        p = payload["pages"][0]
        self.assertEqual(p["first_load_text_bytes"],
                         len(payload["pages"][0]["chain_files"]) and
                         p["html_bytes"] + 300)
        self.assertEqual(p["chain_files"], ["a.js", "s.css"])

    def test_external_fragment_data_scheme_skipped(self):
        _write(os.path.join(self.root, "p.html"),
               page("hi",
                    ["https://cdn.example/s.css", "//cdn/s.css",
                     "data:text/css,a{}", "#frag", "",
                     "s.css?v=2#x"],
                    ["http://e/a.js"]))
        _write(os.path.join(self.root, "s.css"), "x" * 100)
        p = self.scan()["pages"][0]
        self.assertEqual(p["chain_files"], ["s.css"])
        self.assertEqual(p["refs_skipped"]["scheme"], 3)
        self.assertEqual(p["refs_skipped"]["protocol_relative"], 1)
        self.assertEqual(p["refs_skipped"]["fragment"], 1)
        self.assertEqual(p["refs_skipped"]["empty"], 1)

    def test_rooted_ref_resolves_against_site_root(self):
        _write(os.path.join(self.root, "sub", "p.html"),
               page("hi", ["/assets/s.css"]))
        _write(os.path.join(self.root, "assets", "s.css"), "x" * 100)
        payload = self.scan()
        p = next(pg for pg in payload["pages"] if pg["path"] == "sub/p.html")
        self.assertEqual(p["chain_files"], ["assets/s.css"])

    def test_dotdot_normalised_and_escape_skipped(self):
        _write(os.path.join(self.root, "sub", "deep", "p.html"),
               page("hi", ["../s.css", "../../escape.css",
                           "../../../up.css"]))
        _write(os.path.join(self.root, "sub", "s.css"), "x" * 100)
        _write(os.path.join(self.root, "escape.css"), "y" * 100)
        payload = self.scan()
        p = next(pg for pg in payload["pages"]
                 if pg["path"] == "sub/deep/p.html")
        self.assertEqual(p["chain_files"], ["escape.css", "sub/s.css"])
        self.assertEqual(p["refs_skipped"]["escaped_root"], 1)

    def test_duplicate_ref_counted_once(self):
        _write(os.path.join(self.root, "p.html"),
               page("hi", ["s.css", "s.css"]))
        _write(os.path.join(self.root, "s.css"), "x" * 100)
        p = self.scan()["pages"][0]
        self.assertEqual(p["chain_files"], ["s.css"])
        self.assertEqual(p["css_js_bytes"], 100)

    def test_noscript_and_template_refs_excluded(self):
        html = ('<!doctype html><html><head>'
                '<noscript><link rel="stylesheet" href="ns.css">'
                '<script src="ns.js"></script></noscript>'
                '<template><link rel="stylesheet" href="t.css"></template>'
                '</head><body>hi</body></html>')
        _write(os.path.join(self.root, "p.html"), html)
        _write(os.path.join(self.root, "ns.css"), "x" * 100)
        _write(os.path.join(self.root, "ns.js"), "x" * 100)
        _write(os.path.join(self.root, "t.css"), "x" * 100)
        p = self.scan()["pages"][0]
        self.assertEqual(p["chain_files"], [])
        self.assertEqual(p["css_js_bytes"], 0)

    def test_link_string_inside_script_body_not_followed(self):
        html = ('<!doctype html><html><head>'
                '<script>var s = \'<link rel="stylesheet" href="fake.css">\';'
                '</script></head><body>hi</body></html>')
        _write(os.path.join(self.root, "p.html"), html)
        p = self.scan()["pages"][0]
        self.assertEqual(p["chain_files"], [])

    def test_non_stylesheet_links_and_async_scripts_skipped(self):
        _write(os.path.join(self.root, "p.html"),
               '<!doctype html><link rel="icon" href="i.svg">'
               '<link rel="preload" href="f.woff2" as="font">'
               '<link href="rel.css" rel="alternate">'
               '<a href="page2.html">x</a>')
        _write(os.path.join(self.root, "i.svg"), "s" * 100)
        _write(os.path.join(self.root, "rel.css"), "x" * 100)
        p = self.scan()["pages"][0]
        self.assertEqual(p["chain_files"], [])

    def test_missing_target_counted_not_found(self):
        _write(os.path.join(self.root, "p.html"), page("hi", ["gone.css"]))
        payload = self.scan()
        p = payload["pages"][0]
        self.assertEqual(p["refs_missing"], 1)
        self.assertEqual(p["chain_files"], [])
        # link-existence is the link checker's contract, not this tool's
        self.assertNotIn("P1_page_first_load_over_error",
                         self.kinds(payload))

    def test_page_over_error_and_warn(self):
        big = "b" * 600_000
        _write(os.path.join(self.root, "big.html"), page(big))
        mid = "c" * (m.PAGE_WARN + 1000)
        _write(os.path.join(self.root, "mid.html"), page(mid))
        _write(os.path.join(self.root, "ok.html"), page("small"))
        payload = self.scan()
        by = {f["path"]: f["kind"] for f in payload["findings"]
              if f["kind"].startswith("P")}
        self.assertEqual(by, {"big.html": "P1_page_first_load_over_error",
                              "mid.html": "P2_page_first_load_over_warn"})
        self.assertEqual(m.resolve_exit(payload), 2)

    def test_jsonld_script_body_adds_no_chain(self):
        body = "<!doctype html><script type=application/ld+json>" + \
               '{"a":1}' * 50 + "</script>"
        _write(os.path.join(self.root, "p.html"), body)
        p = self.scan()["pages"][0]
        self.assertEqual(p["chain_files"], [])
        self.assertEqual(p["first_load_text_bytes"], len(body))


class TestExitContract(Base):
    def _mk(self, page_html):
        _write(os.path.join(self.root, "p.html"), page_html)
        return m.resolve_exit(self.scan())

    def test_rc0_clean(self):
        self.assertEqual(self._mk(page("tiny")), 0)

    def test_rc1_warn_only(self):
        _write(os.path.join(self.root, "empty.css"), "")
        mid = "d" * (m.FILE_WARN + 10)
        _write(os.path.join(self.root, "mid.js"), mid)
        _write(os.path.join(self.root, "p.html"), page("tiny"))
        payload = self.scan()
        self.assertEqual(m.resolve_exit(payload), 1)

    def test_rc2_when_any_error(self):
        _write(os.path.join(self.root, "p.html"), page("e" * 600_000))
        self.assertEqual(self._mk(page("x" * 600_000)), 2)

    def test_rc3_bad_site_via_main(self):
        self.assertEqual(m.main(["--site", os.path.join(self.root, "nope")]), 3)

    def test_rc3_warn_above_error(self):
        self.assertEqual(m.main([
            "--site", self.root,
            "--max-file-warn", "100", "--max-file-error", "50"]), 3)

    def test_rc3_bad_group_override(self):
        self.assertEqual(m.main(["--site", self.root,
                                 "--max-group", "nope=5"]), 3)
        self.assertEqual(m.main(["--site", self.root,
                                 "--max-group", "js=abc"]), 3)


class TestOverrides(Base):
    def test_override_flips_finding(self):
        _write(os.path.join(self.root, "p.html"), page("x" * 50_000))
        payload = self.scan()
        self.assertEqual(self.kinds(payload), [])
        # tighten the per-file bands in-process via main()
        rc = m.main(["--site", self.root, "--quiet",
                     "--max-file-warn", "30000", "--max-file-error", "40000"])
        self.assertEqual(rc, 2)
        m.reset_budgets()
        self.assertEqual(m.FILE_ERROR, m.DEFAULT_FILE_ERROR)


    def test_group_override_replaces_raw_only(self):
        m.main(["--site", self.root, "--quiet", "--max-group", "css=1"])
        gz_budget = m.DEFAULT_GROUP_BUDGETS["css"][1]
        self.assertEqual(m.GROUP_BUDGETS["css"], (1, gz_budget))
        m.reset_budgets()
        self.assertEqual(m.GROUP_BUDGETS["css"], m.DEFAULT_GROUP_BUDGETS["css"])

    def test_main_resets_between_invocations(self):
        m.main(["--site", self.root, "--quiet", "--max-file-warn", "1"])
        self.assertEqual(m.FILE_WARN, 1)
        m.main(["--site", self.root, "--quiet"])
        self.assertEqual(m.FILE_WARN, m.DEFAULT_FILE_WARN)


class TestRenderers(Base):
    def _payload(self):
        _write(os.path.join(self.root, "p.html"),
               page("hi", ["s.css"], ["a.js"]))
        _write(os.path.join(self.root, "s.css"), "x" * 50_000)
        _write(os.path.join(self.root, "a.js"), "y" * 50_000)
        _write(os.path.join(self.root, "empty.json"), "")
        return self.scan()

    def test_json_schema_keys(self):
        p = self._payload()
        for key in ("schema", "site", "files_scanned", "pages_scanned",
                    "options", "groups", "total_raw_bytes", "total_gz_bytes",
                    "largest_files", "pages", "findings", "advisories"):
            self.assertIn(key, p)
        self.assertEqual(p["schema"], m.SCHEMA)
        self.assertEqual(sorted(p["groups"]),
                         ["css", "html", "js", "json", "svg"])

    def test_md_contains_tables_and_rationale(self):
        md = m.render_md(self._payload(), top=5)
        self.assertIn("l3-portfolio/site-size-budget/v1", md)
        self.assertIn("| family | files |", md)
        self.assertIn("empty.json", md)          # advisory listed
        self.assertIn("first-load", md.lower())
        self.assertIn("MDN", md)

    def test_json_out_written_and_rc_propagated(self):
        _write(os.path.join(self.root, "big.js"),
               "a" * (m.DEFAULT_FILE_ERROR + 1))
        out = os.path.join(self.tmp.name, "..", "budget.json")
        rc = m.main(["--site", self.root, "--quiet", "--json-out", out])
        self.assertEqual(rc, 2)
        with open(out) as fh:
            data = json.load(fh)
        self.assertEqual(data["schema"], m.SCHEMA)


if __name__ == "__main__":
    unittest.main()
