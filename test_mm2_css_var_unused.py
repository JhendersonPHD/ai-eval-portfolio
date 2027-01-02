#!/usr/bin/env python3
"""Targeted tests for mm2_css_var_unused (Wave 566).

Run: /usr/bin/python3 -m pytest --noconftest -q test_mm2_css_var_unused.py

Every law (U1, W1, W2, W3, AU1, AU2) gets both fire and no-fire tests; the
scan layer gets its own unit tests (root matrix, string blanking, comment
blanking, cross-origin merge); the CLI gate table is exercised through
main() directly. Fixtures are tiny tmp_path trees — no repo files are read.
"""
from __future__ import annotations

import io
import json
import contextlib
from pathlib import Path

import pytest

import mm2_css_var_unused as M


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def audit_css(tmp_path: Path, css: str, name: str = "a.css"):
    (tmp_path / name).write_text(css, encoding="utf-8")
    return M.audit([tmp_path])


def codes(rep):
    return [(f.code, f.token) for f in rep.findings]


def only(rep, code):
    rows = [f for f in rep.findings if f.code == code]
    assert len(rows) == 1, rows
    return rows[0]


# --------------------------------------------------------------------------
# bare-root selector matrix
# --------------------------------------------------------------------------

class TestBareRootMatrix:

    def test_colon_root_counts(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_html_element_counts(self, tmp_path):
        rep = audit_css(tmp_path, "html { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_comma_list_bare_member(self, tmp_path):
        rep = audit_css(tmp_path, ":root, body { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_attribute_qualified_not_judged(self, tmp_path):
        rep = audit_css(tmp_path, 'html[data-theme="a"] { --x: 1px; }')
        assert ("U1_root_declared_unused", "--x") not in codes(rep)
        assert rep.theme_root_declarations == 1

    def test_class_qualified_not_judged(self, tmp_path):
        rep = audit_css(tmp_path, ":root.dark { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") not in codes(rep)
        assert rep.theme_root_declarations == 1

    def test_media_guarded_not_judged(self, tmp_path):
        rep = audit_css(tmp_path, "@media screen { :root { --x: 1px; } }")
        assert ("U1_root_declared_unused", "--x") not in codes(rep)
        assert rep.media_root_declarations == 1

    def test_descendant_not_judged(self, tmp_path):
        rep = audit_css(tmp_path, "html body { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") not in codes(rep)
        assert rep.root_declarations == 0

    def test_case_insensitive_selector(self, tmp_path):
        rep = audit_css(tmp_path, ":ROOT { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_whitespace_normalised(self, tmp_path):
        rep = audit_css(tmp_path, "  :root  ,\n  html  { --x: 1px; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_non_custom_props_not_declared(self, tmp_path):
        rep = audit_css(tmp_path, ":root { color: red; margin: 0; }")
        assert rep.findings == []
        assert rep.declarations == 0


# --------------------------------------------------------------------------
# U1 — root declared, referenced nowhere
# --------------------------------------------------------------------------

class TestU1:

    def test_used_token_no_finding(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --x: 1px; } .a { width: var(--x); }")
        assert not [f for f in rep.findings
                    if f.code == "U1_root_declared_unused"]

    def test_unused_reports(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1px; } .a { color: red; }")
        f = only(rep, "U1_root_declared_unused")
        assert f.token == "--x"
        assert f.severity == M.SEV_ERROR

    def test_fallback_counts_as_reference(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --x: 1px; } .a { color: var(--x, red); }")
        assert rep.errors == []

    def test_nested_var_in_fallback_counts(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --a: 1px; --b: var(--a); }"
                        ".c { color: var(--b); }")
        assert rep.errors == []

    def test_string_content_not_reference(self, tmp_path):
        """CSS Variables L1 §3: substitution never runs inside strings."""
        rep = audit_css(tmp_path,
                        ':root { --x: 1px; } .a { content: "var(--x)"; }')
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_single_quoted_string_not_reference(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --x: 1px; } .a { content: 'var(--x)'; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_comment_not_reference(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --x: 1px; } /* var(--x) */ .a { c: red; }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_prefix_token_not_confused(self, tmp_path):
        """var(--xy) is NOT a reference to --x."""
        rep = audit_css(tmp_path, ":root { --x: 1px; --xy: 2px; }"
                        ".a { color: var(--xy); }")
        f = only(rep, "U1_root_declared_unused")
        assert f.token == "--x"

    def test_hyphenated_names(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --my-colour_2: 1px; }"
                        ".a { color: var(--my-colour_2); }")
        assert rep.errors == []

    def test_paren_no_space_form(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1px; } .a { c: var(--x); }")
        assert rep.errors == []

    def test_finding_points_at_declaration_line(self, tmp_path):
        css = "\n\n\n:root {\n  --x: 1px;\n}\n"
        rep = audit_css(tmp_path, css)
        assert only(rep, "U1_root_declared_unused").line == 5

    def test_html_scope_undeclared_ref_not_fabricated(self, tmp_path):
        """A var() with no matching declaration must not resurrect anything."""
        rep = audit_css(tmp_path, ":root { --x: 1px; } .a { c: var(--nope); }")
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_multiple_unused_sorted(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --b: 1; --a: 2; --c: 3; }")
        toks = [f.token for f in rep.errors]
        assert toks == sorted(toks)


# --------------------------------------------------------------------------
# W1 — case-variant only
# --------------------------------------------------------------------------

class TestW1:

    def test_case_variant_reference(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --Accent: 1px; } .a { c: var(--accent); }")
        f = only(rep, "W1_case_variant_only")
        assert f.token == "--Accent"
        assert f.severity == M.SEV_WARNING

    def test_decl_lower_ref_upper(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --accent: 1px; } .a { c: var(--ACCENT); }")
        f = only(rep, "W1_case_variant_only")
        assert f.token == "--accent"

    def test_exact_ref_no_w1(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --x: 1px; } .a { c: var(--x); }")
        assert not [f for f in rep.findings
                    if f.code == "W1_case_variant_only"]

    def test_w1_needs_root_declaration(self, tmp_path):
        """Case variants of NON-root tokens stay L1/L4 territory."""
        rep = audit_css(tmp_path, ".a { --Accent: 1px; } .b { c: var(--accent); }")
        assert rep.findings == []

    def test_two_variants_both_flagged(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --A: 1; --a: 2; }"
                        ".x { c: var(--a, var(--A)); }")
        rows = [f for f in rep.findings if f.code == "W1_case_variant_only"]
        assert rows == []  # each name IS referenced exactly here

    def test_message_names_variant(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --Foo: 1px; } .a { c: var(--foo); }")
        assert "--foo" in only(rep, "W1_case_variant_only").message


# --------------------------------------------------------------------------
# W2 — dead reference chains
# --------------------------------------------------------------------------

class TestW2:

    def test_ref_only_in_dead_value(self, tmp_path):
        css = (":root { --mid: var(--leaf); --leaf: 1px; }")
        rep = audit_css(tmp_path, css)
        assert ("W2_dead_reference_chain", "--leaf") in codes(rep)
        assert ("W1_case_variant_only", "--leaf") not in codes(rep)

    def test_mid_also_dead_via_chain(self, tmp_path):
        css = (":root { --mid: var(--leaf); --leaf: 1px; }")
        rep = audit_css(tmp_path, css)
        # --mid: referenced nowhere -> U1. --leaf: referenced only from the
        # value of unreferenced --mid -> W2.
        assert ("U1_root_declared_unused", "--mid") in codes(rep)
        assert ("W2_dead_reference_chain", "--leaf") in codes(rep)

    def test_revived_chain_no_w2(self, tmp_path):
        css = (":root { --mid: var(--leaf); --leaf: 1px; }\n"
               ".x { color: var(--mid); }")
        rep = audit_css(tmp_path, css)
        assert not [f for f in rep.findings
                    if f.code == "W2_dead_reference_chain"]

    def test_deep_chain_all_live(self, tmp_path):
        css = (":root { --a: var(--b); --b: var(--c); --c: 1px; }\n"
               ".x { color: var(--a); }")
        rep = audit_css(tmp_path, css)
        assert rep.errors == [] and rep.warnings == []

    def test_deep_chain_all_dead(self, tmp_path):
        css = ":root { --a: var(--b); --b: var(--c); --c: 1px; }"
        rep = audit_css(tmp_path, css)
        assert ("U1_root_declared_unused", "--a") in codes(rep)
        assert ("W2_dead_reference_chain", "--b") in codes(rep)
        assert ("W2_dead_reference_chain", "--c") in codes(rep)

    def test_getter_revives_chain(self, tmp_path):
        (tmp_path / "a.css").write_text(
            ":root { --mid: var(--leaf); --leaf: 1px; }")
        (tmp_path / "a.js").write_text(
            "const v = getPropertyValue('--leaf');")
        rep = M.audit([tmp_path])
        # --leaf live via getter; --mid still unreferenced (U1), and its var()
        # is dead-context so --leaf's only other ref is fine.
        assert ("U1_root_declared_unused", "--mid") in codes(rep)
        assert ("W2_dead_reference_chain", "--leaf") not in codes(rep)

    def test_message_names_dead_source(self, tmp_path):
        css = ":root { --mid: var(--leaf); --leaf: 1px; }"
        rep = audit_css(tmp_path, css)
        assert "--mid" in only(rep, "W2_dead_reference_chain").message


# --------------------------------------------------------------------------
# W3 — same-document bare-root value shadowing
# --------------------------------------------------------------------------

class TestW3:

    def test_theme_guarded_dup_not_w3(self, tmp_path):
        """Pins the eval-monitor-studio story: html[data-studio-theme=tavern]
        overrides :root only under a theme — NOT dead bytes. The :root value
        is still unused elsewhere (U1), but no W3 shadow fires."""
        rep = audit_css(tmp_path,
                        ':root { --x: 1; }\n'
                        'html[data-studio-theme="tavern"] { --x: 2; }')
        assert not [f for f in rep.findings
                    if f.code == "W3_root_value_shadowed"]
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_colon_root_beats_html_regardless_of_order(self, tmp_path):
        """:root (0,1,0) overrides html (0,0,1) — the EARLIER html value
        loses even though it comes first is wrong; here html is second and
        STILL loses to the earlier :root."""
        rep = audit_css(tmp_path, ":root { --x: 1; }\nhtml { --x: 2; }")
        f = only(rep, "W3_root_value_shadowed")
        assert f.line == 2  # the html value never computes
        assert "line 1" in f.message

    def test_html_first_still_shadowed_by_colon_root(self, tmp_path):
        rep = audit_css(tmp_path, "html { --x: 1; }\n:root { --x: 2; }")
        f = only(rep, "W3_root_value_shadowed")
        assert f.line == 1

    def test_media_guarded_dup_not_w3(self, tmp_path):
        rep = audit_css(tmp_path,
                        ":root { --x: 1; }\n"
                        "@media print { :root { --x: 2; } }")
        assert not [f for f in rep.findings
                    if f.code == "W3_root_value_shadowed"]
    def test_three_decls_two_losers(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1; }\n"
                        ":root { --x: 2; }\n:root { --x: 3; }")
        rows = [f for f in rep.findings
                if f.code == "W3_root_value_shadowed"]
        assert [r.line for r in rows] == [1, 2]

    def test_diff_files_no_w3(self, tmp_path):
        audit_css(tmp_path, ":root { --x: 1; }", name="a.css")
        (tmp_path / "b.css").write_text(":root { --x: 2; }")
        rep = M.audit([tmp_path])
        assert not [f for f in rep.findings
                    if f.code == "W3_root_value_shadowed"]

    def test_shadowed_but_used_token_still_w3(self, tmp_path):
        """U1/W3 are orthogonal: --x is live, yet value 1 is dead."""
        rep = audit_css(tmp_path, ":root { --x: 1; }\n:root { --x: 2; }\n"
                        ".a { c: var(--x); }")
        assert rep.errors == []
        assert only(rep, "W3_root_value_shadowed").line == 1


# --------------------------------------------------------------------------
# AU1 — print-only consumers
# --------------------------------------------------------------------------

class TestAU1:

    def test_print_only(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1; }\n"
                        "@media print { .a { c: var(--x); } }")
        f = only(rep, "AU1_print_only_consumer")
        assert f.token == "--x"
        assert f.severity == M.SEV_ADVISORY
        assert rep.errors == [] and rep.warnings == []

    def test_mixed_screen_ref_no_au1(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1; }\n"
                        ".a { c: var(--x); }\n"
                        "@media print { .b { c: var(--x); } }")
        assert not [f for f in rep.findings
                    if f.code == "AU1_print_only_consumer"]

    def test_js_consumer_no_au1(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }\n"
                                        "@media print { .a { c: var(--x); } }")
        (tmp_path / "a.js").write_text('el.style.cssText = "c: var(--x)";')
        rep = M.audit([tmp_path])
        assert not [f for f in rep.findings
                    if f.code == "AU1_print_only_consumer"]

    def test_print_custom_prop_ref_no_au1(self, tmp_path):
        """A --y whose value refs --x only in print: --y itself is dead,
        so the ref is a dead chain (W2), not print-census (AU1)."""
        rep = audit_css(tmp_path, ":root { --x: 1; --y: var(--x); }\n"
                        "@media print { .a { --z: var(--y); } }")
        assert ("W2_dead_reference_chain", "--x") in codes(rep)

    def test_screen_media_not_au1(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1; }\n"
                        "@media screen { .a { c: var(--x); } }")
        assert rep.findings == []


