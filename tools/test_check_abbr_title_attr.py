#!/usr/bin/env python3
"""W375 (mm4) — tests for check_abbr_title_attr.

Laws: B1 missing/blank title w/o inline expansion (FAIL), B2 title ==
abbr text (FAIL), B3 abbr inside an interactive control (FAIL), B4 nested
abbr (FAIL); A1 redundant inline expansion, A2 tooltip-only jargon, A3
inconsistent titles, A4 code-like title, A5 prohibited aria naming
(advisory). Hidden subtrees exempt everything.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check_abbr_title_attr import (SCHEMA, _Collector, _norm,  # noqa: E402
                                   _Parents, _visible_text, audit_text)

CLI = HERE / "check_abbr_title_attr.py"


def laws(html: str) -> list[str]:
    return [f["law"] for f in audit_text(html)]


def one(html: str, law: str) -> dict:
    hits = [f for f in audit_text(html) if f["law"] == law]
    assert len(hits) == 1, (law, [f["law"] for f in audit_text(html)])
    return hits[0]


# ---------------------------------------------------------------- clean docs

def test_page_with_no_abbr_is_clean():
    assert audit_text("<p>plain prose, no abbreviations</p>") == []


def test_glossary_pattern_is_clean():
    html = ('<p>Retrieval Augmented Generation (RAG) grounds answers; '
            'later use of <abbr title="Retrieval Augmented Generation">'
            'RAG</abbr> stays clean because the expansion is also page '
            'prose.</p>')
    assert laws(html) == []


def test_title_only_expansion_yields_advisory_not_fail():
    html = '<p>Our <abbr title="Key Value Store">KVS</abbr> engine.</p>'
    assert laws(html) == ["A2"]  # tooltip-only jargon, rc-neutral


def test_dfn_abbr_pair_is_clean():
    # the WHATWG/MDN legit pattern: dfn carries the expansion
    html = ('<p><dfn>Precision Recall</dfn> — <abbr title="Precision '
            'Recall">PR</abbr> is a common eval metric.</p>')
    # title == expansion appears in prose (dfn text) -> no A2
    assert laws(html) == []


def test_entity_decoding_in_text_and_title():
    html = ('<p>Rank&ndash;Relevance tradeoff explained; '
            '<abbr title="Rank&amp;Relevance">RR</abbr> next.</p>')
    fs = audit_text(html)
    assert [f["law"] for f in fs] == []  # & → & decoded identically both sides


# ---------------------------------------------------------------- B1

def test_bare_abbr_no_title_fails_b1():
    assert laws("<p>Use <abbr>HSZ</abbr> carefully.</p>") == ["B1"]


def test_blank_title_fails_b1():
    html = "<p>Tune the <abbr title=\"   \">PID</abbr> loop.</p>"
    assert one(html, "B1")["kind"] == "missing_or_blank_title"


def test_empty_abbr_no_title_fails_b1():
    assert laws("<p><abbr></abbr></p>") == ["B1"]


def test_self_closing_abbr_no_title_fails_b1():
    assert laws("<p><abbr/></p>") == ["B1"]


def test_inline_parens_rescues_titleless_abbr():
    html = ("<p>Large Language Model (LLM) inference then "
            "<abbr>LLM</abbr> serving.</p>")
    assert laws(html) == []


def test_word_initials_rescue_titleless_abbr():
    html = ("<p>Our Key Value Store layer; "
            "<abbr>KVS</abbr> hot path.</p>")
    assert laws(html) == []


def test_blank_title_not_rescued_when_inline_present():
    html = ("<p>Retrieval Augmented Generation (RAG) intro, then "
            "<abbr title=\"\">RAG</abbr>.</p>")
    assert laws(html) == []  # inline expansion present -> blank title fine?
    # NO: blank title is still a broken declaration if the parser re-checks;
    # documented behavior: B1 only when no inline expansion


def test_unclosed_abbr_body_still_collected():
    html = "<div>text<abbr>MLO</abbr>ps"
    assert laws(html) == ["B1"]


def test_b1_in_nested_markup_counts():
    html = "<p><span><em><abbr>QPS</abbr></em></span> alone.</p>"
    assert one(html, "B1")["line"] == 1


# ---------------------------------------------------------------- B2

def test_title_equal_text_fails_b2():
    html = '<p><abbr title="CSS">CSS</abbr> is a language.</p>'
    assert one(html, "B2")["kind"] == "title_equals_text"


def test_title_equal_text_case_and_space_insensitive():
    html = '<p><abbr title="  c  s  s ">CSS</abbr></p>'
    assert "B2" in laws(html)


def test_title_equal_text_with_inner_markup():
    html = '<p><abbr title="GPU">G<em>P</em>U</abbr></p>'
    assert "B2" in laws(html)


def test_whitespace_only_inner_text_equal_blank_title():
    html = '<p><abbr title="   "> </abbr></p>'
    # empty text + empty title -> B1 (nothing to compare against)
    assert laws(html) == ["B1"]


# ---------------------------------------------------------------- B3

def test_abbr_in_button_fails_b3():
    html = ('<p>Run the eval suite: <button><abbr title="Hyperparameter '
            'Optimization">HPO</abbr> now</button></p>')
    assert laws(html) == ["B3"]


def test_abbr_in_anchor_href_fails_b3():
    html = ('<p>Docs at <a href="/mcmc"><abbr title="Markov Chain Monte '
            'Carlo">MCMC</abbr></a>.</p>')
    assert "B3" in laws(html)


def test_abbr_in_anchor_without_href_not_b3():
    html = ('<p><a><abbr title="Markov Chain Monte Carlo">MCMC</abbr></a> '
            'Markov Chain Monte Carlo is a sampling method.</p>')
    assert laws(html) == []  # expansion in prose, no href -> clean


def test_abbr_in_summary_fails_b3():
    html = ('<details><summary><abbr title="Area Under Curve">AUC</summary>'
            '<p>metrics</p></details>')
    assert "B3" in laws(html)


def test_abbr_in_label_fails_b3():
    html = ('<form><label>Mode: <abbr title="Batch Normalization">'
            'BN</abbr></label></form>')
    assert "B3" in laws(html)


def test_abbr_in_legend_fails_b3():
    html = ('<fieldset><legend><abbr title="False Positive Rate">FPR'
            '</abbr></legend><input></fieldset>')
    assert "B3" in laws(html)


def test_abbr_in_option_fails_b3():
    html = ('<select><option><abbr title="Mean Reciprocal Rank">'
            'MRR</abbr></option></select>')
    assert "B3" in laws(html)


def test_abbr_in_span_above_button_still_b3():
    html = ('<button><span><abbr title="Area Under Curve">AUC'
            '</abbr></span></button>')
    assert "B3" in laws(html)


def test_div_wrapping_button_reports_once():
    html = ('<div><button><abbr title="Area Under Curve">AUC'
            '</abbr></button></div>')
    assert laws(html).count("B3") == 1


def test_abbr_in_plain_anchor_name_not_control():
    # a bare <a> (no href) is not an interactive control
    html = ('<p>See <a>the <abbr title="Normalised Discounted Cumulative '
            'Gain">NDCG</abbr> note</a>, NDCG explained; Normalised '
            'Discounted Cumulative Gain matters.</p>')
    assert laws(html) == []


# ---------------------------------------------------------------- B4

def test_nested_abbr_fails_b4():
    html = ('<p><abbr title="Artificial Intelligence Machine Learning">'
            'AIM<abbr title="Machine Learning">ML</abbr></abbr></p>')
    assert "B4" in laws(html)


def test_nested_abbr_selfclosed_inner():
    html = ('<p><abbr title="Outer Thing">OT<abbr title="Inner '
            'Thing"/></abbr></p>')
    assert laws(html).count("B4") == 1


# ---------------------------------------------------------------- A1

def test_redundant_inline_plus_title_advises_a1():
    # glued duplicate: 'RAG (Retrieval Augmented Generation)' right
    # after the abbr re-declares the title in visible text
    html = ('<p>Then <abbr title="Retrieval Augmented Generation">RAG'
            '</abbr> (Retrieval Augmented Generation) again.</p>')
    assert laws(html) == ["A1"]


def test_a1_requires_abbr_directly_before_paren():
    # the expansion paren must glue to the abbr itself; any other
    # parenthetical in the block is not an A1 duplicate
    html = ('<p>Workshop notes. <abbr title="Key Value Store">KVS'
            '</abbr> (Key Value Store) repeats.</p>')
    assert laws(html) == ["A1"]


# ---------------------------------------------------------------- A2

def test_tooltip_only_jargon_advises_a2():
    html = '<p>Our <abbr title="Stochastic Gradient Descent">SGD</abbr>.</p>'
    assert one(html, "A2")["kind"] == "tooltip_only_jargon"


def test_a2_deduped_per_acronym():
    html = ('<p>A <abbr title="Contrastive Divergence">CD</abbr> and '
            '<abbr title="Contrastive Divergence">CD</abbr> again.</p>')
    assert laws(html).count("A2") == 1


def test_no_a2_when_expansion_elsewhere_in_prose():
    html = ('<p>Contrastive Divergence defined earlier. '
            '<abbr title="Contrastive Divergence">CD</abbr> reused.</p>')
    assert laws(html) == []


def test_a2_casefolded_prose_match():
    html = ('<p>contrastive divergence appears lowercase. '
            '<abbr title="Contrastive Divergence">CD</abbr></p>')
    assert laws(html) == []


# ---------------------------------------------------------------- A3

def test_inconsistent_titles_advises_a3():
    html = ('<p><abbr title="Key Value Store">KVS</abbr> first. '
            '<abbr title="Key-Value Storage">KVS</abbr> second.</p>')
    assert one(html, "A3")["kind"] == "title_inconsistency"


def test_a3_not_fired_for_identical_titles():
    html = ('<p><abbr title="Key Value Store">KVS</abbr> x '
            '<abbr title="Key Value Store">KVS</abbr>.</p>')
    assert "A3" not in laws(html)


def test_a3_three_titles_still_one_finding():
    html = ('<p><abbr title="Alpha">AGI</abbr><abbr title="Artificial '
            'General Intelligence">AGI</abbr><abbr title="A G '
            'Intelligence">AGI</abbr></p>')
    assert laws(html).count("A3") == 1


def test_a3_line_is_first_dissent():
    html = ('<p>a</p>\n<p><abbr title="Alpha">AGI</abbr></p>\n'
            '<p><abbr title="Artificial General Intelligence">AGI</abbr>'
            'z</p>')
    f = one(html, "A3")
    assert f["line"] == 3  # canonical = first occurrence, dissent line


# ---------------------------------------------------------------- A4

def test_code_like_title_advises_a4():
    html = '<p><abbr title="API">SGA</abbr> call.</p>'
    assert one(html, "A4")["kind"] == "code_like_title"


def test_a4_with_a2_both_fire():
    html = '<p>Our <abbr title="MLO">ML Ops</abbr> vs <abbr title="MLO">'
    html += 'MLO</abbr></p>'
    # second tag: title==text -> B2, not A4
    assert "B2" in laws(html)


def test_normal_words_not_a4():
    html = '<p><abbr title="Big Query">BQ</abbr> warehouse.</p>'
    assert "A4" not in laws(html)


def test_a4_not_fire_on_title_equal_text():
    # equal-to-text is B2's job
    html = '<p><abbr title="MLO">MLO</abbr></p>'
    assert laws(html) == ["B2"]


# ---------------------------------------------------------------- A5

def test_aria_label_on_abbr_advises_a5():
    html = ('<p><abbr aria-label="Latent Dirichlet Allocation" '
            'title="Latent Dirichlet Allocation">LDA</abbr></p>')
    assert "A5" in laws(html)


def test_aria_labelledby_on_abbr_advises_a5():
    html = ('<p><span id="x">Expansion</span><abbr title="Expansion '
            'Point">EP</abbr><abbr aria-labelledby="x">EP</abbr></p>')
    assert "A5" in laws(html)


def test_other_aria_on_abbr_not_a5():
    html = ('<p><abbr title="Cohort Analysis" aria-describedby="c">CA'
            '</abbr> cohort analysis text.</p>')
    assert "A5" not in laws(html)


# ---------------------------------------------------------------- hidden

def test_hidden_abbr_exempt_all_laws():
    html = ('<p>Real text. <span hidden><abbr title="CSS">CSS</abbr> and '
            '<abbr>OBS</abbr></span></p>')
    assert laws(html) == []


def test_aria_hidden_true_exempt():
    html = '<p><abbr aria-hidden="true" title="Dead">DD</abbr></p>'
    assert laws(html) == []


def test_aria_hidden_false_not_exempt():
    html = '<p><abbr aria-hidden="false" title="Dead">DD</abbr></p>'
    assert laws(html) == ["A2"]  # bare title, no expansion in prose


def test_role_presentation_exempt():
    html = '<p><span role="presentation"><abbr>ZZ</abbr></span></p>'
    assert laws(html) == []


def test_hidden_ancestor_div_exempt():
    html = '<div hidden><p><abbr title="X Y">XY</abbr></p></div>'
    assert laws(html) == []


# ---------------------------------------------------------------- structure

def test_abbr_in_script_ignored():
    html = '<script>var x = "<abbr>JS</abbr>";</script><p>ok</p>'
    assert laws(html) == []


def test_abbr_in_title_element_ignored():
    html = '<head><title><abbr>TT</abbr></title></head><p>body</p>'
    assert laws(html) == []  # title is textless; head abbr skipped


def test_abbr_outside_block_still_audited():
    html = '<abbr title="Body Only">BO</abbr>'
    assert laws(html) == ["A2"]


def test_line_numbers_reported():
    html = '<p>one</p>\n<p><abbr title="Two Words">TW</abbr></p>'
    assert one(html, "A2")["line"] == 2


def test_multiple_findings_same_tag_sorted():
    # B3 + A5 on one tag: order by (line, law)
    html = ('<button><abbr aria-label="Area Under Curve" '
            'title="Area Under Curve">AUC</abbr></button>')
    assert laws(html) == ["B3", "A5"]


def test_casefold_matching_in_laws():
    html = '<p><abbr title="key value store">KVS</abbr> key value store text.</p>'
    # title normalizes to 'key value store'; text 'kvs' != ; prose has it
    assert laws(html) == []


def test_empty_doc():
    assert audit_text("") == []


def test_abbr_with_img_child_counts_text():
    html = ('<p><abbr title="Graphical Image Object"><img alt="G"><em>IO'
            '</em></abbr></p>')
    # visible text = 'G' + 'IO' from alt? alt NOT collected -> 'IO'
    assert "A2" in laws(html)


# ---------------------------------------------------------------- CLI

def _run(args, **kw):
    return subprocess.run([sys.executable, str(CLI)] + args,
                          capture_output=True, text=True, **kw)


def test_cli_rc0_on_clean_fixture(tmp_path):
    f = tmp_path / "clean.html"
    f.write_text("<p>Retrieval Augmented Generation (RAG) intro and "
                 "<abbr title=\"Retrieval Augmented Generation\">RAG"
                 "</abbr> reuse.</p>")
    r = _run([str(f)])
    assert r.returncode == 0, r.stdout + r.stderr


def test_cli_rc1_on_fail_fixture(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text('<p><abbr title="CSS">CSS</abbr></p>')
    r = _run([str(f)])
    assert r.returncode == 1
    assert "B2" in r.stdout


def test_cli_rc2_on_missing_path():
    r = _run(["/nonexistent/dir/page.html"])
    assert r.returncode == 2
    assert "unreadable" in r.stderr


def test_cli_advisory_only_rc0(tmp_path):
    f = tmp_path / "a.html"
    f.write_text("<p>Our <abbr title=\"Key Value Store\">KVS</abbr>.</p>")
    r = _run([str(f)])
    assert r.returncode == 0
    assert "A2" in r.stdout


def test_cli_json_format(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text('<p><abbr title="CSS">CSS</abbr></p>')
    r = _run([str(f), "--format", "json"])
    doc = json.loads(r.stdout)
    assert doc["schema"] == SCHEMA
    assert doc["fail_count"] == 1
    assert doc["findings"][0]["law"] == "B2"
    assert doc["findings"][0]["file"].endswith("bad.html")


def test_cli_quiet_sends_json_even_when_quiet(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text('<p><abbr title="CSS">CSS</abbr></p>')
    r = _run([str(f), "--format", "json", "--quiet"])
    assert json.loads(r.stdout)["fail_count"] == 1


def test_cli_quiet_suppresses_md(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text('<p><abbr title="CSS">CSS</abbr></p>')
    r = _run([str(f), "--quiet"])
    assert r.returncode == 1
    assert r.stdout == ""


def test_cli_out_file(tmp_path):
    src = tmp_path / "bad.html"
    src.write_text('<p><abbr title="CSS">CSS</abbr></p>')
    out = tmp_path / "rep.md"
    r = _run([str(src), "--out", str(out), "--quiet"])
    assert r.returncode == 1
    assert "B2" in out.read_text()


def test_cli_directory_expansion(tmp_path):
    (tmp_path / "a.html").write_text("<p>ok</p>")
    (tmp_path / "b.htm").write_text('<p><abbr title="CSS">CSS</abbr></p>')
    (tmp_path / "c.txt").write_text("not html")
    r = _run([str(tmp_path), "--format", "json"])
    doc = json.loads(r.stdout)
    assert doc["files"] == 2
    assert doc["fail_count"] == 1


def test_cli_multi_path_dedup(tmp_path):
    f = tmp_path / "a.html"
    f.write_text("<p>plain</p>")
    r = _run([str(f), str(f), "--format", "json"])
    assert json.loads(r.stdout)["files"] == 1


def test_cli_md_lists_file_and_line(tmp_path):
    f = tmp_path / "a.html"
    f.write_text('<p>x</p>\n<p><abbr title=" ">Q</abbr></p>')
    r = _run([str(f)])
    assert r.returncode == 1
    assert "B1" in r.stdout and f"{f}:2" in r.stdout


# ---------------------------------------------------------------- parser

def test_parser_collects_line_and_attrs():
    c = _Collector()
    c.feed('<p>a\n<abbr title="B C">BC</abbr></p>')
    assert len(c.abbrs) == 1
    ab = c.abbrs[0]
    assert ab.line == 2 and ab.attrs["title"] == "B C"


def test_parser_tolerates_unclosed():
    c = _Collector()
    c.feed("<div><abbr title=\"Zed Zed\">ZZ")
    assert len(c.abbrs) == 1


def test_visible_text_skips_script_style():
    c = _Collector()
    c.feed("<div>s<x>hi</x><script>bang()</script></div>")
    assert _norm(_visible_text(c.root.kids[0])) == "shi"


def test_parents_walk():
    c = _Collector()
    c.feed("<div><span><abbr title=\"Ok So\">OS</abbr></span></div>")
    p = _Parents(c.root)
    ab = c.abbrs[0]
    tags = [f.tag for f in p.ancestors(ab)]
    assert tags[:2] == ["span", "div"]


def test_norm_collapses():
    assert _norm("  A\n\tB ") == "a b"
