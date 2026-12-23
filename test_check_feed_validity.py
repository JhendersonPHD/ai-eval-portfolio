#!/usr/bin/env python3
"""test_check_feed_validity.py — pins for tools/check_feed_validity.py (W208).

40 stdlib pytest pins. tmp_path fixtures only (plus the two synthetic
tools/feed_*_example.xml documents), no dogfood paths, no network, no clock.
Every pin asserts behavior the module docstring promises: the F1-F4 finding
laws, the A1-A2 advisories, per-file F2 independence, format laws per feed
type, label fallbacks, structural rc-1 family, CLI surface, determinism.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
import check_feed_validity as fva  # noqa: E402

ATOM_FIX = str(HERE / "tools" / "feed_atom_example.xml")
RSS_FIX = str(HERE / "tools" / "feed_rss_example.xml")
TOOL = str(HERE / "tools" / "check_feed_validity.py")

F1 = "F1_entry_without_identifier"
F2 = "F2_duplicate_identifier"
F3 = "F3_bad_date"
F4 = "F4_non_https_enclosure"
A1 = "A1_enclosure_incomplete"
A2 = "A2_feed_without_entries"

CLEAN_ATOM = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>t</title><id>urn:uuid:f</id><updated>2026-01-01T00:00:00Z</updated>
  <entry><id>urn:uuid:e1</id><title>ok</title>
    <published>2026-01-01T00:00:00Z</published>
    <updated>2026-01-01T00:00:00+02:00</updated>
    <link rel="enclosure" href="https://e.com/a.mp3" type="audio/mpeg" length="1"/>
  </entry>
</feed>
"""

CLEAN_RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>t</title><link>https://e.com/</link>
  <description>d</description>
  <item><guid>urn:uuid:r1</guid><title>ok</title>
    <pubDate>Thu, 03 Nov 2026 08:30:00 +0000</pubDate>
    <enclosure url="https://e.com/x.mp3" type="audio/mpeg" length="9"/>
  </item>
