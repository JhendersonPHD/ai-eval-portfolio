#!/usr/bin/env python3
"""W347 pins for tools/video_poster_budget.py (JSON->MD video-poster budget CLI).

Spec under test: ``l3-portfolio/video-poster-budget/v1`` — budgets grounded in
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md (1280x720 · h264/yuv420p ·
+faststart · 30.0s +/-0.5 · mp4 < 1.2 MiB · poster <= 64 KiB · bitrate <=
640 kbps) + A1 near-budget advisory + E0/R0 fail-closed laws.

16 pins: P1 clean · P2/P3 B1 dims · P4 B2 codecs · P5 B3 faststart · P6 B4
duration (+tolerance pass) · P7 B5 boundaries (strict-< mp4 vs <= poster) ·
P8 B6 bitrate · P9 A1 near-budget rc-neutral · P10 E0 incomplete · P11
determinism/sort · P12 R0 IO/rc-2 · P13 --md artifacts · P14 --json/--quiet ·
P15 empty manifest · P16 A1+B5 split on one entry.

Isolated importlib binding (repo convention: never bind sys.path);
``video_poster_budget_w347`` unique across the tree.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "video_poster_budget.py"
EXAMPLE = REPO / "tools" / "video_poster_budget_example.json"


def _load():
    spec = importlib.util.spec_from_file_location("video_poster_budget_w347",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()


def _entry(vid="v1", **over):
    mp4 = {"file": f"{vid}.mp4", "codec": "h264", "pix_fmt": "yuv420p",
           "width": 1280, "height": 720, "duration_s": 30.0,
           "bytes": 657137, "faststart": True}
    poster = {"file": f"{vid}.webp", "codec": "webp",
              "width": 1280, "height": 720, "bytes": 31400}
    mp4.update(over.get("mp4", {}))
    poster.update(over.get("poster", {}))
    entry = {"id": vid, "mp4": mp4, "poster": poster}
    for k, v in over.items():
        if k in ("id",):
            entry[k] = v
    return entry


def _manifest(*entries):
    return {"videos": list(entries)}


def _kinds(report):
    return sorted(f["kind"] for f in report["findings"])


# P1 clean -> rc 0, zero findings --------------------------------------------
def test_p1_clean():
    r = M.audit_manifest(_manifest(_entry()))
    assert r["findings"] == [] and r["advisories"] == []
    assert r["entries_seen"] == 1 and r["error"] is None


# P2 B1 mp4 dims --------------------------------------------------------------
def test_p2_dim_mp4():
    r = M.audit_manifest(_manifest(_entry(mp4={"width": 1920,
                                               "height": 1080})))
    assert "dim_mp4_unexpected" in _kinds(r)
    assert any(f["law"] == "B1" and "1920x1080" in f["detail"]
               for f in r["findings"])


# P3 B1 poster mismatch --------------------------------------------------------
def test_p3_dim_poster_mismatch():
    r = M.audit_manifest(_manifest(_entry(poster={"width": 640,
                                                  "height": 360})))
    assert "dim_poster_mismatch" in _kinds(r)


# P4 B2 codecs -----------------------------------------------------------------
def test_p4_codecs():
    r = M.audit_manifest(_manifest(_entry(
        mp4={"codec": "vp9", "pix_fmt": "yuv444p"},
        poster={"codec": "jpeg"})))
    kinds = _kinds(r)
    assert "codec_unexpected" in kinds
    assert "pixfmt_unexpected" in kinds
    assert "poster_codec_unexpected" in kinds


# P5 B3 faststart ---------------------------------------------------------------
def test_p5_faststart():
    r = M.audit_manifest(_manifest(_entry(mp4={"faststart": False})))
    assert _kinds(r) == ["faststart_missing"]


# P6 B4 duration + tolerance pass ------------------------------------------------
def test_p6_duration():
    r = M.audit_manifest(_manifest(_entry(mp4={"duration_s": 29.0})))
    assert "duration_off_budget" in _kinds(r)
    ok = M.audit_manifest(_manifest(_entry(mp4={"duration_s": 30.4})))
    assert ok["findings"] == []  # within +/-0.5 tolerance


# P7 B5 boundaries: mp4 strict-<, poster <= --------------------------------------
def test_p7_size_boundaries():
    edge = M.audit_manifest(_manifest(_entry(
        mp4={"bytes": M.MP4_BUDGET_BYTES},          # == budget -> over (< law)
        poster={"bytes": M.POSTER_BUDGET_BYTES})))  # == budget -> ok (<= law)
    kinds = _kinds(edge)
    assert kinds.count("size_over_budget") == 1
    assert any(f["detail"].startswith("mp4 ") for f in edge["findings"])
    under = M.audit_manifest(_manifest(_entry(
        mp4={"bytes": M.MP4_BUDGET_BYTES - 1},
        poster={"bytes": M.POSTER_BUDGET_BYTES + 1})))
    assert kinds.count("size_over_budget") == 1  # now the poster is over
    assert any(f["detail"].startswith("poster ")
               for f in under["findings"])


# P8 B6 bitrate (short fat file) ----------------------------------------------------
def test_p8_bitrate():
    r = M.audit_manifest(_manifest(_entry(
        mp4={"duration_s": 10.2, "bytes": 900000})))
    kinds = _kinds(r)
    assert "bitrate_over_budget" in kinds   # 705,882 bps > 640k cap
    assert "duration_off_budget" in kinds   # B4 also fires (independent laws)


# P9 A1 near-budget is rc-neutral ---------------------------------------------------
def test_p9_near_budget_advisory():
    r = M.audit_manifest(_manifest(_entry(
        mp4={"bytes": 1150000},              # >= 90% of 1.2 MiB
        poster={"bytes": 60000})))           # >= 90% of 64 KiB
    assert r["findings"] == []
    assert len(r["advisories"]) == 2
    assert all(a["law"] == "A1" for a in r["advisories"])


# P10 E0 incomplete entry ------------------------------------------------------------
def test_p10_incomplete():
    e = _entry()
    del e["poster"]
    r = M.audit_manifest(_manifest(e))
    assert "entry_incomplete" in _kinds(r)
    assert any(f["law"] == "E0" and "poster" in f["detail"]
               for f in r["findings"])
    bad = _manifest(_entry())
    bad["videos"] = [{"id": "x", "mp4": {}, "poster": {}}]
    r2 = M.audit_manifest(bad)
    assert r2["findings"]  # missing required sub-keys -> E0 findings


# P11 determinism + sorted findings ----------------------------------------------------
def test_p11_determinism():
    m = _manifest(
        _entry("b", mp4={"faststart": False}, poster={"codec": "jpeg"}),
        _entry("a", mp4={"width": 640, "height": 360}))
    r1 = M.audit_manifest(m)
    r2 = M.audit_manifest(m)
    assert r1 == r2
    keys = [(f["id"], f["law"], f["kind"]) for f in r1["findings"]]
    assert keys == sorted(keys)


# P12 R0 IO + rc-2 laws ------------------------------------------------------------------
def test_p12_io_rc(tmp_path, capsys):
    assert M.main(["--manifest", str(tmp_path / "nope.json"),
                   "--quiet"]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert M.main(["--manifest", str(bad), "--quiet"]) == 2
    notlist = tmp_path / "nl.json"
    notlist.write_text('{"videos": 3}')
    assert M.main(["--manifest", str(notlist), "--quiet"]) == 2
    nonobj = tmp_path / "no.json"
    nonobj.write_text("[1,2]")
    assert M.main(["--manifest", str(nonobj), "--quiet"]) == 2


# P13 --md artifacts -------------------------------------------------------------------------
def test_p13_md(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "REPO", tmp_path)
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(_manifest(_entry())))
    rc = M.main(["--manifest", str(mf), "--md", "--quiet"])
    assert rc == 0
    md = tmp_path / "reports" / "video-poster-budget-audit.md"
    js = tmp_path / "reports" / "video-poster-budget-audit.json"
    assert md.is_file() and js.is_file()
    text = md.read_text(encoding="utf-8")
    assert "# Video-poster codec & size budget audit" in text
    assert "_No findings._" in text
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA


# P14 --json / --quiet -------------------------------------------------------------------------
def test_p14_json_quiet(tmp_path, capsys):
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(_manifest(_entry())))
    assert M.main(["--manifest", str(mf), "--json"]) == 0
    out = capsys.readouterr().out
    rep = json.loads(out)
    assert rep["entries_seen"] == 1
    M.main(["--manifest", str(mf), "--quiet"])
    assert capsys.readouterr().out == ""


# P15 empty manifest ------------------------------------------------------------------------------
def test_p15_empty():
    r = M.audit_manifest({"videos": []})
    assert r["entries_seen"] == 0 and r["findings"] == []


# P16 A1+B5 split on one entry (B5 finding AND A1 bitrate advisory) --------------------------------
def test_p16_split():
    r = M.audit_manifest(_manifest(_entry(mp4={"bytes": 2300000})))
    kinds = _kinds(r)
    assert "size_over_budget" in kinds          # 2.3 MB >= 1.2 MiB
    assert any(a["law"] == "A1" and "bitrate" in a["detail"]
               for a in r["advisories"])        # 613 kbps >= 90% of 640k
    assert "bitrate_over_budget" not in kinds   # 613k < 640k cap


# P17 CLI end-to-end on the shipped example (rc 1, 10 findings, 2 advisories) ------------------------
def test_p17_example_cli():
    proc = subprocess.run([sys.executable, str(TOOL),
                           "--manifest", str(EXAMPLE), "--json"],
                         capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["entries_seen"] == 4
    assert len(rep["findings"]) == 10
    assert len(rep["advisories"]) == 2