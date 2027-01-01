#!/usr/bin/env python3
"""test_check_asset_byte_budget.py — targeted pins for
scripts/check_asset_byte_budget.py.

W166: one fixture per law on tmp_path only (no full-repo pytest), plus a
live read-only tie asserting DERIVED invariants over the real site (never a
frozen count).

Run: /usr/bin/python3 -m pytest test_check_asset_byte_budget.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_asset_byte_budget.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_asset_byte_budget as mod  # noqa: E402

KB = 1024


def _site(tmp_path: Path, html: str, *, files: dict = None,
          manifest: bool = False) -> Path:
    site = tmp_path / "site"
    (site / "media" / "videos").mkdir(parents=True)
    (site / "index.html").write_text(html, encoding="utf-8")
    for name, size in (files or {}).items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"\0" * size)
    return site


def _page(body: str) -> str:
    return f"<!doctype html><html><body><main>{body}</main></body></html>"


def _rules(payload: dict, page: str = "index.html") -> set:
    return {f["rule"] for f in payload["findings"] if f["page"] == page}


def _audit(site: Path, **kw) -> dict:
    return mod.audit_site(site, None, **kw)


CLEAN = _page(
    '<img src="a.png" width="10" height="10" loading="lazy">'
    '<img src="b.png" width="10" height="10" loading="lazy">'
    '<video poster="p.webp" preload="none" width="1280" height="720">'
    '<source src="media/videos/x-30s.mp4" type="video/mp4"></video>')
CLEAN_FILES = {"a.png": 1024, "b.png": 1024, "p.webp": 1024,
               "media/videos/x-30s.mp4": 100 * KB}


# -- shape / determinism ------------------------------------------------
def test_clean_page_has_no_findings(tmp_path):
    payload = _audit(_site(tmp_path, CLEAN, files=CLEAN_FILES))
    assert payload["finding_count"] == 0, payload["findings"]
    assert payload["clean"] is True


def test_payload_shape_and_determinism(tmp_path):
    site = _site(tmp_path, CLEAN, files=CLEAN_FILES)
    a, b = _audit(site), _audit(site)
    assert a == b
    assert a["schema"] == "l3-portfolio/asset-byte-budget/v1"
    assert a["pages_audited"] == 1
    assert a["images_audited"] == 2
    assert a["videos_audited"] == 1
    row = a["pages"][0]
    assert set(row) == {"page", "images", "videos", "unique_media_assets",
                        "media_bytes", "media_kb", "findings"}
    assert row["unique_media_assets"] == 4
    assert row["media_bytes"] == sum(CLEAN_FILES.values())


def test_unique_asset_counted_once_per_page(tmp_path):
    html = _page('<img src="a.png" width="1" height="1" loading="lazy">'
                 '<img src="a.png" width="1" height="1" loading="lazy">'
                 '<img src="a.png" width="1" height="1" loading="lazy">')
    payload = _audit(_site(tmp_path, html, files={"a.png": 10 * KB}))
    assert payload["pages"][0]["unique_media_assets"] == 1
    assert payload["pages"][0]["media_bytes"] == 10 * KB


def test_remote_and_data_refs_are_never_counted(tmp_path):
    html = _page('<img src="https://x.example/a.png" width="1" height="1" '
                 'loading="lazy">'
                 '<img src="data:image/gif;base64,R0lGOD" width="1" height="1">')
    payload = _audit(_site(tmp_path, html))
    assert payload["pages"][0]["unique_media_assets"] == 0
    assert payload["finding_count"] == 0


# -- I1..I3 images ------------------------------------------------------
def test_img_missing_dimensions(tmp_path):
    html = _page('<img src="a.png" loading="lazy">')
    assert "img_missing_dimensions" in _rules(
        _audit(_site(tmp_path, html, files={"a.png": 1024})))


def test_img_inline_aspect_ratio_reserves_the_box(tmp_path):
    html = _page('<img src="a.png" loading="lazy" style="aspect-ratio:16/9">')
    assert "img_missing_dimensions" not in _rules(
        _audit(_site(tmp_path, html, files={"a.png": 1024})))


def test_img_one_dimension_only_is_still_missing(tmp_path):
    html = _page('<img src="a.png" width="10" loading="lazy">')
    assert "img_missing_dimensions" in _rules(
        _audit(_site(tmp_path, html, files={"a.png": 1024})))


def test_img_missing_lazy_past_the_fold(tmp_path):
    html = _page('<img src="a.png" width="1" height="1">'
                 '<img src="b.png" width="1" height="1">'
                 '<img src="c.png" width="1" height="1">')
    payload = _audit(_site(tmp_path, html, files={"a.png": 1, "b.png": 1,
                                                 "c.png": 1}))
    lazy = [f for f in payload["findings"] if f["rule"] == "img_missing_lazy"]
    assert [f["element"] for f in lazy] == ["img[2] src=c.png"]


def test_img_first_fold_images_are_exempt(tmp_path):
    html = _page('<img src="a.png" width="1" height="1">'
                 '<img src="b.png" width="1" height="1">')
    payload = _audit(_site(tmp_path, html, files={"a.png": 1, "b.png": 1}))
    assert "img_missing_lazy" not in _rules(payload)


def test_img_lazy_exemptions(tmp_path):
    body = (
        '<img src="a.png" width="1" height="1">'
        '<img src="b.png" width="1" height="1">'
        '<img src="c.png" width="1" height="1" loading="eager">'
        '<img src="d.png" width="1" height="1" fetchpriority="high">'
        '<img src="data:image/gif;base64,R0lGOD">'
        '<div hidden><img src="e.png"></div>'
        '<dialog><img src="f.png"></dialog>'
        '<div aria-hidden="true"><img src="g.png"></div>')
    payload = _audit(_site(tmp_path, _page(body)))
    lazy = [f["element"] for f in payload["findings"]
            if f["rule"] == "img_missing_lazy"]
    assert lazy == []


def test_img_oversized_bytes(tmp_path):
    html = _page('<img src="a.png" width="1" height="1" loading="lazy">')
    payload = _audit(_site(tmp_path, html, files={"a.png": 300 * KB}))
    assert "img_oversized_bytes" in _rules(payload)
    assert "300.0 KB > 256 KB budget" in payload["findings"][0]["detail"]


def test_img_at_budget_is_clean(tmp_path):
    html = _page('<img src="a.png" width="1" height="1" loading="lazy">')
    payload = _audit(_site(tmp_path, html, files={"a.png": 256 * KB}))
    assert "img_oversized_bytes" not in _rules(payload)


# -- V1..V7 videos ------------------------------------------------------
def _video(attrs: str = 'poster="p.webp" preload="none" width="1280" '
                         'height="720"', src: str = "media/videos/x-30s.mp4",
           files: dict = None) -> tuple:
    body = (f'<video {attrs}><source src="{src}" type="video/mp4"></video>')
    return _page(body), (files if files is not None else
                         {"p.webp": 1024, src: 100 * KB})


def test_video_missing_dimensions(tmp_path):
    html, files = _video(attrs='poster="p.webp" preload="none"')
    assert "video_missing_dimensions" in _rules(
        _audit(_site(tmp_path, html, files=files)))


def test_video_preload_tax(tmp_path):
    html, files = _video(attrs='poster="p.webp" width="1280" height="720"')
    assert "video_preload_tax" in _rules(
        _audit(_site(tmp_path, html, files=files)))


def test_video_preload_none_is_clean(tmp_path):
    html, files = _video()
    assert "video_preload_tax" not in _rules(
        _audit(_site(tmp_path, html, files=files)))


def test_video_missing_poster(tmp_path):
    html, files = _video(attrs='preload="none" width="1280" height="720"')
    assert "video_missing_poster" in _rules(
        _audit(_site(tmp_path, html, files=files)))


def test_js_managed_player_is_exempt_from_static_attribute_laws(tmp_path):
    """A modal player whose src/poster the script assigns at open time has no
    static poster or dimensions to audit; byte laws still apply to whatever
    it does resolve (the w957 page-parity gate owns poster<->thumbnailUrl)."""
    html = _page('<video controls playsinline preload="none" '
                 'data-js-managed="true"></video>')
    assert _rules(_audit(_site(tmp_path, html))) == set()


def test_js_managed_player_still_pays_preload_and_byte_laws(tmp_path):
    html = _page('<video controls preload="metadata" data-js-managed="true" '
                 'src="media/videos/x-30s.mp4"></video>')
    rules = _rules(_audit(_site(
        tmp_path, html,
        files={"media/videos/x-30s.mp4": (mod.DEFAULT_MAX_EXPLAINER_KB + 1) * KB})))
    assert {"video_preload_tax", "explainer_oversized_bytes"} <= rules
    assert "video_missing_poster" not in rules


def test_video_asset_missing(tmp_path):
    html, _ = _video(files={})
    assert "video_asset_missing" in _rules(_audit(_site(tmp_path, html)))


def test_video_oversized_bytes(tmp_path):
    html, files = _video(files={"p.webp": 1024, "media/videos/x-30s.mp4":
                                (mod.DEFAULT_MAX_VIDEO_KB + 1) * KB})
    payload = _audit(_site(tmp_path, html, files=files))
    assert "video_oversized_bytes" in _rules(payload)


def test_explainer_oversized_bytes(tmp_path):
    html, files = _video(files={"p.webp": 1024, "media/videos/x-30s.mp4":
                                (mod.DEFAULT_MAX_EXPLAINER_KB + 1) * KB})
    assert "explainer_oversized_bytes" in _rules(
        _audit(_site(tmp_path, html, files=files)))


def test_explainer_budget_only_applies_under_media_videos(tmp_path):
    html, files = _video(src="media/intro.mp4",
                         files={"p.webp": 1024, "media/intro.mp4":
                                (mod.DEFAULT_MAX_EXPLAINER_KB + 1) * KB})
    payload = _audit(_site(tmp_path, html, files=files))
    assert "explainer_oversized_bytes" not in _rules(payload)
    assert "video_oversized_bytes" not in _rules(payload)


def test_poster_oversized_bytes(tmp_path):
    html, files = _video(files={"p.webp": (mod.DEFAULT_MAX_POSTER_KB + 1) * KB,
                                "media/videos/x-30s.mp4": 100 * KB})
    assert "poster_oversized_bytes" in _rules(
        _audit(_site(tmp_path, html, files=files)))


def test_video_src_attribute_form_is_audited(tmp_path):
    html = _page('<video src="media/videos/x-30s.mp4" preload="none" '
                 'width="1280" height="720"></video>')
    payload = _audit(_site(tmp_path, html,
                           files={"media/videos/x-30s.mp4": 100 * KB}))
    assert "video_missing_poster" in _rules(payload)
    assert payload["pages"][0]["videos"] == 1


# -- P1 page budget -----------------------------------------------------
def test_page_media_over_budget(tmp_path):
    html = _page('<video poster="p.webp" preload="none" width="1" height="1">'
                 '<source src="media/videos/x-30s.mp4"></video>')
    payload = _audit(_site(tmp_path, html,
                           files={"p.webp": 1024,
                                  "media/videos/x-30s.mp4": 20000 * KB}),
                     max_video_kb=10 ** 6, max_explainer_kb=10 ** 6,
                     max_page_media_kb=1024)
    assert "page_media_over_budget" in _rules(payload)


def test_page_media_under_budget_is_clean(tmp_path):
    html, files = _video()
    payload = _audit(_site(tmp_path, html, files=files),
                     max_page_media_kb=1024)
    assert "page_media_over_budget" not in _rules(payload)


# -- CLI ----------------------------------------------------------------
def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True)


def test_cli_rc_json_and_outputs(tmp_path):
    site = _site(tmp_path, _page('<img src="a.png" loading="lazy">'),
                 files={"a.png": 1024})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    proc = _run("--site", str(site), "--md-out", str(md),
                "--json-out", str(js), "--json")
    assert proc.returncode == 1, proc.stderr
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA
    assert md.read_text(encoding="utf-8").startswith("# Asset byte-budget")
    assert json.loads(js.read_text(encoding="utf-8"))["finding_count"] == 1


def test_cli_clean_site_is_rc0(tmp_path):
    proc = _run("--site", str(_site(tmp_path, CLEAN, files=CLEAN_FILES)))
    assert proc.returncode == 0, proc.stdout


def test_cli_single_page_mode(tmp_path):
    site = _site(tmp_path, CLEAN, files=CLEAN_FILES)
    (site / "other.html").write_text(_page('<img src="a.png">'),
                                     encoding="utf-8")
    proc = _run("--site", str(site), "--page", "other.html", "--json")
    payload = json.loads(proc.stdout)
    assert payload["pages_audited"] == 1
    assert payload["pages"][0]["page"] == "other.html"


def test_cli_missing_site_is_rc2(tmp_path):
    proc = _run("--site", str(tmp_path / "nope"))
    assert proc.returncode == 2
    assert "IO error" in proc.stderr


def test_cli_budget_flags_thread_through(tmp_path):
    site = _site(tmp_path, _page('<img src="a.png" width="1" height="1" '
                                 'loading="lazy">'),
                 files={"a.png": 300 * KB})
    assert _run("--site", str(site), "--max-image-kb", "512").returncode == 0
    assert _run("--site", str(site), "--max-image-kb", "256").returncode == 1


def test_render_md_table_and_findings(tmp_path):
    payload = _audit(_site(tmp_path, _page('<img src="a.png">'),
                           files={"a.png": 1024}))
    md = mod.render_md(payload)
    assert "| page | imgs | videos | unique assets | media KB | findings |" in md
    assert "`img_missing_dimensions`" in md


# -- live tie: derived invariants only ---------------------------------
def test_live_site_derived_invariants():
    payload = mod.audit_site(SITE, None)
    assert payload["pages_audited"] == len(payload["pages"])
    assert payload["images_audited"] == sum(r["images"] for r in payload["pages"])
    assert payload["videos_audited"] == sum(r["videos"] for r in payload["pages"])
    assert payload["finding_count"] == len(payload["findings"])
    assert payload["clean"] == (payload["finding_count"] == 0)
    assert payload["finding_count"] == sum(len(r["findings"])
                                           for r in payload["pages"])
    for row in payload["pages"]:
        assert row["media_kb"] == round(row["media_bytes"] / 1024, 1)
        assert row["media_bytes"] == 0 or row["unique_media_assets"] > 0
    # every finding names a page that was audited and a known rule
    pages = {r["page"] for r in payload["pages"]}
    rules = {"img_missing_dimensions", "img_missing_lazy", "img_oversized_bytes",
             "video_missing_dimensions", "video_preload_tax",
             "video_missing_poster", "video_asset_missing",
             "video_oversized_bytes", "explainer_oversized_bytes",
             "poster_oversized_bytes", "page_media_over_budget"}
    for f in payload["findings"]:
        assert f["page"] in pages
        assert f["rule"] in rules


def test_live_site_has_no_oversized_explainer_clip():
    """V6 as a site invariant, not a count pin: no clip under media/videos/
    may exceed the 30s-explainer byte target. Wave 532 re-encoded
    mcp-firewall-scan-h3-hook-12s.mp4 (4693.7 KB -> 908.8 KB) after this law
    flagged it on two walkthrough pages."""
    payload = mod.audit_site(SITE, None)
    offenders = [f for f in payload["findings"]
                 if f["rule"] == "explainer_oversized_bytes"]
    assert offenders == [], offenders
