#!/usr/bin/env python3
"""test_wave401_video_meta_parity_keys_videoobject.py — pins for the Wave 401
extension of ``scripts/check_video_meta_parity.py``.

Covered behaviour (all fired by crafted fixtures, never by re-reading the
implementation):

L8 manifest media keys  — manifest_key_missing / manifest_key_not_basename /
    manifest_key_stem_mismatch / manifest_key_duplicate
L9 VideoObject parity   — videoobject_missing / videoobject_duplicate /
    videoobject_field_mismatch (name, thumbnailUrl, uploadDate) /
    videoobject_duration_mismatch (incl. the DURATION_TOLERANCE_S boundary)
advisories              — videoobject_description_drift and
    videoobject_unmanifested are reported but never become violations
explainer_backlog       — read-only census of index cards with no 30s explainer
    and of manifest deep dives no card links
iso8601_seconds         — duration parsing incl. fractional seconds and rejects
live site               — still zero violations; the census is data, not drift
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_SITE = REPO / "site"


def _load():
    path = REPO / "scripts" / "check_video_meta_parity.py"
    spec = importlib.util.spec_from_file_location(
        "check_video_meta_parity_w401", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()

_ROBOTS_OK = ("User-agent: *\nAllow: /\n\n"
              "Sitemap: https://jonathonhendersonphd.com/sitemap.xml\n")


def _entry(slug, title, deep_dive, *, mp4=None, poster=None, duration=30.0,
           description="A 30-second explainer."):
    return {
        "slug": slug, "title": title, "deep_dive": deep_dive,
        "mp4": mp4 if mp4 is not None else slug + ".mp4",
        "poster": poster if poster is not None else slug + ".webp",
        "mp4_bytes": 1000, "poster_bytes": 500, "duration_s": duration,
        "description": description,
    }


def _mp4(e):
    """Manifest mp4 key, falling back to the slug stem so a fixture that
    deliberately breaks the manifest key still builds a page/sitemap."""
    return str(e.get("mp4") or e["slug"] + ".mp4")


def _poster(e):
    return str(e.get("poster") or e["slug"] + ".webp")


def _vo_node(e, *, name=None, thumb=None, content=None, duration=None,
             upload_date="2026-12-22", description=None):
    return {
        "@type": "VideoObject",
        "name": e["title"] + MOD.VO_NAME_SUFFIX if name is None else name,
        "description": e["description"] if description is None else description,
        "thumbnailUrl": (MOD.SITE_BASE + "/media/videos/" + _poster(e)
                         if thumb is None else thumb),
        "contentUrl": (MOD.SITE_BASE + "/media/videos/" + _mp4(e)
                       if content is None else content),
        "uploadDate": upload_date,
        "duration": "PT%dS" % int(float(e["duration_s"]))
                    if duration is None else duration,
    }


def _index(nodes, body="", entries=()):
    """Index page carrying the VideoObject graph. ``entries`` additionally
    emits the og:video group L4 expects for any embedded manifest mp4, plus
    the og:image / twitter pair L3 grades against that group's poster."""
    ogv = ""
    for e in entries:
        mp4 = f"{MOD.SITE_BASE}/media/videos/{_mp4(e)}"
        poster = f"{MOD.SITE_BASE}/media/videos/{_poster(e)}"
        ogv += (
            f'<meta property="og:video" content="{mp4}">\n'
            f'<meta property="og:video:secure_url" content="{mp4}">\n'
            '<meta property="og:video:type" content="video/mp4">\n'
            '<meta property="og:video:width" content="1280">\n'
            '<meta property="og:video:height" content="720">\n'
            f'<meta property="og:image" content="{poster}">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:image" content="{poster}">\n')
    graph = {"@context": "https://schema.org", "@graph": nodes}
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n'
        '<link rel="canonical" href="https://jonathonhendersonphd.com/">\n'
        + ogv +
        '<script type="application/ld+json">'
        + json.dumps(graph) + "</script>\n</head><body>\n"
        + body + "\n</body></html>\n")


