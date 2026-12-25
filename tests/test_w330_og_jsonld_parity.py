"""W330 — og_jsonld_parity_cli: in-page OpenGraph <-> VideoObject parity.

tmp_path fixtures only; no network, no repo site reads (live dogfood is a
separate manual step). Covers every law X1-X4, both severities, the public
sitemap scope, the fallback, census keys, rc semantics, and CLI guards.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "og_jsonld_parity_cli.py"


def page(video_tag="", nodes=None, og_image="", player="", duration=""):
    node_json = json.dumps(
        {"@graph": [{"@type": "VideoObject", **(nodes or {})}]} if nodes is not None else {}
    ) if nodes is not None else ""
    ld = f'<script type="application/ld+json">{node_json}</script>' if nodes is not None else ""
    return f"""<!doctype html><html><head>
<link rel="canonical" href="https://jonathonhendersonphd.com/p.html">
<meta property="og:title" content="T"><meta property="og:type" content="video.other">
{video_tag}{f'<meta property="og:image" content="{og_image}">' if og_image else ''}
<meta name="twitter:card" content="summary_large_image">
{f'<meta name="twitter:player" content="{player}">' if player else ''}
{f'<meta property="og:video:duration" content="{duration}">' if duration else ''}
{ld}</head><body><h1>P</h1></body></html>"""


def site_with(tmp_path, pages, sitemap=True):
    site = tmp_path / "site"
    for rel, html in pages.items():
        f = site / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(html, encoding="utf-8")
    if sitemap:
        locs = "".join(
            f"<url><loc>https://jonathonhendersonphd.com/{rel}</loc></url>"
            for rel in pages if not rel.startswith("_") and rel != "draft.html"
        )
        (site / "sitemap.xml").write_text(
            "<urlset>" + locs + "</urlset>", encoding="utf-8")
    return site


def run(site, *args):
    return subprocess.run([sys.executable, str(SCRIPT), "--site", str(site), *args],
                          capture_output=True, text=True)



def test_x1_og_video_basename_not_in_schema_urls(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="https://cdn.example/media/videos/clip-30s.mp4">',
        {"contentUrl": "https://cdn.example/media/videos/hook-12s.mp4"})})
    r = run(site)
    assert r.returncode == 1
    assert "og_video_unpaired" in r.stdout
    assert "clip-30s.mp4" in r.stdout


def test_x1_paired_contenturl_clean(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/media/videos/a.mp4">',
        {"contentUrl": "https://e.com/media/videos/a.mp4"})})
    r = run(site)
    assert r.returncode == 0, r.stdout


def test_x1_embedurl_alternate_also_pairs(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/v/b.mp4">',
        {"embedUrl": "https://e.com/v/b.mp4"})})
    assert run(site).returncode == 0


def test_x1_query_and_case_normalized(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/V/B.MP4?t=3#x">',
        {"contentUrl": "https://e.com/v/b.mp4"})})
    assert run(site).returncode == 0


def test_x2_video_card_without_schema(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/media/videos/a.mp4">', None)})
    r = run(site)
    assert r.returncode == 1
    assert "video_card_without_schema" in r.stdout


def test_x2_secure_url_alone_counts(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video:secure_url" content="https://e.com/media/a.mp4">', None)})
    assert "video_card_without_schema" in run(site).stdout


def test_x3_duration_conflict(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/a.mp4">',
        {"contentUrl": "https://e.com/a.mp4", "duration": "PT1M54S"}, duration="12")})
    r = run(site)
    assert r.returncode == 1
    assert "duration_conflict" in r.stdout


def test_x3_duration_match_clean(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/a.mp4">',
        {"contentUrl": "https://e.com/a.mp4", "duration": "PT1M54S"}, duration="114")})
    assert run(site).returncode == 0


def test_x3_multi_node_duration_in_range(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    body = page('<meta property="og:video" content="/a.mp4">', None, duration="30")
    extra = json.dumps([{"@type": "VideoObject", "contentUrl": "https://e.com/a.mp4",
                         "duration": "PT15S"},
                        {"@type": "VideoObject", "contentUrl": "https://e.com/b.mp4",
                         "duration": "PT45S"}])
    (site / "p.html").write_text(
        body.replace("</head>", f'<script type="application/ld+json">{extra}</script></head>'),
        encoding="utf-8")
    (site / "sitemap.xml").write_text(
        "<urlset><url><loc>https://e.com/p.html</loc></url></urlset>", encoding="utf-8")
    assert run(site).returncode == 0  # 30s inside [15,45]; a.mp4 pairs with node 1


def test_x4_poster_stale_advisory_only(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/a.mp4">',
        {"contentUrl": "https://e.com/a.mp4", "thumbnailUrl": "https://e.com/p/clip.webp"},
        og_image="https://e.com/media/social/og/p.png")})
    loose = run(site)
    assert loose.returncode == 0
    assert "poster_stale" in loose.stdout  # printed as ADV, rc unchanged
    strict = run(site, "--strict")
    assert strict.returncode == 1


def test_x4_thumbnail_match_clean(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/a.mp4">',
        {"contentUrl": "https://e.com/a.mp4", "thumbnailUrl": ["https://e.com/p/CLIP.webp?v=2"]},
        og_image="https://e.com/media/social/og/clip.webp")})
    r = run(site, "--strict")
    assert r.returncode == 0, r.stdout


def test_draft_pages_never_fire(tmp_path):
    good = page('<meta property="og:video" content="/a.mp4">',
                {"contentUrl": "https://e.com/a.mp4"})
    bad = page('<meta property="og:video" content="/ghost.mp4">', None)
    site = site_with(tmp_path, {"p.html": good, "draft.html": bad, "_build/x.html": bad})
    r = run(site)
    assert r.returncode == 0, r.stdout
    assert "draft.html" not in r.stdout


def test_no_sitemap_fallback_public_everything(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/ghost.mp4">', None)}, sitemap=False)
    r = run(site)
    assert r.returncode == 1
    out = tmp_path / "rep.json"
    run(site, "--out", str(out))
    rep = json.loads(out.read_text())
    assert rep["sitemap_present"] is False
    assert rep["census"]["public_pages"] == 1


def test_census_fields(tmp_path):
    site = site_with(tmp_path, {
        "a.html": page('<meta property="og:video" content="/a.mp4">',
                       {"contentUrl": "https://e.com/a.mp4"}, player="https://e.com/pl"),
        "draft.html": page("x")})
    out = tmp_path / "r.json"
    run(site, "--out", str(out))
    c = json.loads(out.read_text())["census"]
    assert c["pages_scanned"] == 2 and c["public_pages"] == 1 and c["draft_pages"] == 1
    assert c["pages_with_both"] == 1 and c["pages_with_og_video"] == 1
    assert c["pages_with_twitter_player"] == 1 and c["twitter_player_tags"] == 1
    assert c["video_nodes_public"] == 1 and c["declared_videos_public"] == 1


def test_meta_inside_script_never_counted(tmp_path):
    html = page(None, {"contentUrl": "https://e.com/a.mp4"}).replace(
        "</head>", '<script>var s = "<meta property=og:video content=/ghost.mp4>";'
                   "</script></head>")
    site = site_with(tmp_path, {"p.html": html})
    assert run(site).returncode == 0  # JS-string tag ignored; no X2 fired


def test_malformed_ld_json_does_not_crash(tmp_path):
    html = page('<meta property="og:video" content="/a.mp4">', None).replace(
        "</head>", '<script type="application/ld+json">{oops</script></head>')
    site = site_with(tmp_path, {"p.html": html})
    r = run(site)
    assert r.returncode == 1 and "video_card_without_schema" in r.stdout


def test_graph_array_and_nested_types_walked(tmp_path):
    ld = json.dumps({"@graph": {"foo": [{"@type": ["Movie", "VideoObject"],
                                        "contentUrl": "https://e.com/a.mp4"}]}})
    html = page('<meta property="og:video" content="/a.mp4">', None).replace(
        "</head>", "<script>void 0</script></head>")
    html = html.replace("</head>", f'<script type="application/ld+json">{ld}</script></head>')
    site = site_with(tmp_path, {"p.html": html})
    assert run(site).returncode == 0


def test_quiet_mode_one_line(tmp_path):
    site = site_with(tmp_path, {"p.html": page('<meta property="og:video" content="/a.mp4">',
                                               {"contentUrl": "https://e.com/a.mp4"})})
    r = run(site, "--quiet")
    assert r.returncode == 0
    assert r.stdout.strip().startswith("W330 rc=0") and len(r.stdout.strip().splitlines()) == 1


def test_json_shape_stable(tmp_path):
    site = site_with(tmp_path, {"p.html": page(
        '<meta property="og:video" content="/ghost.mp4">', None)})
    out = tmp_path / "r.json"
    run(site, "--out", str(out))
    rep = json.loads(out.read_text())
    assert rep["schema"] == "l3-portfolio/og-jsonld-parity/v1"
    assert set(rep) == {"schema", "site", "sitemap_present", "unmapped_locs", "strict",
                        "census", "findings", "advisories", "summary"}
    assert rep["findings"][0]["law"] == "X2"


def test_rc2_bad_root(tmp_path):
    assert run(tmp_path / "nope").returncode == 2


def test_rc2_zero_pages(tmp_path):
    empty = tmp_path / "site"
    empty.mkdir()
    assert run(empty).returncode == 2


def test_rc2_out_inside_site(tmp_path):
    site = site_with(tmp_path, {"p.html": page("x")})
    assert run(site, "--out", str(site / "r.json")).returncode == 2


def test_rc3_banned_trees():
    assert run(Path("/home/jonathon/ZWork")).returncode == 3
    assert run(Path("/home/jonathon/Probate/x")).returncode == 3


@pytest.mark.parametrize("text,want", [
    ("PT1M54S", 114), ("PT12S", 12), ("PT1H", 3600), ("P1DT1M", 86460),
    ("PT0.5S", 0), ("PT", None), ("P", None), ("garbage", None),
    ("114", None), ("PT1M61S", 121),
])
def test_iso_seconds_units(text, want):
    sys.path.insert(0, str(SCRIPT.parent))
    import og_jsonld_parity_cli as mod
    assert mod._iso_seconds(text) == want
