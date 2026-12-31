"""W215 — tools/check_svg_viewbox_aspect_ratio.py (standalone-SVG aspect audit).

Six pins, tiny tmp_path fixtures only (hard lock: no repo trees copied).
Covers: the SVG2-vs-SVG1.1 root letterbox finding (E1), the explicit
par=none distortion findings (E2/E4), the embedded-raster mismatch that the
site heatmap file actually carries (E3, via a synthetic PNG header so the
decoder is exercised end-to-end), the non-positive and non-absolute box
laws (E5/E6), and the census/exit-code contract (remote refs skipped,
clean files rc 0, strict mode).
"""
from __future__ import annotations

import base64
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import check_svg_viewbox_aspect_ratio as m  # noqa: E402


def png_bytes(w: int, h: int) -> bytes:
    """Minimal PNG with a valid IHDR (decoder reads only the header)."""
    ihdr = struct.pack(">II", w, h) + bytes([8, 2, 0, 0, 0])
    return (b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\r" + b"IHDR" + ihdr
            + b"\x00" * 4 + b"IEND" + b"\x00" * 4)


def data_png(w: int, h: int) -> str:
    return "data:image/png;base64," + base64.b64encode(png_bytes(w, h)).decode()


def write_svg(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def kinds(payload):
    return [f["kind"] for f in payload["findings"]]


def test_root_mismatch_absent_par_is_e1(tmp_path):
    write_svg(tmp_path, "a.svg",
              '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50" '
              'width="200" height="200"><rect/></svg>')
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    assert kinds(payload) == ["E1"]
    assert "renderer-dependent" in findings[0]["detail"]
    assert payload["census"]["root_comparable"] == 1


def test_root_par_none_stretch_is_e2_and_slice_pads(tmp_path):
    write_svg(tmp_path, "n.svg",
              '<svg viewBox="0 0 100 100" width="200" height="100" '
              'preserveAspectRatio="none"><rect/></svg>')
    write_svg(tmp_path, "s.svg",
              '<svg viewBox="0 0 100 100" width="200" height="100" '
              'preserveAspectRatio="xMidYMid slice"><rect/></svg>')
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    assert kinds(payload) == ["E2"]           # slice never distorts
    assert findings[0]["element"] == "svg"
    assert payload["census"]["root_padded_slice"] == 1


def test_embedded_raster_mismatch_and_clean(tmp_path):
    write_svg(tmp_path, "r.svg",
              '<svg viewBox="0 0 400 400" width="400" height="400">'
              f'<image x="0" y="0" width="300" height="100" href="{data_png(40, 200)}"/>'
              f'<image x="0" y="0" width="80" height="100" href="{data_png(40, 200)}" '
              'preserveAspectRatio="none"/></svg>')
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    # first image: box 3.0 vs intrinsic 0.2, par absent -> E3; second: par=none -> E4
    assert payload["census"]["image_comparable"] == 2


def test_non_positive_and_non_absolute_boxes(tmp_path):
    write_svg(tmp_path, "z.svg",
              '<svg viewBox="0 0 10 10" width="0" height="5"><rect/></svg>')
    write_svg(tmp_path, "p.svg",
              '<svg viewBox="0 0 10 10" width="150%" height="5"><rect/></svg>')
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1

    assert kinds(payload) == ["E6", "E5"]      # sorted by file: p.svg then z.svg
    assert [f["file"] for f in findings] == ["p.svg", "z.svg"]


def test_census_skips_remote_and_undecodable(tmp_path):
    write_svg(tmp_path, "c.svg",
              '<svg viewBox="0 0 10 10" width="10" height="10">'
              '<image href="https://example.invalid/x.png" width="1" height="9"/>'
              '<image href="data:image/png;base64,TOTALGARBAGE" width="4" height="4"/>'
              '</svg>')
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 0 and findings == []
    assert payload["census"]["image_ref_remote"] == 1
    assert payload["census"]["image_intrinsic_undecodable"] == 1
    assert payload["census"]["image_comparable"] == 0


def test_clean_file_rc0_and_strict_advisory(tmp_path):
    write_svg(tmp_path, "ok.svg",
              f'<svg viewBox="0 0 100 100" width="100" height="100">'
              f'<image href="{data_png(20, 20)}"/></svg>')
    rc, payload, findings, advs = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 0 and findings == []
    assert [a["kind"] for a in advs] == ["A1"]          # box missing
    rc2, p2, _, _ = m.run(["--root", str(tmp_path), "--quiet", "--strict"])
    assert rc2 == 1
    # output writers
    j = tmp_path / "o.json"
    m.run(["--root", str(tmp_path), "--quiet", "--json-out", str(j)])
    assert json.loads(j.read_text())["schema"] == m.SCHEMA
