"""W363 mm2 — tests for image_aspect_guard_cli (declared aspect vs painted pixels).

Offline, tmp_path fixtures only, byte-deterministic JSON assertions.
"""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CLI = SCRIPTS / "image_aspect_guard_cli.py"
sys.path.insert(0, str(SCRIPTS))

import image_aspect_guard_cli as g  # noqa: E402


# ---------------------------------------------------------------- fixtures


def _tiff(ori: int, big: bool = False) -> bytes:
    e = ">" if big else "<"
    magic = b"MM\x00*" if big else b"II*\x00"
    return magic + struct.pack(e + "I", 8) + b"\x01\x00" + \
        struct.pack(e + "HHI", 0x0112, 3, 1) + \
        struct.pack(e + "H", ori) + b"\x00\x00" + struct.pack(e + "I", 0)


def _chunk(typ: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + typ + data + \
        struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def png(w: int, h: int, ori: int | None = None) -> bytes:
    out = b"\x89PNG\r\n\x1a\n" + _chunk(
        b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    if ori is not None:
        out += _chunk(b"eXIf", _tiff(ori))
    return out + _chunk(b"IDAT", b"") + _chunk(b"IEND", b"")


def jpeg(w: int, h: int, ori: int | None = None, big: bool = False) -> bytes:
    out = b"\xff\xd8"
    if ori is not None:
        payload = b"Exif\x00\x00" + _tiff(ori, big)
        out += b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    return out + b"\xff\xc0\x00\x11\x08" + struct.pack(">HH", h, w) + \
        b"\x01\x11\x00\xff\xd9"


def _ck(typ: bytes, data: bytes) -> bytes:
    return typ + struct.pack("<I", len(data)) + data + \
        (b"\x00" if len(data) % 2 else b"")


def webp(w: int, h: int, ori: int | None = None, big: bool = False) -> bytes:
    body = b"\x00\x00\x00\x00" + struct.pack("<I", w - 1)[:3] + \
        struct.pack("<I", h - 1)[:3]
    chunks = [_ck(b"VP8X", body)]
    if ori is not None:
        chunks.append(_ck(b"EXIF", _tiff(ori, big)))
    blob = b"WEBP" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(blob)) + blob


def write(root: Path, rel: str, data: bytes | str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        p.write_text(data, encoding="utf-8")
    else:
        p.write_bytes(data)
    return p


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *argv],
                          capture_output=True, text=True)


def doc(root: Path, *extra) -> dict:
    r = run("--root", str(root), *extra)
    assert r.returncode in (0, 1), (r.returncode, r.stderr)
    return json.loads(r.stdout)


def laws(d: dict) -> list:
    return sorted(f["law"] for f in d["findings"])


def page(tmp_path: Path, body: str, assets: dict | None = None,
         name: str = "page.html") -> Path:
    for rel, data in (assets or {}).items():
        write(tmp_path, rel, data)
    write(tmp_path, name, "<!doctype html><html><body>\n%s\n</body></html>\n" % body)
    return tmp_path


# ---------------------------------------------------------------- helpers


def test_num_unitless_contract() -> None:
    assert g.num("1200") == 1200.0
    assert g.num(12.5) == 12.5
    assert g.num("  12 ") == 12.0
    assert g.num("1200px") is None
    assert g.num("50%") is None
    assert g.num("auto") is None
    assert g.num("") is None
    assert g.num(None) is None
    assert g.num(True) is None
    assert g.num(0) is None
    assert g.num(-3) is None
    assert g.num(float("inf")) is None


def test_ratio_and_drift_math() -> None:
    assert g.ratio(200.0, 100.0) == 2.0
    assert g.ratio(200.0, None) is None
    assert g.ratio(0.0, 100.0) is None
    assert g.drift_pct(2.0, 2.0) == 0.0
    assert g.drift_pct(4.0, 2.0) == 100.0
    assert g.drift_pct(None, 2.0) is None


