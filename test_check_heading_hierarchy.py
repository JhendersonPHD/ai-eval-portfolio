"""W369 pins — heading-hierarchy skip-level auditor (check_heading_hierarchy.py)."""

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_heading_hierarchy.py"
FIX = HERE / "tools" / "check_heading_hierarchy_examples"


def _load():
    spec = importlib.util.spec_from_file_location("hh", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HH = _load()

CLEAN = """# Clean Doc

Intro text.

## Section

### Sub

Body.

## Another

Tail.
"""


def _law(res, code):
    return [f for f in res["findings"] if f["law"] == code]


def test_p1_clean_corpus_rc0_census_exact():
    res = HH.check([("clean.md", CLEAN)])
    assert res["census"] == {
        "docs_total": 1, "headings_total": 4, "h1_total": 1,
        "multiple_h1_docs": 0, "skipped_levels": 0, "empty_slugs": 0,
        "duplicate_slugs": 0, "findings": 0, "advisories": 0}
    assert res["findings"] == [] and res["by_law"] == {}


def test_p2_multiple_h1_fires():
    res = HH.check([("m.md", "# A\n\n# B\n")])
    assert res["census"]["multiple_h1_docs"] == 1
    ms = _law(res, "M1")
    assert len(ms) == 1 and ms[0]["line"] == 3 and ms[0]["stat"] == "B"


def test_p3_three_h1_two_findings():
    res = HH.check([("m.md", "# A\n\n# B\n\n# C\n")])
    ms = _law(res, "M1")
    assert [f["line"] for f in ms] == [3, 5]
    assert res["census"]["h1_total"] == 3


def test_p4_skip_and_descent():
    res = HH.check([("m.md", "# A\n\n### C\n\n## B\n")])
    ss = _law(res, "S1")
    assert len(ss) == 1 and ss[0]["line"] == 3 and ss[0]["stat"] == "H1->H3"
    assert HH.check([("m.md", "# A\n\n## B\n")])["census"]["skipped_levels"] == 0


def test_p5_first_heading_level():
    # implicit start level 1: a first H2 is +1 (clean); a first H3 skips
    assert HH.check([("m.md", "## Orphan\n")])["census"]["skipped_levels"] == 0
    res = HH.check([("m.md", "### Orphan\n")])
    ss = _law(res, "S1")
    assert len(ss) == 1 and ss[0]["stat"] == "H1->H3"


def test_p6_chained_skip_single_finding():
    res = HH.check([("m.md", "# A\n\n#### D\n\n## B\n")])
    ss = _law(res, "S1")
    assert len(ss) == 1 and ss[0]["line"] == 3 and ss[0]["stat"] == "H1->H4"


def test_p7_empty_slug_laws():
    res = HH.check([("m.md", "# !!!\n\n# 123!\n\n#### \n")])
    es = _law(res, "E1")
    assert [f["stat"] for f in es] == ["!!!", ""]
    assert res["census"]["empty_slugs"] == 2


def test_p8_duplicate_slug_advisory_rc_neutral():
    res = HH.check([("m.md", "## Dup\n\nx\n\n## Dup\n")])
    assert res["census"]["findings"] == 0
    assert res["census"]["duplicate_slugs"] == 1
    a = res["advisories"]
    assert len(a) == 1 and a[0]["law"] == "A1" and a[0]["line"] == 1
    assert a[0]["stat"] == "dup"


def test_p9_fences_ignored():
    res = HH.check([("m.md", "```\n# fake\n```\n\n~~~\n## fake2\n~~~\n")])
    assert res["census"]["headings_total"] == 0


def test_p10_closing_hashes_stripped():
    assert HH._headings("## Title ##\n") == [(1, 2, "Title", "title")]


def test_p11_indent_boundary():
    res = HH.check([("m.md", "   ## x\n\n    ## y\n")])
    assert res["census"]["headings_total"] == 1


def test_p12_slug_algorithm():
    assert HH._slug("Hello, World!") == "hello-world"
    assert HH._slug("  Spaced  Title  ") == "spaced-title"
    assert HH._slug("Café Déjà") == "café-déjà"
    assert HH._slug("") == ""


def test_p13_by_law_and_code():
    res = HH.check([("m.md", "# A\n\n# B\n\n### C\n")])
    assert res["by_law"] == {"M1": 1, "S1": 1}
    assert res["by_code"]["H1->H3"] == 1


def test_p14_main_missing_file_rc2():
    assert HH.main(["/nonexistent/nope.md", "--quiet"]) == 2


def test_p15_main_no_sources_rc2():
    assert HH.main(["--quiet"]) == 2


def test_p16_main_json_payload(tmp_path):
    f = tmp_path / "d.md"
    f.write_text("# A\n\n# B\n")
    out_prefix = tmp_path / "heading-hierarchy-audit"
    assert HH.main([str(f), "--json", "--quiet", "--out", str(out_prefix)]) == 1
    payload = json.loads(out_prefix.with_suffix(".json").read_text())
    assert payload["schema"] == "l3-portfolio/heading-hierarchy/v1"
    assert set(payload["census"]) == {
        "docs_total", "headings_total", "h1_total", "multiple_h1_docs",
        "skipped_levels", "empty_slugs", "duplicate_slugs", "findings",
        "advisories"}


def test_p17_fixture_e2e():
    pages = [(str(FIX / "clean.md"), (FIX / "clean.md").read_text()),
             (str(FIX / "messy.md"), (FIX / "messy.md").read_text())]
    res = HH.check(pages)
    c = res["census"]
    assert (c["docs_total"], c["headings_total"], c["h1_total"],
            c["multiple_h1_docs"], c["skipped_levels"], c["empty_slugs"],
            c["duplicate_slugs"], c["findings"],
            c["advisories"]) == (2, 11, 3, 1, 1, 1, 1, 3, 1)
    keys = [(f["law"], f["line"], f["stat"]) for f in res["findings"]]
    assert keys == [("M1", 3, "Second H1"), ("S1", 7, "H2->H4"),
                    ("E1", 11, "!!!")]
    assert [(a["law"], a["line"], a["stat"]) for a in res["advisories"]] \
        == [("A1", 5, "fine")]


def test_p18_per_doc_counts():
    pages = [(str(FIX / "clean.md"), (FIX / "clean.md").read_text()),
             (str(FIX / "messy.md"), (FIX / "messy.md").read_text())]
    res = HH.check(pages)
    by = {d["name"]: d for d in res["docs"]}
    assert by[str(FIX / "clean.md")] == {
        "name": str(FIX / "clean.md"), "headings_total": 4, "h1_total": 1,
        "findings": 0}
    assert by[str(FIX / "messy.md")]["headings_total"] == 7
    assert by[str(FIX / "messy.md")]["h1_total"] == 2
    assert by[str(FIX / "messy.md")]["findings"] == 3


def test_p19_determinism():
    pages = [("m.md", "# A\n\n# B\n\n### C\n\n## Dup\n\n## Dup\n")]
    a = json.dumps(HH.check(pages), sort_keys=True)
    b = json.dumps(HH.check(pages), sort_keys=True)
    assert a == b


def test_p20_md_render():
    res = HH.check([("m.md", "# A\n\n# B\n")])
    md = HH.render_md(res)
    assert "# Heading Hierarchy Audit" in md
    assert "- M1 @ L3 (m.md) stat B:" in md
    assert "findings=1" in md and "advisories=0" in md
    res0 = HH.check([("m.md", CLEAN)])
    md0 = HH.render_md(res0)
    assert md0.count("- none") == 2
