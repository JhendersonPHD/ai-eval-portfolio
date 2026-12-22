#!/usr/bin/env python3
"""test_check_flagship_explainer_coverage.py — targeted pins for
scripts/check_flagship_explainer_coverage.py.

W165: one fixture per law on tmp_path only (no full-repo pytest), plus a
live read-only tie asserting DERIVED invariants over the real site (never a
frozen count).

Run: /usr/bin/python3 -m pytest test_check_flagship_explainer_coverage.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_flagship_explainer_coverage.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_flagship_explainer_coverage as mod  # noqa: E402

# One flagship target per fixture keeps the audit surface minimal.
T = "safety-eval-pipeline.html"
EXPLAINER_MP4 = "media/videos/safety-30s.mp4"
EXPLAINER_WEBP = "media/videos/safety-30s.webp"
BEATS = [
    {"t": 0.0, "end": 7.5, "label": "01 · A"},
    {"t": 7.5, "end": 15.0, "label": "02 · B"},
    {"t": 15.0, "end": 30.0, "label": "03 · C"},
]


def _site(tmp_path: Path, *, index: str = None, deep: str = None,
          registry: dict = None, manifest: list = None,
          assets: bool = True) -> Path:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "media" / "videos").mkdir(parents=True)
    if assets:
        (site / "media" / "videos" / "safety-30s.mp4").write_bytes(b"x")
        (site / "media" / "videos" / "safety-30s.webp").write_bytes(b"y")
    card = ('<article class="card reveal"><h3>CS 04</h3>'
            f'<a class="more" href="{T}">Read &rarr;</a></article>')
    index_html = index if index is not None else (
        "<!doctype html><html><body><main>" + card + "</main></body></html>")
    (site / "index.html").write_text(index_html, encoding="utf-8")
    deep_html = deep if deep is not None else (
        '<!doctype html><html><body><main>'
        '<section class="video-explainer"><video '
        f'poster="{EXPLAINER_WEBP}" preload="none" controls>'
        f'<source src="{EXPLAINER_MP4}" type="video/mp4"></video>'
        '<div class="ve-meta"><a class="ve-cta" href="#deep-dive">'
        'Open Deep Dive &rarr;</a></div></section>'
        '<article id="deep-dive"><h2>Context</h2></article>'
        '</main></body></html>')
    (site / T).write_text(deep_html, encoding="utf-8")
    if registry is None:
        registry = {"beat": 7.5, "videos": {EXPLAINER_MP4: BEATS}}
    if registry is not False:
        (site / "video-chapters.js").write_text(
            "window.__VIDEO_CHAPTERS__=" + json.dumps(registry) + ";",
            encoding="utf-8")
    if manifest is None:
        manifest = [{"slug": "safety-30s", "mp4": "safety-30s.mp4",
                     "poster": "safety-30s.webp", "duration_s": 30.0,
                     "deep_dive": T}]
    if manifest is not False:
        (site / "media" / "videos" / "manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8")
    return site


def _audit(site: Path) -> dict:
    payload = mod.audit(site, site / "index.html")
    return payload


def _rules(payload: dict, target: str = T) -> set:
    return {f["rule"] for f in payload["findings"] if f["target"] == target}


def _only_target(monkeypatch, target: str = T) -> None:
    monkeypatch.setattr(mod, "FLAGSHIP_TARGETS", (target,))


# -- L0 shape / determinism --------------------------------------------
def test_clean_fixture_has_no_findings(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    payload = _audit(_site(tmp_path))
    assert payload["finding_count"] == 0, payload["findings"]
    assert payload["clean"] is True


def test_payload_shape_and_determinism(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    a, b = _audit(site), _audit(site)
    assert a == b
    assert a["schema"] == "l3-portfolio/flagship-explainer-coverage/v1"
    assert a["targets_audited"] == 1
    assert a["targets_with_card"] == 1
    assert a["targets_with_deepdive_target"] == 1
    assert a["targets_with_explainer_section"] == 1
    assert a["registry_tracks"] == 1
    row = a["targets"][0]
    assert set(row) == {"target", "card", "deepdive_target",
                        "explainer_section", "video_refs", "chapter_cues"}
    assert row["chapter_cues"] == 3
    assert row["video_refs"] == [EXPLAINER_MP4]


# -- K1..K4 card -> deep dive ------------------------------------------
def test_flagship_card_missing(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, index="<!doctype html><html><body><main>"
                                  '<article class="card"><h3>x</h3>'
                                  '<a class="more" href="other.html">y</a>'
                                  "</article></main></body></html>")
    assert "flagship_card_missing" in _rules(_audit(site))


def test_deepdive_target_missing(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, index='<!doctype html><html><body><main>'
                                  '<article class="card"><h3>x</h3>'
                                  f'<a href="{T}">y</a></article>'
                                  "</main></body></html>")
    assert "deepdive_target_missing" in _rules(_audit(site))


def test_deepdive_target_broken(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    (site / T).unlink()
    assert "deepdive_target_broken" in _rules(_audit(site))


def test_deepdive_target_remote(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, index='<!doctype html><html><body><main>'
                                  '<article class="card"><h3>x</h3>'
                                  '<a class="more" href="https://x.example/'
                                  f'{T}">y</a></article>'
                                  "</main></body></html>")
    assert "deepdive_target_remote" in _rules(_audit(site))


def test_unsupported_scheme_href_cannot_claim_a_flagship(tmp_path, monkeypatch):
    """``mailto:``/``javascript:`` carry no page path, so they attribute to
    no flagship target — the honest report is flagship_card_missing, never
    a fabricated deepdive_target_broken against a page nobody linked."""
    _only_target(monkeypatch)
    site = _site(tmp_path, index='<!doctype html><html><body><main>'
                                  '<article class="card"><h3>x</h3>'
                                  '<a class="more" href="mailto:a@b.c">y</a>'
                                  "</article></main></body></html>")
    rules = _rules(_audit(site))
    assert "flagship_card_missing" in rules
    assert "deepdive_target_broken" not in rules


def test_deepdive_target_unsupported_scheme(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, index='<!doctype html><html><body><main>'
                                  '<article class="card"><h3>x</h3>'
                                  f'<a class="more" href="data:text/html,{T}">'
                                  "y</a></article></main></body></html>")
    assert "deepdive_target_broken" in _rules(_audit(site))


# -- E1..E6 deep dive -> explainer -------------------------------------
def test_explainer_section_missing(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, deep='<!doctype html><html><body><main>'
                                '<article id="deep-dive"><h2>x</h2>'
                                "</article></main></body></html>")
    assert "explainer_section_missing" in _rules(_audit(site))


def test_explainer_video_missing(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, deep='<!doctype html><html><body><main>'
                                '<section class="video-explainer">'
                                '<a class="ve-cta" href="#deep-dive">x</a>'
                                '</section><article id="deep-dive"></article>'
                                "</main></body></html>")
    assert "explainer_video_missing" in _rules(_audit(site))


def test_explainer_src_missing_on_disk(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, assets=False)
    rules = _rules(_audit(site))
    assert "explainer_src_missing" in rules


def test_explainer_preload_tax(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, deep='<!doctype html><html><body><main>'
                                '<section class="video-explainer">'
                                f'<video poster="{EXPLAINER_WEBP}" controls>'
                                f'<source src="{EXPLAINER_MP4}"></video>'
                                '<a class="ve-cta" href="#deep-dive">x</a>'
                                '</section><article id="deep-dive"></article>'
                                "</main></body></html>")
    assert "explainer_preload_tax" in _rules(_audit(site))


def test_explainer_cta_missing(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, deep='<!doctype html><html><body><main>'
                                '<section class="video-explainer">'
                                f'<video poster="{EXPLAINER_WEBP}" '
                                'preload="none" controls>'
                                f'<source src="{EXPLAINER_MP4}"></video>'
                                '</section><article id="deep-dive"></article>'
                                "</main></body></html>")
    assert "explainer_cta_missing" in _rules(_audit(site))


def test_explainer_cta_dangling_fragment(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, deep='<!doctype html><html><body><main>'
                                '<section class="video-explainer">'
                                f'<video poster="{EXPLAINER_WEBP}" '
                                'preload="none" controls>'
                                f'<source src="{EXPLAINER_MP4}"></video>'
                                '<a class="ve-cta" href="#gone">x</a>'
                                '</section><article id="deep-dive"></article>'
                                "</main></body></html>")
    assert "explainer_cta_missing" in _rules(_audit(site))


def test_manifest_parity(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, manifest=[])
    assert "manifest_parity" in _rules(_audit(site))


def test_manifest_absent_does_not_fire_parity(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, manifest=False)
    payload = _audit(site)
    assert payload["manifest"] is None
    assert "manifest_parity" not in _rules(payload)


# -- C1..C7 chapter cues ------------------------------------------------
def _cues(site: Path, beats) -> set:
    registry = {"beat": 7.5, "videos": {EXPLAINER_MP4: beats}}
    (site / "video-chapters.js").write_text(
        "window.__VIDEO_CHAPTERS__=" + json.dumps(registry) + ";",
        encoding="utf-8")
    return _rules(_audit(site))


def test_chapter_cues_missing(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    registry = {"beat": 7.5, "videos": {}}
    (site / "video-chapters.js").write_text(
        "window.__VIDEO_CHAPTERS__=" + json.dumps(registry) + ";",
        encoding="utf-8")
    assert "chapter_cues_missing" in _rules(_audit(site))


def test_chapter_registry_file_absent(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, registry=False)
    payload = _audit(site)
    assert payload["registry_tracks"] == 0
    assert "chapter_cues_missing" in _rules(payload)


def test_chapter_cue_count(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    assert "chapter_cue_count" in _cues(site, BEATS[:1])


def test_chapter_cue_start(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [dict(BEATS[0], t=1.0), BEATS[1], BEATS[2]]
    assert "chapter_cue_start" in _cues(site, beats)


def test_chapter_cue_gap(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [BEATS[0], dict(BEATS[1], t=9.0), BEATS[2]]
    assert "chapter_cue_gap" in _cues(site, beats)


def test_chapter_cue_overlap_is_also_a_gap_finding(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [BEATS[0], dict(BEATS[1], t=6.0), BEATS[2]]
    assert "chapter_cue_gap" in _cues(site, beats)


def test_chapter_cue_nonpositive(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [BEATS[0], dict(BEATS[1], end=7.5), BEATS[2]]
    assert "chapter_cue_nonpositive" in _cues(site, beats)


def test_chapter_cue_empty_label(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [BEATS[0], dict(BEATS[1], label="  "), BEATS[2]]
    assert "chapter_cue_label" in _cues(site, beats)


def test_chapter_cue_duplicate_label(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [BEATS[0], dict(BEATS[1], label=BEATS[0]["label"]), BEATS[2]]
    assert "chapter_cue_label" in _cues(site, beats)


def test_chapter_cue_end_mismatch(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path)
    beats = [BEATS[0], BEATS[1], dict(BEATS[2], end=29.0)]
    assert "chapter_cue_end_mismatch" in _cues(site, beats)


def test_chapter_cue_end_unknown_duration_is_not_a_finding(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, manifest=[{"slug": "safety-30s",
                                      "mp4": "safety-30s.mp4",
                                      "poster": "safety-30s.webp"}])
    beats = [BEATS[0], BEATS[1], dict(BEATS[2], end=29.0)]
    assert "chapter_cue_end_mismatch" not in _cues(site, beats)


# -- CLI contract -------------------------------------------------------
def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True)


def test_cli_rc_and_outputs(tmp_path, monkeypatch):
    site = _site(tmp_path)
    md = tmp_path / "r.md"
    js = tmp_path / "r.json"
    proc = _run("--site", str(site), "--md-out", str(md),
                "--json-out", str(js), "--json")
    # The real 12-target inventory is audited, so a 1-target fixture is not
    # clean; rc 1 is the findings law, rc 2 the IO law.
    assert proc.returncode == 1, proc.stderr
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA
    assert md.read_text(encoding="utf-8").startswith("# Flagship explainer")
    assert json.loads(js.read_text(encoding="utf-8"))["finding_count"] >= 1


def test_cli_missing_site_is_rc2(tmp_path):
    proc = _run("--site", str(tmp_path / "nope"))
    assert proc.returncode == 2
    assert "IO error" in proc.stderr


def test_render_md_lists_findings_and_table(tmp_path, monkeypatch):
    _only_target(monkeypatch)
    site = _site(tmp_path, deep="<html><body></body></html>")
    md = mod.render_md(_audit(site))
    assert "| target | card | deep dive | explainer | cues |" in md
    assert "`explainer_section_missing`" in md


# -- live tie: derived invariants only ---------------------------------
def test_live_site_derived_invariants():
    payload = mod.audit(SITE, SITE / "index.html")
    assert payload["targets_audited"] == len(mod.FLAGSHIP_TARGETS)
    # Every row's booleans must agree with the findings it produced.
    by_target: dict = {}
    for f in payload["findings"]:
        by_target.setdefault(f["target"], set()).add(f["rule"])
    for row in payload["targets"]:
        rules = by_target.get(row["target"], set())
        if row["card"]:
            assert "flagship_card_missing" not in rules
        else:
            assert "flagship_card_missing" in rules
        if row["explainer_section"]:
            assert not (rules & {"explainer_section_missing",
                                 "explainer_video_missing"})
        if row["chapter_cues"] is not None:
            assert "chapter_cues_missing" not in rules
            assert row["chapter_cues"] >= 1
    assert payload["finding_count"] == len(payload["findings"])
    assert payload["clean"] == (payload["finding_count"] == 0)