def test_is_local_and_strip_url() -> None:
    assert g.is_local("media/a.png") is True
    assert g.is_local("/media/a.png") is True
    assert g.is_local("https://cdn.example/a.png") is False
    assert g.is_local("//cdn.example/a.png") is False
    assert g.is_local("data:image/png;base64,AAA") is False
    assert g.strip_url("a.png?v=2#frag") == "a.png"


def test_tiff_orientation_endians_and_range() -> None:
    assert g._tiff_orientation(_tiff(6)) == 6
    assert g._tiff_orientation(_tiff(8, big=True)) == 8
    assert g._tiff_orientation(_tiff(9)) is None
    assert g._tiff_orientation(b"ZZ") is None
    assert g._tiff_orientation(b"II*\x00\x08\x00\x00\x00\x00\x00") is None


def test_exif_orientation_all_formats(tmp_path: Path) -> None:
    assert g.exif_orientation(write(tmp_path, "a.jpg", jpeg(200, 100, 6))) == 6
    assert g.exif_orientation(write(tmp_path, "b.png", png(200, 100, 7))) == 7
    assert g.exif_orientation(write(tmp_path, "c.webp", webp(400, 200, 5))) == 5
    assert g.exif_orientation(write(tmp_path, "d.webp", webp(400, 200, 7, big=True))) == 7
    assert g.exif_orientation(write(tmp_path, "plain.jpg", jpeg(200, 100))) is None
    assert g.exif_orientation(write(tmp_path, "plain.png", png(200, 100))) is None
    assert g.exif_orientation(write(tmp_path, "junk.png", b"not a png")) is None
    assert g.exif_orientation(tmp_path / "missing.jpg") is None


def test_corrected_size_transpose_rules(tmp_path: Path) -> None:
    assert g.corrected_size(write(tmp_path, "a.png", png(200, 100))) == ((200.0, 100.0), None)
    assert g.corrected_size(write(tmp_path, "b.jpg", jpeg(200, 100, 6))) == ((100.0, 200.0), 6)
    assert g.corrected_size(write(tmp_path, "c.jpg", jpeg(200, 100, 2))) == ((200.0, 100.0), 2)
    assert g.corrected_size(write(tmp_path, "d.jpg", jpeg(200, 100, 8, big=True))) == ((100.0, 200.0), 8)
    assert g.corrected_size(write(tmp_path, "e.webp", webp(400, 200, 5))) == ((200.0, 400.0), 5)
    assert g.corrected_size(write(tmp_path, "f.png", b"garbage")) == (None, None)


def test_size_cache_preserves_orientation(tmp_path: Path) -> None:
    p = write(tmp_path, "a.jpg", jpeg(200, 100, 6))
    cache: dict = {}
    assert g.corrected_size_cached(p, cache) == ((100.0, 200.0), 6)
    assert g.corrected_size_cached(p, cache) == ((100.0, 200.0), 6)
    assert len(cache) == 1


def test_walk_records_first_key_wins() -> None:
    data = {"gallery": [{"url": "u.png", "file": "f.png", "width": 2, "height": 1},
                        {"src": "s.png", "width": 1, "height": 1}],
            "meta": {"file": "m.jpg", "width": 1, "height": 1}}
    recs = list(g.walk_records(data))
    assert sorted(r[1]["ref"] for r in recs) == ["f.png", "m.jpg", "s.png"]
    assert {r[0] for r in recs} == {"$/gallery[0]", "$/gallery[1]", "$/meta"}
    assert list(g.walk_records({"note": "no asset here"})) == []


def test_json_line_finds_needle(tmp_path: Path) -> None:
    p = write(tmp_path, "g.json", '{\n  "file": "a.png"\n}\n')
    assert g._json_line(p, "a.png") == 2
    assert g._json_line(p, "zzz") == 1


# ---------------------------------------------------------------- HTML laws


