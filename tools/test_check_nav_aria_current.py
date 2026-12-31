#!/usr/bin/env python3
"""W373 (mm4) — targeted unit tests for check_nav_aria_current.py.

Every FAIL law (N1-N4) and advisory (A1-A3) is exercised with an exact
assertion, plus the exemption/scope boundaries (hidden subtrees, ignored
elements, non-link markers) and the CLI/rc contract.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_nav_aria_current as mod  # noqa: E402

TOOL = HERE / "check_nav_aria_current.py"


def laws(html: str, **kw) -> list[str]:
    return [f["law"] for f in mod.audit_text(html, **kw)]


def one(html: str, law: str, **kw) -> dict:
    hits = [f for f in mod.audit_text(html, **kw) if f["law"] == law]
    assert len(hits) == 1, f"{law} expected once, got {hits}"
    return hits[0]


NAV_ONE = ('<nav aria-label="Site"><ul>'
           '<li><a href="index.html">Home</a></li>'
           '<li><a href="about.html" aria-current="page">About</a></li>'
           '</ul></nav>')


# ---------------------------------------------------------------- clean docs

def test_clean_single_current():
    assert laws(NAV_ONE) == []  # no file_path -> A1 suppressed


def test_clean_fragment_current_is_the_canonical_convention():
    html = ('<nav><a href="#top">Top</a>'
            '<a href="#method" aria-current="page">Method</a></nav>')
    assert laws(html) == []


def test_clean_self_path_current():
    p = Path("/fixture/about.html")
    html = '<nav><a href="contact.html">C</a><a href="about.html" aria-current="page">A</a></nav>'
    assert laws(html, file_path=p) == []


def test_clean_case_and_slash_insensitive_self():
    p = Path("/x/Index.html")
    html = '<nav><a href="./INDEX.HTML" aria-current="page">Home</a></nav>'
    assert laws(html, file_path=p) == []


def test_clean_href_with_query_and_fragment_stripped():
    p = Path("/x/report.html")
    html = '<nav><a href="report.html?v=2#s" aria-current="page">R</a></nav>'
    assert laws(html, file_path=p) == []


def test_clean_aria_current_false_is_not_a_declaration():
    html = ('<nav><a href="a.html" aria-current="false">A</a>'
            '<a href="b.html" aria-current="page">B</a></nav>')
    assert laws(html) == []


def test_nav_outside_scope_not_audited():
    html = ('<div><a href="x.html" aria-current="page">X</a>'
            '<a href="y.html" aria-current="page">Y</a></div>')
    assert laws(html) == []


# ---------------------------------------------------------------- N1 duplicate

def test_n1_two_page_values():
    html = ('<nav><a href="a" aria-current="page">A</a>'
            '<a href="b" aria-current="page">B</a></nav>')
    assert laws(html) == ["N1"]


def test_n1_mixed_truthy_values_still_duplicate():
    html = ('<nav><a href="a" aria-current="page">A</a>'
            '<a href="b" aria-current="step">B</a></nav>')
    f = one(html, "N1")
    assert "2 elements" in f["detail"] and "lines" in f["detail"]


def test_n1_counts_non_link_marker():
    # span last-crumb (APG variant) + link current => two declarations
    html = ('<nav aria-label="Breadcrumb"><ol>'
            '<li><a href="/">Home</a></li>'
            '<li aria-current="step"><span>Now</span></li>'
            '<li><a href="/deep" aria-current="page">Deep</a></li>'
            '</ol></nav>')
    assert "N1" in laws(html)


def test_n1_separate_navs_are_independent():
    html = ('<nav aria-label="Primary"><a href="a" aria-current="page">A</a></nav>'
            '<nav aria-label="Footer"><a href="b" aria-current="page">B</a></nav>')
    assert laws(html) == []


def test_n1_hidden_duplicate_exempt():
    html = ('<nav><a href="a" aria-current="page">A</a>'
            '<a href="b" aria-current="page" aria-hidden="true">B</a></nav>')
    assert laws(html) == []


def test_n1_duplicate_inside_hidden_list_exempt():
    html = ('<nav><ul aria-hidden="true">'
            '<li><a href="a" aria-current="page">A</a>'
            '<a href="b" aria-current="page">B</a></li></ul></nav>')
    assert laws(html) == []


# ---------------------------------------------------------------- N2 true

def test_n2_true_is_fail():
    html = '<nav><a href="a.html" aria-current="true">A</a></nav>'
    f = one(html, "N2")
    assert 'use "page"' in f["detail"]


def test_n2_plus_duplicate_both_fire():
    html = ('<nav><a href="a" aria-current="true">A</a>'
            '<a href="b" aria-current="page">B</a></nav>')
    assert sorted(laws(html)) == ["N1", "N2"]


def test_clean_page_value_never_n2():
    assert "N2" not in laws('<nav><a href="a" aria-current="page">A</a></nav>')


# ---------------------------------------------------------------- N3 container

def test_n3_nav_container_declares_current():
    html = ('<nav aria-current="page"><a href="a">A</a></nav>')
    f = one(html, "N3")
    assert "belongs on a link" in f["detail"]


def test_n3_role_navigation_container():
    html = '<div role="navigation" aria-current="true"><a href="a">A</a></div>'
    assert sorted(laws(html)) == ["N3"]


def test_n3_list_inside_nav_is_container_too_via_link_only():
    # a ul carrying aria-current is NOT the nav container itself -> advisory-
    # free unless a link also declares (kept out of N3 by design: N3 = nav elts)
    html = ('<nav><ul aria-current="page"><li><a href="a">A</a></li></ul></nav>')
    assert "N3" not in laws(html)


# ---------------------------------------------------------------- N4 breadcrumb

def test_n4_breadcrumb_unmarked():
    html = ('<nav aria-label="Breadcrumb"><ol>'
            '<li><a href="/">Home</a></li>'
            '<li><a href="/cases">Cases</a></li>'
            '<li>Eval report</li></ol></nav>')
    f = one(html, "N4")
    assert "2 crumb links" in f["detail"]


def test_n4_marked_breadcrumb_clean():
    html = ('<nav aria-label="Breadcrumb"><ol>'
            '<li><a href="/">Home</a></li>'
            '<li><a href="/cases" aria-current="page">Cases</a></li>'
            '</ol></nav>')
    assert laws(html) == []


def test_n4_span_marker_exempts_breadcrumb():
    html = ('<nav aria-label="Breadcrumb"><ol>'
            '<li><a href="/">Home</a></li>'
            '<li aria-current="page">Now</li></ol></nav>')
    assert laws(html) == []


def test_n4_class_match_counts():
    html = ('<nav class="site-breadcrumb"><a href="/">H</a>'
            '<a href="/x">X</a></nav>')
    assert "N4" in laws(html)


def test_n4_single_crumb_page_still_needs_current():
    html = '<nav aria-label="breadcrumb"><a href="/">Home</a></nav>'
    assert "N4" in laws(html)


# ---------------------------------------------------------------- A1 off-page

def test_a1_off_page_path_current():
    p = Path("/site/index.html")
    html = '<nav><a href="about.html" aria-current="page">About</a></nav>'
    f = one(html, "A1", file_path=p)
    assert "marks the wrong page" in f["detail"]


def test_a1_nested_path_current():
    p = Path("/site/index.html")
    html = '<nav><a href="cases/eval.html" aria-current="page">E</a></nav>'
    assert "A1" in [x["law"] for x in mod.audit_text(html, file_path=p)]


def test_a1_does_not_fire_without_file_path():
    html = '<nav><a href="about.html" aria-current="page">About</a></nav>'
    assert laws(html) == []


def test_a1_dir_root_href_exempt():
    p = Path("/site/index.html")
    html = '<nav><a href="./" aria-current="page">Home</a></nav>'
    assert "A1" not in laws(html, file_path=p)


# ---------------------------------------------------------------- A2 / A3

def test_a2_current_on_anchor_without_href():
    p = Path("/site/x.html")
    html = '<nav><a aria-current="page">Section</a></nav>'
    f = one(html, "A2", file_path=p)
    assert "no href" in f["detail"]


def test_a2_empty_href():
    p = Path("/site/x.html")
    html = '<nav><a href="" aria-current="page">S</a></nav>'
    assert "A2" in laws(html, file_path=p)


def test_a3_invalid_token_advisory():
    html = '<nav><a href="a" aria-current="current">A</a></nav>'
    f = one(html, "A3")
    assert "no current" in f["detail"]


def test_a3_counts_toward_duplicate():
    html = ('<nav><a href="a" aria-current="current">A</a>'
            '<a href="b" aria-current="page">B</a></nav>')
    assert sorted(laws(html)) == ["A3", "N1"]


def test_a3_bare_value_on_list_is_not_truthy_for_anchor_only():
    # aria-current="" is empty -> no declaration anywhere
    html = '<nav><a href="a" aria-current="">A</a></nav>'
    assert laws(html) == []


# ---------------------------------------------------------------- scope edges

def test_link_inside_script_ignored():
    html = ('<nav><script>var x = "<a aria-current=\'page\'>A</a>'
            '<a aria-current=\'page\'>B</a>";</script></nav>')
    assert laws(html) == []


def test_link_inside_template_ignored():
    html = ('<nav><template><a href="a" aria-current="page">A</a>'
            '<a href="b" aria-current="page">B</a></template></nav>')
    assert laws(html) == []


def test_menubar_role_in_scope():
    html = ('<div role="menubar"><a role="menuitem" href="a" '
            'aria-current="page">A</a><a role="menuitem" href="b" '
            'aria-current="page">B</a></div>')
    assert "N1" in laws(html)


def test_presentation_link_exempt():
    html = ('<nav><a href="a" aria-current="page" role="presentation">A</a>'
            '<a href="b" aria-current="page">B</a></nav>')
    assert laws(html) == []


def test_self_closed_anchor_counts():
    html = ('<nav><a href="a" aria-current="page"/>B<b/>roken'
            '<a href="b" aria-current="page">C</a></nav>')
    assert "N1" in laws(html)


def test_hidden_nav_exempt_entirely():
    html = ('<nav aria-hidden="true"><a href="a" aria-current="page">A</a>'
            '<a href="b" aria-current="page">B</a></nav>')
    assert laws(html) == []


def test_uppercase_attributes_and_values():
    html = ('<NAV><A HREF="a" ARIA-CURRENT="PAGE">A</A>'
            '<A HREF="b" aria-current="True">B</A></NAV>')
    assert "N1" in laws(html) and "N2" in laws(html)


def test_area_in_nav_not_a_link_target():
    html = '<nav><map><area href="a" aria-current="page"></map></nav>'
    assert laws(html) == []


# ---------------------------------------------------------------- CLI contract

def _cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, cwd=cwd)


def test_cli_rc0_clean_fixture(tmp_path):
    f = tmp_path / "about.html"
    f.write_text(NAV_ONE, encoding="utf-8")
    r = _cli(str(f), "--format", "json", "--quiet")
    assert r.returncode == 0, r.stderr


def test_cli_rc1_duplicate(tmp_path):
    f = tmp_path / "dup.html"
    f.write_text('<nav><a href="a" aria-current="page">A</a>'
                 '<a href="b" aria-current="page">B</a></nav>',
                 encoding="utf-8")
    r = _cli(str(f), "--format", "json")
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    assert payload["schema"] == mod.SCHEMA
    assert payload["fail_count"] == 1
    assert [x["law"] for x in payload["findings"]
            if x["law"].startswith("N")] == ["N1"]


def test_cli_rc2_missing_path():
    r = _cli("/nonexistent/nope.html")
    assert r.returncode == 2
    assert "unreadable input" in r.stderr


def test_cli_directory_expansion(tmp_path):
    (tmp_path / "a.html").write_text(NAV_ONE, encoding="utf-8")
    (tmp_path / "b.htm").write_text(
        '<nav aria-label="Breadcrumb"><a href="/">H</a></nav>',
        encoding="utf-8")
    r = _cli(str(tmp_path), "--format", "json", "--quiet")
    assert r.returncode == 1  # b.htm fires N4
    payload = json.loads(r.stdout)
    assert payload["files"] == 2


def test_cli_advisory_only_rc0(tmp_path):
    f = tmp_path / "index.html"
    f.write_text('<nav><a href="other.html" aria-current="page">O</a></nav>',
                 encoding="utf-8")
    r = _cli(str(f), "--quiet", "--out", str(tmp_path / "out.md"))
    assert r.returncode == 0
    md = (tmp_path / "out.md").read_text(encoding="utf-8")
    assert "A1" in md and "FAIL, 1 advisory" in md


def test_cli_bad_invocation_rc2():
    r = _cli()  # no paths
    assert r.returncode == 2


def test_findings_sorted_by_file_line_law(tmp_path):
    f = tmp_path / "multi.html"
    f.write_text('<nav aria-current="page"><a href="z" aria-current="true">A</a>'
                 '<a href="y" aria-current="page">B</a></nav>',
                 encoding="utf-8")
    r = _cli(str(f), "--format", "json", "--quiet")
    assert r.returncode == 1
    rows = json.loads(r.stdout)["findings"]
    keys = [(x["line"], x["law"]) for x in rows]
    assert keys == sorted(keys)
    assert {x["law"] for x in rows} == {"N1", "N2", "N3", "A1"}