def _ogv_page(e):
    mp4 = MOD.SITE_BASE + "/media/videos/" + _mp4(e)
    poster = MOD.SITE_BASE + "/media/videos/" + _poster(e)
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n'
        f'<meta property="og:video" content="{mp4}">\n'
        f'<meta property="og:video:secure_url" content="{mp4}">\n'
        '<meta property="og:video:type" content="video/mp4">\n'
        '<meta property="og:video:width" content="1280">\n'
        '<meta property="og:video:height" content="720">\n'
        f'<meta property="og:image" content="{poster}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:image" content="{poster}">\n'
        "</head><body></body></html>\n")


def _sitemap(entries):
    ns = ' xmlns:video="http://www.google.com/schemas/sitemap-video/1.1"'
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
             + ns + '>']
    for e in entries:
        poster = MOD.SITE_BASE + "/media/videos/" + _poster(e)
        mp4 = MOD.SITE_BASE + "/media/videos/" + _mp4(e)
        parts += [
            "  <url>", f"    <loc>{MOD.SITE_BASE}/{e['deep_dive']}</loc>",
            "    <video:video>",
            f"      <video:thumbnail_loc>{poster}</video:thumbnail_loc>",
            f"      <video:title>{e['title']}</video:title>",
            "      <video:description>"
            + e["description"] + "</video:description>",
            f"      <video:content_loc>{mp4}</video:content_loc>",
            "      <video:duration>"
            + str(int(float(e["duration_s"])))
            + "</video:duration>",
            "    </video:video>", "  </url>",
        ]
    parts.append("</urlset>")
    return "\n".join(parts) + "\n"