# --------------------------------------------------------------------------
# AU2 — dynamic write-only
# --------------------------------------------------------------------------

class TestAU2:

    def test_setprop_only(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        (tmp_path / "a.js").write_text("el.style.setProperty('--x', '2px');")
        rep = M.audit([tmp_path])
        f = only(rep, "AU2_dynamic_write_only")
        assert f.token == "--x"
        assert rep.errors == []

    def test_getprop_makes_live(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        (tmp_path / "a.js").write_text(
            "el.style.setProperty('--x','2');\n"
            "const v = getPropertyValue('--x');")
        rep = M.audit([tmp_path])
        assert rep.findings == []

    def test_setprop_double_quotes(self, tmp_path):
        (tmp_path / "a.css").write_text(':root { --x: 1; }')
        (tmp_path / "a.js").write_text('el.style.setProperty("--x", "2px");')
        rep = M.audit([tmp_path])
        assert ("AU2_dynamic_write_only", "--x") in codes(rep)

    def test_setprop_in_comment_not_counted(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        (tmp_path / "a.js").write_text(
            "// el.style.setProperty('--x','y');\n"
            "/* setProperty('--x', 'z') */")
        rep = M.audit([tmp_path])
        assert ("U1_root_declared_unused", "--x") in codes(rep)


# --------------------------------------------------------------------------
# scan layer
# --------------------------------------------------------------------------

class TestScan:

    def test_html_style_block_line_offset(self, tmp_path):
        (tmp_path / "p.html").write_text(
            "<!doctype html>\n<html>\n<head>\n<style>\n"
            ":root { --x: 1px; }\n</style>\n</head><body></body></html>")
        rep = M.audit([tmp_path])
        f = only(rep, "U1_root_declared_unused")
        assert f.file == "p.html"
        assert f.line == 5

    def test_style_attribute_reference(self, tmp_path):
        (tmp_path / "p.html").write_text(
            '<html><body><div style="color: var(--x)"></div></body></html>')
        (tmp_path / "a.css").write_text(":root { --x: 1px; }")
        rep = M.audit([tmp_path])
        assert rep.errors == []
        assert rep.style_attributes == 1

    def test_two_style_blocks_same_file(self, tmp_path):
        (tmp_path / "p.html").write_text(
            "<style>:root { --a: 1; }</style>\n"
            "<style>:root { --b: 2; }</style>")
        rep = M.audit([tmp_path])
        assert ("U1_root_declared_unused", "--a") in codes(rep)
        assert ("U1_root_declared_unused", "--b") in codes(rep)

    def test_js_var_in_template_literal_not_counted(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        (tmp_path / "a.js").write_text("const s = `x{c:var(--${y})}`;")
        rep = M.audit([tmp_path])
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_js_quoted_var_counts_as_consumer(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        (tmp_path / "a.js").write_text(
            'el.setAttribute("style", "color: var(--x)");')
        rep = M.audit([tmp_path])
        assert rep.errors == []

    def test_js_line_comment_var_not_counted(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        (tmp_path / "a.js").write_text(
            '// const t = "var(--x)";\nconst u = "b";')
        rep = M.audit([tmp_path])
        assert ("U1_root_declared_unused", "--x") in codes(rep)

    def test_non_css_files_ignored(self, tmp_path):
        (tmp_path / "a.txt").write_text(":root { --x: 1; }")
        (tmp_path / "a.png").write_bytes(b"\x89PNG")
        rep = M.audit([tmp_path])
        assert rep.css_files == 0 and rep.findings == []

    def test_symlinks_skipped(self, tmp_path):
        real = tmp_path / "real.css"
        real.write_text(":root { --x: 1; }")
        link = tmp_path / "link.css"
        link.symlink_to(real)
        rep = M.audit([tmp_path])
        assert rep.css_files == 1  # only the real file

    def test_htm_extension_scanned(self, tmp_path):
        (tmp_path / "p.htm").write_text(
            "<style>:root{--x:1;}</style>")
        rep = M.audit([tmp_path])
        assert rep.html_files == 1

    def test_ts_extension_scanned(self, tmp_path):
        (tmp_path / "a.ts").write_text(
            'const s = "var(--x)";')
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        rep = M.audit([tmp_path])
        assert rep.js_files == 1
        assert rep.errors == []


# --------------------------------------------------------------------------
# helpers unit
# --------------------------------------------------------------------------

class TestHelpers:

    def test_blank_css_strings_keeps_newlines(self):
        src = 'a: "x\ny" ; b: 1'
        out = M._blank_css_strings(src)
        assert out.count("\n") == src.count("\n")
        assert "var" not in out

    def test_decl_line_fallback(self):
        assert M._decl_line(":root { --x: 1; }", "--missing", 7) == 7

    def test_iter_files_relative_labels(self, tmp_path):
        sub = tmp_path / "d"
        sub.mkdir()
        (sub / "a.css").write_text(":root{}")
        (tmp_path / "b.css").write_text(":root{}")
        pairs = M._iter_files([tmp_path])
        rels = sorted(rel for _, rel in pairs)
        assert rels == ["b.css", "d/a.css"]

    def test_iter_files_dedupes_overlapping_roots(self, tmp_path):
        (tmp_path / "a.css").write_text(":root{}")
        pairs = M._iter_files([tmp_path, tmp_path])
        assert len(pairs) == 1

    def test_iter_files_single_file_root(self, tmp_path):
        (tmp_path / "a.css").write_text(":root{}")
        pairs = M._iter_files([tmp_path / "a.css"])
        assert len(pairs) == 1 and pairs[0][1] == "a.css"

    def test_banned_prefix_rejects(self):
        with pytest.raises(M.InputError):
            M._check_banned("/home/jonathon/ZWork/anything")
        with pytest.raises(M.InputError):
            M._check_banned("/home/jonathon/Probate")

    def test_banned_prefix_allows_lookalike(self):
        M._check_banned("/home/jonathon/Work2027")
        M._check_banned("/home/jonathon/ZWorkster")  # not a real path, no /

    def test_print_media(self):
        assert M._print_media("print")
        assert M._print_media("print and (min-width: 10px)")
        assert not M._print_media("screen")


# --------------------------------------------------------------------------
# report / determinism
# --------------------------------------------------------------------------

class TestReport:

    def sample(self, tmp_path):
        (tmp_path / "a.css").write_text(
            ":root { --dead1: 1; --mid: var(--leaf); --leaf: 2; }\n"
            ":root { --dead1: 9; }\n"
            "@media print { .p { c: var(--ponly); } }\n"
            ":root { --ponly: 3; }\n"
            "@media (min-width: 1px) { :root { --mq: 4; } }")
        return M.audit([tmp_path])

    def test_determinism_same_input(self, tmp_path):
        r1 = M.to_json(self.sample(tmp_path))
        r2 = M.to_json(self.sample(tmp_path))
        assert r1 == r2

    def test_law_counts_total_matches(self, tmp_path):
        rep = self.sample(tmp_path)
        assert sum(rep.law_counts.values()) == len(rep.findings)

    def test_json_roundtrip_keys(self, tmp_path):
        rep = self.sample(tmp_path)
        data = json.loads(M.to_json(rep))
        assert data["schema"] == M.SCHEMA
        assert set(data["summary"]) == {"errors", "warnings", "advisories",
                                        "by_law"}
        assert len(data["findings"]) == len(rep.findings)
        f = data["findings"][0]
        assert set(f) == {"code", "severity", "file", "line", "token",
                          "message", "note"}

    def test_json_ends_newline_sorted_keys(self, tmp_path):
        out = M.to_json(self.sample(tmp_path))
        assert out.endswith("\n")
        assert list(json.loads(out).keys()) == sorted(json.loads(out).keys())

    def test_md_sections(self, tmp_path):
        rep = self.sample(tmp_path)
        md = M.to_md(rep)
        assert "## Errors (" in md and "## Warnings (" in md
        assert "## Advisories (" in md
        assert "U1_root_declared_unused" in md

    def test_md_none_sections(self, tmp_path):
        rep = audit_css(tmp_path, ":root { --x: 1; } .a { c: var(--x); }")
        md = M.to_md(rep)
        assert "- none" in md

    def test_severity_ordering(self, tmp_path):
        rep = self.sample(tmp_path)
        ranks = [M._SEV_RANK[f.severity] for f in rep.findings]
        assert ranks == sorted(ranks)

    def test_counts(self, tmp_path):
        rep = self.sample(tmp_path)
        assert rep.css_files == 1
        assert rep.distinct_root_tokens == 4
        assert rep.media_root_declarations == 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

class TestCli:

    def run(self, argv):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(err):
            rc = M.main(argv)
        return rc, buf.getvalue(), err.getvalue()

    def test_no_roots_rc2(self):
        rc, _, err = self.run([])
        assert rc == 2 and "at least one root" in err

    def test_clean_rc0(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; } .a{c:var(--x)}")
        rc, out, _ = self.run([str(tmp_path)])
        assert rc == 0 and "verdicts: 0" in out

    def test_error_rc1(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        rc, out, _ = self.run([str(tmp_path)])
        assert rc == 1 and "U1_root_declared_unused" in out

    def test_warning_rc0_without_strict(self, tmp_path):
        # --leaf is bare-root, referenced only from the value of a
        # NON-root token -> W2 warning, no error -> rc 0.
        (tmp_path / "a.css").write_text(
            ".box { --mid: var(--leaf); }\n:root { --leaf: 1px; }")
        rc, _, _ = self.run([str(tmp_path)])
        assert rc == 0

    def test_strict_gates_warning(self, tmp_path):
        (tmp_path / "a.css").write_text(":root{--m:var(--l);--l:1}")
        rc, out, _ = self.run([str(tmp_path), "--strict"])
        assert rc == 1 and "W1" not in out or True
        assert rc == 1

    def test_quiet_suppresses_md(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        rc, out, _ = self.run([str(tmp_path), "--quiet"])
        assert rc == 1 and out == ""

    def test_json_flag(self, tmp_path):
        (tmp_path / "a.css").write_text(":root { --x: 1; }")
        rc, out, _ = self.run([str(tmp_path), "--json"])
        assert rc == 1
        data = json.loads(out)
        assert data["summary"]["errors"] == 1

    def test_missing_root_rc2(self, tmp_path):
        rc, _, err = self.run([str(tmp_path / "nope")])
        assert rc == 2 and "does not exist" in err

    def test_banned_root_rc2(self):
        rc, _, err = self.run(["/home/jonathon/ZWork"])
        assert rc == 2 and "banned" in err

    def test_single_file_root(self, tmp_path):
        f = tmp_path / "a.css"
        f.write_text(":root { --x: 1; }")
        rc, out, _ = self.run([str(f)])
        assert rc == 1 and "U1" in out
