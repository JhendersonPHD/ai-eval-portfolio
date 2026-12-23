#!/usr/bin/env python3
"""test_check_video_meta_parity.py — pins for the wave-141 video meta parity
verifier (og:video / twitter / video-sitemap chain, manifest -> page -> sitemap).

Fixture-driven: every violation kind is fired by a crafted mini-site; the live
site is pinned by relation laws (no frozen census) plus a clean-scan law that
only holds after ``--inject`` has run (idempotent on the committed tree).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent
_SITE = REPO / "site"


def _load():
    path = REPO / "scripts" / "check_video_meta_parity.py"
    spec = importlib.util.spec_from_file_location("check_video_meta_parity_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()

_EMBED = ('<video class="video-shell" poster="{p}" controls>'
          '<source src="{s}" type="video/mp4"></video>')
_ROBOTS_OK = ("User-agent: *\nAllow: /\n\n"
              "Sitemap: https://jonathonhendersonphd.com/sitemap.xml\n")


def _entry(slug, title, deep_dive, description="A 30-second explainer.",
           mp4=None, poster=None, duration=30.0):
    return {
        "slug": slug,
        "title": title,
        "mp4": mp4 or slug + ".mp4",
        "mp4_bytes": 1000,
        "poster": poster or slug + ".webp",
        "poster_bytes": 500,
        "duration_s": duration,
        "deep_dive": deep_dive,
        "backend_used": "playwright-motion-graphics",
        "h3_hook_ready": True,
        "h3_preflight": "x",
        "h3_prompt_spec": {},
        "description": description,
    }


def _ogv_block(mp4, *, secure=None, vtype="video/mp4", w="1280", h="720",
               emit_secure=True):
    lines = [f'<meta property="og:video" content="{mp4}">']
    if emit_secure:
        lines.append('<meta property="og:video:secure_url" '
                     f'content="{secure if secure is not None else mp4}">')
    if vtype is not None:
        lines.append(f'<meta property="og:video:type" content="{vtype}">')
    if w is not None:
        lines.append(f'<meta property="og:video:width" content="{w}">')
    if h is not None:
        lines.append(f'<meta property="og:video:height" content="{h}">')
    return "\n".join(lines)


def _page(*, url, og_image, ogv="", embed="",
          tw_card="summary_large_image", tw_image=None):
    tw_image = tw_image if tw_image is not None else og_image
    return f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<title>T</title>
<link rel="canonical" href="{url}">
<meta property="og:title" content="T">
<meta property="og:description" content="D">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og_image}">
{ogv}
<meta name="twitter:card" content="{tw_card}">
<meta name="twitter:title" content="T">
<meta name="twitter:description" content="D">
<meta name="twitter:image" content="{tw_image}">
</head><body>
{embed}
</body></html>
"""


def _page_for(e, *, ogv=None, embed=True, og_image=None, tw_image=None,
              tw_card="summary_large_image"):
    mp4 = MOD.SITE_BASE + "/media/videos/" + e["mp4"]
    poster = MOD.SITE_BASE + "/media/videos/" + e["poster"]
    return _page(
        url=MOD.SITE_BASE + "/" + e["deep_dive"],
        og_image=og_image if og_image is not None else poster,
        ogv=ogv if ogv is not None else _ogv_block(mp4),
        embed=(_EMBED.format(p=poster, s=mp4) if embed else ""),
        tw_image=tw_image, tw_card=tw_card,
    )


def _video_xml(e, *, thumb=None, title=None, desc=None, content=None,
               dur=None):
    f = [
        "      <video:thumbnail_loc>%s</video:thumbnail_loc>"
        % (thumb if thumb is not None
           else MOD.SITE_BASE + "/media/videos/" + e["poster"]),
        "      <video:title>%s</video:title>"
        % (title if title is not None else e["title"]),
        "      <video:description>%s</video:description>"
        % (desc if desc is not None else e.get("description", "")),
        "      <video:content_loc>%s</video:content_loc>"
        % (content if content is not None
           else MOD.SITE_BASE + "/media/videos/" + e["mp4"]),
        "      <video:duration>%s</video:duration>"
        % (dur if dur is not None else str(int(float(e["duration_s"])))),
    ]
    return ("    <video:video>\n" + "\n".join(f) + "\n    </video:video>")