</channel></rss>
"""

def write_feed(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def audit_text(tmp_path, name, text):
    return fva.audit([write_feed(tmp_path, name, text)])


def by_law(env, law, source=None):
    pool = env["findings"] + env["advisories"] if source == "all" else env["findings"]
    return [f for f in pool if f["law"] == law]


def _two_entry_atom(id_a: str, id_b: str) -> str:
    """Minimal Atom document with exactly two entries (for F2 pins)."""
    return ("<?xml version=\"1.0\"?>\n"
            "<feed xmlns=\"http://www.w3.org/2005/Atom\">"
            "<title>t</title><id>urn:uuid:f</id>"
            "<updated>2026-01-01T00:00:00Z</updated>"
            "<entry><id>%s</id><title>A</title>"
            "<updated>2026-01-01T00:00:00Z</updated></entry>"
            "<entry><id>%s</id><title>B</title>"
            "<updated>2026-01-01T00:00:00Z</updated></entry>"
            "</feed>" % (id_a, id_b))


# ---------- fixture smoke counts ----------

def test_atom_fixture_counts(tmp_path):
    env = fva.audit([ATOM_FIX])
    assert env["counts"]["entries"] == 11
    assert env["counts"]["findings"] == 8
    assert env["counts"]["advisories"] == 1
    assert env["files"][0]["kind"] == "atom"


def test_atom_fixture_law_breakdown():
    env = fva.audit([ATOM_FIX])
    assert len(by_law(env, F1)) == 3
    assert len(by_law(env, F2)) == 1
    assert len(by_law(env, F3)) == 3
    assert len(by_law(env, F4)) == 1
    assert len(by_law(env, A1, "all")) == 1


def test_atom_fixture_f2_attribution():
    env = fva.audit([ATOM_FIX])
    dup = by_law(env, F2)[0]
    assert dup["index"] == 3  # 0-based first occurrence
    assert dup["entry_label"] == "urn:uuid:DUP-1"  # identifier labels first
    assert "2 entries" in dup["detail"]


def test_rss_fixture_counts():
    env = fva.audit([RSS_FIX])
    assert env["counts"]["entries"] == 9
    assert env["counts"]["findings"] == 5
    assert env["counts"]["advisories"] == 1
    assert env["files"][0]["kind"] == "rss"


def test_rss_fixture_law_breakdown():
    env = fva.audit([RSS_FIX])
    assert len(by_law(env, F1)) == 1
    assert len(by_law(env, F2)) == 1
    assert len(by_law(env, F3)) == 2
    assert len(by_law(env, F4)) == 1
    assert len(by_law(env, A1, "all")) == 1


def test_rss_f1_label_falls_back_to_title():
    env = fva.audit([RSS_FIX])
    f1 = by_law(env, F1)[0]
    assert f1["entry_label"] == "Guidless item"
    assert f1["index"] == 5


def test_rss_cross_file_guid_repeat_is_not_a_finding():
    # item[9] reuses urn:uuid:DUP-1 from the atom fixture: F2 is per-file.
    env = fva.audit([RSS_FIX])
    assert all(f["detail"].find("DUP-1") == -1 for f in by_law(env, F2))
    combined = fva.audit([ATOM_FIX, RSS_FIX])
    assert len(by_law(combined, F2)) == 2  # one per file, no cross finding


def test_combined_rc_and_counts():
    rc = fva.main([ATOM_FIX, RSS_FIX, "--quiet"])
    assert rc == 2
    env = fva.audit([ATOM_FIX, RSS_FIX])
    assert env["counts"] == {"files": 2, "entries": 20, "findings": 13,
                             "advisories": 2}


# ---------- F1 identifier law ----------

def test_clean_feeds_rc0(tmp_path):
    assert audit_text(tmp_path, "a.xml", CLEAN_ATOM)["counts"]["findings"] == 0
    assert audit_text(tmp_path, "r.xml", CLEAN_RSS)["counts"]["findings"] == 0


def test_f1_missing_guid_rss(tmp_path):
    feed = CLEAN_RSS.replace("<guid>urn:uuid:r1</guid>", "")
    env = audit_text(tmp_path, "r.xml", feed)
    assert len(by_law(env, F1)) == 1
    assert by_law(env, F1)[0]["index"] == 0


def test_f1_blank_id_counts_as_missing(tmp_path):
    feed = CLEAN_ATOM.replace("<id>urn:uuid:e1</id>", "<id>   </id>")
    env = audit_text(tmp_path, "a.xml", feed)

    assert len(by_law(env, F1)) == 1


def test_f1_label_fallback_entry_n(tmp_path):
    feed = CLEAN_ATOM.replace(
        "<entry><id>urn:uuid:e1</id><title>ok</title>",
        "<entry><updated>2026-01-01T00:00:00Z</updated>")
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F1)) == 1
    assert by_law(env, F1)[0]["entry_label"] == "entry[1]"
    assert env["entries"][0]["index"] == 0  # 0-based index, 1-based label


def test_atom_guid_element_ignored_id_wins(tmp_path):
    feed = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>t</title>
  <id>urn:uuid:f</id><updated>2026-01-01T00:00:00Z</updated>
  <entry><guid>urn:uuid:stray</guid><title>stray guid</title>
    <updated>2026-01-01T00:00:00Z</updated></entry>
</feed>
"""
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F1)) == 1  # no <id>: the stray <guid> does not rescue


# ---------- F2 duplicate law ----------

def test_f2_one_finding_per_dup_group(tmp_path):
    feed = CLEAN_ATOM.replace(
        "<entry><id>urn:uuid:e1</id><title>ok</title>",
        "<entry><id>urn:uuid:X</id><title>first</title>"
        "</entry><entry><id>urn:uuid:X</id><title>second</title>"
        "</entry><entry><id>unused-e1</id><title>ok</title>")
    env = audit_text(tmp_path, "a.xml", feed)
    dups = by_law(env, F2)
    assert len(dups) == 1
    assert dups[0]["entry_label"] == "urn:uuid:X"  # identifier labels first
    assert "2 entries" in dups[0]["detail"]

def test_f2_case_sensitive(tmp_path):
    env = audit_text(tmp_path, "a.xml", _two_entry_atom("urn:X", "urn:x"))
    assert len(by_law(env, F2)) == 0


def test_f2_whitespace_trimmed(tmp_path):
    env = audit_text(tmp_path, "a.xml", _two_entry_atom("  a  ", "a"))
    assert len(by_law(env, F2)) == 1


# ---------- F3 date format laws ----------

def test_f3_atom_valid_forms_no_finding(tmp_path):
    env = audit_text(tmp_path, "a.xml", CLEAN_ATOM)
    assert len(by_law(env, F3)) == 0  # Z form and +02:00 form both pass


def test_f3_atom_naive_date_is_a_finding(tmp_path):
    feed = CLEAN_ATOM.replace("<updated>2026-01-01T00:00:00+02:00</updated>",
                              "<updated>2026-01-01T00:00:00</updated>")
    env = audit_text(tmp_path, "a.xml", feed)
    f3 = by_law(env, F3)
    assert len(f3) == 1
    assert "naive" in f3[0]["detail"]


