"""Targeted pins for tools/check_og_card_lengths.py (W205).

Each test pins ONE observable law, measured against the cited cap table:
  og:title 60 · twitter:title 70 · og:description 160 ·
  twitter:description 200 · twitter:image:alt 420, length = decoded code
  points, first-wins, whitespace-only = empty, card type case-insensitive,
  the URL-scheme law over EVERY url-bearing property, determinism, and the
  0/1/2 exit-code contract.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parent / "check_og_card_lengths.py"
sys.path.insert(0, str(TOOL.parent))

import check_og_card_lengths as clm  # noqa: E402

EX = clm.extract
AP = clm.audit_page
APAGES = clm.audit_pages
MD = clm.render_md


def head(*lines):
    return "<!doctype html>\n<html><head>\n" + "\n".join(lines) + "\n</head></html>\n"


def og(key, value):
    return f'<meta property="{key}" content="{value}">'


def tw(key, value):
    return f'<meta name="{key}" content="{value}">'


def kinds(payload, field="findings"):
    return [row["kind"] for row in payload[field]]


# ----------------------------------------------------------------- table
def test_schema_constant():
    assert clm.SCHEMA == "l3-portfolio/og-card-lengths/v1"


def test_cap_table_is_the_cited_numbers():
    assert clm.SURFACE_CAPS == {"og:title": 60, "twitter:title": 70,
                                "og:description": 160,
                                "twitter:description": 200,
                                "twitter:image:alt": 420}


def test_bands_are_cited_bands():
    assert clm.TITLE_BAND == (60, 90)
    assert clm.DESCRIPTION_BAND == (155, 200)


def test_url_surfaces_are_the_five_url_bearers():
    assert clm.URL_SURFACES == ("og:url", "og:image", "og:image:secure_url",
                                "twitter:image", "twitter:player")


def test_card_types_are_the_four_x_cards():
    assert clm.CARD_TYPES == ("summary", "summary_large_image", "app",
                              "player")


# ------------------------------------------------------------ extract
def test_extract_reads_property_and_name_metas():
    surfaces = EX(head(og("og:title", "T"), tw("twitter:card", "summary")))
    assert surfaces["og:title"] == ("T", 3)
    assert surfaces["twitter:card"] == ("summary", 4)


def test_extract_is_attribute_order_agnostic():
    surfaces = EX(head('<meta content="T" property="og:title">'))
    assert surfaces["og:title"][0] == "T"


def test_extract_is_case_insensitive_on_the_key():
    surfaces = EX(head('<meta property="OG:TITLE" content="T">'))
    assert surfaces["og:title"][0] == "T"


def test_extract_first_wins_on_a_repeated_property():
    surfaces = EX(head(og("og:title", "FIRST"), og("og:title", "SECOND")))
    assert surfaces["og:title"] == ("FIRST", 3)


def test_extract_captures_title_element_and_canonical():
    surfaces = EX(head("<title>Page &amp; title</title>",
                       '<link rel="canonical" href="https://e.test/x/">'))
    assert surfaces["title"] == ("Page & title", 3)
    assert surfaces["canonical"] == ("https://e.test/x/", 4)


def test_extract_maps_meta_description_to_the_unjudged_surface():
    surfaces = EX(head(tw("description", "d")))
    assert surfaces["meta_description"] == ("d", 3)


# ------------------------------------------------------- per-surface caps
def test_og_title_at_sixty_fits_and_at_sixty_one_finds():
    assert EX(head(og("og:title", "a" * 60)))["og:title"][0] == "a" * 60
    payload = APAGES([("p", head(og("og:title", "a" * 61)))])
    assert kinds(payload) == ["title_oversized"]
    assert payload["findings"][0]["limit"] == 60
    assert payload["findings"][0]["value"] == 61


def test_twitter_title_uses_seventy_not_sixty():
    """The matrix axis: 65 chars is a FINDING on og:title and FITS twitter."""
    over = APAGES([("p", head(og("og:title", "a" * 65)))])
    fits = APAGES([("p", head(tw("twitter:title", "a" * 65)))])
    assert kinds(over) == ["title_oversized"]
    assert kinds(fits) == []
    at_seventy = APAGES([("p", head(tw("twitter:title", "a" * 70)))])
    assert kinds(at_seventy) == []
    over_seventy = APAGES([("p", head(tw("twitter:title", "a" * 71)))])
    assert kinds(over_seventy) == ["title_oversized"]
    assert over_seventy["findings"][0]["value"] == 71


def test_og_description_cap_is_one_sixty():
    assert kinds(APAGES([("p", head(og("og:description", "d" * 160)))])) == []
    payload = APAGES([("p", head(og("og:description", "d" * 161)))])
    assert kinds(payload) == ["description_oversized"]
    assert payload["findings"][0]["value"] == 161


def test_twitter_description_cap_is_two_hundred():
    assert kinds(APAGES([("p", head(tw("twitter:description", "d" * 200)))])) == []
    payload = APAGES([("p", head(tw("twitter:description", "d" * 201)))])
    assert kinds(payload) == ["description_oversized"]


def test_image_alt_cap_is_four_hundred_twenty():
    short = tw("twitter:image:alt", "a" * 420)
    assert kinds(APAGES([("p", head(short))])) == []
    payload = APAGES([("p", head(tw("twitter:image:alt", "a" * 421)))])
    assert kinds(payload) == ["image_alt_oversized"]


def test_matrix_row_records_the_cap_and_the_overflow():
    payload = APAGES([("p", head(og("og:title", "a" * 63)))])
    row = payload["matrix"][0]
    assert row == {"page": "p", "surface": "og:title", "length": 63,
                   "cap": 60, "verdict": "truncated_by_3", "line": 3}


def test_matrix_fits_verdict_on_a_clean_surface():
    payload = APAGES([("p", head(og("og:title", "a" * 10)))])
    assert payload["matrix"][0]["verdict"] == "fits"


# ------------------------------------------------------------ advisories
def test_band_advisories_fire_with_the_finding():
    payload = APAGES([("p", head(og("og:title", "a" * 75),
                                 og("og:description", "d" * 175)))])
    assert kinds(payload) == ["title_oversized", "description_oversized"]
    assert kinds(payload, "advisories") == ["title_within_platform_band",
                                            "description_within_platform_band"]


def test_band_advisories_stop_at_the_band_edge():
    payload = APAGES([("p", head(og("og:title", "a" * 91),
                                 og("og:description", "d" * 201)))])
    assert len(payload["findings"]) == 2
    assert kinds(payload, "advisories") == []


def test_band_advisory_absent_at_the_strict_cap():
    payload = APAGES([("p", head(og("og:title", "a" * 60)))])
    assert kinds(payload, "advisories") == []


def test_unjudged_surfaces_are_advisories_never_findings():
    payload = APAGES([("p", head("<title>Long enough to be interesting</title>",
                                 tw("description", "also long enough")))])
    assert payload["findings"] == []
    assert kinds(payload, "advisories") == ["surface_unjudged_no_cap",
                                            "surface_unjudged_no_cap"]
    assert all(row["cap"] is None for row in payload["matrix"])
    assert all(row["verdict"] == "unjudged" for row in payload["matrix"])


# ------------------------------------------------------- measurement law
def test_entity_counts_as_one_character():
    """61 source characters decode to 57 displayed -> fits under 60."""
    title = "a" * 55 + "&amp;" + "b"
    assert len(title) == 61
    surfaces = EX(head(og("og:title", title)))
    # convert_charrefs decodes at parse time, so the stored surface is the
    # DECODED value the platform actually truncates.
    assert surfaces["og:title"][0] == "a" * 55 + "&" + "b"
    payload = APAGES([("p", head(og("og:title", title)))])
    assert payload["matrix"][0]["length"] == 57
    assert payload["findings"] == []


def test_double_encoded_entity_decodes_to_one_character():
    """``&amp;amp;`` survives the parser as ``&amp;``; _display_length
    decodes it again, so it still counts as ONE character."""
    payload = APAGES([("p", head(og("og:title", "a" * 59 + "&amp;amp;")))])
    assert payload["matrix"][0]["length"] == 60
    assert payload["findings"] == []


def test_entity_pushes_over_the_cap():
    long_title = "a" * 59 + "&amp;"     # 64 source chars, 60 displayed
    assert APAGES([("p", head(og("og:title", long_title)))])["findings"] == []
    over = "a" * 60 + "&amp;"           # 61 displayed -> finding
    payload = APAGES([("p", head(og("og:title", over)))])
    assert payload["matrix"][0]["length"] == 61
    assert kinds(payload) == ["title_oversized"]


def test_emoji_counts_as_one_code_point():
    title = "\U0001f680" * 60
    payload = APAGES([("p", head(og("og:title", title)))])
    assert payload["matrix"][0]["length"] == 60
    assert payload["findings"] == []
    payload = APAGES([("p", head(og("og:title", "\U0001f680" * 61)))])
    assert payload["matrix"][0]["length"] == 61
    assert kinds(payload) == ["title_oversized"]


def test_accented_char_is_one_code_point_not_two_bytes():
    title = "\u00e9" * 60
    payload = APAGES([("p", head(og("og:title", title)))])
    assert payload["matrix"][0]["length"] == 60
    assert payload["findings"] == []


# ------------------------------------------------------- empty vs missing
def test_whitespace_only_surface_is_empty_not_missing():
    payload = APAGES([("p", head(og("og:title", "   "),
                                 tw("description", "\t\n")))])
    assert payload["matrix"] == []
    assert payload["findings"] == []
    assert payload["advisories"] == []


def test_absent_surface_produces_no_row():
    payload = APAGES([("p", head(tw("twitter:card", "summary")))])
    assert payload["matrix"] == []


def test_empty_first_wins_pair_falls_through_to_no_row():
    payload = APAGES([("p", head(og("og:title", "  "), og("og:title", "real")))])
    # first-wins keeps the EMPTY value, so the surface is empty -> no row
    assert payload["matrix"] == []


# ------------------------------------------------------------ url scheme
@pytest.mark.parametrize("surface", clm.URL_SURFACES)
def test_every_url_bearing_property_is_checked_for_http(surface):
    tag = og(surface, "http://e.test/x.png") if surface.startswith("og:") \
        else tw(surface, "http://e.test/x.png")
    payload = APAGES([("p", head(tag))])
    assert kinds(payload) == ["url_scheme_not_https"]
    assert payload["findings"][0]["limit"] == "https"


@pytest.mark.parametrize("surface", clm.URL_SURFACES)
def test_every_url_bearing_property_must_be_absolute(surface):
    tag = og(surface, "/assets/x.png") if surface.startswith("og:") \
        else tw(surface, "/assets/x.png")
    payload = APAGES([("p", head(tag))])
    assert kinds(payload) == ["url_not_absolute"]


@pytest.mark.parametrize("surface", clm.URL_SURFACES)
def test_every_url_bearing_property_accepts_https(surface):
    tag = og(surface, "https://e.test/x.png") if surface.startswith("og:") \
        else tw(surface, "https://e.test/x.png")
    payload = APAGES([("p", head(tag))])
    assert payload["findings"] == []
    assert payload["advisories"] == []


def test_protocol_relative_is_an_advisory_not_a_finding():
    payload = APAGES([("p", head(tw("twitter:image", "//e.test/x.png")))])
    assert payload["findings"] == []
    assert kinds(payload, "advisories") == ["url_protocol_relative"]


def test_data_uri_satisfies_the_scheme_law():
    payload = APAGES([("p", head(og("og:image", "data:image/png;base64,AAA")))])
    assert payload["findings"] == []


def test_first_wins_anchors_the_url_finding_at_the_first_line():
    payload = APAGES([("p", head(og("og:image", "http://e.test/a.png"),
                                 og("og:image", "https://e.test/b.png")))])
    assert payload["findings"][0]["line"] == 3
    assert payload["findings"][0]["value"] == "http://e.test/a.png"


# ------------------------------------------------------------ card type
def test_invalid_card_type_is_a_finding():
    payload = APAGES([("p", head(tw("twitter:card", "hero")))])
    assert kinds(payload) == ["card_type_invalid"]


def test_card_type_is_case_insensitive():
    payload = APAGES([("p", head(tw("twitter:card", "SUMMARY_LARGE_IMAGE")))])
    assert kinds(payload) == []


def test_player_card_missing_required_tags_is_a_finding():
    payload = APAGES([("p", head(tw("twitter:card", "player")))])
    assert kinds(payload) == ["card_type_required_tag_missing"]
    assert "twitter:player, twitter:player:width, " \
           "twitter:player:height" in payload["findings"][0]["detail"]


def test_complete_player_card_passes():
    payload = APAGES([("p", head(tw("twitter:card", "player"),
                                 tw("twitter:player", "https://e.test/p"),
                                 tw("twitter:player:width", "480"),
                                 tw("twitter:player:height", "360"),
                                 tw("twitter:image", "https://e.test/p.jpg")))])
    assert payload["findings"] == []


def test_app_card_needs_both_store_ids():
    payload = APAGES([("p", head(tw("twitter:card", "app"),
                                 tw("twitter:app:id:iphone", "123")))])
    assert kinds(payload) == ["card_type_required_tag_missing"]
    assert "twitter:app:id:googleplay" in payload["findings"][0]["detail"]


def test_summary_card_needs_no_extra_tags():
    payload = APAGES([("p", head(tw("twitter:card", "summary")))])
    assert payload["findings"] == []


# ------------------------------------------------------- purity / order
def test_audit_is_pure_across_calls():
    pages = [("p", head(og("og:title", "a" * 61)))]
    assert APAGES(pages) == APAGES(pages)


def test_findings_are_sorted_by_page_law_kind_line():
    payload = APAGES([("b", head(og("og:title", "a" * 61))),
                      ("a", head(tw("twitter:image", "http://e.test/x.png"))),
                      ("c", head(og("og:image", "/x.png")))])
    ordered = [(f["page"], f["law"], f["kind"], f["line"])
               for f in payload["findings"]]
    assert ordered == sorted(ordered)
    assert [f["page"] for f in payload["findings"]] == ["a", "b", "c"]


def test_multi_page_counts_are_aggregated():
    payload = APAGES([("a", head(og("og:title", "a" * 61))),
                      ("b", head(og("og:title", "ok")))])
    assert payload["pages"] == 2
    assert len(payload["findings"]) == 1
    assert len(payload["matrix"]) == 2


# ------------------------------------------------------------ markdown
def test_render_md_contains_every_section():
    payload = APAGES([("p", head(og("og:title", "a" * 61)))])
    text = MD(payload)
    assert "# Social card lengths & URL schemes" in text
    assert "## Length matrix" in text
    assert "## Findings" in text
    assert "## Advisories" in text
    assert "title_oversized" in text
    # 61 chars is over the strict 60 AND inside the 60-90 band, so the report
    # carries one finding and one advisory for the same surface.
    assert "_Total: 1 finding(s), 1 advisory(ies)._" in text
    assert "title_within_platform_band" in text


def test_render_md_uses_an_em_dash_for_an_unjudged_cap():
    payload = APAGES([("p", head("<title>x</title>"))])
    assert "| \u2014 | unjudged |" in MD(payload)


def test_render_md_is_deterministic():
    payload = APAGES([("p", head(og("og:title", "a" * 61),
                                 og("og:image", "http://e.test/x.png")))])
    second = APAGES([("p", head(og("og:title", "a" * 61),
                                og("og:image", "http://e.test/x.png")))])
    assert MD(payload) == MD(second)


# ---------------------------------------------------------------- CLI
def _run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, check=False)


def test_cli_clean_exits_zero(tmp_path):
    page = tmp_path / "clean.html"
    page.write_text(head(og("og:title", "Fine"), og("og:image", "https://e.test/i.png"),
                         og("og:url", "https://e.test/"),
                         '<link rel="canonical" href="https://e.test/">'),
                    encoding="utf-8")
    proc = _run("--file", str(page))
    assert proc.returncode == 0
    assert "_Total: 0 finding(s), 0 advisory(ies)._" in proc.stdout


def test_cli_findings_exits_one(tmp_path):
    page = tmp_path / "over.html"
    page.write_text(head(og("og:title", "a" * 61)), encoding="utf-8")
    assert _run("--file", str(page)).returncode == 1


def test_cli_usage_errors_exits_two(tmp_path):
    assert _run().returncode == 2
    assert _run("--root", str(tmp_path / "nope")).returncode == 2
    assert _run("--file", str(tmp_path / "nope.html")).returncode == 2


def test_cli_json_payload_round_trips(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(head(og("og:title", "a" * 61)), encoding="utf-8")
    proc = _run("--file", str(page), "--json", "--quiet")
    payload = json.loads(proc.stdout)
    assert payload["schema"] == clm.SCHEMA
    assert payload["pages"] == 1
    assert payload["findings"][0]["kind"] == "title_oversized"


def test_cli_out_writes_json_and_markdown(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(head(og("og:title", "Fine")), encoding="utf-8")
    out_json = tmp_path / "r.json"
    out_md = tmp_path / "r.md"
    assert _run("--file", str(page), "--quiet", "--out", str(out_json)).returncode == 0
    assert _run("--file", str(page), "--quiet", "--out", str(out_md)).returncode == 0
    assert json.loads(out_json.read_text(encoding="utf-8"))["schema"] == clm.SCHEMA
    assert out_md.read_text(encoding="utf-8").startswith(
        "# Social card lengths")


def test_cli_root_walk_is_deterministic(tmp_path):
    for name in ("b.html", "a.html"):
        (tmp_path / name).write_text(head(og("og:title", "Fine")),
                                     encoding="utf-8")
    proc = _run("--root", str(tmp_path), "--json", "--quiet")
    payload = json.loads(proc.stdout)
    assert [r["page"] for r in payload["results"]] == sorted(
        r["page"] for r in payload["results"])


def test_cli_json_output_is_byte_stable(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(head(og("og:title", "a" * 61),
                         og("og:image", "http://e.test/i.png")),
                    encoding="utf-8")
    first = _run("--file", str(page), "--json", "--quiet").stdout
    second = _run("--file", str(page), "--json", "--quiet").stdout
    assert first == second
    assert json.loads(first) == json.loads(second)


def test_cli_json_quiet_prints_only_json(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(head(og("og:title", "Fine")), encoding="utf-8")
    proc = _run("--file", str(page), "--json", "--quiet")
    assert proc.stdout.startswith("{")
    assert "Length matrix" not in proc.stdout


def test_cli_quiet_alone_prints_nothing(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(head(og("og:title", "Fine")), encoding="utf-8")
    proc = _run("--file", str(page), "--quiet")
    assert proc.stdout == ""
    assert proc.returncode == 0


def test_cli_json_and_md_print_both(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(head(og("og:title", "Fine")), encoding="utf-8")
    proc = _run("--file", str(page), "--json", "--md", "--quiet")
    assert proc.stdout.startswith("{")
    assert "Length matrix" in proc.stdout


# --------------------------------------------------------- stdlib only
def test_module_imports_only_stdlib():
    source = TOOL.read_text(encoding="utf-8")
    imports = set(re.findall(r"^(?:import|from)\s+([A-Za-z_][\w.]*)",
                             source, re.M))
    allowed = {"argparse", "html", "json", "os", "re", "sys", "pathlib",
               "html.parser", "__future__"}
    assert imports <= allowed, imports - allowed


def test_no_clock_in_the_module():
    source = TOOL.read_text(encoding="utf-8")
    assert "datetime" not in source
    assert "time.time" not in source
    assert "random" not in source


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))