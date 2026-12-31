#!/usr/bin/env python3
"""Offline pytest pins for html_id_collision_cli.py (W479).

Tiny tmp_path fixtures only: no network, no clock, no RNG, no shared repo
state. Every test asserts a consumer-visible behaviour (a law's fire/no-fire,
its severity, rc, or the report text), never the implementation.
Run: /usr/bin/python3 -m pytest --noconftest -q -p no:cacheprovider \
       scripts/test_html_id_collision_cli.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from html_id_collision_cli import (  # noqa: E402
    SCHEMA, css_id_selectors, js_created_ids, js_id_consumers, main,
    render_md, scan,
)


def site(tmp_path, html=None, css=None, js=None):
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for rel, text in {**(html or {}), **(css or {}), **(js or {})}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def kinds(payload):
    return sorted(f["kind"] for f in payload["findings"])


def of(payload, kind):
    return [f for f in payload["findings"] if f["kind"] == kind]


CLEAN = "<!doctype html><html><body><h1 id='t'>t</h1></body></html>"


# ---------------------------------------------------------------- I1 dup id
def test_i1_two_live_duplicates_is_severe(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p><p id='x'>2</p>"})
    p = scan(root)
    hits = of(p, "I1")
    assert len(hits) == 1
    assert hits[0]["severity"] == "SEVERE"
    assert hits[0]["id"] == "x"
    assert p["duplicate_id_pages"] == 1


def test_i1_reports_first_winner_and_every_shadowed_occurrence(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p>\n<i id='x'>2</i>\n"
                                     "<b id='x'>3</b>"})
    hit = of(scan(root), "I1")[0]
    assert "<p>" in hit["detail"] and "<i>" in hit["detail"]
    assert "<b>" in hit["detail"]


def test_i1_clean_page_has_no_finding(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p><p id='y'>2</p>"})
    assert of(scan(root), "I1") == []


def test_i1_same_id_on_two_different_pages_is_not_a_collision(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p>",
                           "b.html": "<p id='x'>1</p>"})
    p = scan(root)
    assert of(p, "I1") == []
    assert p["ids_unique_corpus"] == 1


def test_i1_ids_are_compared_case_sensitively(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='Foo'>1</p><p id='foo'>2</p>"})
    p = scan(root)
    assert of(p, "I1") == []
    assert len(of(p, "I6")) == 1


def test_i1_duplicate_inside_template_is_advisory_only(tmp_path):
    root = site(tmp_path, {"a.html": "<template><p id='t'></p><p id='t'></p>"
                                     "</template>"})
    hits = of(scan(root), "I1")
    assert len(hits) == 1 and hits[0]["severity"] == "ADVISORY"
    assert scan(root)["duplicate_id_pages"] == 0


def test_i1_template_plus_live_occurrences_emits_both_severities(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='t'>live</p><p id='t'>live2</p>"
                                     "<template><p id='t'></p>"
                                     "<p id='t'></p></template>"})
    severities = sorted(f["severity"] for f in of(scan(root), "I1"))
    assert severities == ["ADVISORY", "SEVERE"]


def test_i1_single_live_plus_template_duplicates_is_advisory_only(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='t'>live</p>"
                                     "<template><p id='t'></p>"
                                     "<p id='t'></p></template>"})
    hits = of(scan(root), "I1")
    assert [f["severity"] for f in hits] == ["ADVISORY"]
    assert scan(root)["duplicate_id_pages"] == 0


def test_i1_id_inside_script_rawtext_is_not_an_id(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p>"
                                     "<script>var s='<p id=\"x\">2</p>';</script>"})
    assert of(scan(root), "I1") == []


# ------------------------------------------------------------ I2 ambiguous
def test_i2_idref_to_duplicated_id_is_severe(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='x'>L</label>"
                                     "<input id='x'><input id='x'>"})
    hits = of(scan(root), "I2")
    assert len(hits) == 1 and hits[0]["severity"] == "SEVERE"
    assert hits[0]["id"] == "x"


def test_i2_absent_when_idref_target_is_unique(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='x'>L</label><input id='x'>"})
    assert of(scan(root), "I2") == []


def test_i2_fires_once_per_idref_token_not_per_target_element(tmp_path):
    root = site(tmp_path, {"a.html": "<input id='x'><input id='x'>"
                                     "<input id='x'>"
                                     "<label for='x'>L</label>"})
    assert len(of(scan(root), "I2")) == 1


def test_i2_aria_labelledby_multi_token_flags_only_the_dup_token(tmp_path):
    root = site(tmp_path, {"a.html": "<span id='ok'></span><b id='d'></b>"
                                     "<b id='d'></b>"
                                     "<div aria-labelledby='ok d'></div>"})
    hits = of(scan(root), "I2")
    assert len(hits) == 1 and hits[0]["id"] == "d"


# -------------------------------------------------------------- I3 missing
def test_i3_idref_to_absent_id_is_severe(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='gone'>L</label>"})
    hits = of(scan(root), "I3")
    assert len(hits) == 1 and hits[0]["severity"] == "SEVERE"
    assert hits[0]["id"] == "gone"


def test_i3_absent_when_target_exists(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='x'>L</label><input id='x'>"})
    assert of(scan(root), "I3") == []


def test_i3_downgraded_when_js_creates_the_id(tmp_path):
    root = site(tmp_path, {"a.html": "<aside aria-labelledby='deep'></aside>"},
                js={"app.js": "el.innerHTML = '<h2 id=\"deep\">t</h2>';"})
    hits = of(scan(root), "I3")
    assert len(hits) == 1 and hits[0]["severity"] == "ADVISORY"
    assert "app.js" in hits[0]["detail"]


def test_i3_downgraded_when_js_reads_the_id(tmp_path):
    root = site(tmp_path, {"a.html": "<div aria-controls='dlg'></div>"},
                js={"app.js": "document.getElementById('dlg').show();"})
    assert of(scan(root), "I3")[0]["severity"] == "ADVISORY"


def test_i3_target_only_inside_template_is_not_missing(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='t'>L</label>"
                                     "<template><input id='t'></template>"})
    assert of(scan(root), "I3") == []


def test_i3_every_idref_attribute_is_collected(tmp_path):
    attrs = ("for", "aria-labelledby", "aria-describedby", "aria-controls",
             "aria-owns", "aria-activedescendant", "aria-details",
             "aria-errormessage", "aria-flowto", "headers", "list")
    body = "".join(f'<i {a}="ghost{i}"></i>' for i, a in enumerate(attrs))
    hits = of(scan(site(tmp_path, {"a.html": body})), "I3")
    assert len(hits) == len(attrs)


def test_i3_ignores_non_idref_attributes(tmp_path):
    root = site(tmp_path, {"a.html": "<a href='#gone'>x</a>"
                                     "<img alt='gone'>"})
    assert of(scan(root), "I3") == []


# ---------------------------------------------------------------- I4 JS id
def test_i4_js_id_on_no_page_is_advisory(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN}, js={"app.js": "getElementById('nope')"})
    hits = of(scan(root), "I4")
    assert len(hits) == 1 and hits[0]["severity"] == "ADVISORY"
    assert hits[0]["id"] == "nope"


def test_i4_backed_id_is_not_reported(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='t'>t</p>"},
                js={"app.js": "getElementById('t')"})
    assert of(scan(root), "I4") == []


def test_i4_query_selector_hash_literal_is_collected(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN}, js={"app.js": "querySelector('#q')"})
    assert [f["id"] for f in of(scan(root), "I4")] == ["q"]


def test_i4_concatenation_prefix_is_not_collected(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN},
                js={"app.js": "getElementById('rf-fam-' + n)"})
    assert of(scan(root), "I4") == []


def test_i4_inline_script_is_collected(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN + "<script>getElementById('inl')"
                                             "</script>"})
    assert [f["id"] for f in of(scan(root), "I4")] == ["inl"]


def test_js_id_consumers_helper_drops_prefixes():
    assert js_id_consumers("getElementById('a')+getElementById('b-')") == {"a"}


def test_js_created_ids_helper():
    assert js_created_ids("'<h2 id=\"deep\">'") == {"deep"}


# --------------------------------------------------------------- I5 CSS id
def test_i5_css_id_matching_no_page_is_advisory(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN}, css={"s.css": "#ghost { color: red }"})
    hits = of(scan(root), "I5")
    assert len(hits) == 1 and hits[0]["id"] == "ghost"


def test_i5_backed_css_id_is_not_reported(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='t'>t</p>"},
                css={"s.css": "#t { color: red }"})
    assert of(scan(root), "I5") == []


def test_i5_hex_colour_in_declaration_is_not_an_id(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN},
                css={"s.css": "p { color: #a0aec4; background: #fff }"})
    assert of(scan(root), "I5") == []


def test_i5_hash_inside_url_is_not_an_id(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN},
                css={"s.css": "p { background: url(#grad) }"})
    assert of(scan(root), "I5") == []


def test_i5_commented_selector_is_ignored(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN},
                css={"s.css": "/* #ghost { color: red } */ p { margin: 0 }"})
    assert of(scan(root), "I5") == []


def test_css_id_selectors_helper_reads_selector_position_only():
    assert css_id_selectors("#a, .b > #c { color:#ddeeff }") == {"a", "c"}


# ------------------------------------------------------- I6 case families
def test_i6_case_variant_family_is_advisory(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='Foo'></p>",
                           "b.html": "<p id='foo'></p>"})
    hits = of(scan(root), "I6")
    assert len(hits) == 1 and hits[0]["severity"] == "ADVISORY"
    assert '"Foo"' in hits[0]["detail"] and '"foo"' in hits[0]["detail"]


def test_i6_absent_for_single_case(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='foo'></p><p id='bar'></p>"})
    assert of(scan(root), "I6") == []


# ------------------------------------------------------------------- rc/io
def test_rc_zero_when_only_advisories(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN}, css={"s.css": "#ghost { color: red }"})
    assert main(["--site-root", str(root), "--quiet"]) == 0


def test_rc_one_on_severe(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p><p id='x'>2</p>"})
    assert main(["--site-root", str(root), "--quiet"]) == 1


def test_advisory_as_error_turns_rc_zero_into_one(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN}, css={"s.css": "#ghost { color: red }"})
    assert main(["--site-root", str(root), "--quiet", "--advisory-as-error"]) == 1


def test_rc_two_on_missing_root(tmp_path):
    assert main(["--site-root", str(tmp_path / "nope"), "--quiet"]) == 2


def test_rc_two_when_no_html_files(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["--site-root", str(empty), "--quiet"]) == 2


def test_dotted_directories_are_skipped(tmp_path):
    root = site(tmp_path, {"a.html": CLEAN,
                           ".hidden/b.html": "<p id='x'>1</p><p id='x'>2</p>"})
    p = scan(root)
    assert p["html_files"] == 1 and of(p, "I1") == []


def test_json_output_is_schema_tagged_and_sorted(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='g'>L</label>"
                                     "<p id='x'>1</p><p id='x'>2</p>"})
    out = tmp_path / "r.json"
    main(["--site-root", str(root), "--quiet", "--json", str(out)])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schema"] == SCHEMA
    assert data["findings"] == sorted(
        data["findings"],
        key=lambda f: (f["kind"], f["page"], f["id"], f["line"], f["detail"]))


def test_markdown_lists_laws_and_findings(tmp_path):
    root = site(tmp_path, {"a.html": "<label for='g'>L</label>"})
    text = render_md(scan(root))
    assert "# HTML id collision & IDREF contract report" in text
    assert "|I3|idref_missing|1|" in text
    assert 'aria-labelledby="g"' in text or 'for="g"' in text


def test_scan_is_deterministic_across_runs(tmp_path):
    root = site(tmp_path, {"a.html": "<p id='x'>1</p><p id='x'>2</p>"
                                     "<label for='g'>L</label>"},
                css={"s.css": "#ghost { color: red }"},
                js={"app.js": "getElementById('q')"})
    assert render_md(scan(root)) == render_md(scan(root))


def test_page_density_table_ranks_duplicates_first(tmp_path):
    root = site(tmp_path, {"clean.html": CLEAN,
                           "dupe.html": "<p id='x'>1</p><p id='x'>2</p>"})
    assert scan(root)["pages"][0]["page"] == "dupe.html"
