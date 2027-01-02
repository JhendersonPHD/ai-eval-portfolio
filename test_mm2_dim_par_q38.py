"""Tests for mm2_dim_par_q38 — Media Dimension Parity (wave 576)."""
import json
import struct
import zlib

import pytest

import mm2_dim_par_q38 as m


# ---------- builders ----------

def png_bytes(w, h):
    raw = b"\x89PNG\r\n\x1a\n"

    def chunk(t, d):
        return (struct.pack(">I", len(d)) + t + d
                + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF))
    raw += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    row = b"\x00" * (1 + w * 3)
    raw += chunk(b"IDAT", zlib.compress(row * h, 0))
    raw += chunk(b"IEND", b"")
    return raw


def jpeg_bytes(w, h):
    return (b"\xff\xd8\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00"
            + b"\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            + b"\xff\xc0" + struct.pack(">H", 17) + b"\x08"
            + struct.pack(">HHB", h, w, 3) + b"\x00" * 9 + b"\xff\xd9")


def webp_vp8x(w, h):
    body = b"\x00" * 4 + struct.pack("<I", (w - 1))[:3] \
        + struct.pack("<I", (h - 1))[:3]
    return (b"RIFF" + struct.pack("<I", 4 + 8 + len(body)) + b"WEBP"
            + b"VP8X" + struct.pack("<I", len(body)) + body)


def webp_lossy(w, h):
    key = b"\x9d\x01\x2a" + struct.pack("<HH", w & 0x3FFF, h & 0x3FFF) \
        + b"\x00"
    body = b"\x30\x01\x00\x00\x01\x00" + key
    return (b"RIFF" + struct.pack("<I", 4 + 8 + len(body)) + b"WEBP"
            + b"VP8 " + struct.pack("<I", len(body)) + body)


def webp_lossless(w, h):
    bits = ((h - 1) << 14) | (w - 1)
    body = b"\x2b" + struct.pack("<I", bits & 0xFFFFFFFF)[:4]
    return (b"RIFF" + struct.pack("<I", 4 + 8 + len(body)) + b"WEBP"
            + b"VP8L" + struct.pack("<I", len(body)) + body)


def gif_bytes(w, h):
    return b"GIF89a" + struct.pack("<HH", w, h) + b"\x00" * 4


def bmp_bytes(w, h):
    dib = struct.pack("<IiiHH", 40, w, h, 1, 24)
    head = b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, 14)
    return head + dib


def mk_tkhd_box(version, w, h):
    ver = bytes([version]) + b"\x00\x00\x01"
    if version == 0:
        body = ver + struct.pack(">II", 0, 0) + struct.pack(">I", 1)
        body += b"\x00\x00\x00\x00" + struct.pack(">I", 60)
    else:
        body = ver + struct.pack(">QQ", 0, 0) + struct.pack(">I", 1)
        body += b"\x00\x00\x00\x00" + struct.pack(">Q", 60)
    body += b"\x00" * 8 + struct.pack(">hHh", 0, 0, 0x0100) + b"\x00" * 2
    body += struct.pack(">9l", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0,
                        0x40000000)
    body += struct.pack(">II", int(w * 65536), int(h * 65536))
    return m_box(b"tkhd", body)


def m_box(t, b):
    return struct.pack(">I", 8 + len(b)) + t + b


def mk_mp4(version, w, h):
    return m_box(b"ftyp", b"isom\x00\x00\x02\x00isom") + m_box(
        b"moov", m_box(b"trak", mk_tkhd_box(version, w, h)))


def write(tmp_path, name, data):
    p = tmp_path / name
    p.write_bytes(data() if callable(data) else data)
    return p


def page(tmp_path, name, html):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return p


def laws(findings):
    return sorted(f["law"] for f in findings)


def audit_pages(tmp_path, tol=0.05):
    return m.audit_files([str(p) for p in sorted(tmp_path.glob("*.html"))],
                         tol)


# ---------- header readers ----------

def test_png_header():
    assert m._png(png_bytes(800, 400)) == (800, 400)
    assert m._png(b"\x89PNG\r\n\x1a\n" + b"x" * 10) is None
    assert m._png(b"not a png") is None


def test_jpeg_header():
    assert m._jpeg(jpeg_bytes(1200, 800)) == (1200, 800)
    assert m._jpeg(b"\xff\xd8\xff\xd9") is None
    assert m._jpeg(b"garbage") is None


