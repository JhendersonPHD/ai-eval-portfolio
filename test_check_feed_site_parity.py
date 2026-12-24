#!/usr/bin/env python3
"""test_check_feed_site_parity.py — pins for scripts/check_feed_site_parity.py (W250).

Three law families, targeted (not a corpus sweep):
  dates      — ISO8601/RFC3339-with-offset law for Atom, RFC822 law for RSS
               pubDate, W3C date/date-time law for sitemap lastmod (+A3);
  identifiers— G1 per-file duplicate guid/id/loc, K1 entry without identifier,
               per-file independence of duplicates;
  live URLs  — U1 site-host path missing on disk, U2 non-https, U3 root escape,
               "/" -> index.html and trailing-slash -> index/ resolution,
               percent-decoding, A1 external-host census;
plus: target classification (non-feed roots skipped), structural rc 1,
feed-level (<feed>) dates, CLI rc laws 0/2/1, --json envelope, determinism,
--page-census A2, live self-consistency (site/feed.xml + sitemap rc 0).

Run: /usr/bin/python3 -m pytest test_check_feed_site_parity.py -q
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "scripts" / "check_feed_site_parity.py"

_spec = importlib.util.spec_from_file_location("cfsp", TOOL)
cfsp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cfsp)

HOST = "example.test"


def site(tmp_path: Path, *pages: str) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    (root / "CNAME").write_text(HOST + "\n", encoding="utf-8")
    for p in pages:
        f = root / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("<html>ok</html>", encoding="utf-8")
    return root


def atom(body: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom">' + body + "</feed>")


def write(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.write_text(text, encoding="utf-8")
    return p


def kinds(res) -> list:
    return [f["kind"] for f in res.findings]


def details(res) -> str:
    return " ".join(f["detail"] for f in res.findings)


# ---------------------------------------------------------------- dates


def test_atom_iso_dates_clean(tmp_path):
    root = site(tmp_path, "a.html", "index.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><updated>2026-01-01T00:00:00Z</updated>"
        "<entry><id>https://%s/a.html</id><title>t</title>"
        "<link href=\"https://%s/a.html\"/>"
        "<published>2026-01-02T10:00:00+02:00</published>"
        "<updated>2026-01-02T08:00:00Z</updated></entry>" % (HOST, HOST)))
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []


def test_atom_naive_date_is_D1(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><updated>2026-01-01T00:00:00</updated>"
        "<entry><id>https://%s/a.html</id><updated>2026-01-01T00:00:00Z</updated>"
        "</entry>" % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["D1_bad_date"]
    assert res.findings[0]["entry"] == "<feed>"


def test_atom_rfc822_date_inside_atom_is_D1(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><updated>Thu, 01 Jan 2026 00:00:00 GMT</updated>"
        "<entry><id>https://%s/a.html</id></entry>" % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert "D1_bad_date" in kinds(res)


def test_atom_bad_iso_garbage_is_D1(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><updated>2026-13-45T99:99:99Z</updated>"
        "<entry><id>https://%s/a.html</id></entry>" % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["D1_bad_date"]


def test_rss_rfc822_pubdate_clean(tmp_path):
    root = site(tmp_path, "a.html")
    rss = ('<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>'
           '<link>https://%s/</link><description>d</description>'
           '<item><guid>https://%s/a.html</guid><title>x</title>'
           '<pubDate>Mon, 22 Dec 2026 08:30:00 +0000</pubDate>'
           '<link>https://%s/a.html</link></item></channel></rss>'
           % (HOST, HOST, HOST))
    f = write(root, "feed.xml", rss)
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []


def test_rss_iso_pubdate_is_D1(tmp_path):
    root = site(tmp_path, "a.html")
    rss = ('<rss version="2.0"><channel><item>'
           '<guid>https://%s/a.html</guid>'
           '<pubDate>2026-12-22T08:30:00Z</pubDate></item></channel></rss>'
           % HOST)
    f = write(root, "feed.xml", rss)
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["D1_bad_date"]
    assert "RFC822" in details(res)


def test_sitemap_lastmod_date_only_ok(tmp_path):
    root = site(tmp_path, "a.html")
    sm = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          '<url><loc>https://%s/a.html</loc><lastmod>2026-12-20</lastmod></url>'
          '</urlset>' % HOST)
    f = write(root, "sitemap.xml", sm)
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == [] and res.advisories == []


def test_sitemap_lastmod_naive_datetime_advisory_A3(tmp_path):
    root = site(tmp_path, "a.html")
    sm = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          '<url><loc>https://%s/a.html</loc>'
          '<lastmod>2026-12-20T05:00:00</lastmod></url></urlset>' % HOST)
    f = write(root, "sitemap.xml", sm)
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []
    assert [a["kind"] for a in res.advisories] == ["A3_lastmod_no_offset"]


def test_sitemap_lastmod_offset_z_ok(tmp_path):
    root = site(tmp_path, "a.html", "b.html")
    sm = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          '<url><loc>https://%s/a.html</loc>'
          '<lastmod>2026-12-20T05:00:00+01:00</lastmod></url>'
          '<url><loc>https://%s/b.html</loc>'
          '<lastmod>2026-12-21T05:00:00Z</lastmod></url></urlset>' % (HOST, HOST))
    f = write(root, "sitemap.xml", sm)
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == [] and res.advisories == []


def test_sitemap_lastmod_garbage_is_D1(tmp_path):
    root = site(tmp_path, "a.html")
    sm = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          '<url><loc>https://%s/a.html</loc><lastmod>yesterday</lastmod></url>'
          '</urlset>' % HOST)
    f = write(root, "sitemap.xml", sm)
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["D1_bad_date"]


def test_absent_dates_not_judged(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/a.html</id></entry>" % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []


def test_iso_with_offset_unit():
    assert cfsp.iso_with_offset("2026-01-01T00:00:00Z")
    assert cfsp.iso_with_offset("2026-01-01T00:00:00+02:00")
    assert not cfsp.iso_with_offset("2026-01-01T00:00:00")
    assert not cfsp.iso_with_offset("2026-01-01")


def test_rfc822_unit():
    assert cfsp.rfc822("Mon, 22 Dec 2026 08:30:00 +0000")
    assert not cfsp.rfc822("2026-12-22T08:30:00Z")
    assert not cfsp.rfc822("not a date")


# ---------------------------------------------------------- identifiers


def test_duplicate_atom_id_is_G1(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id>"
        "<entry><id>https://%s/a.html</id></entry>"
        "<entry><id>https://%s/a.html</id></entry>" % (HOST, HOST)))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["G1_duplicate_guid"]
    assert "first seen" in details(res)


def test_duplicate_is_case_sensitive(tmp_path):
    root = site(tmp_path, "a.html", "A.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id>"
        "<entry><id>https://%s/a.html</id></entry>"
        "<entry><id>https://%s/A.html</id></entry>" % (HOST, HOST)))
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []


def test_entry_without_identifier_is_K1(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><title>anon</title></entry>"))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["K1_entry_without_identifier"]
    assert res.findings[0]["entry"].startswith("entry[")


def test_rss_duplicate_guid_is_G1(tmp_path):
    root = site(tmp_path, "a.html")
    rss = ('<rss version="2.0"><channel>'
           '<item><guid isPermaLink="false">urn:uuid:g1</guid>'
           '<link>https://%s/a.html</link></item>'
           '<item><guid isPermaLink="false">urn:uuid:g1</guid></item>'
           '</channel></rss>' % HOST)
    f = write(root, "feed.xml", rss)
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["G1_duplicate_guid"]


def test_opaque_identifier_exempt_from_url_laws(tmp_path):
    root = site(tmp_path)
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>urn:uuid:dead</id></entry>"))
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []


def test_bare_relative_identifier_is_U2(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>posts/a.html</id></entry>"))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["U2_url_not_https"]


def test_guid_whitespace_stripped_before_compare(tmp_path):
    root = site(tmp_path, "a.html")
    rss = ('<rss version="2.0"><channel>'
           '<item><guid isPermaLink="false"> urn:uuid:g1 </guid></item>'
           '<item><guid isPermaLink="false">urn:uuid:g1</guid></item>'
           '</channel></rss>')
    f = write(root, "feed.xml", rss)
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["G1_duplicate_guid"]


def test_duplicate_across_files_not_flagged(tmp_path):
    root = site(tmp_path, "a.html")
    write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/a.html</id></entry>" % HOST))
    write(root, "rss2.xml", '<rss version="2.0"><channel>'
          '<item><guid>https://%s/a.html</guid></item></channel></rss>' % HOST)
    payload, rc = cfsp.run(list(root.glob("*.xml")), root, HOST, False)
    assert rc == 0 and payload["counts"]["findings"] == 0


# --------------------------------------------------------- live URLs


def test_dead_site_url_is_U1(tmp_path):
    root = site(tmp_path, "index.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/ghost.html</id></entry>" % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["U1_url_not_on_disk"]
    assert "ghost.html" in details(res)


def test_root_slash_resolves_index(tmp_path):
    root = site(tmp_path, "index.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/</id></entry>" % HOST))
    assert cfsp.audit_file(f, root, HOST).findings == []


def test_dir_trailing_slash_resolves_index(tmp_path):
    root = site(tmp_path, "sub/index.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/sub/</id></entry>" % HOST))
    assert cfsp.audit_file(f, root, HOST).findings == []
    root_b = tmp_path / "site-b"
    root_b.mkdir()
    (root_b / "sub").mkdir()
    (root_b / "sub" / "a.html").write_text("<html/>", encoding="utf-8")
    f2 = write(root_b, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/sub/</id></entry>" % HOST))
    assert kinds(cfsp.audit_file(f2, root_b, HOST)) == ["U1_url_not_on_disk"]


def test_percent_encoded_path_decoded(tmp_path):
    root = site(tmp_path, "a b.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/a%%20b.html</id></entry>" % HOST))
    assert cfsp.audit_file(f, root, HOST).findings == []


def test_http_scheme_is_U2(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>http://%s/a.html</id></entry>" % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["U2_url_not_https"]


def test_relative_url_is_U2(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>a.html</id></entry>"))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["U2_url_not_https"]


def test_dotdot_escape_is_U3(tmp_path):
    root = site(tmp_path, "a.html")
    (tmp_path / "outside.html").write_text("<html/>", encoding="utf-8")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/../outside.html</id></entry>"
        % HOST))
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["U3_url_path_escape"]


def test_external_host_advisory_only(tmp_path):
    root = site(tmp_path)
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry>"
        "<id>https://github.com/o/r/blob/main/NOTES.md</id></entry>"))
    res = cfsp.audit_file(f, root, HOST)
    assert res.findings == []
    assert [a["kind"] for a in res.advisories] == ["A1_external_host"]


def test_enclosure_http_is_U2(tmp_path):
    root = site(tmp_path, "a.html")
    rss = ('<rss version="2.0"><channel><item>'
           '<guid>https://%s/a.html</guid>'
           '<enclosure url="http://cdn.evil/x.mp3" length="1" type="audio/mpeg"/>'
           '</item></channel></rss>' % HOST)
    f = write(root, "feed.xml", rss)
    res = cfsp.audit_file(f, root, HOST)
    assert kinds(res) == ["U2_url_not_https"]


def test_base_host_override(tmp_path):
    root = site(tmp_path, "a.html")
    f = write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://other.host/a.html</id></entry>"))
    res = cfsp.audit_file(f, root, "other.host")
    assert res.findings == []  # other.host is now canonical -> resolves on disk


def test_cname_picked_up(tmp_path):
    root = site(tmp_path, "a.html")
    assert cfsp.base_host_for(root, None) == HOST
    assert cfsp.base_host_for(root, " z.host ") == "z.host"


# ------------------------------------------------------------ plumbing


def test_non_feed_root_skipped(tmp_path):
    root = site(tmp_path)
    f = write(root, "noise.xml", '<opml version="1.0"><body/></opml>')
    payload, rc = cfsp.run([f], root, HOST, False)
    assert rc == 0 and payload["skipped_non_feed"] == ["noise.xml"]


def test_malformed_xml_structural_rc1(tmp_path):
    root = site(tmp_path)
    f = write(root, "feed.xml", "<feed><entry>")
    payload, rc = cfsp.run([f], root, HOST, False)
    assert rc == 1 and payload["counts"]["structural"] == 1


def test_missing_file_structural_rc1(tmp_path):
    root = site(tmp_path)
    payload, rc = cfsp.run([root / "nope.xml"], root, HOST, False)
    assert rc == 1


def test_cli_rc_zero_clean(tmp_path):
    root = site(tmp_path, "a.html")
    write(root, "feed.xml", atom(
        "<id>urn:x:f</id><updated>2026-01-01T00:00:00Z</updated>"
        "<entry><id>https://%s/a.html</id></entry>" % HOST))
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                        "--quiet"], capture_output=True, text=True)
    assert r.returncode == 0


def test_cli_rc_two_with_finding_json(tmp_path):
    root = site(tmp_path, "index.html")
    write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/dead.html</id></entry>" % HOST))
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                        "--json"], capture_output=True, text=True)
    assert r.returncode == 2
    d = json.loads(r.stdout)
    assert d["schema"] == "l3-portfolio/feed-site-parity-audit/v1"
    assert d["findings"][0]["kind"] == "U1_url_not_on_disk"


def test_cli_bad_root_rc_one(tmp_path):
    r = subprocess.run([sys.executable, str(TOOL), "--root",
                        str(tmp_path / "nowhere")], capture_output=True, text=True)
    assert r.returncode == 1


def test_page_census_A2(tmp_path):
    root = site(tmp_path, "a.html", "orphan.html")
    write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/a.html</id></entry>" % HOST))
    payload, rc = cfsp.run(list(root.glob("*.xml")), root, HOST, True)
    assert rc == 0
    a2 = [x["entry"] for x in payload["advisories"]
          if x["kind"] == "A2_page_uncovered"]
    assert a2 == ["orphan.html"]


def test_determinism_two_runs(tmp_path):
    root = site(tmp_path, "a.html")
    write(root, "feed.xml", atom(
        "<id>urn:x:f</id><entry><id>https://%s/a.html</id></entry>" % HOST))
    a, _ = cfsp.run(list(root.glob("*.xml")), root, HOST, True)
    b, _ = cfsp.run(list(root.glob("*.xml")), root, HOST, True)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_live_site_self_consistency():
    payload, rc = cfsp.run(
        [ROOT / "site" / "feed.xml", ROOT / "site" / "sitemap.xml"],
        ROOT / "site", "jonathonhendersonphd.com", False)
    assert rc == 0, payload["findings"][:5]
    assert payload["counts"]["findings"] == 0
    by_file = {f["file"]: f["entries"] for f in payload["files"]}
    assert by_file["feed.xml"] == 45 and by_file["sitemap.xml"] >= 63
