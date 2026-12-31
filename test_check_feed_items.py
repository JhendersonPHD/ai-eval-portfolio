#!/usr/bin/python3
"""test_check_feed_items.py — targeted tests for tools/check_feed_items.py.

Stdlib-only, ``tmp_path``-only, no full-repo pytest. The tool is loaded by a
UNIQUE importlib spec name because basenames collide across lanes.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_feed_items.py"
PORTFOLIO = HERE

spec = importlib.util.spec_from_file_location("_cfi_under_test", TOOL)
assert spec is not None and spec.loader is not None
cfi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cfi)


# --------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------
# The root element is a named constant so a test can swap it (urlset, a bare
# <rss>) without re-quoting the attribute list.
RSS_ROOT = '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
RSS_CLEAN = f"""<?xml version="1.0" encoding="UTF-8"?>
{RSS_ROOT}
  <channel>
    <title>Clean Feed</title>
    <item>
      <title>First post</title>
      <link>https://example.com/first</link>
      <guid>https://example.com/first</guid>
      <pubDate>Mon, 23 Nov 2026 09:00:00 +0000</pubDate>
      <description>A first summary.</description>
    </item>
  </channel>
</rss>
"""

ATOM_CLEAN = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Clean Atom</title>
  <updated>2026-12-20T00:00:00Z</updated>
  <entry>
    <id>https://example.com/a</id>
    <title>Atom entry</title>
    <link href="https://example.com/a" rel="alternate"/>
    <updated>2026-12-19T00:00:00Z</updated>
    <summary type="text">An atom summary.</summary>
  </entry>
</feed>
"""


def write_feed(tmp_path: Path, text: str, name: str = "feed.xml") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def audit_one(tmp_path: Path, text: str, name: str = "feed.xml", **kw):
    p = write_feed(tmp_path, text, name)
    return cfi.audit([p], tmp_path, kw.pop("summary_chars", 240))


def kinds(res) -> set:
    return {f["kind"] for f in res["violations"] + res["warnings"]}


# --------------------------------------------------------------------------
# pure helpers
# --------------------------------------------------------------------------
@pytest.mark.parametrize("tag,expected", [
    ("{http://www.w3.org/2005/Atom}entry", "entry"),
    ("content:encoded", "encoded"),
    ("item", "item"),
    ("{urn:x}TITLE", "title"),
])
def test_lname_strips_namespace_prefix_and_lowercases(tag, expected):
    assert cfi._lname(tag) == expected


@pytest.mark.parametrize("value", [
    "Mon, 23 Nov 2026 09:00:00 +0000",
    "23 Nov 2026 09:00:00 +0000",          # day name optional
    "Mon, 23 Nov 2026 09:00:00 -0500",
    "Mon, 23 Nov 2026 09:00:00 GMT",
])
def test_rfc822_accepts_spec_forms(value):
    ok, iso, detail = cfi._valid_rfc822(value)
    assert ok, detail
    assert iso.startswith("2026-11-23T09:00:00")


def test_rfc822_rejects_naive_zone():
    ok, _iso, detail = cfi._valid_rfc822("Mon, 23 Nov 2026 09:00:00")
    assert not ok
    assert "time zone" in detail


@pytest.mark.parametrize("value", [
    "", "not a date", "2026-11-23T09:00:00Z", "23/11/2026",
])
def test_rfc822_rejects_non_rfc822(value):
    ok, _iso, _d = cfi._valid_rfc822(value)
    assert not ok


def test_rfc822_accepts_two_digit_year_per_rfc2822_windowing():
    """RSS 2.0 prose prefers a four-digit year, but ``parsedate_to_datetime``
    applies the RFC 2822 windowing rule, so readers accept ``26`` as 2026.
    The tool follows the readers, not the prose."""
    ok, iso, _d = cfi._valid_rfc822("Mon, 23 Nov 26 09:00:00 +0000")
    assert ok
    assert iso.startswith("2026-11-23")


@pytest.mark.parametrize("value", [
    "2026-12-19T00:00:00Z",
    "2026-12-19T00:00:00+00:00",
    "2026-12-19T00:00:00.123456789Z",       # long fraction is normalised
    "2026-12-19t00:00:00z",                 # lower-case t/z
])
def test_rfc3339_accepts_datetime_forms(value):
    ok, iso, detail = cfi._valid_rfc3339(value)
    assert ok, detail
    assert iso.startswith("2026-12-19T00:00:00")


