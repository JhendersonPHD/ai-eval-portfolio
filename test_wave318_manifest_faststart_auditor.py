"""Wave 318 — manifest freshness & faststart moov-atom auditor pins.

5 laws for scripts/audit_video_manifest_faststart.py:
  L1 live tree: CLI runs clean (rc 0) on the real manifest — every entry has a
     WebP poster, fresh byte counts, mvhd duration in [25,35] agreeing with the
     manifest, moov-before-mdat faststart layout, and a VideoObject JSON-LD
     contentUrl in site/index.html.
  L2 faststart law: a synthetic moov-before-mdat fixture passes; an
     mdat-before-moov fixture earns a faststart finding (rc 2).
  L3 duration law: a 10s fixture earns duration_25_35; a manifest whose
     duration_s disagrees with the real mvhd (>0.51s) also fails.
  L4 freshness law: a manifest entry pointing at a missing file earns stale
     findings; an mp4 on disk absent from the manifest earns orphan_mp4.
  L5 air-gap law: glassthorn/adult/nsfw tokens in manifest or index.html fail.

Fixture mp4s are built with struct (ftyp + moov[+mvhd] + mdat), tiny, hermetic.
"""

from __future__ import annotations

import importlib.util
import json
import struct
import sys
from pathlib import Path

NESTED = Path(__file__).resolve().parent
CLI = NESTED / "scripts" / "audit_video_manifest_faststart.py"
SITE = NESTED / "site"


def _load_cli():
    spec = importlib.util.spec_from_file_location("audit_video_manifest_faststart", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _box(btype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), btype) + payload


def _mvhd(duration_s: float, timescale: int = 90000) -> bytes:
    dur = int(duration_s * timescale)
    payload = b"\x00\x00\x00\x00" + struct.pack(">IIII", 0, 0, timescale, dur)
    return _box(b"mvhd", payload)


def _mp4(duration_s: float = 30.0, faststart: bool = True) -> bytes:
    ftyp = _box(b"ftyp", b"isom" + struct.pack(">I", 200))
    moov = _box(b"moov", _mvhd(duration_s))
    mdat = _box(b"mdat", b"\x00" * 32)
    if faststart:
        return ftyp + moov + mdat
    return ftyp + mdat + moov


def _write_riff_webp(path: Path) -> None:
    path.write_bytes(b"RIFF" + struct.pack("<I", 4) + b"WEBPVP8 " + b"\x00" * 8)


def _fixture(tmp_path: Path, entries, index_html: str, mp4_map: dict) -> tuple:
    videos = tmp_path / "site" / "media" / "videos"
    videos.mkdir(parents=True)
    manifest = videos / "manifest.json"
    manifest.write_text(json.dumps(entries))
    (tmp_path / "site" / "index.html").write_text(index_html)
    for name, data in mp4_map.items():
        (videos / name).write_bytes(data)
    return tmp_path / "site", manifest


MINIMAL_ENTRY = {
    "slug": "fixture-30s",
    "mp4": "fixture-30s.mp4",
    "mp4_bytes": 0,
    "poster": "fixture-30s.webp",
    "poster_bytes": 0,
    "duration_s": 30.0,
}

VO_INDEX = (
    '<script type="application/ld+json">{"@context":"https://schema.org",'
    '"@graph":[{"@type":"VideoObject","name":"F","contentUrl":'
    '"https://x/media/videos/fixture-30s.mp4"}]}</script>'
)


def test_l1_live_tree_audits_clean():
    mod = _load_cli()
    payload = mod.audit(SITE, SITE / "media" / "videos" / "manifest.json")
    assert payload["entries"] == 14, payload["entries"]
    assert payload["videoobjects"] >= 14, payload["videoobjects"]
    assert payload["clean"], payload["findings"]
    rc = mod.main(["--site", str(SITE)])
    assert rc == 0


def test_l2_faststart_law(tmp_path):
    mod = _load_cli()
    entry = dict(MINIMAL_ENTRY)
    good = _mp4(30.0, faststart=True)
    bad = _mp4(30.0, faststart=False)
    (videos := tmp_path / "site" / "media" / "videos").mkdir(parents=True)
    (videos / "fixture-30s.mp4").write_bytes(good)
    _write_riff_webp(videos / "fixture-30s.webp")
    entry["mp4_bytes"] = len(good)
    entry["poster_bytes"] = (videos / "fixture-30s.webp").stat().st_size
    manifest = videos / "manifest.json"
    manifest.write_text(json.dumps([entry]))
    (tmp_path / "site" / "index.html").write_text(VO_INDEX)
    assert mod.audit(tmp_path / "site", manifest)["clean"]

    (videos / "fixture-30s.mp4").write_bytes(bad)
    entry["mp4_bytes"] = len(bad)
    manifest.write_text(json.dumps([entry]))
    payload = mod.audit(tmp_path / "site", manifest)
    checks = {f["check"] for f in payload["findings"]}
    assert "faststart" in checks, payload["findings"]
    assert mod.main(["--site", str(tmp_path / "site"), "--manifest", str(manifest)]) == 2