def _sitemap_xml(entries, *, namespace=False, video_blocks=True, dur=None,
                 desc=None):
    ns = (' xmlns:video="http://www.google.com/schemas/sitemap-video/1.1"'
          if namespace else "")
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"{ns}>']
    for e in entries:
        parts.append("  <url>")
        parts.append(f"    <loc>{MOD.SITE_BASE}/{e['deep_dive']}</loc>")
        if video_blocks:
            parts.append(_video_xml(e, dur=dur, desc=desc))
        parts.append("  </url>")
    parts.append("</urlset>")
    return "\n".join(parts) + "\n"


def _index(entries, embeds=False):
    vos = [{
        "@type": "VideoObject",
        "name": e["title"] + MOD.VO_NAME_SUFFIX,
        "description": e.get("description", ""),
        "thumbnailUrl": MOD.SITE_BASE + "/media/videos/" + e["poster"],
        "contentUrl": MOD.SITE_BASE + "/media/videos/" + e["mp4"],
        "uploadDate": "2026-12-22",
        "duration": "PT%dS" % int(float(e["duration_s"])),
    } for e in entries]
    body = "\n".join(
        _EMBED.format(p=MOD.SITE_BASE + "/media/videos/" + e["poster"],
                      s=MOD.SITE_BASE + "/media/videos/" + e["mp4"])
        for e in entries) if embeds else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<title>Fixture Index</title>