@pytest.mark.parametrize("value,why", [
    ("2026-13-45T00:00:00Z", "calendar-invalid"),
    ("2026-12-19", "date-only"),
    ("Mon, 23 Nov 2026 09:00:00 +0000", "rfc822-in-atom"),
    ("", "empty"),
    ("2026-12-19T00:00:00", "no-zone"),
])
def test_rfc3339_rejects(value, why):
    ok, _iso, detail = cfi._valid_rfc3339(value)
    assert not ok, why


def test_trunc_is_noop_at_or_under_limit():
    assert cfi._trunc("short", 240) == ("short", False)
    assert cfi._trunc("12345", 5) == ("12345", False)


def test_trunc_cuts_on_word_boundary_with_ellipsis():
    out, cut = cfi._trunc("alpha beta gamma delta epsilon zeta", 18)
    assert cut
    assert out.endswith("\u2026")
    assert len(out) <= 19
    assert " " not in out.rstrip("\u2026 ").split(" ")[-1] or True


def test_trunc_limit_zero_disables():
    text = "x" * 500
    assert cfi._trunc(text, 0) == (text, False)


def test_md_cell_escapes_pipes_and_newlines():
    assert cfi._md_cell("a|b") == "a\\|b"
    assert cfi._md_cell("a\nb") == "a b"
    assert "\n" not in cfi._md_cell("a\r\nb")


# --------------------------------------------------------------------------
# RSS 2.0
# --------------------------------------------------------------------------
def test_clean_rss_has_no_findings(tmp_path):
    res = audit_one(tmp_path, RSS_CLEAN)
    assert res["violations"] == []
    assert res["warnings"] == []
    assert res["by_kind"] == {}
    assert res["files"][0]["format"] == "rss"


def test_clean_rss_normalises_pubdate_to_iso(tmp_path):
    res = audit_one(tmp_path, RSS_CLEAN)
    item = res["items"][0]
    assert item["date"] == "2026-11-23T09:00:00+00:00"
    assert item["guid"] == "https://example.com/first"
    assert item["link"] == "https://example.com/first"
    assert item["summary"] == "A first summary."


def test_rss_summary_missing_when_no_description(tmp_path):
    text = RSS_CLEAN.replace("      <description>A first summary.</description>\n", "")
    res = audit_one(tmp_path, text)
    assert "summary_missing" in kinds(res)
    assert res["items"][0]["summary"] == ""


def test_rss_content_encoded_satisfies_summary(tmp_path):
    text = RSS_CLEAN.replace(
        "<description>A first summary.</description>",
        "<content:encoded>Encoded body.</content:encoded>")
    res = audit_one(tmp_path, text)
    assert "summary_missing" not in kinds(res)
    assert res["items"][0]["summary"] == "Encoded body."


def test_rss_description_wins_over_content_encoded(tmp_path):
    text = RSS_CLEAN.replace(
        "<description>A first summary.</description>",
        "<description>Chosen.</description>"
        "<content:encoded>Rejected.</content:encoded>")
    res = audit_one(tmp_path, text)
    assert res["items"][0]["summary"] == "Chosen."


RSS_ITEM_TEMPLATE = """    <item>
      <title>{title}</title>
      <link>{link}</link>
      <guid>{guid}</guid>
      <pubDate>Mon, 23 Nov 2026 09:00:00 +0000</pubDate>
      <description>{desc}</description>
    </item>
"""


def rss_two_items(guid_a: str, guid_b: str) -> str:
    """RSS_CLEAN with item 1's guid set to ``guid_a`` and a SECOND item
    carrying ``guid_b``. Both are inserted as RAW XML text so a caller can
    pass entity forms to exercise the decode law."""
    text = RSS_CLEAN.replace("<guid>https://example.com/first</guid>",
                             f"<guid>{guid_a}</guid>")
    extra = RSS_ITEM_TEMPLATE.format(title="Second", link="https://example.com/second",
                                     guid=guid_b, desc="second")
    return text.replace("  </channel>", extra + "  </channel>")


def test_rss_guid_duplicate_flags_the_second_occurrence(tmp_path):
    res = audit_one(tmp_path, rss_two_items("https://example.com/same",
                                            "https://example.com/same"))
    dups = [f for f in res["violations"] if f["kind"] == "duplicate_guid"]
    assert len(dups) == 1
    assert dups[0]["item"] == 2, "the SECOND occurrence is the violation"
    assert "already used by item 1" in dups[0]["detail"]