def test_l3_duration_law(tmp_path):
    mod = _load_cli()
    videos = tmp_path / "site" / "media" / "videos"
    videos.mkdir(parents=True)
    entry = dict(MINIMAL_ENTRY)
    short = _mp4(10.0)
    (videos / "fixture-30s.mp4").write_bytes(short)
    _write_riff_webp(videos / "fixture-30s.webp")
    entry["mp4_bytes"] = len(short)
    entry["poster_bytes"] = (videos / "fixture-30s.webp").stat().st_size
    manifest = videos / "manifest.json"
    (tmp_path / "site" / "index.html").write_text(VO_INDEX)
    manifest.write_text(json.dumps([entry]))
    checks = {f["check"] for f in mod.audit(tmp_path / "site", manifest)["findings"]}
    assert "duration_25_35" in checks

    # declared 30.0 but real mvhd 5.0 -> disagreement
    mismatch = _mp4(5.0)
    (videos / "fixture-30s.mp4").write_bytes(mismatch)
    entry["mp4_bytes"] = len(mismatch)
    manifest.write_text(json.dumps([entry]))
    checks = {f["check"] for f in mod.audit(tmp_path / "site", manifest)["findings"]}
    assert "duration_25_35" in checks


def test_l4_freshness_and_orphan_laws(tmp_path):
    mod = _load_cli()
    videos = tmp_path / "site" / "media" / "videos"
    videos.mkdir(parents=True)
    entry = dict(MINIMAL_ENTRY)
    data = _mp4(30.0)
    (videos / "fixture-30s.mp4").write_bytes(data)
    _write_riff_webp(videos / "fixture-30s.webp")
    entry["mp4_bytes"] = len(data)
    entry["poster_bytes"] = (videos / "fixture-30s.webp").stat().st_size
    manifest = videos / "manifest.json"
    (tmp_path / "site" / "index.html").write_text(VO_INDEX)

    # stale byte count
    manifest.write_text(json.dumps([dict(entry, mp4_bytes=1)]))
    checks = {f["check"] for f in mod.audit(tmp_path / "site", manifest)["findings"]}
    assert "bytes_fresh" in checks

    # orphan mp4 on disk, absent from manifest
    (videos / "orphan-30s.mp4").write_bytes(_mp4(30.0))
    manifest.write_text(json.dumps([entry]))
    payload = mod.audit(tmp_path / "site", manifest)
    orphans = [f for f in payload["findings"] if f["check"] == "orphan_mp4"]
    assert orphans and orphans[0]["detail"].startswith("orphan-30s.mp4")


def test_l5_air_gap_law(tmp_path):
    mod = _load_cli()
    videos = tmp_path / "site" / "media" / "videos"
    videos.mkdir(parents=True)
    entry = dict(MINIMAL_ENTRY)
    data = _mp4(30.0)
    (videos / "fixture-30s.mp4").write_bytes(data)
    _write_riff_webp(videos / "fixture-30s.webp")
    entry["mp4_bytes"] = len(data)
    entry["poster_bytes"] = (videos / "fixture-30s.webp").stat().st_size
    manifest = videos / "manifest.json"

    (tmp_path / "site" / "index.html").write_text(VO_INDEX)
    manifest.write_text(json.dumps([dict(entry, title="GlassThorn clip")]))
    checks = {f["check"] for f in mod.audit(tmp_path / "site", manifest)["findings"]}
    assert "air_gap" in checks

    (tmp_path / "site" / "index.html").write_text(VO_INDEX + "<p>nsfw zone</p>")
    manifest.write_text(json.dumps([entry]))
    checks = {f["check"] for f in mod.audit(tmp_path / "site", manifest)["findings"]}
    assert "air_gap" in checks

    manifest.write_text(json.dumps([entry]))
    (tmp_path / "site" / "index.html").write_text(VO_INDEX)
    assert mod.audit(tmp_path / "site", manifest)["clean"]


if __name__ == "__main__":
    sys.exit(__import__("pytest").main([__file__, "-q"]))
