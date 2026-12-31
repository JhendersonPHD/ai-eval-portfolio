#!/usr/bin/env python3
"""Targeted tests for tools/portfolio_svg_title_cli.py (W378, mm4).

One test per law, plus the regressions this linter was actually born from:
the empty-string boolean bug (an absent ``aria-hidden`` must NOT hide the tree),
the SVG-void-element bug (``<circle><title/></circle>`` must nest, or every
``<title>`` is invisible to the audit), and the document-title bug (an SVG
``<title>`` in the body must not be read as the page ``<title>``, which made
A4 fire against itself). Root-level conflicts are deliberately NOT asserted —
roots belong to W209/W282, and one node may never be gated by two CLIs.
Fixtures are tiny strings and tmp_path files only — no site/ files, no network,
no clock.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_svg_title_cli as mod  # noqa: E402

HERE = Path(__file__).resolve().parent


def laws(res: dict) -> list[str]:
    return sorted({f["law"] for f in res["findings"]})


def adlaws(res: dict) -> list[str]:
    return sorted({a["law"] for a in res["advisories"]})


def one(html: str) -> dict:
    return mod.audit_text("fixture.html", html)


# ------------------------------------------------------------------- E1
def test_conflicting_label_and_title_is_e1():
    res = one('<svg role="img" aria-label="outer">'
              '<circle aria-label="Sales"><title>Revenue</title></circle></svg>')
    assert "E1" in laws(res)
    row = res["findings"][0]
    assert row["element"] == "circle" and row["file"] == "fixture.html"
    # the detail names the winner, so a reader knows what AT actually says
    assert "aria-label wins" in row["detail"]


def test_root_conflict_stays_with_sibling_linters():
    # W209 N1 owns root pairs; this CLI's delta is the ELEMENTS.
    res = one('<svg role="img" aria-label="Sales"><title>Revenue</title></svg>')
    assert res["findings"] == []


def test_labelledby_conflict_is_e1():
    # labelledby must point at DIFFERENT text than the element's own <title>,
    # otherwise it is the identical-source A1 case (or W363's own-title pattern).
    res = one('<svg role="img" aria-label="outer"><g id="hdr">Latency</g>'
              '<circle aria-labelledby="hdr"><title>Revenue</title></circle></svg>')
    assert "E1" in laws(res)
    assert "aria-labelledby wins" in res["findings"][0]["detail"]


# ------------------------------------------------------------------- E2
def test_declared_nested_symbol_with_no_text_is_e2():
    res = one('<svg role="img" aria-label="Chart">'
              '<rect role="graphics-symbol"></rect></svg>')
    assert "E2" in laws(res)
    assert res["census"]["unnamed_elements"] == 1


def test_plain_nested_geometry_without_declaration_is_census_only():
    res = one('<svg role="img" aria-label="Chart"><path d="M0 0"/></svg>')
    assert res["findings"] == []
    assert res["census"]["unnamed_elements"] == 0


def test_tabindex_makes_nested_element_declared():
    res = one('<svg role="img" aria-label="Chart"><circle tabindex="0"/></svg>')
    assert "E2" in laws(res)


def test_decorative_root_exempts_nested_e2():
    res = one('<svg aria-hidden="true"><rect role="img"></rect></svg>')
    assert res["findings"] == []


# ------------------------------------------------------------------- E3
def test_title_attribute_alone_is_e3():
    res = one('<svg role="img" aria-label="Chart"><circle title="alpha run"/></svg>')
    assert "E3" in laws(res)
    assert res["census"]["title_attributes"] == 1
    assert "no title attribute" in res["findings"][0]["detail"]


def test_e3_fires_even_under_hidden_root():
    res = one('<svg aria-hidden="true"><circle title="alpha"/></svg>')
    assert "E3" in laws(res)


def test_tooltip_attribute_next_to_a_real_name_is_not_e3():
    # title= beside a genuine name is just a mouse tooltip, not a fake name.
    res = one('<svg role="img" aria-label="Chart">'
              '<circle aria-label="beta" title="alpha"/></svg>')
    assert res["findings"] == []
    assert res["census"]["title_attributes"] == 1


# ------------------------------------------------------------------- E4
def test_late_title_on_nested_element_is_e4():
    res = one('<svg role="img" aria-label="Chart">'
              '<circle><desc>x</desc><title>alpha</title></circle></svg>')
    assert "E4" in laws(res)


def test_text_node_before_title_is_not_e4():
    res = one('<svg role="img" aria-label="Chart">'
              '<circle>\n  <title>alpha</title>\n</circle></svg>')
    assert "E4" not in laws(res)


def test_late_title_on_root_is_left_to_sibling_linter():
    # W282 V3 owns the root case; one node never collects two laws for one bug.
    res = one('<svg role="img"><desc>x</desc><title>alpha</title></svg>')
    assert "E4" not in laws(res)


# ------------------------------------------------------------------- E5
def test_duplicate_title_children_is_e5():
    res = one('<svg role="img" aria-label="Chart">'
              '<circle><title>a</title><title>b</title></circle></svg>')
    assert "E5" in laws(res)
    assert "2 <title>" in res["findings"][0]["detail"]


def test_duplicate_title_on_root_is_left_to_w209():
    res = one('<svg role="img"><title>a</title><title>b</title></svg>')
    assert "E5" not in laws(res)


# ------------------------------------------------------------------- E6
def test_focusable_inside_hidden_subtree_is_e6():
    res = one('<svg role="img" aria-label="Chart">'
              '<g aria-hidden="true"><circle tabindex="0"/></g></svg>')
    assert "E6" in laws(res)
    assert "an ancestor is aria-hidden" in res["findings"][0]["detail"]


def test_focusable_hidden_by_own_role_is_e6():
    res = one('<svg role="img" aria-label="Chart">'
              '<circle role="presentation" tabindex="0"/></svg>')
    assert "E6" in laws(res)


def test_negative_tabindex_is_not_a_tab_stop():
    res = one('<svg role="img" aria-label="Chart">'
              '<g aria-hidden="true"><circle tabindex="-1"/></g></svg>')
    assert res["findings"] == []


# ---------------------------------------------------------------- A1 / A2
def test_identical_double_name_is_a1():
    res = one('<svg role="img" aria-label="outer">'
              '<circle aria-label="Revenue 2026"><title>Revenue 2026</title>'
              '</circle></svg>')
    assert res["findings"] == [] and adlaws(res) == ["A1"]


def test_case_and_whitespace_only_difference_is_a1_not_e1():
    res = one('<svg role="img" aria-label="outer"><circle'
              ' aria-label="  Revenue   2026 "><title>revenue 2026</title>'
              '</circle></svg>')
    assert res["findings"] == [] and adlaws(res) == ["A1"]


def test_punctuation_only_drift_is_a2():
    res = one('<svg role="img" aria-label="outer">'
              '<circle aria-label="Rev"><title>Rev.</title></circle></svg>')
    assert adlaws(res) == ["A2"]


# ---------------------------------------------------------------- A3 / A4
def test_legacy_focusable_true_is_a3():
    res = one('<svg role="img" aria-label="Chart"><circle focusable="true"/></svg>')
    assert adlaws(res) == ["A3"]
    assert "IE-only" in res["advisories"][0]["detail"]


def test_root_name_repeating_page_heading_is_a4():
    res = one('<html><head><title>other</title></head><body><h1>Revenue 2026</h1>'
              '<svg role="img" aria-label="Revenue 2026"></svg></body></html>')
    assert "A4" in adlaws(res)


def test_unrelated_root_name_is_clean():
    res = one('<html><head><title>other</title></head><body><h1>Revenue 2026</h1>'
              '<svg role="img" aria-label="Sales chart"></svg></body></html>')
    assert res["advisories"] == []


def test_svg_title_does_not_become_the_document_title():
    # The bug: an SVG <title> read as doc <title> made A4 self-fire on load.
    res = one('<svg role="img" aria-label="Revenue 2026">'
              '<title>Revenue 2026</title></svg>')
    assert adlaws(res) == []


# ------------------------------------------------------- regressions (the bugs)
def test_absent_aria_hidden_does_not_hide_the_tree():
    # is_true("") == True made every node hidden: E1 went silent, E6 fired.
    res = one('<svg role="img" aria-label="Chart"><circle aria-label="a" '
              'tabindex="0"><title>b</title></circle></svg>')
    assert res["census"]["hidden_elements"] == 0
    assert "E6" not in laws(res) and "E1" in laws(res)


def test_bare_aria_hidden_attribute_means_true():
    res = one('<svg role="img" aria-label="Chart"><g aria-hidden>'
              '<circle tabindex="0"/></g></svg>')
    assert "E6" in laws(res)


def test_invalid_aria_hidden_value_falls_back_to_visible():
    res = one('<svg role="img" aria-label="Chart"><g aria-hidden="maybe">'
              '<circle aria-label="a"><title>b</title></circle></g></svg>')
    assert "E1" in laws(res)
    assert res["census"]["hidden_elements"] == 0


def test_svg_graphics_children_nest():
    # Listing <circle> as void dropped its <title>: 6 real conflicts read as 0.
    res = one('<svg role="img" aria-label="Chart">'
              '<circle aria-label="a"><title>alpha</title></circle>'
              '<circle aria-label="b"><title>beta</title></circle></svg>')
    assert res["census"]["title_elements"] == 2
    assert res["census"]["elements"] == 2
    assert res["law_counts"]["E1"] == 2


def test_unclosed_html_void_does_not_swallow_following_svg():
    res = one('<p>text<br><svg role="img" aria-label="Chart">'
              '<circle aria-label="a"><title>b</title></circle></svg>')
    assert res["law_counts"]["E1"] == 1


def test_malformed_self_closing_svg_is_not_dropped():
    # W251: raw "<svg/>" renders nothing, so no elements may be counted.
    res = one('<svg role="img" aria-label="Chart"><path d="M0 0"/></svg>')
    assert res["census"]["svg_roots"] == 1
    assert res["census"]["elements"] == 1


def test_nested_svg_is_element_not_root():
    res = one('<svg role="img" aria-label="outer">'
              '<svg role="img" aria-label="in"><title>inner</title></svg></svg>')
    assert res["census"]["svg_roots"] == 1
    assert res["census"]["nested_svg_roots"] == 1
    assert res["law_counts"]["E1"] == 1


# ------------------------------------------------------------------ plumbing
def test_dangling_labelledby_falls_through_to_title():
    res = one('<svg role="img" aria-label="outer">'
              '<circle aria-labelledby="missing"><title>Revenue</title></circle></svg>')
    assert res["findings"] == []
    assert res["census"]["named_elements"] == 1


def test_labelledby_to_empty_node_is_dangling():
    res = one('<svg role="img" aria-label="outer">'
              '<circle aria-labelledby="t0" role="img"></circle>'
              '<g id="t0"></g></svg>')
    assert "E2" in laws(res)
    assert "resolves to no text" in res["findings"][0]["detail"]


def test_census_counts_roots_by_kind():
    res = one('<svg aria-hidden="true"></svg>'
              '<svg role="img" aria-label="x"></svg>')
    assert res["census"]["svg_roots"] == 2
    assert res["census"]["decorative_roots"] == 1
    assert res["census"]["named_roots"] == 1


def test_per_page_result_shape():
    res = one('<svg role="img" aria-label="Chart"><circle title="a"/></svg>')
    json.dumps(res)
    assert set(res) == {"page", "census", "law_counts", "findings", "advisories"}
    assert res["page"] == "fixture.html"
    assert res["law_counts"]["E3"] == 1


def test_rollup_report_shape():
    report = mod.audit_paths([str(HERE / "check_svg_a11y_example.html")])
    json.dumps(report)
    assert report["schema"] == "l3-portfolio/svg-title-a11y-elements/v1"
    assert report["version"] == mod.VERSION
    assert report["pages_collected"] == 1


@pytest.mark.parametrize("bad", ["", " ", "garbage", "undefined", "<svg", "<svg><circle>"])
def test_broken_pages_never_crash(bad):
    res = one(bad)
    json.dumps(res)
    assert res["census"]["svg_roots"] <= 1 and res["findings"] == []


def test_rc_zero_on_clean_tree(tmp_path):
    page = tmp_path / "clean.html"
    page.write_text('<svg role="img" aria-label="Chart"><title>Chart</title></svg>',
                    encoding="utf-8")
    report = mod.audit_paths([str(page)])
    assert mod.compute_rc(report) == 0


def test_rc_one_on_findings(tmp_path):
    page = tmp_path / "bad.html"
    page.write_text('<svg role="img" aria-label="outer">'
                    '<circle aria-label="Sales"><title>Revenue</title></circle></svg>',
                    encoding="utf-8")
    report = mod.audit_paths([str(page)])
    assert mod.compute_rc(report) == 1
    assert report["pages_with_findings"] == 1


def test_rc_one_on_advisories_only_when_strict(tmp_path):
    page = tmp_path / "adv.html"
    page.write_text('<svg role="img" aria-label="Chart"><circle focusable="true"/></svg>',
                    encoding="utf-8")
    report = mod.audit_paths([str(page)])
    assert mod.compute_rc(report) == 0
    assert mod.compute_rc(report, strict=True) == 1


def test_rc_two_on_missing_root(tmp_path):
    report = mod.audit_paths([str(tmp_path / "nope.html")])
    assert mod.compute_rc(report) == 2
    assert report["input_errors"]


def test_rc_two_on_empty_directory(tmp_path):
    report = mod.audit_paths([str(tmp_path)])
    assert mod.compute_rc(report) == 2


def test_directory_collection_pattern_and_exclude(tmp_path):
    bad = ('<svg role="img" aria-label="S">'
           '<circle aria-label="Sales"><title>Revenue</title></circle></svg>')
    (tmp_path / "a.html").write_text(bad, encoding="utf-8")
    (tmp_path / "b.htm").write_text(bad, encoding="utf-8")
    sub = tmp_path / "vendor"
    sub.mkdir()
    (sub / "c.html").write_text(bad, encoding="utf-8")
    default = mod.audit_paths([str(tmp_path)])
    assert default["pages_collected"] == 3
    assert default["law_counts"]["E1"] == 3
    narrow = mod.audit_paths([str(tmp_path)], pattern="*.htm")
    assert narrow["pages_collected"] == 1 and narrow["law_counts"]["E1"] == 1
    cut = mod.audit_paths([str(tmp_path)], excludes=["vendor"])
    assert cut["pages_collected"] == 2
    assert cut["law_counts"]["E1"] == 2


def test_findings_sorted_deterministically(tmp_path):
    for name in ("z.html", "a.html"):
        (tmp_path / name).write_text(
            '<svg role="img" aria-label="outer"><circle aria-label="s'
            + name[0] + '"><title>R</title></circle></svg>', encoding="utf-8")
    r1 = mod.audit_paths([str(tmp_path)])
    r2 = mod.audit_paths([str(tmp_path)])
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    files = [f["file"] for f in r1["findings"]]
    assert files == sorted(files)


def test_markdown_report_lists_laws_and_rows(tmp_path):
    page = tmp_path / "bad.html"
    page.write_text('<svg role="img" aria-label="outer">'
                    '<circle aria-label="Sales"><title>Revenue</title></circle></svg>',
                    encoding="utf-8")
    report = mod.audit_paths([str(page)])
    md = mod.render_md(report)
    assert md.startswith("# Inline-SVG element")
    for law in mod.LAW_ORDER:
        assert f"| `{law}` |" in md
    assert "fixture" not in md
    assert "grounding-pareto" not in md
    assert "E1" in md
    assert "Grounding (live-verified 2026-12-26)" in md


def test_cli_end_to_end_json_and_rc(tmp_path):
    page = tmp_path / "bad.html"
    page.write_text('<svg role="img" aria-label="outer">'
                    '<circle aria-label="Sales"><title>Revenue</title></circle></svg>',
                    encoding="utf-8")
    out = tmp_path / "r.json"
    proc = subprocess.run(
        [sys.executable, str(HERE / "portfolio_svg_title_cli.py"), str(page),
         "--format", "json", "--json-out", str(out), "--quiet"],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1 and proc.stdout == ""
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["rc"] == 1 and payload["law_counts"]["E1"] == 1


def test_cli_no_targets_is_two():
    assert mod.main([]) == 2


def test_cli_max_examples_below_one_is_two():
    assert mod.main(["tools", "--max-examples", "0"]) == 2


def test_cli_advisories_neutral_then_strict(tmp_path):
    page = tmp_path / "adv.html"
    page.write_text('<svg role="img" aria-label="Chart"><circle focusable="true"/></svg>',
                    encoding="utf-8")
    assert mod.main([str(page), "--quiet"]) == 0
    assert mod.main([str(page), "--quiet", "--strict-advisories"]) == 1
