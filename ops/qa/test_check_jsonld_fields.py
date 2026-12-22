#!/usr/bin/env python3
"""test_check_jsonld_fields.py — pins for ops/qa/check_jsonld_fields.py (w334).

Every law in the tool's docstring gets at least one pin: rc classes, extraction
(canonical + ld+json blocks, line numbers, case-insensitive script type), the
required-key registry (Person/Service/FAQPage/CreativeWork/TechArticle/
Organization; @type list + case), @graph traversal, nested-@context inheritance,
FAQPage mainEntity laws, canonical exact-match laws (incl. the "block must
declare url/@id" qualifier), page_unreadable, BOM, ordering, markdown
header/summary/pipe-escape, determinism, JSON payload shape, --out parity, and
the committed jsonld_fixture's EXACT counts.

Run: /usr/bin/python3 -m pytest ops/qa/test_check_jsonld_fields.py -q
Pure stdlib + pytest; importlib unique-name spec load (no sys.path binds).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "ops" / "qa" / "check_jsonld_fields.py"
FIXTURE = REPO / "ops" / "qa" / "jsonld_fixture"

_spec = importlib.util.spec_from_file_location(
    "check_jsonld_fields_w334", TOOL)
jf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(jf)


def _run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), *extra],
        capture_output=True, text=True)


def _rows(md: str) -> list[list[str]]:
    """Table body rows as cell lists (pipe-escaped cells kept raw)."""
    out = []
    for line in md.splitlines():
        if line.startswith("| ") and "---" not in line and "Pri" not in line:
            out.append([c.strip() for c in line.strip().strip("|").split("|")])
    return out


def _page(tmp_path: Path, name: str, html: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return p


CLEAN = """<html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "TechArticle",
 "headline": "H", "url": "https://x/p.html"}
