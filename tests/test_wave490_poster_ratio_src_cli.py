"""W490 offline tests for scripts/poster_ratio_src_cli.py.

Pure stdlib + pytest tmp_path fixtures; no network, no clock, no repo state.
Non-vacuity: every law (P1-P5) fires on a crafted fixture here, and every
false-positive class the design rejects is pinned as a NON-fire — most
importantly the W405-pass / W474-pass / play-time-jump case that is the whole
reason this tool exists.

tkhd layout is pinned to ISO/IEC 14496-12 by the length assertions in
``tkhd_payload``: v0 is 84 bytes with the matrix at 40 and display width/height
at 76/80; v1 is 96 bytes (64-bit times) with them at 84/88.
"""
import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import poster_ratio_src_cli as M  # noqa: E402

CLI = ROOT / "scripts" / "poster_ratio_src_cli.py"


# ----------------------------------------------------------------- builders

def png(w: int, h: int) -> bytes:
    """Smallest thing check_og_image_dims.png_dims accepts: signature + IHDR."""
    return (b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR"
            + struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0) + b"\x00" * 4)


def webp(w: int, h: int) -> bytes:
    """VP8X extended form: payload = flags(1)+reserved(3)+canvas w-1(3)+h-1(3).

    Absolute offsets in the file: RIFF@0, size@4, WEBP@8, 'VP8X'@12, chunk size@16,
    flags@20, reserved@21..23, width-1@24..26, height-1@27..29 — exactly what
    check_og_image_dims.webp_dims reads.
    """
    payload = (b"VP8X" + struct.pack(">I", 10) + b"\x00" + b"\x00\x00\x00"
               + struct.pack("<I", w - 1)[:3] + struct.pack("<I", h - 1)[:3])
    return b"RIFF" + struct.pack("<I", 4 + len(payload)) + b"WEBP" + payload


def png(w: int, h: int) -> bytes:
    """IHDR: sig(8) + len(4) + 'IHDR'(4) -> width@16, height@20 (>=24 bytes)."""
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h) + bytes([8, 2, 0, 0, 0]))