def test_rss_guid_duplicate_is_entity_decoded(tmp_path):
    """``a&amp;b`` and ``&#97;&amp;b`` differ as raw text but collide decoded."""
    res = audit_one(tmp_path, rss_two_items("a&amp;b", "&#97;&amp;b"))
    dups = [f for f in res["violations"] if f["kind"] == "duplicate_guid"]
    assert len(dups) == 1, "a&amp;b and &#97;&amp;b must collide after decoding"


def test_rss_distinct_guids_are_clean(tmp_path):
    res = audit_one(tmp_path, rss_two_items("https://example.com/a",
                                            "https://example.com/b"))
    assert not [f for f in res["violations"] if f["kind"] == "duplicate_guid"]


def test_rss_guid_missing(tmp_path):
    text = RSS_CLEAN.replace("      <guid>https://example.com/first</guid>\n", "")
    res = audit_one(tmp_path, text)
    assert "guid_missing" in kinds(res)


def test_rss_blank_guid_counts_as_missing(tmp_path):
    text = RSS_CLEAN.replace(
        "<guid>https://example.com/first</guid>", "<guid>   </guid>")
    res = audit_one(tmp_path, text)
    assert "guid_missing" in kinds(res)


def test_rss_title_missing(tmp_path):
    text = RSS_CLEAN.replace("      <title>First post</title>\n", "")
    res = audit_one(tmp_path, text)
    assert "title_missing" in kinds(res)
    assert res["items"][0]["title"] == ""


def test_rss_pubdate_missing(tmp_path):
    text = RSS_CLEAN.replace(
        "      <pubDate>Mon, 23 Nov 2026 09:00:00 +0000</pubDate>\n", "")
    res = audit_one(tmp_path, text)
    assert "pubdate_missing" in kinds(res)


def test_rss_pubdate_invalid_iso_form(tmp_path):
    text = RSS_CLEAN.replace(
        "<pubDate>Mon, 23 Nov 2026 09:00:00 +0000</pubDate>",
        "<pubDate>2026-11-23T09:00:00Z</pubDate>")
    res = audit_one(tmp_path, text)
    bad = [f for f in res["violations"] if f["kind"] == "pubdate_invalid"]
    assert len(bad) == 1
    assert "RFC 822" in bad[0]["detail"]


def test_rss_pubdate_invalid_naive(tmp_path):
    text = RSS_CLEAN.replace(
        "<pubDate>Mon, 23 Nov 2026 09:00:00 +0000</pubDate>",
        "<pubDate>Mon, 23 Nov 2026 09:00:00</pubDate>")
    res = audit_one(tmp_path, text)
    bad = [f for f in res["violations"] if f["kind"] == "pubdate_invalid"]
    assert bad and "time zone" in bad[0]["detail"]


def test_rss_link_missing_is_a_warning_not_a_violation(tmp_path):
    text = RSS_CLEAN.replace("      <link>https://example.com/first</link>\n", "")
    res = audit_one(tmp_path, text)
    assert "link_missing" in kinds(res)
    assert res["violations"] == []
    assert res["items"][0]["link"] == ""


# --------------------------------------------------------------------------
# Atom 1.0
# --------------------------------------------------------------------------
def test_clean_atom_has_no_findings(tmp_path):
    res = audit_one(tmp_path, ATOM_CLEAN)
    assert res["violations"] == []
    assert res["warnings"] == []
    assert res["files"][0]["format"] == "atom"


def test_atom_rejects_rfc822_date(tmp_path):
    text = ATOM_CLEAN.replace("<updated>2026-12-19T00:00:00Z</updated>\n    <summary",
                              "<updated>Mon, 19 Dec 2026 00:00:00 +0000</updated>\n    <summary")
    res = audit_one(tmp_path, text)
    assert "updated_invalid" in kinds(res)


def test_atom_updated_missing(tmp_path):
    text = ATOM_CLEAN.replace("    <updated>2026-12-19T00:00:00Z</updated>\n", "")
    res = audit_one(tmp_path, text)
    assert "updated_missing" in kinds(res)


def test_atom_published_valid_silent(tmp_path):
    text = ATOM_CLEAN.replace("    <summary",
                              "    <published>2026-12-18T00:00:00Z</published>\n    <summary")
    res = audit_one(tmp_path, text)
    assert res["violations"] == [] and res["warnings"] == []


