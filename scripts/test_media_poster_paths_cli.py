#!/usr/bin/env python3
"""Offline tests for media_poster_paths_cli.py (W474).

tmp_path fixtures only — no network, no real site, no mtime/clock in
assertions. CLI invoked in-process (module import) for payload-level law
checks; subprocess for exit-code / flag behaviour.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("media_poster_paths_cli.py")


def site(tmp_path: Path, pages: dict[str, str], manifest=None,
         files: dict[str, bytes] | None = None, manifest_files=True) -> Path:
    root = tmp_path / "site"
    for rel, html in pages.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    for rel, data in (files or {}).items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    mv = root / "media" / "videos"
    mv.mkdir(parents=True, exist_ok=True)
    mv.joinpath("manifest.json").write_text(
        json.dumps(manifest if manifest is not None else
                   [{"slug": "s1", "mp4": "v1.mp4", "poster": "v1.webp"}]),
        encoding="utf-8")
    if manifest is None and manifest_files:
        (mv / "v1.mp4").write_bytes(b"M")
        (mv / "v1.webp").write_bytes(b"P")
    return root


def run(root: Path, *args) -> dict:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--json", *args],
        capture_output=True, text=True)
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(proc.stdout)


def codes(payload: dict) -> list[str]:
    return [f["code"] for f in payload["findings"]]


# ---------- M1 poster absent -----------------------------------------------

def test_m1_video_without_poster_attribute(tmp_path):
    root = site(tmp_path, {"index.html": '<video src="a.mp4"></video>'},
                files={"a.mp4": b"x"})
    p = run(root)
    m1 = [f for f in p["findings"] if f["code"] == "M1_poster_absent"]
    assert len(m1) == 1 and m1[0]["why"] == "attribute_missing"
    assert p["stats"]["videos"] == 1


def test_m1_empty_poster_value(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="  " src="a.mp4"></video>'},
                files={"a.mp4": b"x"})
    m1 = [f for f in run(root)["findings"] if f["code"] == "M1_poster_absent"]
    assert m1[0]["why"] == "attribute_empty"


def test_poster_present_no_m1(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="p.webp" src="a.mp4">'},
                files={"a.mp4": b"x", "p.webp": b"RIFF"})
    assert "M1_poster_absent" not in codes(run(root))


# ---------- M2 missing files ------------------------------------------------

def test_m2_page_poster_missing(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="gone.webp">'})
    p = run(root)
    assert "M2_media_missing" in codes(p)
    assert any(f["where"] == "i.html" for f in p["findings"]
               if f["code"] == "M2_media_missing")


def test_m2_manifest_missing_files(tmp_path):
    root = site(tmp_path, {"i.html": "<html></html>"}, manifest_files=False)
    p = run(root)
    misses = [f for f in p["findings"] if f["code"] == "M2_media_missing"]
    assert {f["where"] for f in misses} == {"manifest:s1"}
    assert p["stats"]["errors"] == 2  # poster + mp4


def test_m2_manifest_resolves_against_manifest_dir(tmp_path):
    """Bare filenames in the manifest resolve next to the manifest, NOT the
    site root — the regression this wave must not ship with."""
    root = site(tmp_path, {"i.html": "<html></html>"}, files={
        "media/videos/v1.mp4": b"M", "media/videos/v1.webp": b"P"})
    assert "M2_media_missing" not in codes(run(root))


# ---------- M3 unparseable ---------------------------------------------------

def test_m3_ref_without_basename(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="?v=2">'})
    assert "M3_ref_unparseable" in codes(run(root))


# ---------- M4 case drift -----------------------------------------------------

def test_m4_case_drift(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="Poster.webp">'},
                files={"poster.webp": b"P"})
    p = run(root)
    m4 = [f for f in p["findings"] if f["code"] == "M4_case_drift"]
    assert len(m4) == 1 and m4[0]["actual"] == "poster.webp"
    assert "M2_media_missing" not in codes(p)
    # the case-matched file still gets hashed
    assert "poster.webp" in p["file_sha256"]


def test_m4_no_twin_is_m2(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="nope.webp">'},
                files={"other.webp": b"O"})
    p = run(root)
    assert "M4_case_drift" not in codes(p) and "M2_media_missing" in codes(p)


# ---------- M5 form taxonomy ---------------------------------------------------

def test_m5_upward_inside_site(tmp_path):
    root = site(tmp_path, {
        "case-studies/p.html": '<video poster="../media/videos/v1.webp">',
    }, files={"media/videos/v1.webp": b"P"})
    p = run(root)
    m5 = [f for f in p["findings"] if f["code"] == "M5_upward_ref"]
    assert len(m5) == 1 and m5[0]["where"] == "case-studies/p.html"
    assert p["forms"]["upward"] == 1
    # still resolves -> no M2
    assert "M2_media_missing" not in codes(p)


def test_m5_above_site_is_error(tmp_path):
    root = site(tmp_path, {
        "deep/p.html": '<video poster="../../../outside.webp">'})
    (tmp_path / "outside.webp").write_bytes(b"X")
    p = run(root)
    m5 = [f for f in p["findings"] if f["code"] == "M5_above_site"]
    assert len(m5) == 1 and m5[0]["severity"] == "error"
    # unresolvable above-site ref must NOT also be reported as M2
    assert "M2_media_missing" not in codes(p)


def test_site_root_form_resolves(tmp_path):
    root = site(tmp_path, {'sub/p.html': '<video poster="/media/v.webp">'},
                files={"media/v.webp": b"P"})
    p = run(root)
    assert p["forms"]["site_root"] == 1
    assert "M2_media_missing" not in codes(p)


def test_external_refs_skipped(tmp_path):
    root = site(tmp_path, {
        'i.html': '<video poster="https://cdn/x.webp" src="data:video/mp4;base64,AA==">'})
    p = run(root)
    assert p["forms"]["external"] == 2
    assert not [f for f in p["findings"]
                if f["code"] in ("M2_media_missing", "M4_case_drift",
                                 "M5_above_site", "M5_upward_ref")]


# ---------- M6 bytes stale -------------------------------------------------------

def test_m6_stale_and_fresh(tmp_path):
    root = site(tmp_path, {"i.html": "<html></html>"}, manifest=[
        {"slug": "a", "mp4": "a.mp4", "mp4_bytes": 999, "poster": "a.webp",
         "poster_bytes": 1},
    ], files={"media/videos/a.mp4": b"12345", "media/videos/a.webp": b"x"})
    p = run(root)
    m6 = [f for f in p["findings"] if f["code"] == "M6_bytes_stale"]
    assert len(m6) == 1 and m6[0]["field"] == "mp4_bytes"


def test_m6_absent_claim_ok(tmp_path):
    root = site(tmp_path, {"i.html": "<html></html>"}, files={
        "media/videos/v1.mp4": b"x", "media/videos/v1.webp": b"y"})
    assert "M6_bytes_stale" not in codes(run(root))


# ---------- M7 stem mismatch --------------------------------------------------------

def test_m7_stem_mismatch(tmp_path):
    root = site(tmp_path, {"i.html": "<html></html>"}, manifest=[
        {"slug": "a", "mp4": "clip.mp4", "poster": "thumb.webp"},
    ], files={"media/videos/clip.mp4": b"x", "media/videos/thumb.webp": b"y"})
    m7 = [f for f in run(root)["findings"] if f["code"] == "M7_stem_mismatch"]
    assert len(m7) == 1 and m7[0]["where"] == "manifest:a"


# ---------- M8 duplicate bytes --------------------------------------------------------

def test_m8_duplicate_hash(tmp_path):
    same = b"IDENTICAL-POSTER-BYTES"
    root = site(tmp_path, {
        'a.html': '<video poster="p1.webp">',
        'b.html': '<video poster="p2.webp">',
    }, files={"p1.webp": same, "p2.webp": same})
    p = run(root)
    assert p["stats"]["duplicate_groups"] == 1
    g = p["duplicate_groups"][0]
    assert g["files"] == ["p1.webp", "p2.webp"]
    assert g["sha256"] == hashlib.sha256(same).hexdigest()
    m8 = [f for f in p["findings"] if f["code"] == "M8_duplicate_bytes"]
    assert len(m8) == 1 and m8[0]["severity"] == "warn"


def test_m8_upward_ref_not_fake_duplicate(tmp_path):
    """case-studies/../media/x.webp and manifest media/x.webp are ONE file;
    unnormalised keys once reported 12 phantom dup groups on the live site."""
    root = site(tmp_path, {
        "case-studies/p.html": '<video poster="../media/videos/v1.webp">'},
        files={"media/videos/v1.mp4": b"M", "media/videos/v1.webp": b"P"})
    p = run(root)
    assert p["stats"]["duplicate_groups"] == 0
    assert list(p["file_sha256"]) == ["media/videos/v1.mp4",
                                      "media/videos/v1.webp"]


def test_m8_skip_hash_suppresses(tmp_path):
    same = b"SAME"
    root = site(tmp_path, {
        'a.html': '<video poster="p1.webp">', 'b.html': '<video poster="p2.webp">'},
        files={"p1.webp": same, "p2.webp": same}, manifest_files=False)
    p = run(root, "--skip-hash")
    assert p["stats"]["duplicate_groups"] == 0 and p["file_sha256"] == {}
    assert "M8_duplicate_bytes" not in codes(p)
    # M2..M7 still run with --skip-hash
    assert p["stats"]["media_refs_checked"] == 4  # 2 pages + 2 manifest refs


def test_m8_dedup_same_ref_counted_once(tmp_path):
    """Two pages referencing the SAME file: one hash entry, no dup group."""
    root = site(tmp_path, {
        'a.html': '<video poster="p.webp">', 'b.html': '<video poster="p.webp">'},
        files={"p.webp": b"ONE"}, manifest_files=False)
    p = run(root)
    assert list(p["file_sha256"]) == ["p.webp"]
    assert p["stats"]["duplicate_groups"] == 0


# ---------- M9 html mp4s vs manifest -----------------------------------------------------

def test_m9_unmanifested_mp4(tmp_path):
    root = site(tmp_path, {
        'i.html': '<video poster="p.webp" src="media/videos/extra.mp4">',
        'j.html': '<video><source src="media/videos/extra.mp4" type="video/mp4">'},
        files={"p.webp": b"P", "media/videos/extra.mp4": b"V"})
    p = run(root)
    m9 = [f for f in p["findings"] if f["code"] == "M9_mp4_unmanifested"]
    assert len(m9) == 1 and m9[0]["mp4"] == "extra.mp4"  # 2 refs -> 1 finding

def test_m9_manifest_only_no_html_finding(tmp_path):
    root = site(tmp_path, {"i.html": "<html></html>"}, files={
        "media/videos/v1.mp4": b"M", "media/videos/v1.webp": b"P"})
    assert "M9_mp4_unmanifested" not in codes(run(root))


def test_m9_query_and_case_normalised(tmp_path):
    root = site(tmp_path, {
        'i.html': '<video src="media/videos/V1.MP4?v=3">'}, manifest=[
            {"slug": "s1", "mp4": "v1.mp4", "poster": "v1.webp"}], files={
            "media/videos/V1.MP4": b"M", "media/videos/v1.webp": b"P"})
    assert "M9_mp4_unmanifested" not in codes(run(root))


# ---------- source tags & attribute forms ----------------------------------------------

def test_source_tag_poster_and_src(tmp_path):
    """<source poster> is non-conforming but player-honoured: disk-checked,
    yet a video without its own poster still raises M1."""
    root = site(tmp_path, {
        'i.html': '<video><source src="m.mp4" poster="gone.webp"></video>'},
        files={"m.mp4": b"M"}, manifest_files=False)
    p = run(root)
    refs = {f.get("ref") for f in p["findings"] if f["code"] == "M2_media_missing"}
    assert "gone.webp" in refs and "m.mp4" not in refs
    assert any(f["code"] == "M1_poster_absent" for f in p["findings"])


def test_bare_unquoted_attr(tmp_path):
    root = site(tmp_path, {"i.html": "<video poster=p.webp src=m.mp4>"},
                files={"m.mp4": b"M", "p.webp": b"P"})
    p = run(root)
    assert p["stats"]["videos"] == 1
    assert "M1_poster_absent" not in codes(p) and "M2_media_missing" not in codes(p)


def test_multiple_videos_per_page(tmp_path):
    root = site(tmp_path, {
        'i.html': '<video poster="a.webp"></video><video poster="b.webp"></video>'},
        files={"a.webp": b"A", "b.webp": b"B"})
    assert run(root)["stats"]["videos"] == 2


# ---------- exit codes / flags -------------------------------------------------------------

def test_rc0_warnings_only(tmp_path):
    root = site(tmp_path, {'i.html': '<video>'})  # M1 warn only
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True, text=True)
    assert proc.returncode == 0
    assert "## Warnings" in proc.stdout


def test_rc1_errors_and_strict(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="gone.webp">'})
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True, text=True)
    assert proc.returncode == 1
    root2 = site(tmp_path / "b", {'i.html': '<video>'})  # M1 warn only
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root2), "--strict"],
        capture_output=True, text=True)
    assert proc.returncode == 1


def test_rc2_input_laws(tmp_path):
    missing = tmp_path / "nope"
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "readme.txt").write_text("x")
    badman = tmp_path / "badman"
    badman.mkdir()
    badman.joinpath("index.html").write_text("<video>")
    (badman / "media").mkdir()
    (badman / "media" / "videos").mkdir()
    (badman / "media" / "videos" / "manifest.json").write_text('{"not": "a list"}')
    for argv in (["--root", str(missing)], ["--root", str(empty / "readme.txt")],
                 ["--root", str(empty)], ["--root", str(badman)]):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), *argv], capture_output=True, text=True)
        assert proc.returncode == 2, argv


def test_out_writes_markdown(tmp_path):
    root = site(tmp_path, {'i.html': '<video poster="gone.webp">'})
    out = tmp_path / "report.md"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root),
         "--out", str(out)], capture_output=True, text=True)
    assert proc.returncode == 1
    assert out.read_text(encoding="utf-8") == proc.stdout
    assert out.read_text(encoding="utf-8").startswith("# Video media paths")


def test_deterministic_reruns(tmp_path):
    same = b"DUP"
    root = site(tmp_path, {
        'a.html': '<video poster="p1.webp" src="x.mp4">',
        'b.html': '<video poster="p2.webp">',
    }, files={"p1.webp": same, "p2.webp": same})
    p1 = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                         "--json"], capture_output=True, text=True).stdout
    p2 = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                         "--json"], capture_output=True, text=True).stdout
    assert p1 == p2