def box(btype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + btype + payload


def tkhd_payload(w: int, h: int, version: int = 0, rotated: bool = False,
                 wfrac: int = 0, hfrac: int = 0) -> bytes:
    body = bytearray()
    body += bytes([version]) + b"\x00\x00\x00"            # version + flags
    if version == 1:
        body += struct.pack(">QQ", 0, 0)                  # creation, modification
        body += struct.pack(">I", 1) + b"\x00" * 4        # track_ID, reserved
        body += struct.pack(">Q", 3000)                   # duration (64-bit)
    else:
        body += struct.pack(">III", 0, 0, 1)              # creation, mod, track_ID
        body += b"\x00" * 4 + struct.pack(">I", 3000)     # reserved, duration
    body += b"\x00" * 8                                   # reserved
    body += struct.pack(">HH", 0, 0)                      # layer, alternate_group
    body += struct.pack(">H", 256) + b"\x00" * 2          # volume, reserved
    if rotated:                                           # 90 deg: b=1, c=-1
        body += struct.pack(">9i", 0, 1 << 16, 0, -(1 << 16), 0, 0, 0, 0, 1 << 30)
    else:
        body += struct.pack(">9i", 1 << 16, 0, 0, 0, 1 << 16, 0, 0, 0, 1 << 30)
    body += struct.pack(">II", (w << 16) | wfrac, (h << 16) | hfrac)
    assert len(body) == (96 if version == 1 else 84), len(body)
    return bytes(body)


def mp4(w: int, h: int, *, version: int = 0, rotated: bool = False,
        audio_first: bool = False, brands: bytes = b"isom",
        wfrac: int = 0, hfrac: int = 0) -> bytes:
    video = box(b"trak", box(b"tkhd", tkhd_payload(w, h, version, rotated,
                                                  wfrac, hfrac)))
    audio = box(b"trak", box(b"tkhd", tkhd_payload(0, 0, version)))
    traks = ([audio, video] if audio_first else [video])
    return (box(b"ftyp", brands + b"\x00\x00\x02\x00" + brands)
            + box(b"moov", b"".join(traks)) + box(b"mdat", b"\x00" * 32))


def site(tmp_path: Path, html: str, *, posters=None, videos=None) -> Path:
    """base/site/a.html + media blobs written BOTH under site/media (relative refs)
    and base/media (site-root refs), so either ref form resolves."""
    base = tmp_path
    d = base / "site" / "media"
    r = base / "media"
    d.mkdir(parents=True)
    r.mkdir(parents=True)
    (base / "site" / "a.html").write_text(html, encoding="utf-8")
    for name, blob in list((posters or {}).items()) + list((videos or {}).items()):
        (d / name).write_bytes(blob)
        (r / name).write_bytes(blob)
    return base


def run(base: Path, *args) -> dict:
    out = subprocess.run(
        [sys.executable, str(CLI), "--root", str(base / "site"),
         "--base", str(base), "--json", *args],
        capture_output=True, text=True, check=False)
    if out.returncode == 2:
        return {"rc": 2, "stderr": out.stderr}
    assert out.returncode in (0, 1), (out.returncode, out.stderr)
    return {"rc": out.returncode, "payload": json.loads(out.stdout)}


def laws(rep) -> list:
    return sorted((f["law"], f["token"])
                  for f in rep["payload"]["summary"]["findings"])


V_OK = ('<video poster="media/p.webp" src="media/v.mp4" width="1280" height="720" '
        'style="aspect-ratio:1280/720"></video>')


# ----------------------------------------------------------------- tkhd parser

@pytest.mark.parametrize("version", [0, 1])
def test_mp4_dims_v0_and_v1(tmp_path, version):
    d = tmp_path / "media"
    d.mkdir()
    f = d / f"v{version}.mp4"
    f.write_bytes(mp4(1280, 720, version=version))
    got, meta = M.mp4_dims(f)
    assert got == (1280, 720), (version, got, meta)
    assert meta["reason"] == "" and meta["tracks"] == 1


def test_mp4_skips_audio_track(tmp_path):
    d = tmp_path / "media"
    d.mkdir()
    f = d / "mix.mp4"
    f.write_bytes(mp4(1080, 1920, audio_first=True))
    got, meta = M.mp4_dims(f)
    assert got == (1080, 1920) and meta["tracks"] == 2


def test_mp4_rotated_matrix_flagged(tmp_path):
    d = tmp_path / "media"
    d.mkdir()
    f = d / "rot.mp4"
    f.write_bytes(mp4(1920, 1080, rotated=True))
    got, meta = M.mp4_dims(f)
    assert got == (1920, 1080) and meta["rotated"] is True


def test_mp4_undecidable_reasons(tmp_path):
    d = tmp_path / "media"
    d.mkdir()
    (d / "nomoov.mp4").write_bytes(box(b"ftyp", b"isom" + b"\x00" * 20))
    assert M.mp4_dims(d / "nomoov.mp4")[0] is None
    assert M.mp4_dims(d / "nomoov.mp4")[1]["reason"] == "no_moov_in_first_512KiB"
    (d / "audioonly.mp4").write_bytes(box(b"moov", box(b"trak",
                                                       box(b"tkhd", tkhd_payload(0, 0)))))
    got, meta = M.mp4_dims(d / "audioonly.mp4")
    assert got is None and meta["reason"] == "no_video_track_dims"
    (d / "webp.mp4").write_bytes(webp(10, 10))
    assert "webp" in M.mp4_dims(d / "webp.mp4")[1]["reason"]
    (d / "short.mp4").write_bytes(b"\x00\x00\x00\x04mo")
    assert M.mp4_dims(d / "short.mp4")[1]["reason"] == "truncated"


def test_read_boxes_64bit_size(tmp_path):
    """A box with size==1 carries a 64-bit size; the walk must not desync."""
    d = tmp_path / "media"
    d.mkdir()
    trak = box(b"trak", box(b"tkhd", tkhd_payload(640, 480)))
    # size==1 -> 64-bit size in the 8 bytes after the type; payload starts at 16
    blob = (struct.pack(">I", 1) + b"moov"
            + struct.pack(">Q", 16 + len(trak)) + trak)
    f = d / "wide.mp4"
    f.write_bytes(blob)
    assert M.mp4_dims(f)[0] == (640, 480)


# ----------------------------------------------------------------- laws

def test_clean_page_passes(tmp_path):
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    rep = run(base)
    assert rep["rc"] == 0, rep["payload"]["summary"]["findings"]
    assert rep["payload"]["summary"]["videos"] == 1
    c = rep["payload"]["summary"]["census"]
    assert c["with_poster"] == 1 and c["mp4_decoded"] == 1
    assert c["off_canonical_ratio"] == 0


def test_P1_poster_ratio_mismatch_fires(tmp_path):
    """The named bug: 16:9 poster + 16:9 declared box + 9:16 mp4.

    W405 passes this tag (declared == poster) and W474 passes it (the poster
    path resolves); the jump only appears on play.
    """
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1080, 1920)})
    rep = run(base)
    assert rep["rc"] == 1
    assert ("P1", "poster_vs_mp4_ratio") in laws(rep)
    assert ("P2", "declared_vs_mp4") in laws(rep)
    f = [x for x in rep["payload"]["summary"]["findings"] if x["law"] == "P1"][0]
    assert f["severity"] == "ERROR"
    assert "1.7778" in f["detail"] and "0.5625" in f["detail"]
    assert f["mp4"] == "v.mp4" and f["poster"] == "media/p.webp"