</script></head><body>x</body></html>"""


# ---------------------------------------------------------------- rc classes

def test_clean_page_rc0_and_clean_notice(tmp_path):
    _page(tmp_path, "p.html", CLEAN)
    r = _run(tmp_path)
    assert r.returncode == 0
    assert "CLEAN" in r.stdout and "0 finding(s)" in r.stdout


def test_findings_rc2(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">{"oops"</script>')
    assert _run(tmp_path).returncode == 2


def test_no_pages_rc2_notice(tmp_path):
    (tmp_path / "readme.txt").write_text("no html here", encoding="utf-8")
    r = _run(tmp_path)
    assert r.returncode == 2
    assert "NO PAGES FOUND" in r.stdout


def test_empty_root_rc2(tmp_path):
    r = _run(tmp_path)
    assert r.returncode == 2 and "NO PAGES FOUND" in r.stdout


def test_root_missing_rc1(tmp_path):
    r = _run(tmp_path / "nope")
    assert r.returncode == 1 and "not a directory" in r.stderr


def test_root_is_file_rc1(tmp_path):
    f = tmp_path / "f.html"
    f.write_text("<html></html>", encoding="utf-8")
    assert _run(f).returncode == 1


# ------------------------------------------------------------ invalid / type

def test_jsonld_invalid_p1(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">{bad, json</script>')
    rows = _rows(_run(tmp_path).stdout)
    assert len(rows) == 1
    assert rows[0][0] == "P1" and rows[0][1] == "jsonld_invalid"


def test_jsonld_no_type_p1(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "name": "x"}</script>')
    rows = _rows(_run(tmp_path).stdout)
    assert [r[1] for r in rows] == ["jsonld_no_type"]


def test_jsonld_string_root_no_type(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">"hello"</script>')
    assert "jsonld_no_type" in _run(tmp_path).stdout


def test_list_root_typed_items_checked(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '[{"@context": "https://schema.org", "@type": "Person", "name": "A"}]'
           '</script>')
    assert _run(tmp_path).returncode == 0


# ------------------------------------------------------------- missing_key

def test_missing_key_person_name(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "Person",'
           ' "jobTitle": "Eng"}</script>')
    rows = _rows(_run(tmp_path).stdout)
    mk = [r for r in rows if r[1] == "missing_key"]
    assert len(mk) == 1 and mk[0][4] == "Person.name" and mk[0][0] == "P2"


def test_missing_key_service_two_keys(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "Service",'
           ' "name": "S"}</script>')
    found = {r[4] for r in _rows(_run(tmp_path).stdout) if r[1] == "missing_key"}
    assert found == {"Service.provider", "Service.description"}


def test_missing_key_registry_other_types(tmp_path):
    for typ, key in [("CreativeWork", "name"), ("TechArticle", "headline"),
                     ("Organization", "name")]:
        d = tmp_path / typ
        d.mkdir()
        (d / "p.html").write_text(
            '<script type="application/ld+json">'
            '{"@context": "https://schema.org", "@type": "%s"}'
            "</script>" % typ, encoding="utf-8")
        r = _run(d)
        found = [x[4] for x in _rows(r.stdout) if x[1] == "missing_key"]
        assert found == [f"{typ}.{key}"], (typ, found)


def test_missing_key_null_value_counts_as_missing(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "Person",'
           ' "name": null}</script>')
    assert "Person.name" in _run(tmp_path).stdout


def test_type_case_insensitive_registry(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "PERSON",'
           ' "jobTitle": "Eng"}</script>')
    # The tool reports the type AS WRITTEN ("PERSON") - registry lookup is
    # case-insensitive, the found-cell echo is not normalised.
    assert "PERSON.name" in _run(tmp_path).stdout


def test_type_list_checks_every_registry_member(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org",'
           ' "@type": ["TechArticle", "Person"], "headline": "H"}</script>')
    found = {r[4] for r in _rows(_run(tmp_path).stdout)
             if r[1] == "missing_key"}
    assert found == {"Person.name"}  # headline present, name missing


def test_nested_typed_dict_checked(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H",'
           ' "author": {"@type": "Person", "jobTitle": "Eng"}}</script>')
    assert "Person.name" in _run(tmp_path).stdout


def test_unregistered_type_no_key_law(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "ProfilePage",'
           ' "name": "N"}</script>')
    assert _run(tmp_path).returncode == 0


# --------------------------------------------------------------- FAQPage law

def test_faq_question_missing_answer(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "FAQPage",'
           ' "mainEntity": [{"@type": "Question", "name": "Q?"}]}</script>')
    rows = [r for r in _rows(_run(tmp_path).stdout)
            if r[1] == "faq_question_missing_name"]
    assert len(rows) == 1 and "Question #1" in rows[0][4] and rows[0][0] == "P2"


def test_faq_question_missing_name(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "FAQPage",'
           ' "mainEntity": [{"acceptedAnswer": {"text": "A"}}]}</script>')
    assert "faq_question_missing_name" in _run(tmp_path).stdout


def test_faq_non_dict_entry(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "FAQPage",'
           ' "mainEntity": ["just a string"]}</script>')
    assert "Question object" in _run(tmp_path).stdout


def test_faq_single_dict_main_entity_law_applies(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "FAQPage",'
           ' "mainEntity": {"name": "Q?"}}</script>')
    assert "faq_question_missing_name" in _run(tmp_path).stdout


def test_graph_root_without_context_items_with_clean(tmp_path):
    # @graph present -> the law checks the ITEMS; items carrying their own
    # @context are clean even when the root block has none.
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@graph": [{"@context": "https://schema.org",'
           ' "@type": "Organization", "name": "O"}]}'
           '</script>')
    r = _run(tmp_path)
    assert r.returncode == 0 and "CLEAN" in r.stdout


def test_faq_blank_name_or_answer_counts_missing(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "FAQPage",'
           ' "mainEntity": [{"name": "  ", "acceptedAnswer": {"text": "A"}}]}'
           '</script>')
    assert "faq_question_missing_name" in _run(tmp_path).stdout


# ---------------------------------------------------------------- context law

def test_missing_context_p3(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@type": "TechArticle", "headline": "H"}</script>')
    rows = _rows(_run(tmp_path).stdout)
    ctx = [r for r in rows if r[1] == "missing_context"]
    assert len(ctx) == 1 and ctx[0][0] == "P3" and "@context=None" in ctx[0][4]


def test_wrong_context_scheme_finding(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "http://schema.org", "@type": "TechArticle",'
           ' "headline": "H"}</script>')
    assert "missing_context" in _run(tmp_path).stdout


def test_context_inherited_by_nested_nodes(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H",'
           ' "author": {"@type": "Person", "name": "N"}}'
           '</script>')
    assert _run(tmp_path).returncode == 0  # nested Person has no own @context


def test_graph_items_checked_and_no_no_type(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@graph": ['
           '{"@type": "Organization"},'
           '{"@type": "TechArticle", "headline": "H"}]}'
           '</script>')
    rows = _rows(_run(tmp_path).stdout)
    kinds = {r[1] for r in rows}
    assert kinds == {"missing_key", "missing_context"}  # graph item w/o ctx
    assert any(r[4] == "Organization.name" for r in rows)
    assert "jsonld_no_type" not in kinds


# ------------------------------------------------------------ canonical laws

def test_canonical_match_clean(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/p.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "url": "https://x/p.html"}</script>')
    assert _run(tmp_path).returncode == 0


def test_canonical_match_nested_url_clean(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/root.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H",'
           ' "author": {"@type": "Person", "name": "N",'
           ' "url": "https://x/root.html"}}</script>')
    assert _run(tmp_path).returncode == 0


def test_canonical_mismatch_p1(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/other.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "url": "https://x/p.html"}</script>')
    rows = [r for r in _rows(_run(tmp_path).stdout)
            if r[1] == "canonical_mismatch"]
    assert len(rows) == 1 and rows[0][0] == "P1"
    assert "canonical=https://x/other.html" in rows[0][4]


def test_canonical_absent_clean(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "url": "https://x/p.html"}</script>')
    assert _run(tmp_path).returncode == 0


def test_block_without_url_id_stays_out_of_canonical_law(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/p.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H"}</script>')
    assert _run(tmp_path).returncode == 0


def test_at_id_counts_for_canonical(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/id.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "@id": "https://x/id.html"}</script>')
    assert _run(tmp_path).returncode == 0


def test_canonical_dict_id_unwrapped(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/id.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "@id": {"@id": "https://x/id.html"}}'
           '</script>')
    assert _run(tmp_path).returncode == 0


def test_two_canonicals_second_mismatches(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/p.html">'
           '<link rel="canonical" href="https://x/q.html">'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "url": "https://x/p.html"}</script>')
    rows = [r for r in _rows(_run(tmp_path).stdout)
            if r[1] == "canonical_mismatch"]
    assert len(rows) == 1 and "https://x/q.html" in rows[0][4]


# --------------------------------------------------------------- extraction

def test_line_numbers_are_script_start_lines(tmp_path):
    html = ('<html><head>\n\n<script type="application/ld+json">\n'
            '{"oops"\n</script>\n<script type="application/ld+json">\n'
            '{"@type": "Person", "name": "N"}</script></head><body></body>'
            '</html>')
    _page(tmp_path, "p.html", html)
    rows = _rows(_run(tmp_path).stdout)
    lines = {r[1]: int(r[3]) for r in rows}
    assert lines["jsonld_invalid"] == 3 and lines["missing_context"] == 6


def test_script_type_case_insensitive(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="APPLICATION/LD+JSON">{oops</script>')
    assert "jsonld_invalid" in _run(tmp_path).stdout


def test_other_scripts_ignored(tmp_path):
    _page(tmp_path, "p.html",
           '<script>var x = "{not ld json";</script>'
           '<script type="application/json">{"plain": 1}</script>'
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H"}</script>')
    assert _run(tmp_path).returncode == 0


def test_charref_inside_json_string(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "A &amp; B"}</script>')
    assert _run(tmp_path).returncode == 0


def test_uppercase_tags_and_attrs(tmp_path):
    _page(tmp_path, "p.html",
           '<LINK REL="canonical" HREF="https://x/p.html">'
           '<SCRIPT TYPE="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "url": "https://x/p.html"}</SCRIPT>')
    assert _run(tmp_path).returncode == 0


def test_bom_tolerated(tmp_path):
    p = _page(tmp_path, "p.html", CLEAN)
    p.write_bytes(b"\xef\xbb\xbf" + CLEAN.encode("utf-8"))
    assert _run(tmp_path).returncode == 0


def test_undecodable_page_unreadable_p1(tmp_path):
    (tmp_path / "p.html").write_bytes(b"\xff\xfe bad latin bytes \x80")
    r = _run(tmp_path)
    assert r.returncode == 2
    rows = _rows(r.stdout)
    assert len(rows) == 1 and rows[0][1] == "page_unreadable"
    assert rows[0][0] == "P1"


def test_pages_root_relative_posix_sorted(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "z.html").write_text("<html></html>", encoding="utf-8")
    (tmp_path / "sub" / "a.html").write_text("<html></html>", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignored", encoding="utf-8")
    r = _run(tmp_path, "--json")
    payload = json.loads(r.stdout)
    assert payload["pages"] == ["sub/a.html", "z.html"]


def test_htm_discovered(tmp_path):
    (tmp_path / "p.htm").write_text(
        '<script type="application/ld+json">{oops</script>',
        encoding="utf-8")
    assert "jsonld_invalid" in _run(tmp_path).stdout


# ------------------------------------------------------ markdown / ordering

def test_table_header_and_separator_pinned(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">{oops</script>')
    md = _run(tmp_path).stdout
    assert "| Pri | Kind | Page | Line | Found | Fix |" in md
    assert "|-----|------|------|------|-------|-----|" in md


def test_summary_counts_pinned(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">{oops</script>'
           '<script type="application/ld+json">'
           '{"@type": "Person", "jobTitle": "E"}</script>')
    md = _run(tmp_path).stdout
    assert "Summary: jsonld_invalid x1, missing_context x1, missing_key x1" in md


def test_priority_order_p1_before_p2_before_p3(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@type": "Person", "jobTitle": "E"}</script>'
           '<script type="application/ld+json">{oops</script>')
    pris = [r[0] for r in _rows(_run(tmp_path).stdout)]
    assert pris == ["P1", "P2", "P3"]


def test_pipe_in_found_cell_escaped(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@context": "https://schema.org", "@type": "TechArticle",'
           ' "headline": "H", "url": "https://x/a|b.html"}</script>'
           '<link rel="canonical" href="https://x/c.html">')
    md = _run(tmp_path).stdout
    row = [ln for ln in md.splitlines() if ln.startswith("| P1 |")][0]
    # 6 columns -> 7 real delimiters + 1 escaped pipe inside the Found cell.
    assert row.count("\\|") == 1 and row.count("|") == 8


def test_determinism_two_runs(tmp_path):
    _page(tmp_path, "p.html",
           '<link rel="canonical" href="https://x/c.html">'
           '<script type="application/ld+json">'
           '{"@type": "Person", "jobTitle": "E"}</script>')
    assert _run(tmp_path).stdout == _run(tmp_path).stdout


# ------------------------------------------------------------- JSON / --out

def test_json_payload_shape(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">{oops</script>')
    payload = json.loads(_run(tmp_path, "--json").stdout)
    assert payload["schema"] == "l3-portfolio/check-jsonld-fields/v1"
    assert payload["root"] == str(tmp_path)
    assert payload["pages"] == ["p.html"] and payload["blocks"] == 1
    assert len(payload["findings"]) == 1
    assert payload["counts_by_kind"] == {"jsonld_invalid": 1}
    assert payload["counts_by_priority"] == {"P1": 1}


def test_json_counts_match_findings(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">'
           '{"@type": "Service", "name": "S"}</script>')
    payload = json.loads(_run(tmp_path, "--json").stdout)
    kinds = {}
    for f in payload["findings"]:
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    assert payload["counts_by_kind"] == kinds
    assert sum(payload["counts_by_priority"].values()) == len(
        payload["findings"])


def test_out_file_byte_parity(tmp_path):
    _page(tmp_path, "p.html",
           '<script type="application/ld+json">{oops</script>')
    out = tmp_path / "table.md"
    r = _run(tmp_path, "--out", str(out))
    assert out.read_text(encoding="utf-8") + "\n" == r.stdout  # print newline


# ----------------------------------------------------------------- fixture

def test_fixture_exact_counts(tmp_path):
    r = _run(FIXTURE, "--json")
    assert r.returncode == 2
    payload = json.loads(r.stdout)
    assert payload["pages"] == ["bad.html", "good.html"]
    assert payload["blocks"] == 8
    assert payload["counts_by_kind"] == {
        "canonical_mismatch": 1, "faq_question_missing_name": 1,
        "jsonld_invalid": 1, "jsonld_no_type": 1, "missing_context": 1,
        "missing_key": 3,
    }
    assert payload["counts_by_priority"] == {"P1": 3, "P2": 4, "P3": 1}
    assert len(payload["findings"]) == 8


def test_fixture_good_page_clean_alone(tmp_path):
    (tmp_path / "good.html").write_bytes((FIXTURE / "good.html").read_bytes())
    r = _run(tmp_path)
    assert r.returncode == 0 and "CLEAN" in r.stdout


if __name__ == "__main__":
    sys.exit(subprocess.call(
        [sys.executable, "-m", "pytest", __file__, "-q"]))