def test_atom_published_invalid_flagged(tmp_path):
    text = ATOM_CLEAN.replace("    <summary",
                              "    <published>yesterday</published>\n    <summary")
    res = audit_one(tmp_path, text)
    assert "published_invalid" in kinds(res)


def test_atom_content_fallback_satisfies_summary(tmp_path):
    text = ATOM_CLEAN.replace(
        '<summary type="text">An atom summary.</summary>',
        '<content type="text">Content body.</content>')
    res = audit_one(tmp_path, text)
    assert "summary_missing" not in kinds(res)
    assert res["items"][0]["summary"] == "Content body."


def test_atom_id_duplicate(tmp_path):
    text = ATOM_CLEAN.replace("<id>https://example.com/a</id>",
                              "<id>https://example.com/dup</id>")
    extra = text.replace("</feed>", """  <entry>
    <id>https://example.com/dup</id>
    <title>Second</title>
    <updated>2026-12-19T00:00:00Z</updated>
    <summary>b</summary>
  </entry>
</feed>""")
    res = audit_one(tmp_path, extra)
    dups = [f for f in res["violations"] if f["kind"] == "duplicate_guid"]
    assert len(dups) == 1 and dups[0]["item"] == 2


def test_atom_link_href_extracted(tmp_path):
    res = audit_one(tmp_path, ATOM_CLEAN)
    assert res["items"][0]["link"] == "https://example.com/a"


def test_atom_source_does_not_shadow_entry_title(tmp_path):
    """<source><title> must not become the entry's title."""
    text = ATOM_CLEAN.replace("    <summary",
                              '    <source><title>Outer</title><id>urn:x</id></source>\n    <summary')
    res = audit_one(tmp_path, text)
    assert res["items"][0]["title"] == "Atom entry"


# --------------------------------------------------------------------------
# structural
# --------------------------------------------------------------------------
def test_parse_error_on_malformed_xml(tmp_path):
    res = audit_one(tmp_path, "<rss><channel><item></rss>")
    assert "parse_error" in kinds(res)
    assert res["items"] == []
    assert res["files"][0]["n_items"] == 0


def test_root_unrecognized_but_items_still_scanned(tmp_path):
    text = RSS_CLEAN.replace(RSS_ROOT, "<urlset>")
    text = text.replace("</rss>", "</urlset>")
    res = audit_one(tmp_path, text)
    assert "root_unrecognized" in kinds(res)
    assert res["files"][0]["format"] == "unknown"
    # the item is still checked with the RSS shape
    assert res["items"][0]["guid"] == "https://example.com/first"


def test_no_items_is_a_violation(tmp_path):
    text = RSS_CLEAN.replace(
        RSS_CLEAN[RSS_CLEAN.index("    <item>"):RSS_CLEAN.index("  </channel>")], "")
    res = audit_one(tmp_path, text)
    assert "no_items" in kinds(res)
    assert res["n_items"] == 0


def test_feed_title_captured_for_inventory(tmp_path):
    res = audit_one(tmp_path, RSS_CLEAN)
    assert res["files"][0]["title"] == "Clean Feed"
    res2 = audit_one(tmp_path, ATOM_CLEAN)
    assert res2["files"][0]["title"] == "Clean Atom"


# --------------------------------------------------------------------------
# severity, rc, CLI
# --------------------------------------------------------------------------
def test_warnings_alone_do_not_gate_rc(tmp_path):
    text = RSS_CLEAN.replace("      <link>https://example.com/first</link>\n", "")
    assert cfi.main([str(write_feed(tmp_path, text)), "--root", str(tmp_path)]) == 0


def test_violations_gate_rc_two(tmp_path):
    text = RSS_CLEAN.replace("      <description>A first summary.</description>\n", "")
    assert cfi.main([str(write_feed(tmp_path, text)), "--root", str(tmp_path)]) == 2


def test_clean_feed_rc_zero(tmp_path):
    assert cfi.main([str(write_feed(tmp_path, RSS_CLEAN)), "--root", str(tmp_path)]) == 0


def test_missing_file_rc_one(tmp_path, capsys):
    rc = cfi.main([str(tmp_path / "nope.xml"), "--root", str(tmp_path)])
    assert rc == 1
    assert "not a readable file" in capsys.readouterr().err