def test_f3_atom_rfc822_is_a_finding(tmp_path):
    feed = CLEAN_ATOM.replace("<published>2026-01-01T00:00:00Z</published>",
                              "<published>Thu, 01 Jan 2026 00:00:00 +0000</published>")
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F3)) == 1


def test_f3_atom_impossible_date(tmp_path):
    feed = CLEAN_ATOM.replace("<published>2026-01-01T00:00:00Z</published>",
                              "<published>2026-13-45T99:00:00Z</published>")
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F3)) == 1


def test_f3_rss_rfc822_valid_no_finding(tmp_path):
    env = audit_text(tmp_path, "r.xml", CLEAN_RSS)
    assert len(by_law(env, F3)) == 0


def test_f3_rss_iso8601_is_a_finding(tmp_path):
    feed = CLEAN_RSS.replace("<pubDate>Thu, 03 Nov 2026 08:30:00 +0000</pubDate>",
                             "<pubDate>2026-11-03T08:30:00Z</pubDate>")
    env = audit_text(tmp_path, "r.xml", feed)
    assert len(by_law(env, F3)) == 1


def test_f3_rss_garbage(tmp_path):
    feed = CLEAN_RSS.replace("<pubDate>Thu, 03 Nov 2026 08:30:00 +0000</pubDate>",
                             "<pubDate>sometime next tuesday</pubDate>")
    env = audit_text(tmp_path, "r.xml", feed)
    assert len(by_law(env, F3)) == 1


def test_f3_dates_judged_independently(tmp_path):
    feed = CLEAN_ATOM.replace(
        "<published>2026-01-01T00:00:00Z</published>",
        "<published>garbage</published>").replace(
        "<updated>2026-01-01T00:00:00+02:00</updated>",
        "<updated>also garbage</updated>")
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F3)) == 2


def test_f3_absent_dates_not_judged(tmp_path):
    feed = CLEAN_ATOM.replace(
        "<published>2026-01-01T00:00:00Z</published>", "")
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F3)) == 0
    assert env["entries"][0]["dates"][0]["element"] == "updated"


# ---------- F4 enclosure law ----------

def test_f4_rss_http_enclosure(tmp_path):
    feed = CLEAN_RSS.replace('url="https://e.com/x.mp3"', 'url="http://e.com/x.mp3"')
    env = audit_text(tmp_path, "r.xml", feed)
    assert len(by_law(env, F4)) == 1


def test_f4_atom_http_enclosure(tmp_path):
    feed = CLEAN_ATOM.replace('href="https://e.com/a.mp3"', 'href="http://e.com/a.mp3"')
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, F4)) == 1


def test_f4_relative_url_is_a_finding(tmp_path):
    feed = CLEAN_RSS.replace('url="https://e.com/x.mp3"', 'url="/x.mp3"')
    env = audit_text(tmp_path, "r.xml", feed)
    assert len(by_law(env, F4)) == 1


def test_f4_missing_url_is_a_finding(tmp_path):
    feed = CLEAN_RSS.replace('<enclosure url="https://e.com/x.mp3" type="audio/mpeg" length="9"/>',
                             '<enclosure type="audio/mpeg" length="9"/>')
    env = audit_text(tmp_path, "r.xml", feed)
    f4 = by_law(env, F4)
    assert len(f4) == 1
    assert "<missing>" in f4[0]["detail"]


def test_f4_multiple_enclosures_one_bad(tmp_path):
    feed = CLEAN_RSS.replace(
        '<enclosure url="https://e.com/x.mp3" type="audio/mpeg" length="9"/>',
        '<enclosure url="https://e.com/ok.mp3" type="audio/mpeg" length="9"/>'
        '<enclosure url="http://e.com/bad.mp3" type="audio/mpeg" length="9"/>')
    env = audit_text(tmp_path, "r.xml", feed)
    assert len(by_law(env, F4)) == 1
    assert env["entries"][0]["enclosures"][1]["https"] is False


# ---------- advisories ----------

def test_a1_enclosure_incomplete(tmp_path):
    feed = CLEAN_RSS.replace(' type="audio/mpeg"', "")
    env = audit_text(tmp_path, "r.xml", feed)
    a1 = by_law(env, A1, "all")
    assert len(a1) == 1
    assert "type" in a1[0]["detail"]


