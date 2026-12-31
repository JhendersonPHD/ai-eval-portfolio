#!/usr/bin/env python3
"""W374 (mm4) — targeted unit tests for check_details_summary_a11y.py.

Every FAIL law (D1-D5) and advisory (A1, A3) is asserted exactly, plus the
exemption boundaries (hidden subtrees, non-blocking inert children,
summary-scoped textless elements, label associations) and the CLI/rc
contract (0 clean, 1 FAIL, 2 unreadable; md/json/out/quiet).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_details_summary_a11y as mod  # noqa: E402

TOOL = HERE / "check_details_summary_a11y.py"


def laws(html: str) -> list[str]:
    return [f["law"] for f in mod.audit_text(html)]


def one(html: str, law: str) -> dict:
    hits = [f for f in mod.audit_text(html) if f["law"] == law]
    assert len(hits) == 1, f"{law} expected once, got {hits}"
    return hits[0]


CLEAN = ('<details><summary>Methodology</summary>'
         '<p>How the eval was run.</p></details>')


# ---------------------------------------------------------------- clean docs

def test_clean_single_disclosure():
    assert laws(CLEAN) == []


def test_clean_multiple_disclosures():
    assert laws(CLEAN + CLEAN) == []


def test_clean_open_attribute_no_effect():
    assert laws('<details open><summary>S</summary><p>x</p></details>') == []


def test_markdown_faq_shape_no_findings():
    html = ('<section><h2>FAQ</h2>'
            '<details><summary>Q1?</summary><p>A1</p></details>'
            '<details><summary>Q2?</summary><p>A2</p></details></section>')
    assert laws(html) == []


def test_nested_details_both_labelled():
    html = ('<details><summary>Outer</summary>'
            '<details><summary>Inner</summary><p>y</p></details>'
            '</details>')
    assert laws(html) == []


def test_empty_document():
    assert laws("") == []


def test_no_details_at_all():
    assert laws('<main><p>Nothing to disclose</p></main>') == []


def test_full_page_with_head():
    html = ('<!doctype html><html><head><title>T</title>'
            '<style>details{border:0}</style></head>'
            '<body>' + CLEAN + '</body></html>')
    assert laws(html) == []


# ---------------------------------------------------------------- D1

def test_d1_missing_summary():
    f = one('<details><p>no label</p></details>', "D1")
    assert f["kind"] == "missing_summary"
    assert "default" in f["detail"]


def test_d1_summary_is_direct_child_only():
    # summary buried in a div is NOT the label -> details reports D1, and
    # the misplaced summary is itself a content-model violation -> D3
    assert laws('<details><div><summary>S</summary></div></details>') \
        == ["D1", "D3"]


def test_d1_line_points_at_details():
    html = '<p>a</p>\n<details><p>x</p></details>'
    assert one(html, "D1")["line"] == 2


def test_two_bare_details_report_two_d1():
    html = '<details><p>a</p></details><details><p>b</p></details>'
    assert laws(html) == ["D1", "D1"]


# ---------------------------------------------------------------- D2

def test_d2_summary_after_element():
    f = one('<details><p>lead</p><summary>S</summary></details>', "D2")
    assert f["kind"] == "summary_not_first"


def test_d2_blocker_is_script_exempt():
    assert laws('<details><script>x=1</script>'
                '<summary>S</summary></details>') == []


def test_d2_blocker_is_style_exempt():
    assert laws('<details><style>p{}</style>'
                '<summary>S</summary></details>') == []


def test_d2_blocker_is_template_exempt():
    assert laws('<details><template><p>x</p></template>'
                '<summary>S</summary></details>') == []


def test_d2_whitespace_and_comment_only_is_clean():
    assert laws('<details>\n  <!-- note -->\n  <summary>S</summary>'
                '<p>x</p></details>') == []


def test_d2_reports_summary_line():
    html = '<details>\n<p>lead</p>\n<summary>S</summary></details>'
    assert one(html, "D2")["line"] == 3


def test_d2_named_blocker_in_detail():
    f = one('<details><h3>Head</h3><summary>S</summary></details>', "D2")
    assert "<h3>" in f["detail"]


def test_d2_two_blockers_counted():
    f = one('<details><b>1</b><i>2</i><summary>S</summary></details>', "D2")
    assert f["detail"].startswith("2 element child(ren)")


# ---------------------------------------------------------------- D3

def test_d3_orphan_summary_div():
    f = one('<div><summary>orphan</summary></div>', "D3")
    assert f["kind"] == "orphan_summary"
    assert "<div>" in f["detail"]


def test_d3_orphan_at_document_root():
    assert laws('<summary>stray</summary>') == ["D3"]


def test_d3_nested_in_p():
    assert laws('<p><summary>stray</summary></p>') == ["D3"]


def test_d3_summary_inside_summary_not_d3():
    # D5 owns an interactive trap inside a summary
    html = '<details><summary>a<summary>b</summary></summary></details>'
    got = laws(html)
    assert "D3" not in got
    assert "D5" in got


def test_d3_hidden_orphan_exempt():
    assert laws('<div><summary hidden>orphan</summary></div>') == []


def test_d3_inside_hidden_section_exempt():
    assert laws('<section aria-hidden="true">'
                '<summary>orphan</summary></section>') == []


# ---------------------------------------------------------------- D4

def test_d4_whitespace_only_summary():
    f = one('<details><summary>   \n </summary></details>', "D4")
    assert f["kind"] == "empty_summary_label"


def test_d4_totally_empty_summary():
    assert laws('<details><summary></summary></details>') == ["D4"]


def test_d4_self_closing_summary():
    assert laws('<details><summary/></details>') == ["D4"]


def test_d4_img_with_alt_counts():
    assert laws('<details><summary><img alt="Charts"></summary></details>') \
        == []


def test_d4_img_without_alt_does_not_count():
    assert laws('<details><summary><img src="x.png"></summary></details>') \
        == ["D4"]


def test_d4_aria_label_on_summary_counts():
    assert laws('<details><summary aria-label="FAQ"> </summary>'
                '</details>') == []


def test_d4_aria_labelledby_on_details_counts():
    assert laws('<details aria-labelledby="t"><summary></summary></details>') \
        == []


def test_d4_nested_span_text_counts():
    assert laws('<details><summary><span>Hi</span></summary></details>') == []


def test_d4_script_text_not_label():
    assert laws('<details><summary><script>var s="Hi"</script>'
                '</summary></details>') == ["D4"]


def test_d4_style_text_not_label():
    assert laws('<details><summary><style>a{content:"x"}</style>'
                '</summary></details>') == ["D4"]


def test_d4_entity_decodes_to_label():
    assert laws('<details><summary>&amp;</summary></details>') == []


# ---------------------------------------------------------------- D5

def test_d5_anchor_with_href():
    f = one('<details><summary>S <a href="/x">link</a></summary>'
            '</details>', "D5")
    assert f["kind"] == "interactive_in_summary"
    assert "double activation" in f["detail"]


def test_d5_anchor_without_href_exempt():
    assert laws('<details><summary><a name="top">S</a></summary>'
                '</details>') == []


def test_d5_button():
    assert laws('<details><summary><button>B</button>S</summary>'
                '</details>') == ["D5"]


def test_d5_input_select_textarea():
    for t in ("input", "select", "textarea"):
        assert laws(f'<details><summary>S<{t}></{t}></summary></details>') \
            == ["D5"], t


def test_d5_nested_details():
    assert laws('<details><summary>S<details><summary>I</summary>'
                '</details></summary></details>') == ["D5"]


def test_d5_hidden_control_exempt():
    assert laws('<details><summary>S<span hidden><button>B</button></span>'
                '</summary></details>') == []


def test_d5_aria_hidden_exempt():
    assert laws('<details><summary>S<button aria-hidden="true">B</button>'
                '</summary></details>') == []


def test_d5_reports_control_line():
    html = '<details>\n<summary>S\n<button>B</button></summary></details>'
    assert one(html, "D5")["line"] == 3


def test_d5_only_inside_summary():
    # a link in the BODY is normal content, not a trap
    assert laws('<details><summary>S</summary><a href="/x">l</a></details>') \
        == []


# ---------------------------------------------------------------- A1

def test_a1_unlabelled_input():
    f = one('<details><summary>S</summary><input name=q></details>', "A1")
    assert f["kind"] == "unassociated_control"


def test_a1_wrapping_label_clears():
    assert laws('<details><summary>S</summary><label>Q'
                '<input name=q></label></details>') == []


def test_a1_for_target_clears():
    assert laws('<details><summary>S</summary><label for=q>Q</label>'
                '<input id=q></details>') == []


def test_a1_for_target_cross_details_clears():
    html = ('<label for=q>Q</label>'
            '<details><summary>S</summary><input id=q></details>')
    assert laws(html) == []


def test_a1_aria_label_clears():
    assert laws('<details><summary>S</summary><input aria-label="Q">'
                '</details>') == []


def test_a1_title_clears():
    assert laws('<details><summary>S</summary><select title="S">'
                '</select></details>') == []


def test_a1_hidden_input_clears():
    assert laws('<details><summary>S</summary>'
                '<input type="hidden" name=h></details>') == []


def test_a1_control_in_summary_is_d5_not_a1():
    assert laws('<details><summary>S<input name=q></summary>'
                '</details>') == ["D5"]


def test_a1_select_and_textarea():
    assert laws('<details><summary>S</summary><select></select>'
                '</details>') == ["A1"]
    assert laws('<details><summary>S</summary><textarea></textarea>'
                '</details>') == ["A1"]


def test_a1_inner_details_body_assessed():
    html = ('<details><summary>O</summary>'
            '<details><summary>I</summary><input name=q></details>'
            '</details>')
    assert laws(html) == ["A1"]


def test_a1_advisory_is_rc_neutral():
    from pathlib import Path as _P
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = _P(td) / "a.html"
        p.write_text('<details><summary>S</summary>'
                     '<input name=q></details>', encoding="utf-8")
        r = subprocess.run([sys.executable, str(TOOL), str(p)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout
        assert "A1" in r.stdout


# ---------------------------------------------------------------- A3 / hidden

def test_a3_role_on_summary():
    f = one('<details><summary role="button">S</summary></details>', "A3")
    assert f["kind"] == "summary_role_override"


def test_a3_empty_role_no_finding():
    assert laws('<details><summary role="">S</summary></details>') == []


def test_hidden_details_exempt_from_d1():
    assert laws('<details hidden><p>x</p></details>') == []


def test_aria_hidden_details_exempt():
    assert laws('<details aria-hidden="true"><p>x</p></details>') == []


def test_role_presentation_exempt():
    assert laws('<details role="presentation"><p>x</p></details>') == []


def test_hidden_summary_still_d1():
    # summary hidden from AT == no accessible label; details stays visible
    assert laws('<details><summary hidden>S</summary><p>x</p></details>') \
        == ["D1"]


def test_d4_counts_visible_text_not_hidden_span():
    assert laws('<details><summary><span aria-hidden="true"></span>'
                '</summary></details>') == ["D4"]


# ---------------------------------------------------------------- misc parse

def test_unclosed_details_still_audited():
    assert laws('<details><p>x</p>') == ["D1"]


def test_uppercase_tags_and_attrs_normalized():
    # HTMLParser lowercases tag + attribute names; laws must match
    assert laws('<DETAILS ARIA-HIDDEN="TRUE"><P>x</P></DETAILS>') == []
    assert laws('<DETAILS><P>x</P></DETAILS>') == ["D1"]


def test_details_summary_pairing_is_local():
    html = ('<details><summary>A</summary></details>'
            '<p><summary>B</summary></p>')
    assert laws(html) == ["D3"]


def test_findings_sorted_by_line():
    html = ('<details><p>a</p></details>\n'
            '<div><summary>b</summary></div>')
    fs = mod.audit_text(html)
    assert [f["line"] for f in fs] == sorted(f["line"] for f in fs)


def test_law_keys_present():
    fs = mod.audit_text(CLEAN + '<details><p>x</p></details>')
    for f in fs:
        assert set(f) == {"law", "kind", "line", "detail"}


# ---------------------------------------------------------------- CLI

def _run(args, **kw):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, **kw)


def test_cli_rc0_clean(tmp_path):
    p = tmp_path / "c.html"
    p.write_text(CLEAN, encoding="utf-8")
    r = _run([str(p)])
    assert r.returncode == 0
    assert "0 FAIL" in r.stdout


def test_cli_rc1_fail(tmp_path):
    p = tmp_path / "f.html"
    p.write_text('<details><p>x</p></details>', encoding="utf-8")
    r = _run([str(p)])
    assert r.returncode == 1
    assert "D1" in r.stdout
    assert str(p) in r.stdout


def test_cli_rc2_missing_path():
    r = _run(["/nonexistent/z.html"])
    assert r.returncode == 2
    assert "unreadable input" in r.stderr


def test_cli_json_schema(tmp_path):
    p = tmp_path / "f.html"
    p.write_text('<details><p>x</p></details>', encoding="utf-8")
    r = _run([str(p), "--format", "json"])
    d = json.loads(r.stdout)
    assert d["schema"] == mod.SCHEMA
    assert d["files"] == 1
    assert d["fail_count"] == 1
    assert d["advisory_count"] == 0
    assert d["findings"][0]["law"] == "D1"
    assert d["findings"][0]["file"].endswith("f.html")


def test_cli_json_prints_even_when_quiet(tmp_path):
    p = tmp_path / "c.html"
    p.write_text(CLEAN, encoding="utf-8")
    r = _run([str(p), "--format", "json", "--quiet"])
    assert json.loads(r.stdout)["files"] == 1


def test_cli_quiet_suppresses_md(tmp_path):
    p = tmp_path / "f.html"
    p.write_text('<details><p>x</p></details>', encoding="utf-8")
    r = _run([str(p), "--quiet"])
    assert r.stdout == ""
    assert r.returncode == 1


def test_cli_out_file(tmp_path):
    src = tmp_path / "f.html"
    src.write_text('<details><p>x</p></details>', encoding="utf-8")
    dst = tmp_path / "findings.md"
    r = _run([str(src), "--out", str(dst), "--quiet"])
    assert r.returncode == 1
    assert "D1" in dst.read_text(encoding="utf-8")


def test_cli_directory_expansion_sorted(tmp_path):
    (tmp_path / "b.html").write_text('<details><p>x</p></details>',
                                     encoding="utf-8")
    (tmp_path / "a.htm").write_text('<div><summary>y</summary></div>',
                                    encoding="utf-8")
    r = _run([str(tmp_path), "--format", "json"])
    d = json.loads(r.stdout)
    assert d["files"] == 2
    assert d["fail_count"] == 2
    names = [Path(f["file"]).name for f in d["findings"]]
    assert names == sorted(names)


def test_cli_multiple_paths_dedup(tmp_path):
    p = tmp_path / "c.html"
    p.write_text(CLEAN, encoding="utf-8")
    r = _run([str(p), str(p), tmp_path, "--format", "json"])
    assert json.loads(r.stdout)["files"] == 1   # file + dir deduped


def test_cli_no_paths_is_usage_error():
    r = _run([])
    assert r.returncode != 0
    assert "argument paths" in r.stderr or "usage" in r.stderr.lower()
