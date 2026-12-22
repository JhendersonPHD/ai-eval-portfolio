#!/usr/bin/env python3
"""test_build_case_study_filter_index.py — the fourteen laws of wave 330.

Every law of ``build_case_study_filter_index.py`` (JSON -> HTML case-study
tag filter index) is pinned here: schema/structural rc 2, slug/title/tag/
summary/url/year findings, the CSS-only filter structure (radio per tag +
generated sibling-selector rules + cfi-t-N card classes + zero JS), the
zero-CDN and escape laws, document order (cards + first-appearance tag
bar), rc 0/1/2, determinism, CLI byte parity + formats + --report, the
committed fixture's parity, and the print rules.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "build_case_study_filter_index.py")
FIXTURE = os.path.join(HERE, "case_study_filter_index_example.json")


def _load():
    spec = importlib.util.spec_from_file_location("bcfi", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


def run_cli(*args):
    return subprocess.run([sys.executable, TOOL, *args],
                          capture_output=True, text=True)


def manifest(studies, title="T"):
    return json.dumps({"schema": MOD.SCHEMA, "title": title,
                       "studies": studies})


def good_study(**over):
    s = {"slug": "cs-1", "title": "Study One", "tags": ["rag"],
         "summary": "s", "url": "https://ex.invalid/a", "year": 2026}
    s.update(over)
    return s


def state_for(text):
    return MOD.compute(text, "mem.json")


def page_for(studies, title="T"):
    st = state_for(manifest(studies, title))
    return MOD.render(st), st


# ------------------------------------------------- law 1-2: schema, rc 2


def test_law1_bad_schema_rc2():
    st = state_for(json.dumps({"schema": "other", "studies": []}))
    assert st["rc"] == 2 and "bad_schema" in st["findings"]


def test_law1_non_dict_rc2():
    st = state_for("[1,2]")
    assert st["rc"] == 2 and "bad_schema" in st["findings"]


def test_law2_bad_json_rc2():
    st = state_for("{oops")
    assert st["rc"] == 2 and "bad_json" in st["findings"]


def test_law2_bad_studies_empty():
    st = state_for(manifest([]))
    assert st["rc"] == 2 and "bad_studies" in st["findings"]


def test_law2_bad_studies_over_cap():
    st = state_for(manifest([good_study(slug=f"cs-{i}")
                             for i in range(MOD.MAX_STUDIES + 1)]))
    assert st["rc"] == 2 and "bad_studies" in st["findings"]


def test_law2_non_list_studies():
    st = state_for(manifest({"a": 1}))
    assert st["rc"] == 2 and "bad_studies" in st["findings"]


def test_law2_non_dict_entry_finding():
    st = state_for(manifest([good_study(), "nope"]))
    assert st["rc"] == 1 and "bad_study_entry" in st["findings"]
    assert st["counts"]["studies"] == 1


def test_law13_cli_unreadable_rc2(tmp_path):
    r = run_cli(str(tmp_path / "missing.json"))
    assert r.returncode == 2 and "file_unreadable" in r.stderr


def test_law13_cli_bad_json_rc2(tmp_path):
    p = tmp_path / "m.json"
    p.write_text("{oops")
    r = run_cli(str(p))
    assert r.returncode == 2


# --------------------------------------------------------- law 3: slug


def test_law3_bad_slug_finding():
    st = state_for(manifest([good_study(slug="Bad Slug!")]))
    assert st["rc"] == 1 and "study[0].bad_slug" in st["findings"]


def test_law3_slug_too_long():
    st = state_for(manifest([good_study(slug="a" * 81)]))
    assert "study[0].bad_slug" in st["findings"]


def test_law3_duplicate_slug_finding():
    st = state_for(manifest([good_study(slug="dup"),
                             good_study(slug="dup", title="Two")]))
    assert st["rc"] == 1
    assert "study[1].duplicate_slug" in st["findings"]
    assert st["counts"]["cards"] == 2  # both still render


# -------------------------------------------------------- law 4: title


def test_law4_empty_title_finding():
    st = state_for(manifest([good_study(title="   ")]))
    assert "study[0].empty_title" in st["findings"]


def test_law4_title_too_long_finding():
    st = state_for(manifest([good_study(title="t" * 121)]))
    assert "study[0].title_too_long" in st["findings"]


def test_law4_page_title_falls_back_to_source(tmp_path):
    p = tmp_path / "my-manifest.json"
    p.write_text(manifest([good_study()], title="  "))
    st = MOD.compute(p.read_text(), str(p))
    assert st["title"] == "my-manifest.json"


# --------------------------------------------------------- law 5: tags


def test_law5_tag_normalization_lowercase_strip_dedupe():
    st = state_for(manifest([good_study(tags=[" RAG ", "rag", "Eval"])]))
    assert st["studies"][0]["tags"] == ["rag", "eval"]


def test_law5_tag_charset_finding():
    st = state_for(manifest([good_study(tags=["ok", "not ok!"])]))
    assert "study[0].tag.charset" in st["findings"]
    assert st["studies"][0]["tags"] == ["ok"]


def test_law5_tag_count_cap():
    st = state_for(manifest([good_study(tags=[f"t{i}" for i in range(9)])]))
    assert "study[0].tag_count" in st["findings"]


def test_law5_no_tags_finding():
    st = state_for(manifest([good_study(tags=[])]))
    assert "study[0].no_tags" in st["findings"]


def test_law5_tag_not_list_finding():
    st = state_for(manifest([good_study(tags="rag")]))
    assert "study[0].tag_not_list" in st["findings"]


def test_law5_tag_not_string_finding():
    st = state_for(manifest([good_study(tags=["rag", 5])]))
    assert "study[0].tag_not_string" in st["findings"]


def test_law5_tag_bar_first_appearance_not_sorted():
    studies = [good_study(slug="a", tags=["zeta", "alpha"]),
               good_study(slug="b", tags=["alpha", "mid"])]
    _, st = page_for(studies)
    assert st["tags"] == ["zeta", "alpha", "mid"]  # never sorted


def test_law6_summary_too_long_finding():
    st = state_for(manifest([good_study(summary="x" * 241)]))
    assert "study[0].summary_too_long" in st["findings"]
    assert len(st["studies"][0]["summary"]) == 241  # advisory, full render


def test_law7_bad_url_finding():
    st = state_for(manifest([good_study(url="ftp://ex.invalid/a")]))
    assert "study[0].bad_url" in st["findings"]
    assert st["studies"][0]["url"] == ""  # dropped -> no link


def test_law7_url_too_long_finding():
    st = state_for(manifest([good_study(url="https://ex.invalid/" + "p" * 300)]))
    assert "study[0].bad_url" in st["findings"]


def test_law7_url_optional():
    s = good_study()
    del s["url"]
    st = state_for(manifest([s]))
    assert st["rc"] == 0 and st["studies"][0]["url"] == ""


def test_law8_bad_year_finding():
    for bad in ["2026", True, 1899, 2101]:
        st = state_for(manifest([good_study(year=bad)]))
        assert "study[0].bad_year" in st["findings"], bad
        assert st["studies"][0]["year"] is None


def test_law8_year_none_is_clean():
    s = good_study()
    del s["year"]
    assert state_for(manifest([s]))["rc"] == 0


# ------------------------------------------------- law 9: CSS filter


def test_law9_radio_per_tag_plus_all_checked():
    studies = [good_study(slug="a", tags=["t1", "t2"]),
               good_study(slug="b", tags=["t2"])]
    page, st = page_for(studies)
    assert page.count('type="radio" name="cfi-tag"') == len(st["tags"]) + 1
    assert page.count('type="radio" name="cfi-tag"') == 3  # t1, t2, all
    assert 'id="cfi-all" checked' in page
    for i, t in enumerate(st["tags"]):
        assert f'id="cfi-t-{i}"' in page
        assert f'<label for="cfi-t-{i}">{t}</label>' in page


def test_law9_generated_sibling_rules():
    page, st = page_for([good_study(tags=["t1", "t2"])])
    for i in range(len(st["tags"])):
        assert (f"#cfi-t-{i}:checked ~ main .card:not(.cfi-t-{i})"
                "{display:none}") in page
        assert (f"#cfi-t-{i}:checked ~ main label[for=cfi-t-{i}]") in page


def test_law9_cards_carry_tag_classes():
    page, st = page_for([good_study(tags=["t1", "t2"]),
                         good_study(slug="b", tags=["t1"])])
    assert '<article class="card cfi-t-0 cfi-t-1">' in page
    assert '<article class="card cfi-t-0">' in page


def test_law9_zero_javascript():
    page, _ = page_for([good_study(tags=["t1"])])
    assert "<script" not in page
    assert "onclick" not in page
    assert "javascript:" not in page


# ------------------------------------------------- laws 10-12: page


def test_law10_zero_cdn():
    page, _ = page_for([good_study(tags=["t1"])])
    for tok in ("<script", "<link", "@import", "url("):
        assert tok not in page


def test_law11_escape_everywhere():
    page, _ = page_for([good_study(
        title='<b>bold</b> & "quotes"',
        summary="a & b < c",
        url='https://ex.invalid/"q"')])
    assert "&lt;b&gt;bold&lt;/b&gt;" in page
    assert "&amp;" in page and "<b>bold</b>" not in page
    assert "a &amp; b &lt; c" in page
    assert 'href="https://ex.invalid/&quot;q&quot;"' in page


def test_law11_page_title_escaped():
    page, _ = page_for([good_study()], title="<em>Evil</em>")
    assert "<title>&lt;em&gt;Evil&lt;/em&gt;</title>" in page


def test_law12_cards_document_order():
    page, _ = page_for([good_study(slug="z-first"),
                        good_study(slug="a-second")])
    assert page.index("z-first") < page.index("a-second")


def test_law12_findings_section_trails_cards():
    page, _ = page_for([good_study(slug="a"),
                        good_study(slug="b", tags=[])])
    assert page.index("</article>") < page.index('class="cfi-findings"')


def test_law12_no_findings_section_when_clean():
    page, _ = page_for([good_study()])
    assert '<section class="cfi-findings"' not in page


def test_counts_law():
    st = state_for(manifest([good_study(tags=["t1", "t2"]),
                             good_study(slug="b", tags=["t2"])]))
    assert st["counts"] == {"studies": 2, "tags": 2, "cards": 2}


def test_law14_determinism():
    text = manifest([good_study(tags=["t1", "t2"]),
                     good_study(slug="b", tags=["t1"])])
    a = MOD.render(state_for(text))
    b = MOD.render(state_for(text))
    assert a == b
    assert hashlib.sha256(a.encode()).hexdigest() == \
        hashlib.sha256(MOD.render(state_for(text)).encode()).hexdigest()


def test_print_rules():
    page, _ = page_for([good_study()])
    assert "@media print" in page and "@page{margin:18mm 16mm;}" in page


def test_generator_meta():
    page, _ = page_for([good_study()])
    assert f'<meta name="generator" content="{MOD.GENERATOR}">' in page


# ---------------------------------------------------- CLI + fixture


def test_cli_clean_rc0_and_out_parity(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(manifest([good_study(tags=["t1"])]))
    r = run_cli(str(p))
    assert r.returncode == 0
    out = tmp_path / "o.html"
    r2 = run_cli(str(p), "--out", str(out))
    assert r2.returncode == 0
    assert out.read_text() == r.stdout

def test_cli_findings_rc1(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(manifest([good_study(tags=[])]))
    r = run_cli(str(p))
    assert r.returncode == 1 and "study[0].no_tags" in r.stdout


def test_cli_format_json(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(manifest([good_study()]))
    r = run_cli(str(p), "--format", "json")
    env = json.loads(r.stdout)
    assert env["rc"] == 0 and env["counts"]["cards"] == 1
    assert "<html" not in r.stdout


def test_cli_format_both(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(manifest([good_study()]))
    r = run_cli(str(p), "--format", "both")
    assert r.stdout.startswith("<!DOCTYPE html>")
    env = json.loads(r.stdout.split("</html>\n", 1)[1].lstrip("\n"))
    assert env["schema"] == MOD.SCHEMA


def test_cli_report_stderr(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(manifest([good_study()]))
    r = run_cli(str(p), "--report")
    env = json.loads(r.stderr)
    assert env["rc"] == 0 and env["findings"] == []


def test_cli_json_payload_roundtrip(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(manifest([good_study(tags=["t1", "t2"])]))
    r = run_cli(str(p), "--format", "json")
    env = json.loads(r.stdout)
    assert env["tags"] == ["t1", "t2"]
    assert env["studies"][0]["tags"] == ["t1", "t2"]


def test_fixture_clean_parity():
    text = open(FIXTURE, encoding="utf-8").read()
    st = MOD.compute(text, FIXTURE)
    assert st["rc"] == 0 and st["findings"] == []
    assert st["counts"] == {"studies": 4, "tags": 9, "cards": 4}
    assert st["tags"][0] == "rag"  # first-appearance order
    page = MOD.render(st)
    assert page.count("<article") == 4
    assert page.count('type="radio" name="cfi-tag"') == 10  # 9 tags + all
    r = run_cli(FIXTURE)
    assert r.returncode == 0 and r.stdout == page
