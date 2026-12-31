#!/usr/bin/env python3
"""Unit tests for tools/check_jsonld_required_keys.py (wave W362).

Covers: the R1-R5 severe laws, the A1/A2/P1/P2 advisories (rc-neutral by
design), @graph + list-root + multi-file accumulation, the reference-vs-
definition threshold (a 2-property dict is NOT a reference), determinism,
read-error -> rc 2, --root validation, and the shipped example fixture
self-demonstrating every code path.

Run: /usr/bin/python3 -m pytest -q tools/test_check_jsonld_required_keys.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_jsonld_required_keys as R  # noqa: E402

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / "check_jsonld_required_keys_example.html"


def page(tmp_path, name, *blocks):
    """Write an HTML file embedding raw JSON-LD block strings."""
    scripts = "".join('<script type="application/ld+json">%s</script>\n' % b
                      for b in blocks)
    p = tmp_path / name
    p.write_text("<html><head>%s</head><body>x</body></html>" % scripts,
                 encoding="utf-8")
    return str(p)


def ld(**kw):
    d = {"@context": "https://schema.org"}
    d.update(kw)
    return json.dumps(d, sort_keys=True)


GOOD_SOFTWARE = ld(**{"@type": "WebApplication", "name": "EvalHarness",
                      "applicationCategory": "DeveloperApplication",
                      "operatingSystem": "any",
                      "offers": {"@type": "Offer", "price": "0",
                                 "priceCurrency": "USD"},
                      "aggregateRating": {"@type": "AggregateRating",
                                          "ratingValue": "4.9",
                                          "ratingCount": 137}})


def laws(res):
    return sorted(f["law"] for f in res["findings"])


# ---------------------------------------------------------------------------
# clean baseline
# ---------------------------------------------------------------------------

def test_software_node_with_every_required_field_is_clean(tmp_path):
    p = page(tmp_path, "clean.html", GOOD_SOFTWARE)
    res = R.audit([p])
    assert res["findings"] == []
    assert res["rc"] == 0
    assert res["census"]["software_nodes"] == 1


def test_no_jsonld_blocks_is_not_a_finding(tmp_path):
    p = page(tmp_path, "empty.html")
    res = R.audit([p])
    assert res["findings"] == []
    assert res["rc"] == 0
    assert res["census"]["blocks_total"] == 0


# ---------------------------------------------------------------------------
# R1 name
# ---------------------------------------------------------------------------

def test_R1_software_name_missing(tmp_path):
    p = page(tmp_path, "n.html", ld(**{"@type": "SoftwareApplication",
                                       "applicationCategory": "GameApplication",
                                       "operatingSystem": "any"}))
    res = R.audit([p])
    assert "R1" in laws(res)
    assert res["rc"] == 1


def test_R1_whitespace_only_name_counts_as_missing(tmp_path):
    p = page(tmp_path, "ws.html", ld(**{"@type": "WebApplication",
                                        "name": "   ",
                                        "applicationCategory": "Utilities",
                                        "operatingSystem": "any"}))
    assert "R1" in laws(R.audit([p]))


def test_R1_empty_string_name(tmp_path):
    p = page(tmp_path, "es.html", ld(**{"@type": "WebApplication",
                                        "name": "",
                                        "applicationCategory": "Utilities",
                                        "operatingSystem": "any"}))
    assert "R1" in laws(R.audit([p]))


# ---------------------------------------------------------------------------
# R2 applicationCategory
# ---------------------------------------------------------------------------

def test_R2_applicationCategory_missing(tmp_path):
    p = page(tmp_path, "c.html", ld(**{"@type": "SoftwareApplication",
                                       "name": "Tool",
                                       "operatingSystem": "any"}))
    assert "R2" in laws(R.audit([p]))


def test_R2_null_category_missing(tmp_path):
    p = page(tmp_path, "cn.html", ld(**{"@type": "MobileApplication",
                                        "name": "Tool",
                                        "applicationCategory": None}))
    assert "R2" in laws(R.audit([p]))


# ---------------------------------------------------------------------------
# A1 operatingSystem (advisory, rc-neutral)
# ---------------------------------------------------------------------------

def test_A1_operatingSystem_missing_is_advisory_only(tmp_path):
    p = page(tmp_path, "os.html", ld(**{"@type": "WebApplication",
                                         "name": "Tool",
                                         "applicationCategory": "Utilities"}))
    res = R.audit([p])
    assert "A1" in sorted(a["law"] for a in res["advisories"])
    assert res["rc"] == 0                      # missing OS must not fail CI


# ---------------------------------------------------------------------------
# R3 offers
# ---------------------------------------------------------------------------

def test_R3_empty_offers_list(tmp_path):
    p = page(tmp_path, "o1.html", ld(**{"@type": "WebApplication",
                                         "name": "T",
                                         "applicationCategory": "U",
                                         "operatingSystem": "any",
                                         "offers": []}))
    assert "R3" in laws(R.audit([p]))


def test_R3_string_scalar_offers(tmp_path):
    p = page(tmp_path, "o2.html", ld(**{"@type": "WebApplication",
                                         "name": "T",
                                         "applicationCategory": "U",
                                         "operatingSystem": "any",
                                         "offers": "free"}))
    assert "R3" in laws(R.audit([p]))


def test_R3_offer_missing_price_currency(tmp_path):
    p = page(tmp_path, "o3.html", ld(**{"@type": "WebApplication",
                                         "name": "T",
                                         "applicationCategory": "U",
                                         "operatingSystem": "any",
                                         "offers": {"@type": "Offer",
                                                    "price": "0"}}))
    assert "R3" in laws(R.audit([p]))


def test_R3_offer_empty_price_string(tmp_path):
    p = page(tmp_path, "o4.html", ld(**{"@type": "WebApplication",
                                         "name": "T",
                                         "applicationCategory": "U",
                                         "operatingSystem": "any",
                                         "offers": {"@type": "Offer",
                                                    "price": "",
                                                    "priceCurrency": "USD"}}))
    assert "R3" in laws(R.audit([p]))


def test_R3_offer_list_with_one_bad_entry(tmp_path):
    p = page(tmp_path, "o5.html", ld(**{"@type": "WebApplication",
                                         "name": "T",
                                         "applicationCategory": "U",
                                         "operatingSystem": "any",
                                         "offers": [
                                             {"@type": "Offer", "price": "9",
                                              "priceCurrency": "USD"},
                                             {"@type": "Offer"}]}))
    assert "R3" in laws(R.audit([p]))


def test_no_offers_key_is_not_an_R3_finding(tmp_path):
    p = page(tmp_path, "o6.html", ld(**{"@type": "WebApplication",
                                         "name": "T",
                                         "applicationCategory": "U",
                                         "operatingSystem": "any"}))
    assert "R3" not in laws(R.audit([p]))      # optional property


# ---------------------------------------------------------------------------
# R4 aggregateRating
# ---------------------------------------------------------------------------

def _rating(rating_count):
    return ld(**{"@type": "WebApplication", "name": "T",
                 "applicationCategory": "U", "operatingSystem": "any",
                 "aggregateRating": {"@type": "AggregateRating",
                                     "ratingValue": "4.9",
                                     "ratingCount": rating_count}})


def test_R4_ratingCount_absent(tmp_path):
    p = page(tmp_path, "r0.html", _rating(None) if False else ld(
        **{"@type": "WebApplication", "name": "T",
           "applicationCategory": "U", "operatingSystem": "any",
           "aggregateRating": {"@type": "AggregateRating",
                               "ratingValue": "4.9"}}))
    assert "R4" in laws(R.audit([p]))


def test_R4_ratingCount_zero(tmp_path):
    p = page(tmp_path, "r1.html", _rating(0))
    assert "R4" in laws(R.audit([p]))


def test_R4_ratingCount_negative(tmp_path):
    p = page(tmp_path, "r2.html", _rating(-3))
    assert "R4" in laws(R.audit([p]))


def test_R4_ratingCount_word_three(tmp_path):
    p = page(tmp_path, "r3.html", _rating("three"))
    assert "R4" in laws(R.audit([p]))


def test_R4_ratingCount_boolean_true_rejected(tmp_path):
    p = page(tmp_path, "r4.html", _rating(True))
    assert "R4" in laws(R.audit([p]))


def test_R4_numeric_string_count_accepted(tmp_path):
    """Google examples ship ratingCount both as number and as a numeric
    string; only a non-numeric value is a defect."""
    p = page(tmp_path, "r5.html", _rating("1200"))
    assert "R4" not in laws(R.audit([p]))


def test_R4_float_count_accepted(tmp_path):
    p = page(tmp_path, "r6.html", _rating(43.0))
    assert "R4" not in laws(R.audit([p]))


# ---------------------------------------------------------------------------
# R5 dangling @id references
# ---------------------------------------------------------------------------

def test_R5_dangling_author_reference(tmp_path):
    p = page(tmp_path, "d.html", ld(
        **{"@type": "TechArticle", "headline": "H",
           "author": {"@id": "#nope"}}))
    res = R.audit([p])
    assert "R5" in laws(res)
    assert "#nope" in res["findings"][0]["detail"]


def test_R5_valid_reference_is_clean(tmp_path):
    p = page(tmp_path, "v.html", json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Person", "@id": "#me", "name": "Me"},
            {"@type": "TechArticle", "headline": "H",
             "author": {"@id": "#me"}}]}))
    assert R.audit([p])["findings"] == []


def test_R5_definition_with_two_properties_is_not_a_reference(tmp_path):
    """{"@id": "...", "name": ..., "url": ...} is an embedded node, not a
    pointer — it defines itself and must not trigger R5."""
    p = page(tmp_path, "e.html", ld(
        **{"@type": "TechArticle", "headline": "H",
           "author": {"@type": "Person", "@id": "#inline",
                      "name": "Inline", "url": "https://x.test/#inline"}}))
    assert "R5" not in laws(R.audit([p]))


def test_R5_reference_with_single_hint_property_still_checked(tmp_path):
    p = page(tmp_path, "h.html", ld(
        **{"@type": "TechArticle", "headline": "H",
           "publisher": {"@id": "#ghost", "name": "Ghost"}}))
    assert "R5" in laws(R.audit([p]))


def test_R5_across_blocks_in_one_file(tmp_path):
    """@ids are file-scoped: a reference in block 1 may resolve into block 2."""
    b1 = ld(**{"@type": "TechArticle", "headline": "H",
               "author": {"@id": "#later"}})
    b2 = ld(**{"@type": "Person", "@id": "#later", "name": "Later"})
    p = page(tmp_path, "x.html", b1, b2)
    assert "R5" not in laws(R.audit([p]))


def test_R5_never_resolves_across_files(tmp_path):
    """The id of file A must not rescue a dangling reference in file B."""
    a = page(tmp_path, "a.html", ld(**{"@type": "Person", "@id": "#p",
                                       "name": "P"}))
    b = page(tmp_path, "b.html", ld(**{"@type": "TechArticle",
                                        "headline": "H",
                                        "author": {"@id": "#p"}}))
    assert "R5" in laws(R.audit([a, b]))


def test_R5_reference_list(tmp_path):
    p = page(tmp_path, "l.html", ld(
        **{"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "item": {"@id": "#missing"}}]}))
    assert "R5" in laws(R.audit([p]))


# ---------------------------------------------------------------------------
# A2 unlinkable top-level nodes
# ---------------------------------------------------------------------------

def test_A2_multi_node_page_with_unlinked_node(tmp_path):
    p = page(tmp_path, "m.html", json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "url": "https://x.test/"},
            {"@type": "Person", "name": "P"}]}))
    res = R.audit([p])
    assert res["findings"] == []
    a2 = [a for a in res["advisories"] if a["law"] == "A2"]
    assert len(a2) == 2


def test_A2_referenced_node_has_id_so_no_advisory(tmp_path):
    p = page(tmp_path, "k.html", json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Person", "@id": "#p", "name": "P"},
            {"@type": "WebApplication", "@id": "https://x.test/app",
             "name": "A", "applicationCategory": "U", "author": {"@id": "#p"},
             "operatingSystem": "any"}]}))
    res = R.audit([p])
    assert "A2" not in [a["law"] for a in res["advisories"]]
    assert res["findings"] == []


def test_A2_single_node_page_silent(tmp_path):
    p = page(tmp_path, "s.html", ld(**{"@type": "WebApplication",
                                        "name": "T",
                                        "applicationCategory": "U",
                                        "operatingSystem": "any"}))
    assert "A2" not in [a["law"] for a in R.audit([p])["advisories"]]


# ---------------------------------------------------------------------------
# Person advisories
# ---------------------------------------------------------------------------

def test_P1_person_url_offcanonical(tmp_path):
    p = page(tmp_path, "pu.html", json.dumps({
        "@context": "https://schema.org",
        "@type": "Person", "name": "P", "jobTitle": "Lead",
        "sameAs": ["https://github.com/p"],
        "url": "https://legacy.example/p"}))
    res = R.audit([p])
    assert "P1" in [a["law"] for a in res["advisories"]]


def test_P1_person_url_absent(tmp_path):
    p = page(tmp_path, "pn.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person",
        "name": "P", "sameAs": ["https://github.com/p"]}))
    assert "P1" in [a["law"] for a in R.audit([p])["advisories"]]


def test_P1_trailing_slash_difference_is_clean(tmp_path):
    p = page(tmp_path, "ps.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person",
        "name": "P", "sameAs": ["https://github.com/p"],
        "url": "https://jonathonhendersonphd.com"}))
    res = R.audit([p], canonical_url="https://jonathonhendersonphd.com/")
    assert "P1" not in [a["law"] for a in res["advisories"]]


def test_P1_custom_canonical_url_accepted(tmp_path):
    p = page(tmp_path, "pc.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person",
        "name": "P", "sameAs": ["https://github.com/p"],
        "url": "https://example.org/"}))
    res = R.audit([p], canonical_url="https://example.org/")
    assert "P1" not in [a["law"] for a in res["advisories"]]


def test_P2_identity_person_without_sameAs(tmp_path):
    p = page(tmp_path, "pi.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person",
        "name": "P", "jobTitle": "Evaluator",
        "url": "https://jonathonhendersonphd.com/"}))
    res = R.audit([p])
    assert "P2" in [a["law"] for a in res["advisories"]]


def test_P2_sameAs_list_of_empty_strings_counts_as_missing(tmp_path):
    p = page(tmp_path, "pz.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person",
        "name": "P", "knowsAbout": "evaluation",
        "url": "https://jonathonhendersonphd.com/",
        "sameAs": ["", "  "]}))
    assert "P2" in [a["law"] for a in R.audit([p])["advisories"]]


def test_P2_bare_name_person_is_not_identity_grade(tmp_path):
    """A byline Person inside an article is not an identity node; requiring
    sameAs there would fire on every inline author."""
    p = page(tmp_path, "pb.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person",
        "name": "Jonathon Henderson",
        "url": "https://jonathonhendersonphd.com/"}))
    res = R.audit([p])
    assert "P2" not in [a["law"] for a in res["advisories"]]
    assert res["census"]["person_nodes"] == 1


# ---------------------------------------------------------------------------
# extraction shapes
# ---------------------------------------------------------------------------

def test_list_root_block_nodes_walked(tmp_path):
    p = page(tmp_path, "lr.html", json.dumps([
        {"@context": "https://schema.org", "@type": "WebApplication",
         "operatingSystem": "any"},
        {"@context": "https://schema.org", "@type": "Person",
         "name": "Q"}]))
    res = R.audit([p])
    assert "R1" in laws(res) and "R2" in laws(res)


def test_nested_software_node_inside_article(tmp_path):
    p = page(tmp_path, "nn.html", ld(
        **{"@type": "TechArticle", "headline": "H",
           "about": {"@type": "SoftwareApplication",
                     "applicationCategory": "Utilities"}}))
    res = R.audit([p])
    assert res["census"]["software_nodes"] == 1
    assert "R1" in laws(res)


def test_type_array_matches_software(tmp_path):
    p = page(tmp_path, "ta.html", ld(
        **{"@type": ["WebApplication", "SoftwareApplication"],
           "applicationCategory": "Utilities"}))
    assert "R1" in laws(R.audit([p]))
    assert R.audit([p])["census"]["software_nodes"] == 1   # one node, two types


def test_invalid_json_block_counted_but_not_lawed(tmp_path):
    p = page(tmp_path, "bad.html", "{ this is not json ,,,", GOOD_SOFTWARE)
    res = R.audit([p])
    c = res["census"]
    assert c["blocks_total"] == 2 and c["blocks_parsed"] == 1
    assert res["findings"] == []          # syntax is W263's law, not ours


def test_empty_block_skipped(tmp_path):
    p = page(tmp_path, "eb.html", "   ")
    res = R.audit([p])
    assert res["census"]["blocks_parsed"] == 0
    assert res["findings"] == []


def test_script_attribute_order_case_insensitive(tmp_path):
    p = tmp_path / "ao.html"
    p.write_text('<html><head><script type="application/ld+json" '
                 'id="x">%s</script></head><body>y</body></html>'
                 % ld(**{"@type": "WebApplication", "name": "T"}),
                 encoding="utf-8")
    res = R.audit([str(p)])
    assert "R2" in laws(res)              # W338 attribute-order bug guarded


# ---------------------------------------------------------------------------
# software-type set
# ---------------------------------------------------------------------------

def test_custom_software_types_extend_detection(tmp_path):
    p = page(tmp_path, "st.html", ld(**{"@type": "VideoGame",
                                         "operatingSystem": "any"}))
    assert R.audit([p])["census"]["software_nodes"] == 0
    res = R.audit([p], software_types=R.SOFTWARE_TYPES + ("VideoGame",))
    assert res["census"]["software_nodes"] == 1
    assert "R1" in laws(res)


def test_article_nodes_do_not_trigger_software_laws(tmp_path):
    p = page(tmp_path, "ar.html", ld(**{"@type": "TechArticle",
                                         "headline": "H",
                                         "author": {"@type": "Person",
                                                    "name": "A"}}))
    res = R.audit([p])
    assert res["census"]["software_nodes"] == 0
    assert not [f for f in res["findings"] if f["law"] in ("R1", "R2", "R3")]


# ---------------------------------------------------------------------------
# census / determinism / errors
# ---------------------------------------------------------------------------

def test_census_counts(tmp_path):
    a = page(tmp_path, "c1.html", json.dumps({
        "@context": "https://schema.org", "@graph": [
            {"@type": "Person", "@id": "#p", "name": "P",
             "url": "https://jonathonhendersonphd.com/"},
            {"@type": "WebApplication", "@id": "https://x/a", "name": "A",
             "applicationCategory": "U", "author": {"@id": "#p"}}]}),
        GOOD_SOFTWARE)
    b = page(tmp_path, "c2.html", ld(**{"@type": "SoftwareApplication",
                                         "name": "S"}))
    res = R.audit([a, b])
    c = res["census"]
    assert c["pages_scanned"] == 2
    assert c["blocks_total"] == 3 and c["blocks_parsed"] == 3
    assert c["software_nodes"] == 3
    assert c["person_nodes"] == 1
    assert c["ids_defined"] == 2          # file a: #p + https://x/a; b: none
    assert c["refs_total"] == 1


def test_output_order_deterministic(tmp_path):
    files = sorted([page(tmp_path, "z.html",
                         ld(**{"@type": "WebApplication"})),
                    page(tmp_path, "y.html",
                         ld(**{"@type": "SoftwareApplication"}))])
    r1 = R.audit(files)
    r2 = R.audit(files)
    assert json.dumps(r1["findings"], sort_keys=True) == \
        json.dumps(r2["findings"], sort_keys=True)
    paths = [f["file"] for f in r1["findings"]]
    assert paths == sorted(paths)


def test_unreadable_file_marked(tmp_path):
    missing = str(tmp_path / "nope.html")
    res = R.audit([missing, page(tmp_path, "ok.html", GOOD_SOFTWARE)])
    assert res["rc"] == 0
    assert len(res["read_errors"]) == 1
    assert res["census"]["pages_scanned"] == 1


def test_all_unreadable_rc2(tmp_path):
    res = R.audit([str(tmp_path / "ghost.html")])
    assert res["rc"] == 2


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def test_cli_json_ok(tmp_path):
    p = page(tmp_path, "cli.html", GOOD_SOFTWARE)
    rc = R.main([p, "--json"])
    assert rc == 0


def test_cli_quiet_returns_rc1(tmp_path, capsys):
    p = page(tmp_path, "q.html", ld(**{"@type": "WebApplication"}))
    assert R.main([p, "--quiet"]) == 1
    assert capsys.readouterr().out == ""


def test_cli_no_inputs_rc2(capsys):
    assert R.main([]) == 2
    assert "no HTML inputs" in capsys.readouterr().err


def test_cli_root_not_a_directory_rc2(tmp_path):
    f = tmp_path / "plain.txt"
    f.write_text("x")
    assert R.main(["--root", str(f)]) == 2


def test_cli_root_scans_recursive(tmp_path):
    sub = tmp_path / "site" / "deep"
    sub.mkdir(parents=True)
    (sub / "a.html").write_text("<html><head>%s</head></html>"
                                % ('<script type="application/ld+json">%s'
                                   '</script>'
                                   % ld(**{"@type": "WebApplication"})),
                                encoding="utf-8")
    (tmp_path / "site" / "b.txt").write_text("ignored", encoding="utf-8")
    assert R.main(["--root", str(tmp_path / "site"), "--quiet"]) == 1


def test_cli_canonical_url_flag(tmp_path):
    p = page(tmp_path, "cu.html", json.dumps({
        "@context": "https://schema.org", "@type": "Person", "name": "P",
        "sameAs": ["https://github.com/p"], "url": "https://example.net/"}))
    res = R.audit([p], canonical_url="https://example.net/")
    assert "P1" not in [a["law"] for a in res["advisories"]]


# ---------------------------------------------------------------------------
# shipped example self-demo
# ---------------------------------------------------------------------------

def test_example_fixture_demonstrates_every_code_path():
    res = R.audit([str(EXAMPLE)])
    assert res["rc"] == 1
    assert set(laws(res)) == {"R1", "R2", "R3", "R4", "R5"}
    assert set(a["law"] for a in res["advisories"]) == {"A1", "A2", "P1", "P2"}
    c = res["census"]
    assert c["blocks_total"] == 3 and c["blocks_parsed"] == 2  # invalid block
    assert c["software_nodes"] == 2 and c["person_nodes"] == 1
    assert all(f["law"] != "A2" for f in res["findings"])      # advisory-only