def test_webp_variants():
    assert m._webp(webp_vp8x(1500, 1000)) == (1500, 1000)
    assert m._webp(webp_lossy(640, 360)) == (640, 360)
    assert m._webp(webp_lossless(1024, 1024)) == (1024, 1024)
    assert m._webp(b"RIFF\x00\x00\x00\x00XXXX") is None


def test_gif_bmp():
    assert m._gif(gif_bytes(320, 240)) == (320, 240)
    assert m._bmp(bmp_bytes(400, 300)) == (400, 300)
    assert m._bmp(bmp_bytes(400, -300)) == (400, 300)  # top-down DIB
    assert m._gif(b"GIF") is None


def test_svg_dims():
    assert m._svg_dims('<svg width="200" height="100"></svg>') == (200, 100)
    assert m._svg_dims('<svg viewBox="0 0 160 80"></svg>') == (160.0, 80.0)
    assert m._svg_dims("<svg></svg>") is None
    assert m._svg_dims('<svg width="200"></svg>') is None


def test_dims_of(tmp_path):
    p = write(tmp_path, "a.png", lambda: png_bytes(900, 560))
    assert m.dims_of(str(p)) == (900, 560)
    s = write(tmp_path, "b.svg", '<svg width="4" height="2"/>'.encode())
    assert m.dims_of(str(s)) == (4, 2)
    assert m.dims_of(str(tmp_path / "nope.png")) is None
    assert m.dims_of(str(write(tmp_path, "x.txt", b"hi"))) is None
    # unknown header inside a .png name
    assert m.dims_of(str(write(tmp_path, "z.png", b"junkjunk"))) is None


def test_mp4_v0_v1(tmp_path):
    v0 = write(tmp_path, "v0.mp4", mk_mp4(0, 1280, 720))
    v1 = write(tmp_path, "v1.mp4", mk_mp4(1, 1920, 1080))
    assert m.mp4_canvas_dims(str(v0)) == (1280.0, 720.0)
    assert m.mp4_canvas_dims(str(v1)) == (1920.0, 1080.0)
    assert m.mp4_canvas_dims(str(write(tmp_path, "bad.mp4", b"junk"))) is None


# ---------- srcset parsing ----------

def test_parse_srcset_basic():
    assert m.parse_srcset("a.png 1x, b.png 2x") == [
        ("a.png", "1x"), ("b.png", "2x")]
    assert m.parse_srcset("") == []
    assert m.parse_srcset(None) == []
    assert m.parse_srcset("  ") == []
    assert m.parse_srcset("a.png 640w,b.png 1280w") == [
        ("a.png", "640w"), ("b.png", "1280w")]
    assert m.parse_srcset("a.png,") == [("a.png", "")]


def test_descriptor_density():
    assert m._descriptor_density("2x") == 2.0
    assert m._descriptor_density("1.5x") == 1.5
    assert m._descriptor_density("640w") is None
    assert m._descriptor_density("") is None


# ---------- declaration integrity MD05 ----------

def test_md05_units(tmp_path):
    page(tmp_path, "p.html",
         '<img src="a.png" width="900px" height="560px">')
    write(tmp_path, "a.png", lambda: png_bytes(900, 560))
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert "MD05_declaration_integrity" in laws(audit.findings)
    assert any("not a plain" in f["detail"] for f in audit.findings)


def test_md05_percent_and_negative(tmp_path):
    page(tmp_path, "p.html",
         '<img src="a.png" width="50%" height="-4">')
    write(tmp_path, "a.png", lambda: png_bytes(100, 100))
    audit = m.audit_files([str(tmp_path / "p.html")])
    md05 = [f for f in audit.findings
            if f["law"] == "MD05_declaration_integrity"]
    assert len(md05) == 2


def test_md05_duplicate_attr(tmp_path):
    page(tmp_path, "p.html",
         '<img src="a.png" width="100" width="200" height="100">')
    write(tmp_path, "a.png", lambda: png_bytes(100, 100))
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert any("duplicate width" in f["detail"] for f in audit.findings)


def test_md05_legal_integers_silent(tmp_path):
    page(tmp_path, "p.html",
         '<img src="a.png" width="100" height="100">')
    write(tmp_path, "a.png", lambda: png_bytes(100, 100))
    assert m.audit_files([str(tmp_path / "p.html")]).findings == []


# ---------- MD01 srcset / refused-surface parity ----------