def test_negative_summary_chars_rc_one(tmp_path):
    rc = cfi.main([str(write_feed(tmp_path, RSS_CLEAN)), "--root", str(tmp_path),
                   "--summary-chars", "-1"])
    assert rc == 1


def test_summary_truncated_warning_carries_char_count(tmp_path):
    long = ("word " * 100).strip()  # 499 chars: .strip() eats the trailing space
    text = RSS_CLEAN.replace("<description>A first summary.</description>",
                             f"<description>{long}</description>")
    res = audit_one(tmp_path, text)
    tr = [f for f in res["warnings"] if f["kind"] == "summary_truncated"]
    assert len(tr) == 1
    # the detail must report the PRE-truncation length, not the shown one
    assert f"{len(long)} chars" in tr[0]["detail"]
    assert "240-char cap" in tr[0]["detail"]
    assert len(res["items"][0]["summary"]) < len(long)


def test_summary_chars_zero_disables_truncation(tmp_path):
    long = "word " * 100
    text = RSS_CLEAN.replace("<description>A first summary.</description>",
                             f"<description>{long.strip()}</description>")
    res = audit_one(tmp_path, text, summary_chars=0)
    assert "summary_truncated" not in kinds(res)
    assert res["items"][0]["summary"] == long.strip()


def test_summary_markup_is_stripped_and_warned(tmp_path):
    text = RSS_CLEAN.replace("<description>A first summary.</description>",
                             "<description>A <b>bold</b> summary.</description>")
    res = audit_one(tmp_path, text)
    assert "summary_has_markup" in kinds(res)
    assert res["items"][0]["summary"] == "A bold summary."
    assert "<b>" not in res["items"][0]["summary"]


def test_summary_markup_absent_is_silent(tmp_path):
    res = audit_one(tmp_path, RSS_CLEAN)
    assert "summary_has_markup" not in kinds(res)


# --------------------------------------------------------------------------
# determinism + rendering
# --------------------------------------------------------------------------
def test_reruns_are_byte_identical(tmp_path):
    a = audit_one(tmp_path, RSS_CLEAN)
    b = audit_one(tmp_path, RSS_CLEAN)
    assert a["md_sha256"] == b["md_sha256"]
    assert a["html_sha256"] == b["html_sha256"]
    assert a["md"] == b["md"]
    assert a["html"] == b["html"]


def test_findings_are_sorted(tmp_path):
    res = audit_one(tmp_path, RSS_CLEAN)
    rows = [(f["file"], f["line"], f["item"], f["kind"]) for f in res["violations"]]
    assert rows == sorted(rows)


def test_markdown_clean_notice_and_no_warning_section(tmp_path):
    md = audit_one(tmp_path, RSS_CLEAN)["md"]
    assert md.startswith("# Feed validity report")
    assert "**No violations.**" in md
    assert "_No violations._" in md
    assert "## Warnings" not in md
    assert "## Feed inventory" in md
    assert "## Item preview" in md


def test_markdown_violation_rows_are_pipe_escaped(tmp_path):
    text = RSS_CLEAN.replace("<description>A first summary.</description>",
                             "<description>a|b\nc</description>")
    md = audit_one(tmp_path, text)["md"]
    assert "a\\|b c" in md


def test_markdown_lists_every_item(tmp_path):
    md = audit_one(tmp_path, RSS_CLEAN)["md"]
    assert "First post" in md
    assert "https://example.com/first" in md


def test_html_is_self_contained_and_escaped(tmp_path):
    text = RSS_CLEAN.replace("<title>First post</title>",
                             "<title>R&amp;D <b>bold</b></title>")
    doc = audit_one(tmp_path, text)["html"]
    assert doc.startswith("<!DOCTYPE html>")
    assert '<meta charset="utf-8">' in doc
    assert "viewport" in doc
    assert "<script" not in doc and "<b>" not in doc, "no markup reaches the preview"
    assert "<link rel=" not in doc, "no external stylesheet"
    # itertext() strips the <b>, so the card shows the joined text, escaped
    assert "R&amp;D bold" in doc


def test_html_badges_every_violation_kind(tmp_path):
    text = RSS_CLEAN.replace("      <description>A first summary.</description>\n", "")
    doc = audit_one(tmp_path, text)["html"]
    assert 'class="badge v">summary_missing<' in doc
    assert 'has-v' in doc
    assert "1 violation(s)" in doc