def test_d1_attr_ratio_vs_pixels(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.png" width="400" height="100">',
         {"a.png": png(200, 100)})
    d = doc(tmp_path)
    assert laws(d) == ["D1"]
    assert d["census"]["claims_html"] == 1
    assert d["census"]["errors"] == 1
    f = d["findings"][0]
    assert f["declared_ratio"] == 4.0 and f["painted_ratio"] == 2.0
    assert f["where"] == "page.html:2"


def test_clean_matching_declaration(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.png" width="200" height="100">',
         {"a.png": png(200, 100)})
    r = run("--root", str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["findings"] == []


def test_d2_exif_orientation_ignored_suppresses_d1(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.jpg" width="200" height="100">',
         {"a.jpg": jpeg(200, 100, 6)})
    d = doc(tmp_path)
    assert laws(d) == ["D2"]
    f = d["findings"][0]
    assert f["exif_orientation"] == 6
    assert f["declared_ratio"] == 2.0 and f["painted_ratio"] == 0.5
    assert d["census"]["exif_orientation_histogram"] == {"6": 1}


def test_d2_absent_without_orientation(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.jpg" width="200" height="100">',
         {"a.jpg": jpeg(200, 100)})
    assert doc(tmp_path)["findings"] == []


def test_d3_poster_ratio_vs_video(tmp_path: Path) -> None:
    page(tmp_path,
         '<video width="160" height="90" poster="cover.png"></video>',
         {"cover.png": png(200, 200)})
    d = doc(tmp_path)
    assert laws(d) == ["D3"]
    assert d["findings"][0]["poster_ratio"] == 1.0


def test_d5_source_attrs_vs_file(tmp_path: Path) -> None:
    page(tmp_path,
         '<picture><source src="a.png" type="image/png" width="400" height="100">'
         '</picture>',
         {"a.png": png(200, 100)})
    assert laws(doc(tmp_path)) == ["D5"]


def test_d6_input_image_ratio(tmp_path: Path) -> None:
    page(tmp_path, '<input type="image" src="a.png" width="100" height="100">',
         {"a.png": png(200, 100)})
    d = doc(tmp_path)
    assert laws(d) == ["D6"]
    assert d["census"]["advisories"] == 1 and d["census"]["errors"] == 0


def test_d11_malformed_px_width(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.png" width="1200px" height="200">',
         {"a.png": png(200, 100)})
    d = doc(tmp_path)
    assert laws(d) == ["D11"]
    assert d["census"]["claims_html"] == 0


def test_d9_missing_and_undecodable_assets(tmp_path: Path) -> None:
    page(tmp_path,
         '<img src="gone.png" width="200" height="100">'
         '<img src="bad.png" width="200" height="100">',
         {"bad.png": b"not really a png"})
    d = doc(tmp_path)
    assert laws(d) == ["D9", "D9"]
    assert d["census"]["assets_referenced"] == 2
    assert d["census"]["assets_undecodable_or_missing"] == 1
    assert d["census"]["assets_decoded"] == 0


def test_d9_case_only_asset(tmp_path: Path) -> None:
    page(tmp_path, '<img src="media/a.png" width="200" height="100">',
         {"media/A.png": png(200, 100)})
    d = doc(tmp_path)
    assert laws(d) == ["D9"]
    assert "different case" in d["findings"][0]["detail"]


def test_remote_src_skips_pixel_check(tmp_path: Path) -> None:
    page(tmp_path, '<img src="https://cdn.example/a.png" width="400" height="100">')
    assert doc(tmp_path)["findings"] == []


def test_claims_counted_without_src(tmp_path: Path) -> None:
    page(tmp_path, '<img width="400" height="100">')
    d = doc(tmp_path)
    assert d["census"]["claims_html"] == 1
    assert d["findings"] == []


def test_script_contents_ignored(tmp_path: Path) -> None:
    page(tmp_path,
         '<script>var x = "<img src=a.png width=2 height=1>";</script>'
         '<img src="a.png" width="200" height="100">',
         {"a.png": png(200, 100)})
    d = doc(tmp_path)
    assert d["census"]["elements_by_tag"] == {"img": 1}
    assert d["findings"] == []


def test_uppercase_tag_and_attrs(tmp_path: Path) -> None:
    page(tmp_path, '<IMG SRC="a.png" WIDTH="400" HEIGHT="100">',
         {"a.png": png(200, 100)})
    assert laws(doc(tmp_path)) == ["D1"]


def test_tolerance_knob(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.png" width="400" height="100">',
         {"a.png": png(200, 100)})
    assert laws(doc(tmp_path)) == ["D1"]
    assert doc(tmp_path, "--aspect-tolerance", "1.0")["findings"] == []


# ---------------------------------------------------------------- JSON laws


def _gallery(tmp_path: Path, records: list, assets: dict | None = None) -> Path:
    for rel, data in (assets or {}).items():
        write(tmp_path, rel, data)
    return write(tmp_path, "gallery.json", json.dumps({"gallery": records}))


def test_d7_json_ratio_mismatch(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "a.png", "width": 400, "height": 100}],
             {"a.png": png(200, 100)})
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D7"]
    assert d["census"]["claims_json"] == 1
    assert d["census"]["records_json"] == 1


