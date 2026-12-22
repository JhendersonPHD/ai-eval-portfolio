#!/usr/bin/env python3
"""Targeted tests for build_atom_reader_html.py (wave 327).

Every law of the tool is pinned: XML parse fail-closed, feed header laws,
entry laws (required fields, caps, duplicates, count), escape, zero-CDN,
order, print CSS + semantic skeleton, rc laws live through main(), CLI
(--out parity, --format json/both, --report), determinism, no clock, and
fixture parity. Self-contained builders; no shared fixtures.
"""

from __future__ import annotations

import hashlib
import html
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "build_atom_reader_html.py"
FIXTURE = Path(__file__).resolve().parent / "atom_reader_example.xml"

_SPEC = importlib.util.spec_from_file_location(
    "atom_reader_under_test_w327", TOOL
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)


# ------------------------------------------------------------- builders


def entry(
    title="Entry title",
    eid="urn:uuid:e1",
    updated="2026-12-01T00:00:00Z",
    link="https://vexpivot.com/e1",
    summary="Summary text",
    content=None,
    author=None,
    raw=None,
):
    if raw is not None:
        return raw
    parts = ["<entry>"]
    if title is not None:
        parts.append("<title>%s</title>" % html.escape(title))
    if eid is not None:
        parts.append("<id>%s</id>" % html.escape(eid))
    if updated is not None:
        parts.append("<updated>%s</updated>" % updated)
    if author is not None:
        parts.append("<author><name>%s</name></author>" % html.escape(author))
    if link is not None:
        parts.append('<link href="%s"/>' % link)
    if summary is not None:
        parts.append("<summary>%s</summary>" % html.escape(summary))
    if content is not None:
        parts.append('<content type="text">%s</content>' % html.escape(content))
    parts.append("</entry>")
    return "".join(parts)


def feed(
    title="Feed Title",
    subtitle=None,
    fid="urn:uuid:feed-1",
    updated="2026-12-20T09:00:00Z",
    author="VexPivot",
    link="https://vexpivot.com/feed.xml",
    entries=None,
):
    parts = ['<feed xmlns="http://www.w3.org/2005/Atom">']
    if title is not None:
        parts.append("<title>%s</title>" % html.escape(title))
    if subtitle is not None:
        parts.append("<subtitle>%s</subtitle>" % html.escape(subtitle))
    if fid is not None:
        parts.append("<id>%s</id>" % html.escape(fid))
    if updated is not None:
        parts.append("<updated>%s</updated>" % updated)
    if author is not None:
        parts.append("<author><name>%s</name></author>" % html.escape(author))
    if link is not None:
        parts.append('<link href="%s"/>' % link)
    if entries is None:
        entries = [entry()]
    parts.extend(entries)
    parts.append("</feed>")
    return "".join(parts)


def fixture_text():
    return FIXTURE.read_text(encoding="utf-8")


def state(text):
    return mod.compute(text)


def html_of(text):
    return mod.render(mod.compute(text))


def run(paths_or_argv):
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, str(TOOL)] + list(paths_or_argv),
        capture_output=True,
        text=True,
    )
    return proc


# ------------------------------------------------------------- law 1: XML parse


def test_clean_fixture_rc0(tmp_path):
    path = tmp_path / "atom.xml"
    path.write_text(fixture_text(), encoding="utf-8")
    assert mod.main([str(path)]) == 0


def test_fixture_parity():
    st = state(fixture_text())
    assert st["rc"] == 0
    assert st["violations"] == []
    assert len(st["entries"]) == 3
    assert st["feed"]["title"] == "VexPivot Engineering Notes"


def test_unparseable_rc2():
    st = state("not xml at all <<<")
    assert st["rc"] == 2
    assert st["violations"] == ["xml_unparseable"]
    assert st["feed"] is None


def test_no_feed_root_rc2():
    st = state('<rss version="2.0"><channel><title>x</title></channel></rss>')
    assert st["rc"] == 2
    assert st["violations"] == ["no_atom_feed_root"]


