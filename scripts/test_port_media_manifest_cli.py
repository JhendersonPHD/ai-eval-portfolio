#!/usr/bin/env python3
"""test_port_media_manifest_cli.py — W454 media-manifest gate (offline, tmp_path only)."""
import json
import struct
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import port_media_manifest_cli as cli  # noqa: E402



def _build_avcc(profile: int, level: int, sps: bytes) -> bytes:
    body = bytes([1, profile, 0, level, 0xFF, 0xE1]) + struct.pack(">H", len(sps)) + sps
    return _box(b"avcC", body)


def _box(tag: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + tag + payload


def _sps(profile: int, level: int, chroma_ue: int = 1, bitdepth_minus8: int = 0) -> bytes:
    """Hand-assemble an SPS NAL: header, profile, constraints, level, then
    ue(seq_id=0)[, ue(chroma), ue(bitdepth-8)] for the 100-family profiles."""

    def ue(v: int) -> str:
        code, n = v + 1, 0
        while code >> n:
            n += 1
        return "0" * (n - 1) + bin(code)[2:]

    bits = ue(0)  # seq_parameter_set_id
    if profile in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134):
        bits += ue(chroma_ue)
        if chroma_ue == 3:
            bits += "0"                      # separate_colour_plane_flag
        bits += ue(bitdepth_minus8)
        bits += ue(bitdepth_minus8)          # chroma depth mirrors luma
        bits += "0"                          # qpprime bypass
        bits += "0"                          # scaling matrices absent
    bits += "1" * 40                         # filler (log2 ranges etc. — parser stops before)
    data = bytearray()
    for i in range(0, len(bits), 8):
        chunk = bits[i:i + 8].ljust(8, "0")
        data.append(int(chunk, 2))
    return b"\x67" + bytes([profile, 0x1F, level]) + bytes(data)


def avc1_trak(codec: bytes, sps_profile: int, sps_level: int,
              chroma: int = 1, depth8: int = 0) -> bytes:
    entry_body = b"\x00" * 6 + struct.pack(">H", 1)      # reserved + data_ref_index
    entry_body += b"\x00" * 4 + b"\x00" * 12                   # pre_defined/reserved[16]
    entry_body += struct.pack(">HH", 640, 360)                 # width, height
    entry_body += struct.pack(">II", 0x00480000, 0x00480000)   # horiz/vert coded pixels
    entry_body += b"\x00" * 4 + struct.pack(">H", 1)           # reserved[4] + frame_count
    entry_body += b"\x00" * 32 + struct.pack(">HH", 0x0018, 0xFFFF)  # compressorname + depth/pre_defined (78B)
    avcc = _build_avcc(sps_profile, sps_level, _sps(sps_profile, sps_level, chroma, depth8))
    entry = _box(codec, entry_body + avcc + _box(b"pasp", b"\x00\x00\x00\x01\x00\x00\x00\x01"))
    stsd = _box(b"stsd", struct.pack(">II", 0, 1) + entry)
    stbl = _box(b"stbl", stsd)
    minf = _box(b"minf", stbl)
    mdia = _box(b"mdia", minf)
    trak = _box(b"trak", mdia)
    return trak


def write_mp4(path: Path, codec: bytes = b"avc1", profile: int = 100, level: int = 31,
              chroma: int = 1, depth8: int = 0, major: bytes = b"isom",
              brands: bytes = b"isomiso2avc1mp41") -> Path:
    ftyp = _box(b"ftyp", major + struct.pack(">I", 0x200) + brands)
    moov = _box(b"moov", avc1_trak(codec, profile, level, chroma, depth8))
    path.write_bytes(ftyp + moov + _box(b"mdat", b"\x00" * 16))
    return path


def write_webp(path: Path, size: int = 3000) -> Path:
    path.write_bytes(b"RIFF" + struct.pack("<I", size) + b"WEBPVP8 " + b"\x00" * (size - 4))
    return path


def make_manifest(tmp_path: Path, entries, mp4_kwargs=None) -> Path:
    base = tmp_path / "videos"
    base.mkdir(parents=True, exist_ok=True)
    (tmp_path / "site").mkdir(exist_ok=True)
    (tmp_path / "site" / "proof.html").write_text("<html></html>", encoding="utf-8")
    mp4_kwargs = mp4_kwargs or {}
    for i, e in enumerate(entries):
        kw = dict(mp4_kwargs)
        kw.update(e.pop("_mp4", {}))
        if e.get("mp4"):
            write_mp4(base / e["mp4"], **kw)
        if e.pop("_no_poster", False) or not e.get("poster"):
            continue
        write_webp(base / e["poster"], e.pop("_poster_size", 3000))
    mf = base / "manifest.json"
    mf.write_text(json.dumps(entries, indent=1), encoding="utf-8")
    # fix claimed sizes so only the intended laws fire
    data = json.loads(mf.read_text(encoding="utf-8"))
    for e in data:
        if e.get("mp4") and (base / e["mp4"]).is_file():
            if e.get("mp4_bytes") == "auto":
                e["mp4_bytes"] = (base / e["mp4"]).stat().st_size
        if e.get("poster") and (base / e["poster"]).is_file():
            if e.get("poster_bytes") == "auto":
                e["poster_bytes"] = (base / e["poster"]).stat().st_size
    mf.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return mf


def _laws(findings):
    return sorted({f.law for f in findings})


def test_law_table_is_declared_and_severity_split_is_stable():
    assert cli.SUPPORTED_LAWS == tuple(sorted(cli.LAW_TITLES))
    assert cli.ERROR_LAWS == frozenset(k for k in cli.SUPPORTED_LAWS if k.startswith("E"))
    assert cli.ADVISORY_LAWS == frozenset(k for k in cli.SUPPORTED_LAWS if k.startswith("A"))