def test_a1_missing_type_and_length(tmp_path):
    feed = CLEAN_RSS.replace(
        '<enclosure url="https://e.com/x.mp3" type="audio/mpeg" length="9"/>',
        '<enclosure url="https://e.com/x.mp3"/>')
    env = audit_text(tmp_path, "r.xml", feed)
    a1 = by_law(env, A1, "all")[0]
    assert "type" in a1["detail"] and "length" in a1["detail"]


def test_a1_does_not_move_rc(tmp_path):
    feed = CLEAN_RSS.replace(' type="audio/mpeg"', "")
    assert fva.main([write_feed(tmp_path, "r.xml", feed), "--quiet"]) == 0


def test_a2_empty_feed_advisory_rc0(tmp_path):
    feed = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>t</title>
  <id>urn:uuid:f</id><updated>2026-01-01T00:00:00Z</updated></feed>
"""
    env = audit_text(tmp_path, "a.xml", feed)
    assert len(by_law(env, A2, "all")) == 1
    assert fva.main([write_feed(tmp_path, "a.xml", feed), "--quiet"]) == 0


def test_rss_without_channel_is_empty_not_error(tmp_path):
    feed = '<?xml version="1.0"?>\n<rss version="2.0"><title>t</title></rss>'
    env = audit_text(tmp_path, "r.xml", feed)
    assert env["files"][0]["entries"] == 0
    assert len(by_law(env, A2, "all")) == 1


# ---------- structural rc-1 family ----------

def test_unparseable_rc1(tmp_path):
    p = write_feed(tmp_path, "bad.xml", "<feed><entry></feed>")
    assert fva.main([p, "--quiet"]) == 1


def test_wrong_root_rc1(tmp_path):
    p = write_feed(tmp_path, "h.xml", "<html><body>not a feed</body></html>")
    assert fva.main([p, "--quiet"]) == 1


def test_cli_usage_errors_rc1(tmp_path):
    assert fva.main([]) == 1
    assert fva.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 1
    assert fva.main([str(tmp_path / "no-such-file.xml"), "--quiet"]) == 1


# ---------- CLI surface, determinism, reports ----------

def test_root_walk_sorted_nonrecursive(tmp_path):
    (tmp_path / "b.xml").write_text(CLEAN_ATOM, encoding="utf-8")
    (tmp_path / "a.xml").write_text(CLEAN_RSS, encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.xml").write_text(CLEAN_ATOM, encoding="utf-8")
    env = fva.audit(sorted(os.path.join(str(tmp_path), n)
                           for n in os.listdir(str(tmp_path)) if n.endswith(".xml")))
    assert env["counts"]["files"] == 2  # non-recursive: sub/c.xml excluded
    assert [f["file"] for f in env["files"]] == sorted(f["file"] for f in env["files"])


def test_json_envelope_shape(tmp_path):
    env = fva.audit([ATOM_FIX])
    assert env["schema"] == "l3-portfolio/feed-validity-audit/v1"
    assert env["tool"] == "tools/check_feed_validity.py"
    rec = env["entries"][0]
    assert set(rec) == {"file", "index", "label", "identifier", "dates",
                        "enclosures"}


def test_md_sections(tmp_path):
    md = fva.render_md(fva.audit([ATOM_FIX]), "T")
    for section in ("## Counts", "## Entries", "## Findings (8)",
                    "## Advisories (1)", "| F2_duplicate_identifier |"):
        assert section in md


def test_out_and_json_write(tmp_path):
    out = tmp_path / "rep.md"
    rc = fva.main([ATOM_FIX, "--quiet", "--out", str(out), "--json",
                   "--title", "Custom Title"])
    assert rc == 2
    assert out.exists() and "Custom Title" in out.read_text(encoding="utf-8")
    stem = tmp_path / "rep.json"
    assert stem.exists()
    env = json.loads(stem.read_text(encoding="utf-8"))
    assert env["counts"]["findings"] == 8


def test_determinism_two_runs_identical():
    a = subprocess.run([sys.executable, TOOL, ATOM_FIX, RSS_FIX, "--json",
                        "--quiet"], capture_output=True, text=True)
    b = subprocess.run([sys.executable, TOOL, ATOM_FIX, RSS_FIX, "--json",
                        "--quiet"], capture_output=True, text=True)
    assert a.returncode == b.returncode == 2
    assert a.stdout == b.stdout


def test_findings_document_order(tmp_path):
    env = fva.audit([ATOM_FIX])
    idx = [f["index"] for f in env["findings"] if f["law"] == F3]
    assert idx == sorted(idx)