def test_md01_lying_2x_candidate(tmp_path):
    write(tmp_path, "same.png", lambda: png_bytes(800, 400))
    write(tmp_path, "wide.png", lambda: png_bytes(1200, 400))
    page(tmp_path, "p.html",
         '<img src="same.png" width="800" height="400" '
         'srcset="wide.png 2x">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    hits = [f for f in audit.findings if f["law"] == "MD01_srcset_aspect"]
    assert len(hits) == 1
    assert "wide.png" in hits[0]["detail"]


def test_md01_density_same_ratio_clean(tmp_path):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "d.png", lambda: png_bytes(1600, 800))
    page(tmp_path, "p.html",
         '<img src="s.png" width="800" height="400" '
         'srcset="d.png 2x">')
    assert m.audit_files([str(tmp_path / "p.html")]).findings == []


def test_md01_picture_source(tmp_path):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "w.png", lambda: png_bytes(1200, 400))
    page(tmp_path, "p.html",
         '<picture><source srcset="w.png" type="image/png">'
         '<img src="s.png" width="800" height="400"></picture>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    hits = [f for f in audit.findings if f["law"] == "MD01_srcset_aspect"]
    assert len(hits) == 1
    assert "w.png" in hits[0]["detail"]


def test_md01_css_ratio_reference(tmp_path):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "w.png", lambda: png_bytes(1200, 400))
    page(tmp_path, "p.html",
         '<img src="s.png" style="aspect-ratio: 2 / 1" '
         'srcset="w.png">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert any(f["law"] == "MD01_srcset_aspect" for f in audit.findings)


def test_plain_src_mismatch_fires_because_w113_defers(tmp_path):
    # probe-verified: W113 refuses srcset rows, but this module reports
    # the ratio drift ONLY when the row carries srcset/picture (MD01);
    # plain-src drift with a readable raster is deferred to W113 L5.
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    page(tmp_path, "p.html", '<img src="s.png" width="800" height="500">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    md01 = [f for f in audit.findings if f["law"] == "MD01_srcset_aspect"]
    assert md01 == []
    md04 = [f for f in audit.findings if f["law"] == "MD04_declared_upscale"]
    assert len(md04) == 1
    assert audit.deferred_w113 == 1


def test_md01_unreadable_candidate_counted(tmp_path):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    page(tmp_path, "p.html",
         '<img src="s.png" width="800" height="400" '
         'srcset="https://cdn.example/x.png 2x, https://cdn.example/y.png">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert audit.findings == []
    assert audit.unjudgeable["candidate_external_or_data"] == 2


# ---------- MD02 cross-page parity ----------

def test_md02_mode_wins(tmp_path):
    write(tmp_path, "a.png", lambda: png_bytes(900, 560))
    page(tmp_path, "p1.html", '<img src="a.png" width="900" height="560">')
    page(tmp_path, "p2.html", '<img src="a.png" width="900" height="560">')
    page(tmp_path, "p3.html", '<img src="a.png" width="900" height="700">')
    audit = m.audit_root(str(tmp_path))
    hits = [f for f in audit.findings if f["law"] == "MD02_cross_page_aspect"]
    assert len(hits) == 1
    assert hits[0]["file"] == "p3.html"
    assert "9/7" in hits[0]["detail"] or "1.2857" in hits[0]["detail"]


def test_md02_identical_pages_clean(tmp_path):
    write(tmp_path, "a.png", lambda: png_bytes(900, 560))
    for name in ("p1.html", "p2.html"):
        page(tmp_path, name, '<img src="a.png" width="900" height="560">')
    assert m.audit_root(str(tmp_path)).findings == []


# ---------- MD04 upscale ----------

def test_md04_upscale(tmp_path):
    write(tmp_path, "a.png", lambda: png_bytes(800, 400))
    page(tmp_path, "p.html",
         '<img src="a.png" width="1600" height="800" srcset="a.png">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    hits = [f for f in audit.findings if f["law"] == "MD04_declared_upscale"]
    assert len(hits) == 1


def test_md04_exact_fit_clean(tmp_path):
    write(tmp_path, "a.png", lambda: png_bytes(800, 400))
    page(tmp_path, "p.html", '<img src="a.png" width="800" height="400">')
    assert m.audit_files([str(tmp_path / "p.html")]).findings == []


# ---------- MD03 video boxes ----------

def test_md03_poster_vs_canvas(tmp_path):
    write(tmp_path, "clip.mp4", mk_mp4(0, 1280, 720))
    write(tmp_path, "bad.png", lambda: png_bytes(800, 600))
    page(tmp_path, "p.html",
         '<video poster="bad.png"><source src="clip.mp4"></video>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    hits = [f for f in audit.findings if f["law"] == "MD03_video_box"]
    assert len(hits) == 1
    assert "bad.png" in hits[0]["detail"]


def test_md03_matching_poster_clean(tmp_path):
    write(tmp_path, "clip.mp4", mk_mp4(0, 1280, 720))
    write(tmp_path, "post.png", lambda: png_bytes(640, 360))
    page(tmp_path, "p.html",
         '<video poster="post.png" width="640" height="360">'
         '<source src="clip.mp4"></video>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert [f for f in audit.findings
            if f["law"] == "MD03_video_box"] == []


def test_md03_declared_vs_canvas(tmp_path):
    write(tmp_path, "clip.mp4", mk_mp4(0, 1280, 720))
    page(tmp_path, "p.html",
         '<video src="clip.mp4" width="800" height="600"></video>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert any(f["law"] == "MD03_video_box" for f in audit.findings)


def test_md03_unparsable_canvas_unjudgeable(tmp_path):
    write(tmp_path, "clip.mp4", b"junkjunkjunk")
    write(tmp_path, "post.png", lambda: png_bytes(640, 360))
    page(tmp_path, "p.html",
         '<video poster="post.png"><source src="clip.mp4"></video>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert audit.findings == []
    assert audit.unjudgeable["video_header_unparsable"] >= 1


# ---------- MD06 picture integrity ----------

def test_md06_img_without_src(tmp_path):
    page(tmp_path, "p.html",
         '<picture><source srcset="a.png">'
         '<img width="800" height="400"></picture>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert any(f["law"] == "MD06_picture_src_absent"
               for f in audit.findings)


def test_md06_empty_picture(tmp_path):
    page(tmp_path, "p.html",
         '<picture><source srcset="a.png"></picture>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert any(f["law"] == "MD06_picture_src_absent"
               for f in audit.findings)


def test_md06_lone_img_no_src_deferred(tmp_path):
    # outside <picture> a src-less img is counted unjudgeable, not MD06
    page(tmp_path, "p.html", '<img width="800" height="400">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert audit.findings == []
    assert audit.unjudgeable["bound_src_absent"] == 1


# ---------- MD07 video without ratio ----------

def test_md07_video_no_ratio(tmp_path):
    write(tmp_path, "clip.mp4", b"junkjunkjunk")
    page(tmp_path, "p.html", '<video src="clip.mp4"></video>')
    audit = m.audit_files([str(tmp_path / "p.html")])
    hits = [f for f in audit.findings if f["law"] == "MD07_video_no_ratio"]
    assert len(hits) == 1
    assert "provable canvas" in hits[0]["detail"]
    assert audit.unjudgeable["video_header_unparsable"] == 1


# ---------- AD1 unjudgeable classes ----------

def test_external_and_data_srcs_unjudgeable(tmp_path):
    page(tmp_path, "p.html",
         '<img src="https://cdn.example/a.png" width="800" height="400">'
         '<img src="data:image/png;base64,AAAA" width="800" height="400">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert audit.findings == []
    assert audit.unjudgeable["bound_external_or_data"] == 2


def test_missing_asset_unjudgeable(tmp_path):
    page(tmp_path, "p.html",
         '<img src="gone.png" width="800" height="400" srcset="gone2.png">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert audit.findings == []
    assert audit.unjudgeable["bound_asset_missing"] >= 1


def test_path_escape_never_read(tmp_path, monkeypatch):
    (tmp_path / "p.html").write_text('<img src="../secret.png" '
                                     'width="10" height="10" '
                                     'srcset="../secret.png">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    assert audit.findings == []
    assert audit.unjudgeable["bound_path_escapes_root"] >= 1
    real = m.dims_of
    def guard(path):
        assert "/secret.png" not in path
        return real(path)
    monkeypatch.setattr(m, "dims_of", guard)
    m.audit_files([str(tmp_path / "p.html")])


# ---------- API / outputs ----------

def test_root_mode(tmp_path):
    write(tmp_path, "a.png", lambda: png_bytes(800, 400))
    page(tmp_path, "p.html", '<img src="a.png" width="800" height="400">')
    audit = m.audit_root(str(tmp_path))
    assert audit.count_pages == 1 and audit.findings == []


def test_summary_keys(tmp_path):
    page(tmp_path, "p.html", '<img src="x.png" width="10" height="10">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    s = m.summary(audit, "files", 0.05)
    for k in ("schema", "version", "mode", "tol", "pages", "imgs",
              "videos", "srcset_candidates", "deferred_w113_plain_src",
              "unjudgeable", "by_law", "errors", "clean"):
        assert k in s, k
    assert s["schema"] == "l3-portfolio/mm2-dim-par/v1"


def test_to_json_roundtrip(tmp_path):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "w.png", lambda: png_bytes(1200, 400))
    page(tmp_path, "p.html",
         '<img src="s.png" width="800" height="400" srcset="w.png 2x">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    doc = json.loads(m.to_json(audit, "files", 0.05))
    assert doc["errors"] == 1
    assert doc["findings"][0]["law"] == "MD01_srcset_aspect"
    assert isinstance(doc["findings"][0]["line"], int)


def test_render_md(tmp_path):
    audit = m.Audit(None, 0.05)
    text = m.render_md(audit, "files", 0.05)
    assert "No findings" in text
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "w.png", lambda: png_bytes(1200, 400))
    page(tmp_path, "p.html",
         '<img src="s.png" width="800" height="400" srcset="w.png 2x">')
    audit = m.audit_files([str(tmp_path / "p.html")])
    text = m.render_md(audit, "files", 0.05)
    assert "MD01_srcset_aspect" in text


def test_deterministic_sort(tmp_path):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "w.png", lambda: png_bytes(1200, 400))
    write(tmp_path, "v.png", lambda: png_bytes(1500, 500))
    page(tmp_path, "z.html",
         '<img src="s.png" width="800" height="400" srcset="w.png 2x">'
         '<img src="s.png" width="800" height="400" srcset="v.png 2x">')
    page(tmp_path, "a.html",
         '<img src="s.png" width="800" height="400" srcset="w.png 2x">')
    one = m.audit_root(str(tmp_path)).findings
    two = m.audit_root(str(tmp_path)).findings
    assert one == two
    assert [f["file"] for f in one] == sorted(f["file"] for f in one)


# ---------- CLI ----------

def run_cli(tmp_path, argv):
    import sys
    old = sys.argv
    sys.argv = ["mm2_dim_par_q38.py"] + argv
    try:
        return m.main()
    finally:
        sys.argv = old


def test_cli_rc0_clean(tmp_path, capsys):
    write(tmp_path, "a.png", lambda: png_bytes(800, 400))
    page(tmp_path, "p.html", '<img src="a.png" width="800" height="400">')
    assert run_cli(tmp_path, [str(tmp_path)]) == 0


def test_cli_rc1_errors(tmp_path, capsys):
    write(tmp_path, "s.png", lambda: png_bytes(800, 400))
    write(tmp_path, "w.png", lambda: png_bytes(1200, 400))
    page(tmp_path, "p.html",
         '<img src="s.png" width="800" height="400" srcset="w.png 2x">')
    assert run_cli(tmp_path, [str(tmp_path)]) == 1


def test_cli_rc2_bad_tol(tmp_path):
    assert run_cli(tmp_path, [str(tmp_path), "--tol", "0"]) == 2
    assert run_cli(tmp_path, [str(tmp_path), "--tol", "1"]) == 2
    with pytest.raises(SystemExit) as e:
        run_cli(tmp_path, [str(tmp_path), "--tol", "x"])
    assert e.value.code == 2


def test_cli_rc2_paths_with_root(tmp_path):
    assert run_cli(tmp_path, [str(tmp_path), "--root", str(tmp_path)]) == 2


def test_cli_rc2_banned_root():
    assert run_cli(None, ["/home/jonathon/ZWork"]) == 2
    assert run_cli(None, ["/home/jonathon/Probate/x"]) == 2


def test_cli_rc2_missing_file(tmp_path):
    assert run_cli(tmp_path, [str(tmp_path / "nope.html")]) == 2


def test_cli_json_and_strict(tmp_path, capsys):
    page(tmp_path, "p.html", '<img src="gone.png" width="1" height="1">')
    assert run_cli(tmp_path, [str(tmp_path), "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["unjudgeable"]["bound_asset_missing"] == 1
    assert run_cli(tmp_path, [str(tmp_path), "--strict"]) == 1