def test_sps_parser_golden_matches_ffprobe_verified_bytes(tmp_path):
    """The fixture builder's SPS must round-trip to the same facts ffprobe
    reports for the real hero mp4 (100/31/1/8) — and the unsafe variants too."""
    good = write_mp4(tmp_path / "good.mp4")
    facts, notes = cli.inspect_mp4(good)
    assert notes == []
    assert (facts["profile_idc"], facts["level_idc"],
            facts["chroma_format_idc"], facts["bit_depth_luma"]) == (100, 31, 1, 8)
    assert facts["brands"] == ["isom", "iso2", "avc1", "mp41"] and facts["major"] == "isom"
    yuv444 = write_mp4(tmp_path / "c444.mp4", chroma=3)
    f2, _ = cli.inspect_mp4(yuv444)
    assert f2["chroma_format_idc"] == 3
    ten = write_mp4(tmp_path / "p10.mp4", profile=110, depth8=2)
    f3, _ = cli.inspect_mp4(ten)
    assert (f3["profile_idc"], f3["bit_depth_luma"]) == (110, 10)


def test_clean_manifest_passes_and_hevc_fires_e3(tmp_path):
    good = [
        {"slug": "hero-a", "mp4": "hero-a.mp4", "mp4_bytes": "auto",
         "poster": "hero-a.webp", "poster_bytes": "auto", "duration_s": 30.0,
         "deep_dive": "../site/proof.html"},
        {"slug": "hero-b", "mp4": "hero-b.mp4", "mp4_bytes": "auto",
         "poster": "hero-b.webp", "poster_bytes": "auto", "duration_s": 29.0,
         "deep_dive": "../site/proof.html"},
    ]
    mf = make_manifest(tmp_path, good)
    findings, stats = cli.check_manifest(mf, cli.DEFAULTS)
    assert findings == []
    assert stats["entries"] == 2 and stats["codecs"] == ["avc1"]

    mf2 = make_manifest(tmp_path / "x", [
        {"slug": "hevc-one", "mp4": "h.mp4", "mp4_bytes": "auto",
         "poster": "h.webp", "poster_bytes": "auto"},
    ], mp4_kwargs={"codec": b"hev1", "major": b"qt  ", "brands": b"qt  "})
    f2, _ = cli.check_manifest(mf2, cli.DEFAULTS)
    assert _laws(f2) == ["E3_non_web_codec", "E6_container_not_mp4"]


def test_unsafe_sps_profile_level_and_stale_bytes_fire(tmp_path):
    mf = make_manifest(tmp_path, [
        {"slug": "c422", "mp4": "c422.mp4", "mp4_bytes": "auto",
         "poster": "p.webp", "poster_bytes": "auto", "_mp4": {"profile": 118, "chroma": 2}},
        {"slug": "hi-level", "mp4": "hi.mp4", "mp4_bytes": "auto",
         "poster": "p.webp", "poster_bytes": "auto", "_mp4": {"level": 60}},
        {"slug": "stale", "mp4": "s.mp4", "mp4_bytes": 999,
         "poster": "p.webp", "poster_bytes": 1, "duration_s": 12.0,
         "deep_dive": "nope.html", "mp4_dup": None},
        {"slug": "stale", "mp4": "s2.mp4", "mp4_bytes": "auto",
         "poster": "gone.webp", "poster_bytes": "auto", "_no_poster": True},
    ])
    findings, _ = cli.check_manifest(mf, cli.DEFAULTS)
    laws = _laws(findings)
    assert "E4_not_yuv420p" in laws and "E5_profile_level_unsafe" in laws
    assert "E7_mp4_bytes_stale" in laws        # 999 claim + poster_bytes=1 (E9)
    assert "E9_poster_bytes_stale" in laws
    assert "E8_poster_unusable" in laws        # gone.webp
    assert "E10_deep_dive_missing" in laws     # nope.html under videos/ -> tmp/site/... absent
    assert "E1_manifest_shape" in laws         # duplicate slug + mp4_dup is ignored (not a law)
    assert "A3_duration_off_window" in laws


def test_size_caps_and_main_rc_ladder(tmp_path):
    entries = [{"slug": "big", "mp4": "big.mp4", "mp4_bytes": "auto",
                "poster": "b.webp", "poster_bytes": "auto", "_poster_size": 20000}]
    mf = make_manifest(tmp_path / "cap", entries)
    caps = dict(cli.DEFAULTS, poster_cap=16000, poster_soft=8000)
    findings, _ = cli.check_manifest(mf, caps)
    assert _laws(findings) == ["E12_size_over_cap"]

    good_mf = make_manifest(tmp_path / "ok", [
        {"slug": "g", "mp4": "g.mp4", "mp4_bytes": "auto",
         "poster": "g.webp", "poster_bytes": "auto"}])
    assert cli.main(["--manifest", str(good_mf)]) == 0
    assert cli.main(["--manifest", str(mf), "--max-poster-bytes", "16000",
                     "--poster-soft-bytes", "8000"]) == 1             # E12 hard cap = error
    assert cli.main(["--manifest", str(tmp_path / "absent.json")]) == 2
    # advisories alone: rc 0 unless --strict
    adv = make_manifest(tmp_path / "adv", [
        {"slug": "a", "mp4": "a.mp4", "mp4_bytes": "auto",
         "poster": "a.webp", "poster_bytes": "auto", "duration_s": 60.0}])
    assert cli.main(["--manifest", str(adv)]) == 0
    assert cli.main(["--manifest", str(adv), "--strict"]) == 1