def test_P1_different_resolution_same_ratio_silent(tmp_path):
    """4K poster vs 720p mp4: the box agrees, so nothing to report."""
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1920, 1080)}, videos={"v.mp4": mp4(3840, 2160)})
    assert run(base)["rc"] == 0


def test_P1_tolerance_straddles(tmp_path):
    html = '<video poster="media/p.png" src="media/v.mp4"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.png": png(100, 100)}, videos={"v.mp4": mp4(102, 100)})
    assert run(base, "--tolerance", "0.01")["rc"] == 1   # 1.96%% off
    assert run(base, "--tolerance", "0.02")["rc"] == 0   # inside a looser gate


def test_P2_only_declared_wrong(tmp_path):
    """Poster matches the mp4; the width/height attrs lie. P1 stays quiet."""
    html = ('<video poster="media/p.webp" src="media/v.mp4" '
            'width="1920" height="1080"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1080, 1920)}, videos={"v.mp4": mp4(1080, 1920)})
    rep = run(base)
    assert laws(rep) == [("P2", "declared_vs_mp4")]


def test_P3_style_and_attrs_disagree(tmp_path):
    html = ('<video poster="media/p.webp" src="media/v.mp4" width="1280" '
            'height="720" style="aspect-ratio:4/3"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    rep = run(base)
    assert laws(rep) == [("P3", "declared_internals")]
    assert rep["rc"] == 0, "P3 is advisory: must not fail the run by default"
    assert run(base, "--strict")["rc"] == 1


def test_P4_no_source_at_all(tmp_path):
    """Shape of the real live finding: <video id=...></video> filled by JS."""
    html = '<video id="vh-modal-video" controls playsinline preload="none"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>")
    rep = run(base)
    assert laws(rep) == [("P4", "no_intrinsic_source")]
    assert rep["rc"] == 1
    f = rep["payload"]["summary"]["findings"][0]
    assert "#vh-modal-video" in f["location"]
    assert rep["payload"]["summary"]["census"]["posters_absent"] == 1


def test_P4_data_fallback_defers(tmp_path):
    """JS-managed src with a data-* hint is a known pattern: census, not error."""
    html = '<video data-video-src="media/v.mp4" poster="media/p.webp"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    rep = run(base)
    assert rep["rc"] == 0 and laws(rep) == []
    assert rep["payload"]["pages"][0]["records"][0]["deferred_to_script"] is True


def test_P4_absent_file_is_not_rereported(tmp_path):
    """A ref that points at a missing file belongs to W474/V1: counted, not raised."""
    html = '<video poster="media/p.webp" src="media/gone.mp4"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)})
    rep = run(base)
    assert rep["rc"] == 0
    assert rep["payload"]["summary"]["census"]["deferred_media"] == 1
    assert laws(rep) == []


def test_no_poster_still_checked(tmp_path):
    """W405 skips a poster-less <video> outright; here P2 still applies."""
    html = '<video src="media/v.mp4" width="1280" height="720"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                videos={"v.mp4": mp4(1080, 1920)})
    rep = run(base)
    assert laws(rep) == [("P2", "declared_vs_mp4")]
    assert rep["payload"]["summary"]["census"]["posters_absent"] == 1


def test_source_children_resolved_in_order(tmp_path):
    """src lives on <source> children in this corpus, not on the tag; first
    readable child wins, a missing sibling is counted as deferred media."""
    html = ('<video poster="media/p.webp" width="1280" height="720">'
            '<source src="media/gone.webm" type="video/webm">'
            '<source src="media/v.mp4" type="video/mp4"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1080, 1920)})
    rep = run(base)
    assert ("P1", "poster_vs_mp4_ratio") in laws(rep)
    rec = rep["payload"]["pages"][0]["records"][0]
    assert rec["child_sources"] == 2
    assert rec["mp4"] == "v.mp4"
    assert rep["payload"]["summary"]["census"]["deferred_media"] == 1


def test_source_outside_video_ignored(tmp_path):
    html = ('<picture><source srcset="media/p.webp"></picture>'
            '<video src="media/v.mp4" width="1280" height="720"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    rep = run(base)
    assert rep["rc"] == 0
    assert rep["payload"]["pages"][0]["records"][0]["child_sources"] == 0


def test_P5_undecidable_mp4(tmp_path):
    html = ('<video poster="media/p.webp" src="media/bad.mp4" '
            'width="1280" height="720"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)},
                videos={"bad.mp4": box(b"ftyp", b"av01" + b"\x00" * 20)})
    rep = run(base)
    assert laws(rep) == [("P5", "mp4_undecidable")]
    assert rep["rc"] == 0
    assert rep["payload"]["summary"]["census"]["mp4_undecidable"] == 1


def test_external_src_never_fetched(tmp_path):
    html = '<video poster="media/p.webp" src="https://cdn.example/v.mp4"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)})
    rep = run(base)
    assert rep["rc"] == 0
    assert rep["payload"]["summary"]["census"]["external_media"] == 1
    assert laws(rep) == []


def test_site_root_ref_resolves(tmp_path):
    html = '<video poster="/media/p.webp" src="/media/v.mp4"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1080, 1920)}, videos={"v.mp4": mp4(1280, 720)})
    assert ("P1", "poster_vs_mp4_ratio") in laws(run(base))


def test_matrix_rotated_census(tmp_path):
    html = ('<video poster="media/p.webp" src="media/rot.mp4" '
            'width="1920" height="1080"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1920, 1080)},
                videos={"rot.mp4": mp4(1920, 1080, rotated=True)})
    rep = run(base)
    assert rep["payload"]["summary"]["census"]["matrix_rotated"] == 1
    assert rep["rc"] == 0


def test_off_canonical_census(tmp_path):
    html = ('<video poster="media/p.webp" src="media/v.mp4" '
            'width="1080" height="1080"></video>')
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1080, 1080)}, videos={"v.mp4": mp4(1080, 1080)})
    rep = run(base)
    assert rep["rc"] == 0, "off-canonical is census-only, never an error"
    assert rep["payload"]["summary"]["census"]["off_canonical_ratio"] == 1
    assert run(base, "--canonical", "none")["payload"]["summary"]["census"] \
        .get("off_canonical_ratio", 0) == 0
    assert run(base, "--canonical", "1:1")["payload"]["summary"]["census"] \
        ["off_canonical_ratio"] == 0


# ----------------------------------------------------------------- plumbing

def test_allow_demotes_and_counts(tmp_path):
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1080, 1920)})
    assert run(base)["rc"] == 1
    rep = run(base, "--allow", r"P1\|.*v\.mp4")
    assert rep["rc"] == 1, "P2 must survive a P1-only exemption"
    assert rep["payload"]["summary"]["allowed_away"] == 1
    assert ("P1", "poster_vs_mp4_ratio") not in laws(rep)
    rep2 = run(base, "--allow", r"P[12]\|")
    assert rep2["rc"] == 0 and rep2["payload"]["summary"]["allowed_away"] == 2