def test_wrong_namespace_rc2():
    st = state("<feed><title>t</title><id>i</id><updated>2026-12-01T00:00:00Z</updated></feed>")
    assert st["rc"] == 2
    assert st["violations"] == ["no_atom_feed_root"]


# ------------------------------------------------------------- laws 2-4: feed header


def test_missing_feed_title_rc1():
    st = state(feed(title=None))
    assert st["rc"] == 1
    assert "feed_title_missing" in st["violations"]


def test_feed_title_too_long_rc1():
    st = state(feed(title="T" * 201))
    assert "feed_title_too_long" in st["violations"]


def test_missing_feed_id_rc1():
    st = state(feed(fid=None))
    assert "feed_id_missing" in st["violations"]


def test_missing_feed_updated_rc1():
    st = state(feed(updated=None))
    assert "feed_updated_missing" in st["violations"]


def test_feed_updated_not_iso_rc1():
    st = state(feed(updated="yesterday"))
    assert "feed_updated_not_iso" in st["violations"]


def test_feed_subtitle_too_long_rc1():
    st = state(feed(subtitle="S" * 301))
    assert "feed_subtitle_too_long" in st["violations"]


def test_feed_author_too_long_rc1():
    st = state(feed(author="A" * 121))
    assert "feed_author_too_long" in st["violations"]


def test_feed_link_bad_rc1():
    st = state(feed(link="ftp://vexpivot.com/feed.xml"))
    assert "feed_link_bad" in st["violations"]


def test_subtitle_omitted_when_absent():
    st = state(feed(subtitle=None))
    assert st["rc"] == 0
    assert '<p class="feed-subtitle">' not in mod.render(st)


def test_author_omitted_when_absent():
    st = state(feed(author=None))
    assert st["rc"] == 0
    assert "<dt>author</dt>" not in mod.render(st)


def test_is_iso_dt_helpers():
    assert mod.is_iso_dt("2026-12-01T00:00:00Z") is True
    assert mod.is_iso_dt("2026-12-01T00:00:00+00:00") is True
    assert mod.is_iso_dt("2026-12-01T00:00:00") is True
    assert mod.is_iso_dt("yesterday") is False
    assert mod.is_iso_dt("") is False
    assert mod.is_iso_dt(None) is False
    assert mod.is_iso_dt(20261201) is False


def test_is_url_helpers():
    assert mod.is_url("https://vexpivot.com/a") is True
    assert mod.is_url("http://x.com") is True
    assert mod.is_url("ftp://x.com") is False
    assert mod.is_url("mailto:a@b.com") is False
    assert mod.is_url("") is False
    assert mod.is_url(None) is False


# ------------------------------------------------------------- laws 5-7: entries


def test_too_many_entries_rc1():
    entries = [entry(eid="urn:uuid:e%d" % i) for i in range(51)]
    st = state(feed(entries=entries))
    assert st["rc"] == 1
    assert "too_many_entries" in st["violations"]


def test_entries_fifty_ok():
    entries = [entry(eid="urn:uuid:e%d" % i) for i in range(50)]
    st = state(feed(entries=entries))
    assert st["rc"] == 0


def test_entry_title_missing_rc1():
    st = state(feed(entries=[entry(title=None)]))
    assert "entry[0].entry_title_missing" in st["violations"]


def test_entry_title_too_long_rc1():
    st = state(feed(entries=[entry(title="T" * 201)]))
    assert "entry[0].entry_title_too_long" in st["violations"]


def test_entry_id_missing_rc1():
    st = state(feed(entries=[entry(eid=None)]))
    assert "entry[0].entry_id_missing" in st["violations"]


def test_entry_id_duplicate_rc1():
    st = state(feed(entries=[entry(eid="urn:uuid:dup"), entry(eid="urn:uuid:dup")]))
    assert "entry[1].entry_id_duplicate" in st["violations"]


def test_entry_updated_missing_and_bad_rc1():
    st = state(feed(entries=[entry(updated=None), entry(eid="urn:uuid:e2", updated="nope")]))
    assert "entry[0].entry_updated_missing" in st["violations"]
    assert "entry[1].entry_updated_not_iso" in st["violations"]


