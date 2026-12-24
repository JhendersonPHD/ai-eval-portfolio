"""Pins for scripts/media_mime_ext_check_cli.py (Wave 120).

Five pins, each targeting a claim the CLI makes: the signature matrix detects
the real formats with zero findings, the E1 mismatch law fires on renamed
payloads across family boundaries, E2/E3 split unreadable from truncated,
the A3/A4/A5 advisories fire exactly where the docstring says (container
cousins, text-sniffed SVG, aggregated skips), and the exit-code + SFW
fail-closed + determinism contract holds end to end.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import media_mime_ext_check_cli as mm  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 24
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 16
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00" + b"\x00" * 24
MOV_QT = b"\x00\x00\x00\x18ftypqt  \x00\x00\x02\x00" + b"\x00" * 24
WEBM = b"\x1a\x45\xdf\xa3\x01\x00\x00\x00\x00\x00\x00\x1f\x42\x82\x84webm" \
    + b"\x00" * 16
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 16
ID3 = b"ID3\x03\x00\x00\x00\x00\x00" + b"\x00" * 16
SVG = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
OPUS_OGG = b"OggS\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00" \
    b"\x01OpusHead" + b"\x00" * 16


def _mk(root: Path, name: str, blob: bytes) -> Path:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(blob)
    return root / name


def _run(root: Path, tmp_path: Path, *extra: str) -> dict:
    tmp_path.mkdir(parents=True, exist_ok=True)
    jout = tmp_path / "p.json"
    mout = tmp_path / "p.md"
    rc = mm.main(["--root", str(root), "--quiet", "--json-out", str(jout),
                  "--md-out", str(mout), *extra])
    return {"rc": rc,
            "json": json.loads(jout.read_text()) if jout.exists() else None,
            "md": mout.read_text() if mout.exists() else "",
            "written": jout.exists()}


def test_signature_matrix_detects_real_formats_clean(tmp_path: Path) -> None:
    root = tmp_path / "good"
    _mk(root, "a.png", PNG)
    _mk(root, "b.jpg", JPEG)
    _mk(root, "c.webp", WEBP)
    _mk(root, "d.mp4", MP4)
    _mk(root, "e.webm", WEBM)
    _mk(root, "f.wav", WAV)
    _mk(root, "g.mp3", ID3)
    out = _run(root, tmp_path / "o1")
    assert out["rc"] == 0, out["json"]
    c = out["json"]["census"]
    assert c["files_scanned"] == 7 and c["judged"] == 7
    assert c["matched"] == 7 and c["mismatched"] == 0
    assert c["by_detected_format"]["png"] == 1
    assert c["by_detected_format"]["mp4"] == 1
    assert c["by_mime"]["image/png"] == 1
    assert out["json"]["errors"] == []
    assert out["json"]["advisories"] == []


def test_e1_fires_across_family_boundaries(tmp_path: Path) -> None:
    root = tmp_path / "mis"
    _mk(root, "png_named_jpg.jpg", PNG)
    _mk(root, "mp4_named_webp.webp", MP4)
    _mk(root, "wav_named_ogv.ogg", WAV)
    out = _run(root, tmp_path / "o2")
    assert out["rc"] == 1
    laws = {e["path"]: e["law"] for e in out["json"]["errors"]}
    assert laws == {"png_named_jpg.jpg": "E1", "mp4_named_webp.webp": "E1",
                    "wav_named_ogv.ogg": "E1"}
    e1 = [e for e in out["json"]["errors"] if e["path"] == "mp4_named_webp.webp"]
    assert "video/mp4" in e1[0]["detail"] and e1[0]["mime"] == "video/mp4"


def test_e2_unreadable_and_e3_truncated_split(tmp_path: Path) -> None:
    root = tmp_path / "broken"
    _mk(root, "garbage.png", b"\x00\xde\xad\xbe\xef" * 4)
    _mk(root, "empty.png", b"")
    _mk(root, "tiny.mp4", b"\x00\x00\x00")
    out = _run(root, tmp_path / "o3")
    assert out["rc"] == 1
    laws = {e["path"]: e["law"] for e in out["json"]["errors"]}
    assert laws == {"garbage.png": "E2", "empty.png": "E3",
                    "tiny.mp4": "E3"}
    c = out["json"]["census"]
    assert c["unreadable"] == 1 and c["truncated"] == 2


def test_advisories_fire_where_docstring_says(tmp_path: Path) -> None:
    root = tmp_path / "adv"
    _mk(root, "qt_named_mov.mov", MP4)          # A3: .mov with isom-family bytes
    _mk(root, "isom_named_mp4.mp4", MOV_QT)     # A3: quicktime brand on .mp4
    _mk(root, "opus_named_ogv.ogv", OPUS_OGG)  # A3: audio stream on .ogv
    _mk(root, "chart.svg", SVG)                # A4: text-sniffed SVG
    _mk(root, "data.json", b"{}")              # A5: outside taxonomy
    _mk(root, "other.md", b"# x")              # A5: aggregated, one row
    out = _run(root, tmp_path / "o4")
    assert out["rc"] == 0  # advisories alone do not gate
    adv = out["json"]["advisories"]
    by_law = {}
    for a in adv:
        by_law.setdefault(a["law"], []).append(a["path"])
    assert sorted(by_law["A3"]) == ["isom_named_mp4.mp4",
                                    "opus_named_ogv.ogv", "qt_named_mov.mov"]
    assert by_law["A4"] == ["chart.svg"]
    assert by_law["A5"] == ["*.json", "*.md"]  # ONE row per distinct ext
    assert out["json"]["counts"]["errors"] == 0
    strict = _run(root, tmp_path / "o4s", "--strict-advisories")
    assert strict["rc"] == 1


def test_cli_contract_codes_sfw_and_determinism(tmp_path: Path) -> None:
    root = tmp_path / "live"
    _mk(root, "ok.png", PNG)
    a = _run(root, tmp_path / "da")
    b = _run(root, tmp_path / "db")
    assert a["rc"] == 0 and a["json"] == b["json"]
    assert a["md"] == b["md"] and a["md"]  # report actually rendered
    sfw_root = tmp_path / "sfw"
    _mk(sfw_root, "nude_poster.png", PNG)  # L2 token in path -> air-gap law
    sfw = _run(sfw_root, tmp_path / "s")
    # SFW aborts inside build_report, so the json-out file was never written.
    assert sfw["rc"] == 3 and not sfw["written"]
    assert mm.main(["--root", str(tmp_path / "nope")]) == 2
    assert mm.main(["--root", str(root), "--limit", "-1"]) == 2