def _site(tmp_path, entries, *, nodes=None, index_body="", pages=None,
          index_ogv=()):
    site = tmp_path / "site"
    (site / "media" / "videos").mkdir(parents=True, exist_ok=True)
    (site / "media" / "videos" / "manifest.json").write_text(
        json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    nodes = nodes if nodes is not None else [_vo_node(e) for e in entries]
    (site / "index.html").write_text(_index(nodes, index_body, index_ogv),
                                     encoding="utf-8")
    for rel, html in (pages or {}).items():
        (site / rel).write_text(html, encoding="utf-8")
    (site / "sitemap.xml").write_text(_sitemap(entries), encoding="utf-8")
    (site / "robots.txt").write_text(_ROBOTS_OK, encoding="utf-8")
    return site


def _entries():
    return [_entry("aaa-30s", "Alpha Explainer", "a.html"),
            _entry("bbb-30s", "Beta Explainer", "b.html")]


def _clean_site(tmp_path, entries=None, **kw):
    entries = entries if entries is not None else _entries()
    pages = {e["deep_dive"]: _ogv_page(e) for e in entries}
    pages.update(kw.pop("pages", {}))
    return _site(tmp_path, entries, pages=pages, **kw)


def _kinds(site):
    return {v["kind"] for v in MOD.scan(site)["violations"]}


def _details(site, kind):
    return [v["detail"] for v in MOD.scan(site)["violations"]
            if v["kind"] == kind]


# --- iso8601_seconds ----------------------------------------------------------

def test_iso8601_seconds_parses_and_rejects():
    assert MOD.iso8601_seconds("PT30S") == 30.0
    assert MOD.iso8601_seconds("PT1M30S") == 90.0
    assert MOD.iso8601_seconds("PT12.25S") == 12.25
    assert MOD.iso8601_seconds("PT1H") == 3600.0
    assert MOD.iso8601_seconds("P1DT2H") == 93600.0
    # no time component / not a duration / not a string
    assert MOD.iso8601_seconds("P1D") == 86400.0
    assert MOD.iso8601_seconds("P") is None
    assert MOD.iso8601_seconds("30") is None
    assert MOD.iso8601_seconds("") is None
    assert MOD.iso8601_seconds(None) is None


# --- L8 manifest media keys ----------------------------------------------------

def test_clean_fixture_has_no_key_or_videoobject_violations(tmp_path):
    site = _clean_site(tmp_path)
    assert _kinds(site) == set()


def test_manifest_key_missing(tmp_path):
    entries = _entries()
    entries[0]["mp4"] = ""
    entries[1]["poster"] = None
    site = _clean_site(tmp_path, entries)
    details = _details(site, "manifest_key_missing")
    assert len(details) == 2
    assert any("aaa-30s" in d and "mp4" in d for d in details)
    assert any("bbb-30s" in d and "poster" in d for d in details)


def test_manifest_key_not_basename(tmp_path):
    entries = _entries()
    entries[0]["mp4"] = "media/videos/aaa-30s.mp4"
    site = _clean_site(tmp_path, entries)
    details = _details(site, "manifest_key_not_basename")
    assert len(details) == 1
    assert "aaa-30s" in details[0]


def test_manifest_key_stem_mismatch(tmp_path):
    """A renamed mp4 breaks the join _embed_slugs performs against slug."""
    entries = _entries()
    entries[0]["mp4"] = "alpha-renamed.mp4"
    site = _clean_site(tmp_path, entries)
    details = _details(site, "manifest_key_stem_mismatch")
    assert len(details) == 1
    assert "alpha-renamed.mp4" in details[0] and "aaa-30s.mp4" in details[0]


def test_manifest_key_duplicate(tmp_path):
    entries = _entries()
    entries[1]["poster"] = entries[0]["poster"]
    site = _clean_site(tmp_path, entries)
    details = _details(site, "manifest_key_duplicate")
    assert len(details) == 1
    assert "aaa-30s.webp" in details[0] and "2 manifest entries" in details[0]


# --- L9 VideoObject parity -----------------------------------------------------

def test_videoobject_missing(tmp_path):
    entries = _entries()
    site = _clean_site(tmp_path, entries, nodes=[_vo_node(entries[0])])
    details = _details(site, "videoobject_missing")
    assert len(details) == 1
    assert "bbb-30s" in details[0]


def test_videoobject_duplicate(tmp_path):
    entries = _entries()
    site = _clean_site(
        tmp_path, entries,
        nodes=[_vo_node(e) for e in entries] + [_vo_node(entries[0])])
    details = _details(site, "videoobject_duplicate")
    assert len(details) == 1
    assert "aaa-30s" in details[0] and "2 VideoObject nodes" in details[0]


def test_videoobject_field_mismatches(tmp_path):
    entries = _entries()
    bad = _vo_node(entries[0], name="Totally Different Title",
                   thumb=MOD.SITE_BASE + "/media/videos/other.webp",
                   upload_date="")
    site = _clean_site(tmp_path, entries,
                       nodes=[bad, _vo_node(entries[1])])
    details = _details(site, "videoobject_field_mismatch")
    assert len(details) == 3  # name, thumbnailUrl, uploadDate
    assert any("does not start with manifest title" in d for d in details)
    assert any("thumbnailUrl" in d for d in details)
    assert any("uploadDate absent" in d for d in details)
    assert all("aaa-30s" in d for d in details)


def test_videoobject_duration_mismatch_and_tolerance(tmp_path):
    entries = _entries()
    entries[0]["duration_s"] = 12.25
    # 12.25 - 12.0 = 0.25 <= DURATION_TOLERANCE_S -> clean (live H3 hook shape)
    ok = _vo_node(entries[0], duration="PT12S")
    site = _clean_site(tmp_path, entries,
                       nodes=[ok, _vo_node(entries[1])])
    assert "videoobject_duration_mismatch" not in _kinds(site)
    # beyond tolerance -> violation
    bad = _vo_node(entries[0], duration="PT30S")
    site = _clean_site(tmp_path, entries,
                       nodes=[bad, _vo_node(entries[1])])
    details = _details(site, "videoobject_duration_mismatch")
    assert len(details) == 1 and "aaa-30s" in details[0]
    # unparseable duration -> violation, not a crash
    junk = _vo_node(entries[0], duration="30 seconds")
    site = _clean_site(tmp_path, entries,
                       nodes=[junk, _vo_node(entries[1])])
    details = _details(site, "videoobject_duration_mismatch")
    assert len(details) == 1 and "not an ISO 8601 duration" in details[0]


def test_description_drift_and_unmanifested_are_advisories(tmp_path):
    entries = _entries()
    extra = _vo_node(_entry("ghost-30s", "Ghost", "g.html"))
    drift = _vo_node(entries[0], description="Index-only wording.")
    site = _clean_site(tmp_path, entries,
                       nodes=[drift, _vo_node(entries[1]), extra])
    payload = MOD.scan(site)
    assert payload["violations"] == []
    adv_kinds = {a["kind"] for a in payload["advisories"]}
    assert adv_kinds == {"videoobject_description_drift",
                         "videoobject_unmanifested"}
    drift_row = next(a for a in payload["advisories"]
                     if a["kind"] == "videoobject_description_drift")
    assert "aaa-30s" in drift_row["detail"]
    unman = next(a for a in payload["advisories"]
                 if a["kind"] == "videoobject_unmanifested")
    assert "ghost-30s.mp4" in unman["detail"]


# --- explainer backlog census --------------------------------------------------

def test_explainer_backlog_census(tmp_path):
    entries = _entries()
    body = (
        '<article class="card"><span class="num">CS 01</span>'
        '<a href="a.html">covered</a></article>\n'
        '<article class="card"><span class="num">CS 02</span>'
        '<a href="uncovered.html">uncovered</a></article>\n'
        '<article class="card"><a href="embedded.html">embedded</a>'
        '<video><source src="media/videos/aaa-30s.mp4"></video></article>\n'
        '<article class="card"><a href="https://example.com/x.html">off</a>'
        '</article>\n')
    site = _clean_site(tmp_path, entries, index_body=body,
                       index_ogv=[entries[0]])
    eb = MOD.scan(site)["explainer_backlog"]
    targets = {row["target"] for row in eb["missing_explainer"]}
    # a.html is a manifest deep dive, embedded.html ships an mp4,
    # the off-site card has no local target at all.
    assert targets == {"uncovered.html"}
    assert eb["missing_explainer_case_studies"] == ["uncovered.html"]
    assert eb["cards_total"] == 4
    assert eb["cards_embedding_video"] == 1
    # b.html is a manifest deep dive that no card links.
    assert eb["uncarded_deep_dives"] == ["b.html"]
    # The census is data, not drift: exit-code surface stays clean.
    assert MOD.scan(site)["violations"] == []


# --- live site -----------------------------------------------------------------

def test_live_site_still_clean_with_new_laws():
    payload = MOD.scan(_SITE)
    assert payload["violations"] == []
    assert payload["by_kind"] == {}
    assert payload["index_videoobjects"] == 25
    assert {a["kind"] for a in payload["advisories"]} <= {
        "videoobject_description_drift", "videoobject_unmanifested"}


def test_live_site_explainer_backlog_is_reported_not_blocking():
    eb = MOD.scan(_SITE)["explainer_backlog"]
    assert eb["cards_total"] > eb["cards_embedding_video"] > 0
    assert len(eb["missing_explainer"]) >= 15
    assert len(eb["missing_explainer_case_studies"]) >= 15
    assert "eval-monitor-studio.html" not in {
        row["target"] for row in eb["missing_explainer"]}
    # every backlog target is a real page on disk
    for row in eb["missing_explainer"]:
        assert (_SITE / row["target"]).is_file(), row["target"]


def test_live_backlog_targets_are_absent_from_manifest():
    """A backlog row must mean 'no manifest entry', never 'checker missed one'."""
    manifest = json.loads(
        (_SITE / "media" / "videos" / "manifest.json").read_text())
    deep_dives = {e["deep_dive"] for e in manifest}
    eb = MOD.scan(_SITE)["explainer_backlog"]
    for row in eb["missing_explainer"]:
        assert row["target"] not in deep_dives
    for rel in eb["uncarded_deep_dives"]:
        assert rel in deep_dives
