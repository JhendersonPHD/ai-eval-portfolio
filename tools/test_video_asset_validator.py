#!/usr/bin/env python3
"""test_video_asset_validator.py — unit pins for tools/video_asset_validator.py (wave 350).

Covers: <video> source extraction (poster attr, own src attr, <source> children,
multiple sources, self-closing), the four audit outcomes (ok / broken / unmanifested /
manifest-exempt), manifest staleness, path-exact manifest matching (no basename
cross-match), case-study ../ relative resolution, empty-manifest tolerance,
malformed-manifest Fail, HTML render, and the CLI --out path.

Stdlib + pytest only. Imports the module by unique importlib spec (no sys.path binding).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "video_asset_validator", _HERE / "video_asset_validator.py"
)
vav = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(vav)


# --------------------------------------------------------------------------- helpers

def _manifest(*entries) -> str:
    return json.dumps(list(entries))


def _entry(slug, mp4, poster) -> dict:
    return {"slug": slug, "mp4": mp4, "poster": poster, "duration_s": 30.0}


def _build_site(
    root,
    *,
    index_html="",
    case_studies=None,
    asset_files=(),
    manifest=None,
    write_manifest=True,
):
    """Create a fake site tree. asset_files = relpaths (content irrelevant; the
    validator only checks existence). manifest = str (raw) | list (json) | None."""
    site = Path(root)
    (site / "case-studies").mkdir(parents=True, exist_ok=True)
    (site / "index.html").write_text(index_html, encoding="utf-8")
    for name, html in (case_studies or {}).items():
        (site / "case-studies" / name).write_text(html, encoding="utf-8")
    for rel in asset_files:
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"")
    if write_manifest:
        mp = site / "media" / "videos" / "manifest.json"
        mp.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(manifest, str):
            mp.write_text(manifest, encoding="utf-8")
        elif manifest is None:
            mp.write_text("[]", encoding="utf-8")
        else:
            mp.write_text(json.dumps(manifest), encoding="utf-8")
    return site


# --------------------------------------------------------------------------- extraction

def test_extract_videos_poster_and_source_child():
    html = (
        '<video poster="media/videos/a.webp" preload="none" controls>'
        '<source src="media/videos/a.mp4" type="video/mp4">'
        "</video>"
    )
    vids = vav.extract_videos(html)
    assert len(vids) == 1
    assert vids[0]["poster"] == "media/videos/a.webp"
    assert vids[0]["sources"] == ["media/videos/a.mp4"]
    assert vids[0]["src"] == ""


def test_extract_videos_own_src_attr():
    html = '<video src="media/videos/direct.mp4" poster="media/videos/direct.webp"></video>'
    vids = vav.extract_videos(html)
    assert len(vids) == 1
    assert vids[0]["src"] == "media/videos/direct.mp4"
    assert vids[0]["poster"] == "media/videos/direct.webp"


def test_extract_videos_self_closing():
    html = '<video src="media/videos/sc.mp4" poster="media/videos/sc.webp"/>'
    vids = vav.extract_videos(html)
    assert len(vids) == 1
    assert vids[0]["src"] == "media/videos/sc.mp4"


def test_extract_videos_multiple_sources():
    html = (
        '<video poster="p.webp">'
        '<source src="a.mp4"><source src="b.webm">'
        "</video>"
    )
    vids = vav.extract_videos(html)
    assert vids[0]["sources"] == ["a.mp4", "b.webm"]


def test_extract_videos_tolerates_unclosed_and_no_video():
    # An unclosed <video> at EOF must still be flushed.
    vids = vav.extract_videos('<video poster="p.webp"><source src="a.mp4">')
    assert len(vids) == 1
    # A page with no <video> yields [].
    assert vav.extract_videos("<p>just text</p><img src='x.png'>") == []


# --------------------------------------------------------------------------- audit outcomes

def test_valid_site_rc0(tmp_path):
    site = _build_site(
        tmp_path / "site",
        index_html=(
            '<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>'
        ),
        asset_files=["media/videos/a.mp4", "media/videos/a.webp"],
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    res = vav.audit(site)
    assert res["rc"] == 0
    assert res["counts"]["assets"] == 2
    assert res["counts"]["on_disk"] == 2
    assert res["counts"]["in_manifest"] == 2
    assert res["counts"]["broken"] == 0
    assert res["counts"]["unmanifested"] == 0
    assert res["findings"] == []


def test_broken_poster_rc2(tmp_path):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/missing.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4"],  # poster deliberately absent
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    res = vav.audit(site)
    assert res["rc"] == 2
    assert res["counts"]["broken"] == 1
    assert any(f.startswith("broken:") for f in res["findings"])


def test_broken_source_rc2(tmp_path):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/a.webp"><source src="media/videos/gone.mp4"></video>',
        asset_files=["media/videos/a.webp"],  # source deliberately absent
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    res = vav.audit(site)
    assert res["rc"] == 2
    assert res["counts"]["broken"] == 1


def test_unmanifested_media_videos_asset_rc2(tmp_path):
    # A media/videos/ asset referenced on the page but absent from the manifest.
    site = _build_site(
        tmp_path / "site",
        index_html=(
            '<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>'
            '<video poster="media/videos/b.webp"><source src="media/videos/b.mp4"></video>'
        ),
        asset_files=[
            "media/videos/a.mp4", "media/videos/a.webp",
            "media/videos/b.mp4", "media/videos/b.webp",
        ],
        manifest=[_entry("a", "a.mp4", "a.webp")],  # b NOT manifested
    )
    res = vav.audit(site)
    assert res["rc"] == 2
    assert res["counts"]["unmanifested"] == 2  # b.mp4 + b.webp
    assert any("unmanifested" in f for f in res["findings"])


def test_manifest_exempt_top_level_asset_rc0(tmp_path):
    # The demo-reel pattern: a media/ (NOT media/videos/) asset, absent from the
    # manifest, must be disk-checked but manifest-EXEMPT (no finding).
    site = _build_site(
        tmp_path / "site",
        index_html=(
            '<video poster="media/reel-poster.webp">'
            '<source src="media/dewey-highlight-reel.mp4"></video>'
        ),
        asset_files=["media/reel-poster.webp", "media/dewey-highlight-reel.mp4"],
        manifest=[],
    )
    res = vav.audit(site)
    assert res["rc"] == 0
    assert res["counts"]["assets"] == 2
    assert res["counts"]["on_disk"] == 2
    assert res["counts"]["manifest_exempt"] == 2
    assert res["counts"]["in_manifest"] == 0
    assert res["counts"]["unmanifested"] == 0
    assert res["findings"] == []


def test_stale_manifest_entry_rc2(tmp_path):
    # Manifest lists a.mp4 + a.webp but a.webp is missing on disk.
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4", "media/videos/a.webp"],
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    # Remove a.webp AFTER building so the manifest still references it.
    (site / "media" / "videos" / "a.webp").unlink()
    res = vav.audit(site)
    assert res["rc"] == 2
    assert res["counts"]["stale_manifest"] == 1
    assert any(f.startswith("stale:") for f in res["findings"])


def test_no_videos_rc0(tmp_path):
    site = _build_site(tmp_path / "site", index_html="<p>no video here</p>", manifest=[])
    res = vav.audit(site)
    assert res["rc"] == 0
    assert res["counts"]["assets"] == 0
    assert res["findings"] == []


def test_case_studies_empty_is_scanned_clean(tmp_path):
    # Case-study pages with zero <video> elements must not error.
    site = _build_site(
        tmp_path / "site",
        index_html="<p>index</p>",
        case_studies={"cs1.html": "<p>cs one</p>", "cs2.html": "<p>cs two</p>"},
        manifest=[],
    )
    res = vav.audit(site)
    assert res["rc"] == 0
    assert res["counts"]["pages_scanned"] == 3  # index + 2 case studies
    assert res["counts"]["assets"] == 0


def test_case_study_relative_path_resolution(tmp_path):
    # A case-study page referencing ../media/videos/x.mp4 must resolve to site/media/videos/x.mp4.
    site = _build_site(
        tmp_path / "site",
        index_html="<p>index</p>",
        case_studies={"cs.html": '<video poster="../media/videos/x.webp"><source src="../media/videos/x.mp4"></video>'},
        asset_files=["media/videos/x.mp4", "media/videos/x.webp"],
        manifest=[_entry("x", "x.mp4", "x.webp")],
    )
    res = vav.audit(site)
    assert res["rc"] == 0
    assert res["counts"]["assets"] == 2
    assert res["counts"]["on_disk"] == 2
    assert res["counts"]["in_manifest"] == 2


# --------------------------------------------------------------------------- manifest edge cases

def test_missing_manifest_is_not_an_error(tmp_path):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4", "media/videos/a.webp"],
        write_manifest=False,
    )
    res = vav.audit(site)
    assert res["counts"]["manifest_entries"] == 0
    # Assets on disk but unmanifested (media/videos/ scope) -> rc 2, not a crash.
    assert res["rc"] == 2
    assert res["counts"]["unmanifested"] == 2


def test_empty_manifest_string_is_ok(tmp_path):
    site = _build_site(tmp_path / "site", index_html="<p>x</p>", manifest="")
    res = vav.audit(site)
    assert res["counts"]["manifest_entries"] == 0
    assert res["rc"] == 0


def test_manifest_non_array_fails(tmp_path):
    site = _build_site(tmp_path / "site", index_html="<p>x</p>", manifest='{"slug": "a"}')
    with pytest.raises(vav.Fail) as ei:
        vav.audit(site)
    assert ei.value.kind == "manifest_shape"


def test_path_exact_no_basename_crossmatch(tmp_path):
    # manifest covers media/videos/poster.webp; page references media/poster.webp
    # (same basename, different dir). Path-exact matching must NOT cross-match.
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/poster.webp"><source src="media/poster.mp4"></video>',
        asset_files=[
            "media/poster.webp", "media/poster.mp4",        # referenced (top-level media/)
            "media/videos/poster.webp", "media/videos/poster.mp4",  # manifest-covered (exist, not stale)
        ],
        manifest=[_entry("v", "poster.mp4", "poster.webp")],  # manifest files live in media/videos/
    )
    res = vav.audit(site)
    # Both referenced assets are top-level media/ (exempt), so in_manifest stays 0.
    assert res["counts"]["in_manifest"] == 0
    assert res["counts"]["manifest_exempt"] == 2
    assert res["rc"] == 0


# --------------------------------------------------------------------------- render + cli

def test_render_html_contains_verdict_and_table(tmp_path):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4", "media/videos/a.webp"],
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    res = vav.audit(site)
    html = vav.render(res)
    assert html.startswith("<!DOCTYPE html>")
    assert "Video asset" in html
    assert "CLEAN" in html  # rc 0 verdict
    assert "media/videos/a.mp4" in html
    assert html.count("<table>") == 2  # asset table + manifest table


def test_render_html_no_videos_message(tmp_path):
    site = _build_site(tmp_path / "site", index_html="<p>x</p>", manifest=[])
    html = vav.render(vav.audit(site))
    assert "No &lt;video&gt; assets found" in html


def test_render_html_shows_findings(tmp_path):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/missing.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4"],
        manifest=[],
    )
    html = vav.render(vav.audit(site))
    assert "FINDING" in html
    assert "broken" in html


def test_main_out_writes_file_and_rc(tmp_path, capsys):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4", "media/videos/a.webp"],
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    out = tmp_path / "report.html"
    rc = vav.main(["--site", str(site), "--out", str(out), "--quiet"])
    assert rc == 0
    assert out.is_file()
    assert "<!DOCTYPE html>" in out.read_text(encoding="utf-8")


def test_main_json_format(tmp_path, capsys):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/a.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4", "media/videos/a.webp"],
        manifest=[_entry("a", "a.mp4", "a.webp")],
    )
    rc = vav.main(["--site", str(site), "--format", "json"])
    assert rc == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["schema"] == vav.SCHEMA
    assert payload["counts"]["assets"] == 2


def test_main_broken_rc2(tmp_path, capsys):
    site = _build_site(
        tmp_path / "site",
        index_html='<video poster="media/videos/missing.webp"><source src="media/videos/a.mp4"></video>',
        asset_files=["media/videos/a.mp4"],
        manifest=[],
    )
    rc = vav.main(["--site", str(site), "--quiet"])
    assert rc == 2