<link rel="canonical" href="https://jonathonhendersonphd.com/">
<meta property="og:title" content="Fixture Index">
<meta property="og:description" content="D">
<meta property="og:type" content="website">
<meta property="og:url" content="https://jonathonhendersonphd.com/">
<meta property="og:image" content="https://jonathonhendersonphd.com/site-media/hero.png">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": vos})}</script>
</head><body>
{body}
</body></html>
"""


def _site(tmp_path, entries, *, pages=None, sitemap=None, robots=None,
          index_html=None):
    site = tmp_path / "site"
    (site / "media" / "videos").mkdir(parents=True)
    (site / "media" / "videos" / "manifest.json").write_text(
        json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    (site / "index.html").write_text(
        index_html if index_html is not None else _index(entries),
        encoding="utf-8")
    for rel, html in (pages or {}).items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    (site / "sitemap.xml").write_text(
        sitemap if sitemap is not None else _sitemap_xml(entries),
        encoding="utf-8")
    (site / "robots.txt").write_text(
        robots if robots is not None else _ROBOTS_OK, encoding="utf-8")
    return site


def _base_entries():
    return [
        _entry("aaa-30s", "Alpha Explainer", "a.html"),
        _entry("bbb-30s", "Beta Explainer", "b.html"),
    ]


def _clean_site(tmp_path, entries=None, **kw):
    entries = entries if entries is not None else _base_entries()
    pages = {"a.html": _page_for(entries[0]), "b.html": _page_for(entries[1])}
    pages.update(kw.pop("pages", {}))
    sitemap = kw.pop("sitemap", None)
    if sitemap is None:
        sitemap = _sitemap_xml(entries, namespace=True)
    return _site(tmp_path, entries, pages=pages, sitemap=sitemap, **kw)


def _kinds(site):
    return {v["kind"] for v in MOD.scan(site)["violations"]}


def _count(site, kind):
    return sum(1 for v in MOD.scan(site)["violations"] if v["kind"] == kind)


# --- live site laws -----------------------------------------------------------

def test_live_site_is_clean():
    payload = MOD.scan(_SITE)
    assert payload["violations"] == []
    assert payload["by_kind"] == {}


def test_live_site_relations():
    payload = MOD.scan(_SITE)
    assert payload["manifest_entries"] == 24
    assert payload["sitemap_video_blocks"] == payload["manifest_entries"]
    assert payload["pages_with_og_video"] >= payload["manifest_entries"]
    assert MOD.INDEX_VIDEO_SLUG + ".mp4" in (
        _SITE / "media" / "videos" / "manifest.json").read_text()


def test_live_site_inject_is_idempotent():
    report = MOD.inject(_SITE)
    assert report["changed_files"] == []
    assert report["idempotent"] is True


# --- L1 og:video <-> manifest --------------------------------------------------

def test_og_video_orphan(tmp_path):
    entries = _base_entries()
    zzz = MOD.SITE_BASE + "/media/videos/zzz-30s.mp4"
    site = _clean_site(
        tmp_path,
        pages={"a.html": _page_for(entries[0], ogv=_ogv_block(zzz))})
    kinds = _kinds(site)
    assert kinds == {"og_video_orphan", "coverage_missing",
                     "embed_without_ogvideo"}
    assert _count(site, "og_video_orphan") == 2  # og:video + secure_url
    detail = next(v["detail"] for v in MOD.scan(site)["violations"]
                  if v["kind"] == "og_video_orphan")
    assert "zzz-30s.mp4" in detail


def test_og_video_secure_missing(tmp_path):
    entries = _base_entries()
    mp4 = MOD.SITE_BASE + "/media/videos/aaa-30s.mp4"
    site = _clean_site(
        tmp_path,
        pages={"a.html": _page_for(entries[0],
                                   ogv=_ogv_block(mp4, emit_secure=False))})
    assert _kinds(site) == {"og_video_secure_missing", "coverage_missing"}


def test_og_video_legacy_mismatch(tmp_path):
    entries = _base_entries()
    mp4_a = MOD.SITE_BASE + "/media/videos/aaa-30s.mp4"
    mp4_b = MOD.SITE_BASE + "/media/videos/bbb-30s.mp4"
    site = _clean_site(
        tmp_path,
        pages={"a.html": _page_for(entries[0],
                                   ogv=_ogv_block(mp4_a, secure=mp4_b))})
    assert _kinds(site) == {"og_video_legacy_mismatch", "coverage_missing"}


def test_og_video_type_and_dim_mismatch(tmp_path):
    entries = _base_entries()
    mp4 = MOD.SITE_BASE + "/media/videos/aaa-30s.mp4"
    site = _clean_site(
        tmp_path,
        pages={"a.html": _page_for(
            entries[0],
            ogv=_ogv_block(mp4, vtype="video/webm", w="640", h="480"))})
    assert _kinds(site) == {"og_video_type_mismatch", "og_video_dim_mismatch"}


# --- L2 coverage ----------------------------------------------------------------

def test_coverage_missing(tmp_path):
    entries = _base_entries()
    site = _clean_site(tmp_path,
                       pages={"b.html": _page_for(entries[1], ogv="",
                                                  embed=False)})
    violations = [v for v in MOD.scan(site)["violations"]
                  if v["kind"] == "coverage_missing"]
    assert len(violations) == 1
    assert "bbb-30s" in violations[0]["detail"]


# --- L3 image + twitter card parity ----------------------------------------------

def test_image_and_card_parity_mismatches(tmp_path):
    entries = _base_entries()
    other = MOD.SITE_BASE + "/site-media/other.png"
    site = _clean_site(
        tmp_path,
        pages={"a.html": _page_for(entries[0], og_image=other,
                                   tw_image=other, tw_card="summary")})
    assert _kinds(site) == {"og_image_mismatch", "twitter_image_mismatch",
                            "twitter_card_missing"}


# --- L4 embed parity ---------------------------------------------------------------

def test_embed_without_ogvideo(tmp_path):
    entries = _base_entries()
    site = _clean_site(tmp_path, pages={"a.html": _page_for(entries[0],
                                                             ogv="")})
    assert _kinds(site) == {"embed_without_ogvideo", "coverage_missing"}


# --- L5 manifest descriptions --------------------------------------------------------

def test_manifest_description_missing(tmp_path):
    entries = _base_entries()
    entries[0]["description"] = ""
    site = _clean_site(tmp_path, entries=entries)
    assert _kinds(site) == {"manifest_description_missing",
                            "sitemap_description_empty"}


# --- L6 sitemap video entries -----------------------------------------------------------

def test_sitemap_namespace_and_video_missing(tmp_path):
    entries = _base_entries()
    site = _clean_site(
        tmp_path, sitemap=_sitemap_xml(entries, namespace=False,
                                       video_blocks=False))
    kinds = _kinds(site)
    assert kinds == {"sitemap_namespace_missing", "sitemap_video_missing"}
    assert _count(site, "sitemap_video_missing") == 2


def test_sitemap_field_mismatch(tmp_path):
    entries = _base_entries()
    site = _clean_site(
        tmp_path,
        sitemap=_sitemap_xml(entries, namespace=True, dur="99",
                             desc="WRONG"))
    assert _kinds(site) == {"sitemap_field_mismatch"}
    assert _count(site, "sitemap_field_mismatch") == 4  # duration + description x2


# --- L7 robots ---------------------------------------------------------------------------

def test_robots_laws(tmp_path):
    entries = _base_entries()
    site = _clean_site(
        tmp_path,
        robots="User-agent: *\nDisallow: /media\n\n"
               "Sitemap: https://example.com/other.xml\n")
    assert _kinds(site) == {"robots_sitemap_missing", "robots_media_disallowed"}


# --- --inject repair ------------------------------------------------------------------------

def test_inject_repairs_broken_fixture_and_is_idempotent(tmp_path):
    entries = _base_entries()
    stripped = []
    for e in entries:
        e2 = dict(e)
        e2["description"] = ""
        stripped.append(e2)
    hero_png = MOD.SITE_BASE + "/site-media/hero.png"
    pages = {
        "a.html": _page_for(stripped[0], ogv="", og_image=hero_png),
        "b.html": _page_for(stripped[1], ogv="", og_image=hero_png),
    }
    site = _site(tmp_path, stripped, pages=pages,
                 sitemap=_sitemap_xml(stripped, namespace=False,
                                      video_blocks=False),
                 index_html=_index(entries))
    broken = MOD.scan(site)
    assert {"coverage_missing", "embed_without_ogvideo",
            "manifest_description_missing", "sitemap_namespace_missing",
            "sitemap_video_missing"} <= {v["kind"] for v in
                                         broken["violations"]}
    report = MOD.inject(site)
    assert report["meta_injected"] == 2
    assert report["images_fixed"] == 4  # og:image + twitter:image per page
    assert report["manifest_descriptions_added"] == 2
    assert report["sitemap_blocks_added"] == 2
    assert report["sitemap_namespace_added"] is True
    assert report["unfixed"] == []
    assert MOD.scan(site)["violations"] == []
    again = MOD.inject(site)
    assert again["changed_files"] == []
    assert again["idempotent"] is True


def test_inject_reports_unfixed_description(tmp_path):
    entries = _base_entries()
    stripped = []
    for e in entries:
        e2 = dict(e)
        e2["description"] = ""
        stripped.append(e2)
    site = _site(tmp_path, stripped,
                 pages={"a.html": _page_for(stripped[0], ogv=""),
                        "b.html": _page_for(stripped[1], ogv="")},
                 sitemap=_sitemap_xml(stripped),
                 index_html=_index([entries[0]]))  # VO map lacks Beta
    report = MOD.inject(site)
    assert report["manifest_descriptions_added"] == 1
    assert any("bbb-30s" in u for u in report["unfixed"])
    kinds = {v["kind"] for v in MOD.scan(site)["violations"]}
    assert "manifest_description_missing" in kinds
    assert "sitemap_description_empty" in kinds
# --- multi-video deep-dive pages (all-group iteration) -------------------------

def _shared_dd_entries():
    """Two manifest entries on the SAME deep-dive page (d.html)."""
    return [
        _entry("aaa-30s", "Alpha Explainer", "d.html"),
        _entry("bbb-30s", "Beta Explainer", "d.html"),
    ]


def _multi_page(entries, *, group_slugs=None, bad_second_type=False):
    """d.html declaring one og:video group per entry in `group_slugs`."""
    urls = {str(e["slug"]): MOD.SITE_BASE + "/media/videos/" + str(e["mp4"])
            for e in entries}
    posters = {str(e["slug"]): MOD.SITE_BASE + "/media/videos/" + str(e["poster"])
               for e in entries}
    slugs = group_slugs if group_slugs is not None else list(urls)
    groups = []
    for i, s in enumerate(slugs):
        vtype = "video/webm" if (bad_second_type and i == 1) else "video/mp4"
        groups.append(_ogv_block(urls[s], vtype=vtype))
    embed = "".join(_EMBED.format(p=posters[s], s=urls[s]) for s in slugs)
    return _page(url=MOD.SITE_BASE + "/d.html", og_image=posters[slugs[0]],
                 ogv="\n".join(groups), embed=embed)


def _multi_sitemap(entries, *, second_dur=None, second_desc=None):
    ns = (' xmlns:video="http://www.google.com/schemas/sitemap-video/1.1"')
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"{ns}>',
             "  <url>", f"    <loc>{MOD.SITE_BASE}/d.html</loc>"]
    for i, e in enumerate(entries):
        kw = {}
        if i == 1 and second_dur is not None:
            kw["dur"] = second_dur
        if i == 1 and second_desc is not None:
            kw["desc"] = second_desc
        parts.append(_video_xml(e, **kw))
    parts.append("  </url>")
    parts.append("</urlset>")
    return "\n".join(parts) + "\n"


def _multi_site(tmp_path, *, group_slugs=None, bad_second_type=False,
                second_dur=None, second_desc=None):
    entries = _shared_dd_entries()
    return _site(tmp_path, entries,
                 pages={"d.html": _multi_page(
                     entries, group_slugs=group_slugs,
                     bad_second_type=bad_second_type)},
                 sitemap=_multi_sitemap(entries, second_dur=second_dur,
                                        second_desc=second_desc))


def test_multi_video_page_is_clean(tmp_path):
    """Both groups declared on one page: zero violations. Pre-fix, the
    first-match og:video + vids[0] sitemap indexing flagged the second
    entry as coverage_missing and its block as a field mismatch."""
    site = _multi_site(tmp_path)
    assert MOD.scan(site)["violations"] == []


def test_multi_video_page_second_undeclared(tmp_path):
    """Page declares only Alpha's group; Beta's coverage_missing fires."""
    site = _multi_site(tmp_path, group_slugs=["aaa-30s"])
    violations = [v for v in MOD.scan(site)["violations"]
                  if v["kind"] == "coverage_missing"]
    assert len(violations) == 1
    assert "bbb-30s" in violations[0]["detail"]


def test_multi_video_second_group_type_mismatch(tmp_path):
    """Wrong og:video:type on the SECOND group is detected (pre-fix, only
    the first occurrence was read, so the bad second tag was invisible)."""
    site = _multi_site(tmp_path, bad_second_type=True)
    violations = [v for v in MOD.scan(site)["violations"]
                  if v["kind"] == "og_video_type_mismatch"]
    assert len(violations) == 1
    assert "video/webm" in violations[0]["detail"]


def test_multi_video_sitemap_second_block_mismatch(tmp_path):
    """Bad duration on the SECOND block under the shared <loc> is detected
    and reported against Beta (pre-fix, both entries compared against
    blocks[0]: Alpha passed, Beta got a bogus content_loc mismatch and the
    real duration defect stayed hidden)."""
    site = _multi_site(tmp_path, second_dur="99")
    violations = [v for v in MOD.scan(site)["violations"]
                  if v["kind"] == "sitemap_field_mismatch"]
    assert len(violations) == 1
    assert violations[0]["detail"].startswith("bbb-30s")
    assert "duration" in violations[0]["detail"]
    assert "content_loc" not in violations[0]["detail"]
    kinds = {v["kind"] for v in MOD.scan(site)["violations"]}
    assert kinds == {"sitemap_field_mismatch"}