def test_d4_json_orientation_trap(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "a.jpg", "width": 200, "height": 100}],
             {"a.jpg": jpeg(200, 100, 6)})
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D4"]
    assert d["findings"][0]["exif_orientation"] == 6


def test_d8_missing_and_case_only(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "media/nope.png", "width": 1, "height": 1},
                        {"file": "media/a.png", "width": 1, "height": 1}],
             {"media/A.png": png(200, 100)})
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D8", "D8"]
    details = sorted(str(f["detail"]) for f in d["findings"])
    assert any("different case" in x for x in details)
    assert any("missing local asset" in x for x in details)


def test_d9_undecodable_and_unreadable(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "bad.png", "width": 200, "height": 100}],
             {"bad.png": b"junk"})
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D9"]
    page(tmp_path, '<img src="a.png" width="200" height="100">',
         {"a.png": png(200, 100)})
    write(tmp_path, "broken.json", "not json{{{")
    d2 = doc(tmp_path, "--json-file", str(tmp_path / "broken.json"))
    assert d2["findings"][0]["pointer"] == "$"
    assert d2["findings"][0]["law"] == "D9"


def test_d10_dims_absent(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "a.png"}], {"a.png": png(200, 100)})
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D10"]
    assert d["census"]["claims_json"] == 0
    assert d["census"]["records_json"] == 1


def test_d11_json_malformed_width(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "a.png", "width": "1200px", "height": 200}],
             {"a.png": png(200, 100)})
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D11"]


def test_remote_record_counts_but_skips(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "https://cdn.example/a.png", "width": 2, "height": 1}])
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert d["findings"] == []
    assert d["census"]["claims_json"] == 1
    assert d["census"]["records_json"] == 1


def test_json_glob_picks_up_fixtures(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "a.png", "width": 400, "height": 100}],
             {"a.png": png(200, 100)})
    d = doc(tmp_path, "--json-glob", "*.json")
    assert laws(d) == ["D7"]


# ---------------------------------------------------------------- CLI guards


def test_rc2_knobs_and_missing_roots(tmp_path: Path) -> None:
    assert run("--root", str(tmp_path), "--aspect-tolerance", "0").returncode == 2
    assert run("--root", str(tmp_path), "--aspect-tolerance", "1.5").returncode == 2
    assert run("--root", str(tmp_path), "--max-pages", "0").returncode == 2
    assert run("--root", str(tmp_path / "nope")).returncode == 2
    assert run().returncode == 2
    assert run("--root", str(tmp_path), "--json-file", str(tmp_path / "no.json")).returncode == 2


