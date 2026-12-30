#!/usr/bin/env python3
"""test_wave341_video_deepdive_coverage_pins.py — W341 (Wave 161) pins for
scripts/check_video_deepdive_coverage.py.

Locks the Directive-B laws of PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22:
every project / case-study card must expose a video preview trigger and a
WORKING deep-dive target. Strict L2/L3 air-gap: rule pins run on tmp_path
fixtures only; the live tie runs the real site read-only and asserts
derived invariants (no frozen counts).

L1 exit-code law · L2 one fixture per rule · L3 shape, determinism, live tie.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_video_deepdive_coverage.py"
SITE = REPO / "site"

VIDEO_OK = ('<video poster="media/videos/x-30s.webp" preload="none" controls '
            'playsinline aria-label="30 second explainer">'
            '<source src="media/videos/x-30s.mp4" type="video/mp4"></video>')
DEEP_OK = '<a class="ex-cta" href="deep.html">Open Deep Dive &rarr;</a>'
MANIFEST_OK = [{"slug": "x-30s", "mp4": "x-30s.mp4", "poster": "x-30s.webp"}]


def _card(inner: str, cls: str = "card", si: str = "1",
          heading: str = "CS 01 Demo") -> str:
    return (f'<article class="{cls} reveal" data-si="{si}">'
            f'<h3>{heading}</h3>{inner}</article>')


def _page(cards: str, tail: str = "") -> str:
    return ("<!doctype html><html><head><title>t</title></head><body><main>"
            + cards + tail + "</main></body></html>")


def _site(tmp_path: Path, html: str, files: dict | None = None,
          page: str = "index.html", manifest: list | None = None) -> Path:
    site = tmp_path / "site"
    target = site / page
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    for rel, content in (files or {}).items():
        f = site / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
    if manifest is not None:
        m = site / "media" / "videos" / "manifest.json"
        m.parent.mkdir(parents=True, exist_ok=True)
        m.write_text(json.dumps(manifest), encoding="utf-8")
    return site


def _assets() -> dict:
    return {
        "media/videos/x-30s.mp4": "mp4-bytes",
        "media/videos/x-30s.webp": "webp-bytes",
        "deep.html": "<!doctype html><html><body>deep</body></html>",
    }


def _run(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--site", str(site), *extra],
        capture_output=True, text=True, timeout=30,
    )


def _report(site: Path, *extra: str) -> dict:
    r = _run(site, "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def _rules(rep: dict) -> set:
    return {f["rule"] for f in rep["findings"]}


def _clean_site(tmp_path: Path) -> Path:
    return _site(tmp_path, _page(_card(VIDEO_OK + DEEP_OK)),
                 _assets(), manifest=MANIFEST_OK)


# --- L1 exit-code law ---------------------------------------------------------

def test_rc_law(tmp_path):
    assert _run(_clean_site(tmp_path), "--json").returncode == 0
    dirty = _site(tmp_path / "d", _page(_card(DEEP_OK)), _assets())
    assert _run(dirty, "--json").returncode == 1
    empty = tmp_path / "e" / "site"
    empty.mkdir(parents=True)
    assert _run(empty, "--json").returncode == 2      # page absent -> IO error


# --- L2 one fixture per law ---------------------------------------------------

def test_clean_explainer_card_has_no_findings(tmp_path):
    rep = _report(_clean_site(tmp_path))
    assert rep["clean"] is True
    assert rep["cards_audited"] == 1
    assert rep["cards_with_video_trigger"] == 1
    assert rep["cards_with_deepdive_target"] == 1


def test_video_trigger_missing(tmp_path):
    site = _site(tmp_path, _page(_card(DEEP_OK)), _assets())
    rep = _report(site)
    assert _rules(rep) == {"video_trigger_missing"}
    assert rep["cards_with_deepdive_target"] == 1


def test_video_src_missing(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK + DEEP_OK)),
                 {"deep.html": "x"})
    rep = _report(site)
    assert "video_src_missing" in _rules(rep)
    assert "video_poster_missing" in _rules(rep)


def test_video_src_and_poster_missing_are_distinct(tmp_path):
    no_poster = ('<video preload="none" controls aria-label="v">'
                 '<source src="media/videos/x-30s.mp4"></video>')
    site = _site(tmp_path, _page(_card(no_poster + DEEP_OK)),
                 {"media/videos/x-30s.mp4": "b", "deep.html": "x"})
    rep = _report(site)
    assert _rules(rep) == set()                      # poster is optional


def test_video_preload_tax(tmp_path):
    tax = VIDEO_OK.replace('preload="none"', 'preload="auto"')
    site = _site(tmp_path, _page(_card(tax + DEEP_OK)), _assets(),
                 manifest=MANIFEST_OK)
    rep = _report(site)
    assert _rules(rep) == {"video_preload_tax"}


def test_video_trigger_unnamed(tmp_path):
    unnamed = ('<video poster="media/videos/x-30s.webp" preload="none" '
               'controls><source src="media/videos/x-30s.mp4"></video>')
    site = _site(tmp_path, _page(_card(unnamed + DEEP_OK)), _assets(),
                 manifest=MANIFEST_OK)
    rep = _report(site)
    assert _rules(rep) == {"video_trigger_unnamed"}


def test_chapter_track_missing_and_present(tmp_path):
    with_track = VIDEO_OK.replace(
        "</video>",
        '<track kind="chapters" src="media/videos/x-30s.vtt"></video>')
    absent = _site(tmp_path, _page(_card(with_track + DEEP_OK)), _assets(),
                   manifest=MANIFEST_OK)
    assert "chapter_track_missing" in _rules(_report(absent))
    present = _site(tmp_path / "p", _page(_card(with_track + DEEP_OK)),
                    dict(_assets(), **{"media/videos/x-30s.vtt": "WEBVTT"}),
                    manifest=MANIFEST_OK)
    rep = _report(present)
    assert rep["chapter_tracks"] == 1
    assert rep["clean"] is True


def test_deepdive_target_missing(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK)), _assets(),
                 manifest=MANIFEST_OK)
    rep = _report(site)
    assert _rules(rep) == {"deepdive_target_missing"}
    assert rep["cards_with_video_trigger"] == 1


def test_deepdive_target_broken_file(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK + '<a class="more" '
                                        'href="gone.html">Read</a>')),
                 _assets(), manifest=MANIFEST_OK)
    assert _rules(_report(site)) == {"deepdive_target_broken"}


def test_deepdive_target_broken_scheme(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK + '<a class="more" '
                                        'href="javascript:void(0)">Read</a>')),
                 _assets(), manifest=MANIFEST_OK)
    assert _rules(_report(site)) == {"deepdive_target_broken"}


def test_deepdive_fragment_and_drawer_targets(tmp_path):
    frag_ok = _site(tmp_path, _page(
        _card(VIDEO_OK + '<a class="more" href="#deep-inner">Read</a>')
        + '<div id="deep-inner"></div>'), _assets(), manifest=MANIFEST_OK)
    assert _report(frag_ok)["clean"] is True
    frag_bad = _site(tmp_path / "b", _page(
        _card(VIDEO_OK + '<a class="more" href="#nope">Read</a>')),
        _assets(), manifest=MANIFEST_OK)
    assert _rules(_report(frag_bad)) == {"deepdive_target_broken"}
    drawer_ok = _site(tmp_path / "c", _page(
        _card(VIDEO_OK + '<button aria-controls="deep-drawer">Open</button>')
        + '<aside id="deep-drawer"></aside>'), _assets(), manifest=MANIFEST_OK)
    assert _report(drawer_ok)["clean"] is True
    drawer_bad = _site(tmp_path / "d", _page(
        _card(VIDEO_OK + '<button aria-controls="deep-drawer">Open</button>')),
        _assets(), manifest=MANIFEST_OK)
    assert _rules(_report(drawer_bad)) == {"deepdive_target_broken"}


def test_deepdive_target_remote(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK + '<a class="ex-cta" '
                                        'href="https://example.com/x">Open</a>')),
                 _assets(), manifest=MANIFEST_OK)
    assert _rules(_report(site)) == {"deepdive_target_remote"}


def test_manifest_parity(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK + DEEP_OK)), _assets(),
                 manifest=[])
    rep = _report(site)
    assert _rules(rep) == {"manifest_parity"}
    assert len(rep["findings"]) == 2                   # mp4 + poster
    no_manifest = _site(tmp_path / "n", _page(_card(VIDEO_OK + DEEP_OK)),
                        _assets())
    rep2 = _report(no_manifest)
    assert rep2["manifest"] is None
    assert rep2["clean"] is True                       # parity not enforced


def test_root_relative_refs_resolve_against_site_root(tmp_path):
    root_video = ('<video poster="/media/videos/x-30s.webp" preload="none" '
                  'controls aria-label="v">'
                  '<source src="/media/videos/x-30s.mp4"></video>')
    root_deep = '<a class="ex-cta" href="/deep.html">Open Deep Dive</a>'
    site = _site(tmp_path, _page(_card(root_video + root_deep)), _assets(),
                 page="sub/page.html", manifest=MANIFEST_OK)
    rep = _report(site, "--page", "sub/page.html")
    assert rep["clean"] is True, rep["findings"]
    assert rep["source"] == "sub/page.html"


def test_attr_trigger_laws(tmp_path):
    ok = ('<button data-video="media/videos/x-30s.mp4" aria-label="Play '
          'explainer">Play</button>')
    site = _site(tmp_path, _page(_card(ok + DEEP_OK)), _assets())
    rep = _report(site)
    assert rep["clean"] is True, rep["findings"]
    assert rep["cards_with_video_trigger"] == 1
    absent = _site(tmp_path / "a", _page(
        _card('<button data-video="media/videos/none.mp4" aria-label="Play">'
              'Play</button>' + DEEP_OK)), _assets())
    assert _rules(_report(absent)) == {"video_src_missing"}
    unnamed = _site(tmp_path / "u", _page(
        _card('<button data-preview="media/videos/x-30s.mp4"></button>'
              + DEEP_OK)), _assets())
    assert _rules(_report(unnamed)) == {"video_trigger_unnamed"}


def test_non_project_cards_out_of_scope(tmp_path):
    html = _page(
        '<article class="sys-card reveal"><h3>System</h3></article>'
        '<article class="vp-delta-card accent-em"><h3>Delta</h3></article>'
        '<article class="rc-card"><h3>RC</h3></article>')
    rep = _report(_site(tmp_path, html))
    assert rep["cards_audited"] == 0
    assert rep["clean"] is True


def test_explainer_kind_and_labels(tmp_path):
    site = _site(tmp_path, _page(_card(VIDEO_OK + DEEP_OK, cls="explainer-card",
                                       heading="Hero Overview")), _assets(),
                 manifest=MANIFEST_OK)
    rep = _report(site)
    row = rep["cards"][0]
    assert row["kind"] == "explainer-card"
    assert row["card"] == "Hero Overview"
    assert row["video_refs"] == ["media/videos/x-30s.mp4"]
    assert row["posters"] == ["media/videos/x-30s.webp"]


# --- L3 shape, determinism, live tie ------------------------------------------

def test_shape_and_determinism(tmp_path):
    site = _site(tmp_path, _page(
        _card(VIDEO_OK + '<a class="more" href="gone.html">Read</a>', si="2")
        + _card(DEEP_OK, si="1")), _assets())
    r1 = _run(site, "--json")
    r2 = _run(site, "--json")
    assert r1.stdout == r2.stdout                      # byte-identical
    rep = json.loads(r1.stdout)
    assert rep["schema"] == "l3-portfolio/video-deepdive-coverage/v2"
    assert set(rep) == {
        "schema", "site", "source", "cards_audited", "cards_with_video_trigger",
        "cards_with_deepdive_target", "chapter_tracks", "manifest", "cards",
        "findings", "finding_count", "clean"}
    fs = rep["findings"]
    assert fs == sorted(fs, key=lambda f: (f["card"], f["rule"], f["detail"]))
    assert set(fs[0]) == {"card", "rule", "detail"}
    assert rep["finding_count"] == len(fs)
    assert rep["cards_audited"] == 2
    assert rep["cards_with_video_trigger"] == 1
    assert rep["cards_with_deepdive_target"] == 1


def test_md_render_and_out_files(tmp_path):
    site = _site(tmp_path, _page(_card(DEEP_OK)), _assets())
    md = tmp_path / "r.md"
    js = tmp_path / "r.json"
    r = _run(site, "--md-out", str(md), "--json-out", str(js))
    assert r.returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "| card | kind | video trigger | deep dive |" in text
    assert "`video_trigger_missing`" in text
    assert json.loads(js.read_text(encoding="utf-8"))["finding_count"] == 1


def test_live_repo_tie_derived_invariants(tmp_path):
    """The real site: every project card's deep-dive target resolves, every
    explainer card carries a video trigger, the manifest entry count equals
    the triggered-card count, and the only open gap is missing 30s
    explainers on the plain case-study cards (rc 1)."""
    r = _run(SITE, "--json")
    assert r.returncode in (0, 1), r.stderr
    live = json.loads(r.stdout)
    manifest = json.loads(
        (SITE / "media" / "videos" / "manifest.json").read_text(encoding="utf-8"))
    entries = manifest if isinstance(manifest, list) else manifest["videos"]
    assert live["manifest"] == "media/videos/manifest.json"
    assert live["cards_audited"] > 0
    assert live["cards_with_deepdive_target"] == live["cards_audited"]
    assert 1 <= live["cards_with_video_trigger"] <= len(entries)
    assert live["finding_count"] == (live["cards_audited"]
                                     - live["cards_with_video_trigger"])
    assert {f["rule"] for f in live["findings"]} <= {"video_trigger_missing"}
    for row in live["cards"]:
        assert row["deepdive_target"] is True
        if row["kind"] == "explainer-card":
            assert row["video_trigger"] is True