def test_entry_link_missing_and_bad_rc1():
    st = state(feed(entries=[entry(link=None), entry(eid="urn:uuid:e2", link="javascript:x")]))
    assert "entry[0].entry_link_missing" in st["violations"]
    assert "entry[1].entry_link_bad" in st["violations"]


def test_entry_body_missing_rc1():
    st = state(feed(entries=[entry(summary=None, content=None)]))
    assert "entry[0].entry_body_missing" in st["violations"]


def test_entry_summary_too_long_rc1():
    st = state(feed(entries=[entry(summary="S" * 401)]))
    assert "entry[0].entry_summary_too_long" in st["violations"]


def test_entry_content_too_long_rc1():
    st = state(feed(entries=[entry(summary=None, content="C" * 2001)]))
    assert "entry[0].entry_content_too_long" in st["violations"]


def test_entry_author_too_long_rc1():
    st = state(feed(entries=[entry(author="A" * 121)]))
    assert "entry[0].entry_author_too_long" in st["violations"]


# ------------------------------------------------------------- law 8: escape


def test_escape_text_nodes():
    raw = entry(
        raw='<entry><title>R&amp;D "quotes" &amp; more</title>'
        "<id>urn:uuid:raw</id><updated>2026-12-01T00:00:00Z</updated>"
        '<link href="https://x.com/a"/><summary>s</summary></entry>'
    )
    st = state(feed(entries=[raw]))
    assert st["entries"][0]["title"] == 'R&D "quotes" & more'
    out = mod.render(st)
    assert "R&amp;D &quot;quotes&quot; &amp; more" in out


def test_escape_in_time_attribute():
    st = state(feed(updated="2026-12-20T09:00:00Z"))
    out = mod.render(st)
    assert '<time datetime="2026-12-20T09:00:00Z">2026-12-20T09:00:00Z</time>' in out


# ------------------------------------------------------------- law 9: zero CDN


def test_zero_cdn_rc0():
    out = html_of(feed(subtitle="Sub"))
    for banned in ("<script", "<link", "<img", "@import", "url("):
        assert banned not in out


def test_zero_cdn_rc2():
    out = mod.render(state("<<<not xml"))
    for banned in ("<script", "<link", "<img", "@import", "url("):
        assert banned not in out


def test_anchor_allowed():
    out = html_of(feed(link="https://vexpivot.com/feed.xml"))
    assert '<a href="https://vexpivot.com/feed.xml">' in out


# ------------------------------------------------------------- laws 10-11: order + print


def test_feed_header_order():
    out = html_of(feed(subtitle="Sub"))
    marks = [
        out.index('<h1 class="feed-title">'),
        out.index('<p class="feed-subtitle">'),
        out.index("<dt>id</dt>"),
        out.index("<dt>updated</dt>"),
        out.index("<dt>author</dt>"),
        out.index("<dt>link</dt>"),
    ]
    assert marks == sorted(marks)


def test_entry_field_order():
    out = html_of(
        feed(
            entries=[
                entry(
                    author="A Name",
                    summary="Sum",
                    content="Con",
                )
            ]
        )
    )
    marks = [
        out.index('<h3 class="entry-title">'),
        out.index('<p class="entry-meta">'),
        out.index('<p class="entry-link">'),
        out.index('<p class="entry-summary">'),
        out.index('<div class="entry-content">'),
    ]
    assert marks == sorted(marks)


def test_entry_document_order():
    out = html_of(feed(entries=[entry(title="AAA"), entry(eid="urn:uuid:e2", title="BBB")]))
    assert out.index("AAA") < out.index("BBB")


def test_entry_count_heading():
    out = html_of(fixture_text())
    assert "<h2>Entries (3)</h2>" in out


def test_print_css_laws():
    out = html_of(feed())
    assert "@page" in out
    assert "size: A4" in out
    assert "@media print" in out
    assert "break-inside: avoid" in out
    assert "margin: 18mm 16mm" in out


def test_doctype_lang_charset():
    out = html_of(feed())
    assert out.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in out
    assert '<meta charset="utf-8">' in out