def test_rc2_vacuous_runs(tmp_path: Path) -> None:
    assert run("--root", str(tmp_path)).returncode == 2
    write(tmp_path, "empty.html", "<!doctype html><html><body></body></html>")
    r = run("--root", str(tmp_path))
    assert r.returncode == 2
    assert "vacuous run" in r.stderr


def test_rc3_boundaries(tmp_path: Path) -> None:
    assert run("--root", "/home/jonathon/ZWork").returncode == 3
    assert run("--root", "koopa:backup").returncode == 3
    assert run("--root", str(tmp_path), "--json-file", "192.168.4.20/g.json").returncode == 3
    page(tmp_path, "<p>192.168.4.20</p>")
    assert run("--root", str(tmp_path)).returncode == 3
    write(tmp_path, "page.html", "<!doctype html><html><body><p>porn</p></body></html>")
    r = run("--root", str(tmp_path))
    assert r.returncode == 3 and "BOUNDARY" in r.stderr


def test_fail_on_and_strict_advisories(tmp_path: Path) -> None:
    _gallery(tmp_path, [{"file": "gone.png", "width": 1, "height": 1}])
    base = ("--root", str(tmp_path), "--json-file", str(tmp_path / "gallery.json"))
    assert run(*base).returncode == 0
    assert run(*base, "--fail-on", "any").returncode == 1
    assert run(*base, "--strict-advisories").returncode == 1


def test_determinism_and_json_out(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.png" width="400" height="100">',
         {"a.png": png(200, 100)})
    r1 = run("--root", str(tmp_path))
    r2 = run("--root", str(tmp_path))
    assert r1.stdout == r2.stdout and r1.returncode == 1
    out = tmp_path / "out.json"
    run("--root", str(tmp_path), "--json-out", str(out), "--quiet")
    assert out.read_text(encoding="utf-8") == r1.stdout
    md = tmp_path / "out.md"
    run("--root", str(tmp_path), "--md-out", str(md), "--quiet")
    text = md.read_text(encoding="utf-8")
    assert text.startswith("# Image aspect guard (W363)")
    assert "**D1 error**" in text


def test_max_pages_bound(tmp_path: Path) -> None:
    for i in range(3):
        write(tmp_path, f"p{i}.html",
              '<!doctype html><html><body><img src="a.png" width="400" height="100">'
              "</body></html>")
    write(tmp_path, "a.png", png(200, 100))
    d = doc(tmp_path, "--max-pages", "2")
    assert d["census"]["pages"] == 2
    assert d["census"]["elements"] == 2


def test_histogram_counts_refs_not_unique_assets(tmp_path: Path) -> None:
    page(tmp_path,
         '<img src="a.jpg" width="200" height="100">'
         '<img src="a.jpg" width="200" height="100">',
         {"a.jpg": jpeg(200, 100, 6)})
    d = doc(tmp_path)
    assert d["census"]["exif_orientation_histogram"] == {"6": 2}
    assert d["census"]["assets_referenced"] == 1
    assert d["census"]["assets_decoded"] == 1
    assert laws(d) == ["D2", "D2"]


def test_version(tmp_path: Path) -> None:
    r = run("--version")
    assert r.returncode == 0
    assert r.stdout.strip() == g.SCHEMA


def test_combined_html_and_json_census(tmp_path: Path) -> None:
    page(tmp_path, '<img src="a.png" width="400" height="100">',
         {"a.png": png(200, 100)})
    _gallery(tmp_path, [{"file": "a.png", "width": 400, "height": 100}])
    d = doc(tmp_path, "--json-file", str(tmp_path / "gallery.json"))
    assert laws(d) == ["D1", "D7"]
    assert d["census"]["elements_by_tag"] == {"img": 1}
    assert d["census"]["claims_html"] == 1 and d["census"]["claims_json"] == 1
    assert d["census"]["errors"] == 2
    assert d["census"]["findings_by_law"] == {"D1": 1, "D7": 1}
    assert d["schema"] == "l3-portfolio/image-aspect-guard/v1"