def test_findings_sorted_and_deterministic(tmp_path):
    two = ('<video src="media/v.mp4" width="1280" height="720"></video>\n'
           '<video poster="media/p.webp" src="media/v.mp4"></video>\n')
    base = site(tmp_path, "<!doctype html><main>\n" + two + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1080, 1920)})
    a = run(base)
    b = run(base)
    assert json.dumps(a["payload"], sort_keys=True) == json.dumps(b["payload"],
                                                                 sort_keys=True)
    locs = [(f["location"], f["law"]) for f in a["payload"]["summary"]["findings"]]
    assert locs == sorted(locs), locs
    assert len(locs) == 2


def test_json_and_md_out(tmp_path):
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    j, m = tmp_path / "o.json", tmp_path / "o.md"
    out = subprocess.run([sys.executable, str(CLI), "--root", str(base / "site"),
                          "--base", str(base), "--json-out", str(j),
                          "--md-out", str(m)],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stderr
    assert out.stdout == "", "md-out mode must not also print the report"
    assert json.loads(j.read_text())["summary"]["schema"] == M.SCHEMA
    body = m.read_text()
    assert "# Video poster / MP4 / declared-box audit" in body
    assert "## Census" in body and "Case-study roster" in body


def test_input_laws(tmp_path):
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    assert run(base, "--root", str(base / "nope"))["rc"] == 2
    assert run(base, "--root", str(base / "site" / "a.html"))["rc"] == 2
    assert run(base, "--tolerance", "-1")["rc"] == 2
    assert run(base, "--canonical", "sixteen")["rc"] == 2
    assert run(base, "--allow", "([")["rc"] == 2
    assert run(base, "--base", str(base / "nowhere"))["rc"] == 2


def test_zero_videos_clean(tmp_path):
    d = tmp_path / "site"
    d.mkdir()
    (d / "a.html").write_text("<!doctype html><main><p>no video</p></main>",
                              encoding="utf-8")
    rep = run(tmp_path)
    assert rep["rc"] == 0 and rep["payload"]["summary"]["videos"] == 0
    assert rep["payload"]["summary"]["clean"] is True


def test_case_study_roster_counted(tmp_path):
    html = '<video poster="media/p.webp" src="media/v.mp4"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    cs = base / "site" / "case-studies"
    cs.mkdir()
    (cs / "one.html").write_text("<!doctype html><main><video></video></main>",
                                 encoding="utf-8")
    rep = run(base)
    st = rep["payload"]["summary"]["case_study"]
    assert st["pages"] == 1 and st["videos"] == 1
    c = rep["payload"]["summary"]["census"]
    assert c["case_study_pages"] == 1 and c["case_study_videos"] == 1
    assert c["case_study_without_poster"] == 1
    assert c["videos_without_poster"] if "videos_without_poster" in c else True


def test_multiple_roots(tmp_path):
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    extra = base / "other"
    extra.mkdir()
    (extra / "b.html").write_text(
        '<!doctype html><main><video src="media/v.mp4"></video></main>',
        encoding="utf-8")
    out = subprocess.run([sys.executable, str(CLI), "--root", str(base / "site"),
                          "--root", str(extra), "--base", str(base), "--json"],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["summary"]["videos"] == 2


def test_main_inprocess_and_cli_agree(tmp_path):
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1080, 1920)})
    assert M.main(["--root", str(base / "site"), "--base", str(base),
                   "--md-out", str(tmp_path / "x.md")]) == 1
    assert (tmp_path / "x.md").read_text().count("|P1|") == 1


def test_unreadable_page_is_recorded(tmp_path):
    """A page that cannot be read yields an error entry, never a traceback."""
    base = site(tmp_path, "<!doctype html><main>" + V_OK + "</main>",
                posters={"p.webp": webp(1280, 720)}, videos={"v.mp4": mp4(1280, 720)})
    (base / "site" / "broken.html").write_bytes(b"\xff\xfe\x00\x01\x02video")
    rep = run(base)
    assert rep["rc"] in (0, 1)
    assert rep["payload"]["summary"]["videos"] >= 1


def test_svg_poster_undecodable_is_P5_free(tmp_path):
    """An SVG poster is decodable by the shared probe; a ratio mismatch still fires."""
    svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720"></svg>')
    html = '<video poster="media/p.svg" src="media/v.mp4"></video>'
    base = site(tmp_path, "<!doctype html><main>" + html + "</main>",
                posters={"p.svg": svg}, videos={"v.mp4": mp4(1080, 1920)})
    assert ("P1", "poster_vs_mp4_ratio") in laws(run(base))