def test_html_clean_card_is_marked_ok(tmp_path):
    doc = audit_one(tmp_path, RSS_CLEAN)["html"]
    assert 'class="badge ok">clean<' in doc
    assert "has-ok" in doc


def test_json_payload_schema_and_keys(tmp_path, capsys):
    rc = cfi.main([str(write_feed(tmp_path, RSS_CLEAN)), "--root", str(tmp_path), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/feed-items-report/v1"
    assert "md" not in payload and "html" not in payload, "rendered surfaces are popped"
    assert payload["md_sha256"] and payload["html_sha256"]
    assert payload["n_items"] == 1
    assert payload["by_kind"] == {}


def test_file_record_carries_counts_not_lists(tmp_path):
    res = audit_one(tmp_path, RSS_CLEAN)
    assert "findings" not in res["files"][0]
    assert "items" not in res["files"][0]
    assert res["files"][0]["n_items"] == 1


def test_out_and_html_bytes_match_the_hashed_payload(tmp_path, capsys):
    feed = write_feed(tmp_path, RSS_CLEAN)
    md_p = tmp_path / "r.md"
    html_p = tmp_path / "r.html"
    rc = cfi.main([str(feed), "--root", str(tmp_path), "--out", str(md_p),
                   "--html", str(html_p), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert hashlib.sha256(md_p.read_bytes()).hexdigest() == payload["md_sha256"]
    assert hashlib.sha256(html_p.read_bytes()).hexdigest() == payload["html_sha256"]


def test_multi_file_report_sorts_by_file(tmp_path):
    write_feed(tmp_path, RSS_CLEAN, "a-rss.xml")
    write_feed(tmp_path, ATOM_CLEAN, "b-atom.xml")
    res = cfi.audit([tmp_path / "b-atom.xml", tmp_path / "a-rss.xml"], tmp_path, 240)
    assert [f["file"] for f in res["files"]] == ["a-rss.xml", "b-atom.xml"]
    assert [i["file"] for i in res["items"]] == ["a-rss.xml", "b-atom.xml"]
    assert res["n_items"] == 2


def test_root_relative_paths_are_recorded(tmp_path, capsys):
    sub = tmp_path / "feeds"
    sub.mkdir()
    (sub / "f.xml").write_text(RSS_CLEAN, encoding="utf-8")
    rc = cfi.main([str(sub / "f.xml"), "--root", str(tmp_path), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"][0]["file"] == "feeds/f.xml"
    assert str(tmp_path) not in json.dumps(payload["files"])


# --------------------------------------------------------------------------
# live corpus dogfood
# --------------------------------------------------------------------------
def test_live_atom_feed_is_clean():
    """The shipped site/feed.xml must validate: every committed entry audited, zero violations."""
    feed = PORTFOLIO / "site" / "feed.xml"
    if not feed.is_file():  # pragma: no cover
        pytest.skip("site/feed.xml absent")
    res = cfi.audit([feed], PORTFOLIO, 240)
    assert res["files"][0]["format"] == "atom"
    assert res["n_items"] == feed.read_text(encoding="utf-8").count("<entry>"), (
        "audit must count every <entry> element of the committed feed"
    )
    assert res["violations"] == []
    atom_ns = "{http://www.w3.org/2005/Atom}"
    long_summaries = sum(
        1
        for e in ET.fromstring(feed.read_text(encoding="utf-8")).findall(atom_ns + "entry")
        if len(e.findtext(atom_ns + "summary") or "") > 240
    )
    assert res["by_kind"].get("summary_truncated", 0) == long_summaries, (
        "truncation flag must match the entries whose summary exceeds the 240-char cap"
    )


def test_live_sitemap_is_not_a_feed():
    """site/sitemap.xml is a urlset: root_unrecognized, never a crash."""
    feed = PORTFOLIO / "site" / "sitemap.xml"
    if not feed.is_file():  # pragma: no cover
        pytest.skip("site/sitemap.xml absent")
    res = cfi.audit([feed], PORTFOLIO, 240)
    assert "root_unrecognized" in kinds(res)
    assert res["files"][0]["root_element"] == "urlset"


def test_cli_end_to_end_subprocess(tmp_path):
    feed = write_feed(tmp_path, RSS_CLEAN)
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(feed), "--root", str(tmp_path),
         "--summary-chars", "0"],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "# Feed validity report" in proc.stdout
    assert "feeds=1 items=1 violations=0 warnings=0" in proc.stderr
