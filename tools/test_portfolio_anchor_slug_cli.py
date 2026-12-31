"""Tests for tools/portfolio_anchor_slug_cli.py (mm4 W379).

Every test is a BEHAVIOUR pin against the documented laws: slugs, the four
WHATWG fragment passes, S1-S4 errors, A1-A4 advisories, rc codes, sort
determinism, collection. tmp_path fixtures only.
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_anchor_slug_cli as mod  # noqa: E402


def one(html: str) -> dict:
    return mod.audit_text("page.html", html)


def laws(res: dict) -> list[str]:
    return [f["law"] for f in res["findings"]]


def advs(res: dict) -> list[str]:
    return [a["law"] for a in res["advisories"]]


# --------------------------------------------------------------------------
# slug() — the GitHub-slugger law itself
# --------------------------------------------------------------------------

def test_slug_basic():
    assert mod.slug("Hello, World!") == "hello-world"
    assert mod.slug("  Deep   Dive  ") == "deep-dive"
    assert mod.slug("R&D: 2026") == "rd-2026"


def test_slug_unicode_and_nfkc():
    assert mod.slug("Über Cohort") == "über-cohort"
    # NFKC folds ligature/width before stripping
    assert mod.slug("Aｂ") == "ab"


def test_slug_punctuation_only_is_empty():
    assert mod.slug("!!!") == ""


def test_fold_strips_and_lowercases():
    assert mod.fold(" Intro ") == "intro"
    assert mod.fold("A\tB") == "a\tb"  # inner whitespace is NOT folded away


# --------------------------------------------------------------------------
# S1 duplicate_id
# --------------------------------------------------------------------------

def test_s1_exact_duplicate_id():
    res = one('<h2 id="a">A</h2><h2 id="a">B</h2>')
    assert "S1" in laws(res)
    dup = [f for f in res["findings"] if f["law"] == "S1"][0]
    assert "wins every fragment" in dup["detail"]

def test_s1_line_points_at_second_definition():
    res = one('<div id="x"></div>\n<div id="x"></div>')
    s1 = [f for f in res["findings"] if f["law"] == "S1"]
    assert len(s1) == 1 and s1[0]["line"] == 2


def test_no_s1_for_single_id():
    assert "S1" not in laws(one('<h2 id="a">A</h2><a href="#a">x</a>'))


# --------------------------------------------------------------------------
# S2 case-variant duplicate ids (the invisible-to-w305 class)
# --------------------------------------------------------------------------

def test_s2_case_variant_pair():
    res = one('<h2 id="Intro">a</h2><h3 id="intro">b</h3>')
    assert "S2" in laws(res)
    assert res["census"]["case_variant_pairs"] == 1


def test_s2_whitespace_variant():
    res = one('<div id=" a"></div><div id="a"></div>')
    assert "S2" in laws(res)


def test_exact_dup_is_s1_not_s2():
    res = one('<div id="a"></div><div id="a"></div>')
    assert "S1" in laws(res) and "S2" not in laws(res)


# --------------------------------------------------------------------------
# S3 heading slug collision
# --------------------------------------------------------------------------

def test_s3_same_text_headings():
    res = one("<h2>Overview</h2><h2>Overview</h2>")
    assert "S3" in laws(res)
    assert "overview" in res["findings"][0]["detail"]


def test_s3_punctuation_drift_collides():
    res = one("<h2>Deep Dive</h2><h3>Deep dive!</h3>")
    assert "S3" in laws(res)


def test_s3_explicit_id_matches_other_heading_slug():
    res = one('<h2>Setup</h2><h3 id="setup">Run</h3>')
    assert "S3" in laws(res)


def test_own_id_equal_own_slug_is_not_s3():
    res = one('<h2 id="setup">Setup</h2>')
    assert "S3" not in laws(res)


def test_no_s3_without_headings():
    assert "S3" not in laws(one('<p id="a">x</p><p id="b">y</p>'))


# --------------------------------------------------------------------------
# A2 heading without id
# --------------------------------------------------------------------------

def test_a2_idless_heading():
    res = one("<h2>Methodology</h2>")
    assert "A2" in advs(res)
    assert "slugger" in res["advisories"][0]["detail"]


def test_a2_not_for_empty_heading():
    assert "A2" not in advs(one("<h2></h2>"))


def test_a2_not_for_heading_with_id():
    res = one('<h2 id="m">Methodology</h2><a href="#m">l</a>')
    assert "A2" not in advs(res)


# --------------------------------------------------------------------------
# S4 broken in-page fragment
# --------------------------------------------------------------------------

def test_s4_missing_target():
    res = one('<h2 id="a">A</h2><a href="#b">x</a>')
    assert "S4" in laws(res)
    assert "dead-ends" in res["findings"][0]["detail"]


def test_s4_resolves_case_insensitive_as_a1_not_s4():
    res = one('<h2 id="Intro">A</h2><a href="#intro">x</a>')
    assert "S4" not in laws(res)
    assert "A1" in advs(res)


def test_s4_legacy_name_target_resolves():
    res = one('<a name="old">o</a><a href="#old">x</a>')
    assert "S4" not in laws(res)


def test_s4_percent_encoded_fragment():
    res = one('<div id="a b"></div><a href="#a%20b">x</a>')
    assert "S4" not in laws(res)


def test_s4_query_before_fragment_stripped():
    res = one('<div id="sec"></div><a href="?utm=1#sec">x</a>')
    assert "S4" not in laws(res)
    assert res["census"]["in_page_refs"] == 1


def test_s4_any_element_id_counts():
    res = one('<span id="s">z</span><a href="#s">x</a>')
    assert "S4" not in laws(res)


# --------------------------------------------------------------------------
# skips and classification census
# --------------------------------------------------------------------------

def test_bare_hash_skipped():
    res = one('<a href="#">top</a>')
    assert "S4" not in laws(res)
    assert res["census"]["in_page_refs"] == 1


def test_top_and_html_resolve_to_body():
    res = one('<a href="#top">t</a><a href="#Top">T</a><a href="#HTML">h</a>')
    assert "S4" not in laws(res)


def test_file_qualified_not_scored():
    res = one('<a href="other.html#frag">x</a>')
    assert "S4" not in laws(res)
    assert res["census"]["file_qualified_refs"] == 1


def test_external_and_mailto_not_scored():
    res = one('<a href="https://x.dev#f">e</a>'
              '<a href="mailto:a@b.c#f">m</a>'
              '<a href="//cdn.dev#f">p</a>')
    assert "S4" not in laws(res)
    assert res["census"]["external_refs"] == 3


def test_ids_inside_script_and_template_inert():
    res = one('<script>var h = "<h2 id=&quot;fake&quot;>x</h2>";</script>'
              '<template><h2 id="tpl">t</h2></template>'
              '<a href="#fake">f</a><a href="#tpl">t</a>')
    assert laws(res) == ["S4", "S4"]
    assert res["census"]["ids"] == 0


# --------------------------------------------------------------------------
# A1 / A3 / A4 advisories
# --------------------------------------------------------------------------

def test_a1_names_the_back_compat_pass():
    res = one('<h2 id="Camel">a</h2><a href="#camel">l</a>')
    a1 = res["advisories"][0]
    assert a1["law"] == "A1" and "Camel" in a1["detail"]


def test_a3_empty_and_ws_id():
    res = one('<div id=""></div><div id="  "></div>')
    assert advs(res) == ["A3", "A3"]


def test_a4_legacy_name():
    res = one('<a name="x">x</a>')
    assert "A4" in advs(res)


# --------------------------------------------------------------------------
# parser robustness / HTML semantics
# --------------------------------------------------------------------------

def test_uppercase_tags_and_unquoted_attrs():
    res = one('<H2 ID=sec>Sec</H2><A HREF=#sec>l</A>')
    assert "S4" not in laws(res)


def test_single_quoted_id():
    res = one("<div id='q'></div><a href='#q'>x</a>")
    assert "S4" not in laws(res)


def test_entity_unescaped_fragment():
    res = one('<div id="a&b"></div><a href="#a&amp;b">x</a>')
    assert "S4" not in laws(res)


def test_heading_text_excludes_children_tags():
    res = one("<h2>Eval <em>Report</em> 2026</h2><h3>Eval Report 2026</h3>")
    s3 = [f for f in res["findings"] if f["law"] == "S3"]
    assert len(s3) == 1 and "eval-report-2026" in s3[0]["detail"]


def test_implicit_heading_close_at_next_heading():
    res = one("<h2>A<h2>B")  # malformed nesting: both still counted
    assert res["census"]["headings"] == 2


def test_unclosed_heading_at_eof_counted():
    res = one("<h2>Dangling")
    assert res["census"]["headings"] == 1


def test_nbsp_in_heading_text():
    res = one("<h2>a&nbsp;b</h2><h3>a&nbsp;b</h3>")
    assert "S3" in laws(res)


# --------------------------------------------------------------------------
# rc codes + report shape
# --------------------------------------------------------------------------

def test_rc_zero_on_clean_page():
    res = one('<h2 id="a">A</h2><a href="#a">l</a>')
    assert mod.compute_rc(res) == 0


def test_rc_one_on_findings():
    assert mod.compute_rc(one('<a href="#nope">x</a>')) == 1


def test_rc_one_on_advisories_only_with_strict():
    res = one("<h2>No id</h2>")
    assert not res["findings"] and res["advisories"]
    assert mod.compute_rc(res) == 0
    assert mod.compute_rc(res, strict_advisories=True) == 1


# --------------------------------------------------------------------------
# corpus plumbing (tmp_path only)
# --------------------------------------------------------------------------

def test_rc_two_on_missing_root(tmp_path):
    report = mod.audit_paths([str(tmp_path / "nope.html")])
    assert mod.compute_rc(report) == 2
    assert report["input_errors"]


def test_rc_two_on_empty_directory(tmp_path):
    assert mod.compute_rc(mod.audit_paths([str(tmp_path)])) == 2


def test_directory_collection_and_exclude(tmp_path):
    bad = '<h2 id="x">A</h2><h2 id="x">B</h2><a href="#zz">l</a>'
    (tmp_path / "a.html").write_text(bad, encoding="utf-8")
    (tmp_path / "b.htm").write_text(bad, encoding="utf-8")
    sub = tmp_path / "vendor"
    sub.mkdir()
    (sub / "c.html").write_text(bad, encoding="utf-8")
    default = mod.audit_paths([str(tmp_path)])
    assert default["pages_collected"] == 3
    assert default["law_counts"]["S1"] == 3
    narrow = mod.audit_paths([str(tmp_path)], pattern="*.htm")
    assert narrow["pages_collected"] == 1
    cut = mod.audit_paths([str(tmp_path)], excludes=["vendor"])
    assert cut["pages_collected"] == 2


def test_findings_sorted_deterministically(tmp_path):
    page = '<h2 id="d">A</h2><h2 id="d">B</h2><a href="#gone">l</a>'
    for name in ("z.html", "a.html"):
        (tmp_path / name).write_text(page, encoding="utf-8")
    report = mod.audit_paths([str(tmp_path)])
    files = [f["file"] for f in report["findings"]]
    assert files == sorted(files)
    again = mod.audit_paths([str(tmp_path)])
    assert json.dumps(report, sort_keys=True) == json.dumps(again,
                                                            sort_keys=True)


def test_census_sums_across_pages(tmp_path):
    (tmp_path / "p.html").write_text('<h2 id="x">A</h2><h2 id="x">B</h2>'
                                     "<h3>C</h3>", encoding="utf-8")
    (tmp_path / "q.html").write_text('<div id="k"></div>', encoding="utf-8")
    report = mod.audit_paths([str(tmp_path)])
    assert report["census"]["ids"] == 3
    assert report["census"]["headings"] == 3


# --------------------------------------------------------------------------
# render / CLI surface
# --------------------------------------------------------------------------

def test_render_md_contains_tables():
    res = one('<h2 id="a">A</h2><h2 id="a">B</h2><h3>Orphan</h3>')
    md = mod.render_md(res, ["p"])
    assert "## Findings" in md and "## Advisories" in md
    assert "| `S1` |" in md and "| `A2` |" in md


def test_render_md_clean():
    res = one('<h2 id="a">A</h2><a href="#a">l</a>')
    md = mod.render_md(res, ["p"])
    assert "PASS" in md and "## Findings" not in md


def test_json_report_serialisable():
    res = one('<a href="#void">x</a>')
    json.dumps(res)  # must not raise
    assert res["schema"] == mod.SCHEMA


def test_max_examples_caps_table():
    rows = []
    for i in range(10):
        rows.append(f'<div id="d{i}"></div><div id="d{i}"></div>')
    res = one("".join(rows))
    md = mod.render_md(res, ["p"], max_examples=2)
    assert "more |" in md


def test_cli_main_rc_and_quiet(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text('<a href="#gone">broken</a>', encoding="utf-8")
    rc = mod.main([str(page), "--quiet"])
    assert rc == 1
    assert capsys.readouterr().err == ""


def test_cli_json_out(tmp_path):
    page = tmp_path / "p.html"
    page.write_text('<div id="x"></div><div id="x"></div>', encoding="utf-8")
    out = tmp_path / "r.json"
    rc = mod.main([str(page), "--format", "json", "--json-out", str(out),
                   "--quiet", "--out", str(tmp_path / "r.md")])
    assert rc == 1
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["law_counts"]["S1"] == 1


def test_cli_version():
    rc = subprocess.run([sys.executable,
                         str(Path(__file__).resolve().parent
                             / "portfolio_anchor_slug_cli.py"), "--version"],
                        capture_output=True, text=True)
    assert rc.returncode == 0 and rc.stdout.strip() == mod.VERSION
