#!/usr/bin/env python3
"""Targeted tests for build_case_study_md_html.py (wave 329).

Every law of the tool is pinned: headings (levels, trimming, trailing hashes,
inline markup), paragraphs (soft-break joining, blank-line runs), fenced code
(language class, escaping, unclosed fence, tilde fences), pipe tables
(thead/tbody, alignment, ``\\|`` cells, cell-count mismatch), lists (ul/ol,
two-space nesting, kind/depth switches, empty markers), blockquotes, hr vs
list-marker precedence, the inline pipeline (escape-first, code placeholder
stash, images/links, blank-url literal, raw-HTML escaping), the title law
(first h1 / basename fallback / no_h1 / h1_not_first), zero-CDN + house
palette, rc laws live through main(), CLI (--out parity, --format, --report),
determinism, and fixture parity. Self-contained builders; no shared fixtures.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "build_case_study_md_html.py"
FIXTURE = Path(__file__).resolve().parent / "case_study_md_example.md"

_SPEC = importlib.util.spec_from_file_location(
    "case_study_md_html_under_test_w329", TOOL
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)


# ------------------------------------------------------------- builders


def compute(text: str, source: str = "t.md") -> dict:
    return mod.compute(text, source)


def render(text: str) -> str:
    return mod.render(compute(text))


# ------------------------------------------------------------ law 1: heads


def test_heading_levels_map_to_h_tags():
    page = render("\n".join(f"{'#' * i} H{i}" for i in range(1, 7)))
    for i in range(1, 7):
        assert f"<h{i}>H{i}</h{i}>" in page


def test_heading_trailing_hashes_stripped():
    assert "<h2>Title</h2>" in render("## Title ##")


def test_heading_inline_markup_rendered():
    page = render("# The **fast** `index`")
    assert "<h1>The <strong>fast</strong> <code>index</code></h1>" in page


def test_seven_hashes_is_paragraph():
    page = render("####### not a heading")
    assert "<h7>" not in page
    assert "####### not a heading" in page


# ------------------------------------------------------ law 2: paragraphs


def test_soft_breaks_join_with_single_space():
    page = render("line one\nline two")
    assert "<p>line one line two</p>" in page


def test_blank_line_splits_paragraphs():
    page = render("para one\n\npara two")
    assert page.count("<p>") == 2
    assert "<p>para one</p>" in page
    assert "<p>para two</p>" in page


# ----------------------------------------------------------- law 3: fences


def test_code_fence_with_language_gets_class():
    page = render("```python\nx = 1\n```")
    assert '<pre><code class="language-python">x = 1</code></pre>' in page


def test_code_fence_content_escaped():
    page = render("```\n<b>raw</b> & more\n```")
    assert "<pre><code>&lt;b&gt;raw&lt;/b&gt; &amp; more</code></pre>" in page


def test_unclosed_fence_records_finding_and_renders():
    st = compute("# T\n\n```\nabc\n")
    assert st["findings"] == ["unclosed_code_fence"]
    assert st["rc"] == 1
    assert "<pre><code>abc" in mod.render(st)


def test_tilde_fence_and_longer_closer():
    page = render("# T\n\n~~~js\nx\n~~~~\n")
    assert '<pre><code class="language-js">x</code></pre>' in page
    assert compute("# T\n\n~~~\nx\n~~~~\n")["findings"] == []


def test_fence_marker_inside_fence_is_content():
    st = compute("# T\n\n```\n```\nstill inside\n```")
    # The first fence closes at the next ``` line (empty content); the
    # trailing fence opens and never closes -> finding + second block.
    assert st["counts"]["code_blocks"] == 2
    assert "unclosed_code_fence" in st["findings"]
    assert "<pre><code></code></pre>" in mod.render(st)


# ---------------------------------------------------------- law 4: tables


def test_table_thead_tbody_and_alignment():
    page = render("# T\n\n| a | b | c |\n|---|--:|:-:|\n| 1 | 2 | 3 |")
    assert "<thead><tr><th>a</th>" in page
    assert '<th style="text-align:right">b</th>' in page
    assert '<th style="text-align:center">c</th>' in page
    assert "<tbody><tr><td>1</td>" in page


def test_table_escaped_pipe_is_literal_cell():
    page = render("| a | b |\n|---|---|\n| x \\| y | z |")
    assert "<td>x | y</td>" in page


def test_table_cell_count_mismatch_finding():
    st = compute("# T\n\n| a | b |\n|---|---|\n| 1 | 2 | 3 |")
    assert st["findings"] == ["table.cell_count_mismatch"]
    assert st["rc"] == 1


def test_pipe_row_without_separator_is_paragraph():
    page = render("| just | pipes |")
    assert "<table>" not in page
    assert "<p>| just | pipes |</p>" in page


def test_table_cells_render_inline():
    page = render("| a |\n|---|\n| **b** `c` |")
    assert "<td><strong>b</strong> <code>c</code></td>" in page


# ----------------------------------------------------------- law 5: lists


def test_unordered_and_ordered_lists():
    page = render("# T\n\n- a\n- b\n\n1. x\n2. y")
    assert "<ul><li>a</li><li>b</li></ul>" in page
    assert "<ol><li>x</li><li>y</li></ol>" in page


def test_list_marker_variants_normalise_to_ul():
    page = render("# T\n\n- a\n+ b\n* c")
    assert page.count("<ul>") == 1
    assert "<li>a</li><li>b</li><li>c</li>" in page


def test_two_space_indent_nests_inside_previous_li():
    page = render("- a\n  - deep\n- b")
    assert "<ul><li>a<ul><li>deep</li></ul></li><li>b</li></ul>" in page


def test_kind_switch_at_same_level_restarts_list():
    page = render("# T\n\n- a\n1. b")
    assert page.count("<ul>") == 1 and page.count("<ol>") == 1
    assert page.index("<ul>") < page.index("<ol>")


def test_empty_marker_text_allowed():
    page = render("# T\n\n- \n- b")
    assert "<li></li>" in page


def test_bare_dash_without_space_is_paragraph():
    page = render("# T\n\n-")
    assert "<li>" not in page


# -------------------------------------------------- laws 6-7: quote and hr


def test_blockquote_one_p_per_line():
    page = render("> one\n> two")
    assert "<blockquote><p>one</p><p>two</p></blockquote>" in page


def test_blockquote_content_escaped():
    assert "<blockquote><p>&lt;b&gt;</p></blockquote>" in render("> <b>")


def test_hr_variants():
    for rule in ("---", "***", "___"):
        assert "<hr>" in render(f"\n\n{rule}\n\n")


def test_hr_wins_over_list_marker():
    page = render("# T\n\n---")
    assert "<hr>" in page and "<li>" not in page


# ------------------------------------------------------- law 8: inline


def test_bold_italic_code_inline():
    page = render("**b** *i* `c`")
    assert "<strong>b</strong>" in page
    assert "<em>i</em>" in page
    assert "<code>c</code>" in page


def test_code_span_shields_inner_markup():
    page = render("`a*b_c`")
    assert "<code>a*b_c</code>" in page
    assert "<em>" not in page


def test_raw_html_escaped_never_passed_through():
    page = render("<b>bold?</b> & <i>it</i>")
    assert "&lt;b&gt;bold?&lt;/b&gt;" in page
    assert "<b>" not in page


def test_link_renders_anchor():
    page = render("[docs](https://example.com/d)")
    assert '<a href="https://example.com/d">docs</a>' in page


def test_image_renders_alt_and_lazy():
    page = render("![chart](media/x.svg)")
    assert '<img src="media/x.svg" alt="chart" loading="lazy">' in page


def test_blank_url_renders_literal_no_empty_href():
    page = render("[text]()")
    assert '<a href=""></a>' not in page
    assert "[text]()" in page


# ------------------------------------------- laws 10-12: title, rc, CDN


def test_title_is_first_h1():
    st = compute("# Real Title\n\nbody")
    assert st["title"] == "Real Title"
    assert "<title>Real Title</title>" in mod.render(st)


def test_no_h1_falls_back_to_basename_and_finds():
    st = compute("## only h2\n\nbody", "case_notes.md")
    assert st["title"] == "case_notes.md"
    assert "no_h1" in st["findings"]
    assert st["rc"] == 1


def test_h1_not_first_finding():
    st = compute("## sub\n\n# main")
    assert st["findings"] == ["h1_not_first"]


def test_empty_document_finding():
    st = compute("\n\n   \n")
    assert st["findings"] == ["empty_document"]
    assert st["rc"] == 1


def test_zero_cdn_law_over_page():
    page = render("# T\n\n![i](x.svg)\n\n```py\nx\n```\n\n> q\n\n| a |\n|---|\n| 1 |")
    for banned in ("<script", "<link", "@import", "url("):
        assert banned not in page
    assert "<img" in page  # images allowed, CDN not


def test_house_palette_pinned_in_page():
    page = render("# T")
    for hexv in (mod.C_BG, mod.C_CARD, mod.C_TEXT, mod.C_OBSIDIAN):
        assert hexv in page


def test_print_css_present():
    assert "@media print" in render("# T")
    assert "@page" in render("# T")


# --------------------------------------------- law 13: determinism + counts


def test_determinism_same_bytes_same_sha():
    text = FIXTURE.read_text(encoding="utf-8")
    a = mod.render(compute(text, "f.md"))
    b = mod.render(compute(text, "f.md"))
    assert a == b
    assert hashlib.sha256(a.encode()).hexdigest() == \
        hashlib.sha256(b.encode()).hexdigest()


def test_counts_law():
    st = compute("# T\n\np\n\n- a\n\n| a |\n|---|\n| 1 |\n\n```\nx\n```\n\n> q\n\n![i](x.svg)")
    assert st["counts"] == {
        "headings": 1, "paragraphs": 2, "lists": 1, "tables": 1,
        "code_blocks": 1, "quotes": 1, "images": 1,
    }


def test_json_payload_shape():
    st = compute("# T\n\nbody")
    payload = mod.json_payload(st)
    assert set(payload.keys()) == {
        "schema", "source", "rc", "title", "counts", "findings",
    }
    assert payload["rc"] == 0


def test_state_blocks_not_in_json():
    st = compute("# T")
    assert "blocks" not in mod.json_payload(st)


# ---------------------------------------------------- laws 12-14: main()


def _write(tmp_path: Path, text: str, name: str = "c.md") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_main_rc_zero_clean(tmp_path, capsys):
    p = _write(tmp_path, "# T\n\nbody\n")
    assert mod.main([str(p)]) == 0
    assert "<!DOCTYPE html>" in capsys.readouterr().out


def test_main_rc_one_findings(tmp_path, capsys):
    p = _write(tmp_path, "## sub only\n")
    assert mod.main([str(p)]) == 1
    assert "no_h1" in capsys.readouterr().out


def test_main_rc_two_unreadable(tmp_path, capsys):
    assert mod.main([str(tmp_path / "missing.md")]) == 2
    assert "file_unreadable" in capsys.readouterr().out


def test_main_out_byte_parity_and_parents(tmp_path, capsys):
    p = _write(tmp_path, "# T\n")
    out_path = tmp_path / "deep" / "page.html"
    rc = mod.main([str(p), "--out", str(out_path)])
    captured = capsys.readouterr().out
    assert rc == 0
    assert out_path.read_text(encoding="utf-8") == captured


def test_main_format_json(tmp_path, capsys):
    p = _write(tmp_path, "# T\n")
    mod.main([str(p), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["title"] == "T"


def test_main_format_both(tmp_path, capsys):
    p = _write(tmp_path, "# T\n")
    mod.main([str(p), "--format", "both"])
    out = capsys.readouterr().out
    md_part, json_part = out.split("\n\n{", 1)
    assert md_part.startswith("<!DOCTYPE html>")
    assert json.loads("{" + json_part)["rc"] == 0


def test_main_report_stderr_keys(tmp_path, capsys):
    p = _write(tmp_path, "## sub\n")
    mod.main([str(p), "--report"])
    err = json.loads(capsys.readouterr().err)
    assert set(err.keys()) == {
        "schema", "rc", "title", "counts", "findings", "out",
    }
    assert err["rc"] == 1
    assert err["out"] is None


# ------------------------------------------------------- fixture parity


def test_fixture_parity():
    st = compute(FIXTURE.read_text(encoding="utf-8"),
                 "case_study_md_example.md")
    assert st["rc"] == 0
    assert st["findings"] == []
    assert st["title"] == "Case Study: Retrieval Latency Cut 62% on VexPivot CS-14"
    assert st["counts"] == {
        "headings": 4, "paragraphs": 3, "lists": 2, "tables": 1,
        "code_blocks": 1, "quotes": 1, "images": 1,
    }
    page = mod.render(st)
    assert '<th style="text-align:right">Before</th>' in page
    assert '<th style="text-align:center">After</th>' in page
    assert "<li>deep</li>" not in page  # no nested list in the fixture
    assert '<a href="https://vexpivot.example.com/cs14">production traffic</a>' in page
    assert '<img src="../media/cs14-latency.svg" alt="latency chart" loading="lazy">' in page
    assert "<hr>" in page
    assert 'class="language-python"' in page
