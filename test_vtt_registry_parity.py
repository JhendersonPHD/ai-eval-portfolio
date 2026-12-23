#!/usr/bin/env python3
"""test_vtt_registry_parity.py — Wave 334 pins for scripts/check_vtt_registry_parity.py.

Pins the VTT-registry <-> video-manifest parity laws (V1-V7) on the LIVE
site plus tmp_path negative controls (house pattern: importlib-loaded
checker module, ROOT-anchored, cwd-independent, offline, stdlib-only).

Laws pinned:
  P1 live site is CLEAN (0 findings) with the measured shape: manifest
     entries == registry tracks (both DERIVED from the manifest, never a
     literal — every wave that renders a video would otherwise have to
     re-pin it), >=20 chaptered cards, >=1 out-of-scope montage (the index
     reel), >=3 indexed VTT tracks.
  P2 registry<->manifest set parity: every __VIDEO_CHAPTERS__ key basename
     is a manifest mp4 and vice versa; all keys live under media/videos/.
  P3 negative control: a broken mini site fires V1-V6 exactly once each
     (V3 twice: poster + mp4 asset) and nothing else.
  P4 VTT law: indexed tracks missing / header-less / cue-less fire
     vtt_track_unparseable; a parseable track (manifest + site drift guard)
     stays clean.
  P5 determinism: audit + render_md are byte-stable across runs.
  P6 md render carries schema, all 7 law ids, and the findings headline.
  P7 CLI: main() writes both reports (rc 0 clean / rc 2 findings).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT / "scripts" / "check_vtt_registry_parity.py"


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_vtt_registry_parity_under_test", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


def _broken_site(tmp_path: Path) -> Path:
    """Mini root: card A wrong poster, card B unindexed+missing mp4,
    orphan registry beat, unembedded manifest entry b."""
    root = tmp_path
    site = root / "site"
    vids = site / "media" / "videos"
    vids.mkdir(parents=True)
    for name in ("a.mp4", "a.webp", "b.mp4", "b.webp"):
        (vids / name).write_bytes(b"x")
    (site / "index.html").write_text(
        '<html><body>'
        '<video poster="media/videos/wrong.webp">'
        '<source src="media/videos/a.mp4" type="video/mp4"></video>'
        '<video poster="media/videos/b.webp">'
        '<source src="media/videos/c.mp4" type="video/mp4"></video>'
        '</body></html>', encoding="utf-8")
    (site / "media" / "videos" / "manifest.json").write_text(json.dumps([
        {"slug": "a-30s", "mp4": "a.mp4", "poster": "a.webp",
         "deep_dive": "a.html"},
        {"slug": "b-30s", "mp4": "b.mp4", "poster": "b.webp",
         "deep_dive": "b.html"},
    ]), encoding="utf-8")
    (site / "video-chapters.js").write_text(
        'window.__VIDEO_CHAPTERS__={"beat":7.5,"videos":{'
        '"media/videos/a.mp4":[{"t":0.0,"end":7.5,"label":"X"}],'
        '"media/videos/zzz.mp4":[{"t":0.0,"end":7.5,"label":"Y"}]}};\n',
        encoding="utf-8")
    return root


def test_p1_live_site_clean() -> None:
    report = MOD.audit(ROOT)
    assert report["findings"] == [], report["findings"]
    c = report["counts"]
    manifest = MOD.load_manifest(ROOT / "site")
    assert c["manifest_entries"] == len(manifest), (c["manifest_entries"], len(manifest))
    assert c["registry_tracks"] == len(manifest), (c["registry_tracks"], len(manifest))
    assert c["chaptered_cards"] >= 20
    assert c["out_of_scope_cards"] >= 1  # the index highlight reel
    assert c["vtt_tracks"] >= 3
    assert c["pages_scanned"] >= 50 and c["pages_with_chapters_js"] >= 7


def test_p2_registry_manifest_set_parity() -> None:
    report = MOD.audit(ROOT)
    manifest = MOD.load_manifest(ROOT / "site")
    reg_bases = {k.rsplit("/", 1)[-1] for k in report["registry_keys"]}
    man_bases = {e["mp4"] for e in manifest}
    assert reg_bases == man_bases
    assert all(k.startswith("media/videos/") for k in report["registry_keys"])


def test_p3_negative_control_v1_v6(tmp_path: Path) -> None:
    root = _broken_site(tmp_path)
    report = MOD.audit(root)
    kinds = sorted(f["kind"] for f in report["findings"])
    assert kinds == sorted([
        "card_registry_missing",   # V1: c.mp4 not in registry
        "card_manifest_missing",   # V2: c.mp4 not in manifest
        "card_poster_asset_missing",  # V3: wrong.webp absent
        "card_mp4_asset_missing",      # V3: c.mp4 absent
        "card_poster_mismatch",    # V4: a.mp4 poster != a.webp
        "registry_orphan",         # V5: zzz.mp4 stale beat
        "manifest_unembedded",     # V6: b.mp4 never embedded
    ])
    lc = report["law_counts"]
    assert [lc["V1"], lc["V2"], lc["V3"], lc["V4"], lc["V5"], lc["V6"]] == [1, 1, 2, 1, 1, 1]
    assert lc["V7"] == 0


def test_p4_vtt_track_law(tmp_path: Path) -> None:
    root = tmp_path
    ft = root / "fixtures" / "transcripts"
    ft.mkdir(parents=True)
    (ft / "good.vtt").write_text(
        "WEBVTT\n\n00:00:00.000 --> 00:00:07.500\nIntro\n", encoding="utf-8")
    (ft / "bad.vtt").write_text(
        "\n00:00:00.000 --> 00:00:07.500\nNo header\n", encoding="utf-8")
    (ft / "manifest.json").write_text(json.dumps({"entries": [
        {"slug": "good", "source": "good.vtt"},
        {"slug": "bad", "source": "bad.vtt"},
        {"slug": "missing", "source": "missing.vtt"},
    ]}), encoding="utf-8")
    site = root / "site"
    site.mkdir()
    (site / "drift.vtt").write_text(
        "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nDrift guard\n",
        encoding="utf-8")
    report = MOD.audit(root)
    assert report["counts"]["vtt_tracks"] == 4
    fires = [f for f in report["findings"]
             if f["kind"] == "vtt_track_unparseable"]
    assert sorted(f["detail"].split(" ")[0] for f in fires) == [
        "fixtures/transcripts/bad.vtt",
        "fixtures/transcripts/missing.vtt",
    ]


def test_p5_determinism() -> None:
    r1 = json.dumps(MOD.audit(ROOT), indent=2, ensure_ascii=False,
                    sort_keys=True)
    r2 = json.dumps(MOD.audit(ROOT), indent=2, ensure_ascii=False,
                    sort_keys=True)
    assert r1 == r2
    assert MOD.render_md(MOD.audit(ROOT)) == MOD.render_md(MOD.audit(ROOT))


def test_p6_md_render_shape() -> None:
    md = MOD.render_md(MOD.audit(ROOT))
    assert MOD.SCHEMA in md
    for law_id in ("V1", "V2", "V3", "V4", "V5", "V6", "V7"):
        assert f"| {law_id} " in md
    assert "findings: **0**" in md and "CLEAN" in md


def test_p7_cli_writes_reports(tmp_path: Path) -> None:
    md = tmp_path / "r.md"
    js = tmp_path / "r.json"
    rc = MOD.main(["--root", str(ROOT), "--md", str(md), "--json", str(js),
                   "--quiet"])
    assert rc == 0 and md.is_file() and js.is_file()
    data = json.loads(js.read_text(encoding="utf-8"))
    assert data["schema"] == MOD.SCHEMA and data["findings"] == []
    broken = _broken_site(tmp_path / "broken")
    rc2 = MOD.main(["--root", str(broken), "--md", str(tmp_path / "b.md"),
                    "--json", str(tmp_path / "b.json"), "--quiet"])
    assert rc2 == 2