def test_semantic_skeleton():
    out = html_of(feed())
    for frag in (
        '<header class="feed-head">',
        '<section class="entries"',
        '<article class="entry">',
        "<time ",
        '<dl class="feed-meta">',
    ):
        assert frag in out


def test_entry_meta_author_time():
    out = html_of(feed(entries=[entry(author="A Name")]))
    assert '<p class="entry-meta">A Name · <time datetime="2026-12-01T00:00:00Z">' in out


def test_entry_link_omitted_when_missing():
    st = state(feed(entries=[entry(link=None)]))
    out = mod.render(st)
    assert '<p class="entry-link">' not in out


def test_content_rendered_summary_omitted():
    st = state(feed(entries=[entry(summary=None, content="The content body")]))
    out = mod.render(st)
    assert '<div class="entry-content">The content body</div>' in out
    assert '<p class="entry-summary">' not in out


# ------------------------------------------------------------- law 12: findings + rc


def test_findings_section_rc1():
    st = state(feed(title=None))
    out = mod.render(st)
    assert '<section class="findings"><h2>Findings</h2><ul>' in out
    assert "<li>feed_title_missing</li>" in out


def test_findings_absent_when_clean():
    out = html_of(feed())
    assert '<section class="findings">' not in out


def test_structural_error_document():
    out = mod.render(state("<<<not xml"))
    assert '<section class="structural-error"><h1>Structural error (rc 2)</h1><ul>' in out
    assert "<li>xml_unparseable</li>" in out
    assert out.startswith("<!DOCTYPE html>")


def test_rc_live_through_main(tmp_path):
    clean = tmp_path / "clean.xml"
    clean.write_text(fixture_text(), encoding="utf-8")
    assert mod.main([str(clean)]) == 0

    bad = tmp_path / "bad.xml"
    bad.write_text(feed(title=None), encoding="utf-8")
    assert mod.main([str(bad)]) == 1

    broken = tmp_path / "broken.xml"
    broken.write_text("<<<not xml", encoding="utf-8")
    assert mod.main([str(broken)]) == 2


def test_missing_feed_path_rc2(tmp_path):
    assert mod.main([str(tmp_path / "nope.xml")]) == 2


# ------------------------------------------------------------- law 13: determinism


def test_determinism():
    text = fixture_text()
    a = mod.render(mod.compute(text))
    b = mod.render(mod.compute(text))
    assert hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()
    assert mod.json_payload(mod.compute(text)) == mod.json_payload(mod.compute(text))


def test_no_clock_stamps_verbatim():
    out = html_of(fixture_text())
    assert 'datetime="2026-12-20T09:00:00Z"' in out
    assert "2026-12-19T14:30:00Z" in out


# ------------------------------------------------------------- law 14: CLI


def test_out_parity(tmp_path):
    src = tmp_path / "atom.xml"
    src.write_text(fixture_text(), encoding="utf-8")
    out = tmp_path / "nested" / "reader.html"
    proc = run([str(src), "--out", str(out)])
    assert proc.returncode == 0
    assert out.read_text(encoding="utf-8") == proc.stdout


def test_format_json_payload(tmp_path):
    src = tmp_path / "atom.xml"
    src.write_text(fixture_text(), encoding="utf-8")
    proc = run([str(src), "--format", "json"])
    payload = json.loads(proc.stdout)
    assert payload["schema"] == mod.SCHEMA
    assert payload["rc"] == 0
    assert len(payload["entries"]) == 3
    assert payload["violations"] == []


def test_format_both(tmp_path):
    src = tmp_path / "atom.xml"
    src.write_text(fixture_text(), encoding="utf-8")
    proc = run([str(src), "--format", "both"])
    out = proc.stdout
    assert out.startswith("<!DOCTYPE html>")
    assert '{\n  "schema": "l3-portfolio/atom-reader-html/v1"' in out


def test_report_json(tmp_path):
    src = tmp_path / "atom.xml"
    src.write_text(feed(title=None), encoding="utf-8")
    proc = run([str(src), "--report"])
    report = json.loads(proc.stderr)
    assert report["schema"] == mod.SCHEMA
    assert report["rc"] == 1
    assert report["violations"] == ["feed_title_missing"]
    assert report["entries"] == 1
