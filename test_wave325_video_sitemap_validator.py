#!/usr/bin/env python3
"""W325 — video sitemap XML schema & URL parity validator: 6 pins.

L1 fail-closed (missing sitemap / malformed XML / missing manifest)
L2 exact fixture census (5 planted findings, coverage 5/5, rc 2)
L3 duration tolerance boundary + orphan + disk laws
L4 Markdown shape + JSON schema
L5 determinism (byte-identical re-run)
L6 real-sitemap dogfood rc=0 + cwd independence
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLI = ROOT / "scripts" / "check_video_sitemap.py"
FIX = ROOT / "fixtures" / "sitemap"


def run_cli(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        cwd=str(cwd), capture_output=True, text=True,
    )


def fixture_args(*extra: str, **over: str) -> list[str]:
    a = {
        "--sitemap": str(FIX / "sitemap.xml"),
        "--manifest": str(FIX / "manifest.json"),
        "--site-root": str(FIX / "site"),
    }
    a.update(over)
    out: list[str] = list(extra)
    for k, v in a.items():
        out += [k, v]
    return out


def test_l1_fail_closed(tmp_path: Path) -> None:
    # missing sitemap
    p = run_cli(*fixture_args(**{"--sitemap": str(tmp_path / "nope.xml")}))
    assert p.returncode == 2
    assert "missing_sitemap" in p.stdout
    # malformed XML
    bad = tmp_path / "bad.xml"
    bad.write_text("<urlset><url>", encoding="utf-8")
    p = run_cli(*fixture_args(**{"--sitemap": str(bad)}))
    assert p.returncode == 2
    assert "malformed_xml" in p.stdout
    # missing manifest
    p = run_cli(*fixture_args(**{"--manifest": str(tmp_path / "nope.json")}))
    assert p.returncode == 2
    assert "missing_manifest" in p.stdout


def test_l2_fixture_census() -> None:
    p = run_cli(*fixture_args("--json"))
    assert p.returncode == 2, p.stdout
    r = json.loads(p.stdout)
    assert r["schema"] == "l3-portfolio/video-sitemap-validator/v1"
    codes = sorted(f["code"] for f in r["findings"])
    assert codes == [
        "duration_mismatch",
        "duration_unparsable",
        "loc_file_missing",
        "orphan_sitemap_entry",
        "title_empty",
    ], codes
    assert r["coverage"] == "5/5"
    assert r["video_entries"] == 6
    assert r["manifest_entries"] == 5
    assert not r["fatal"]


def test_l3_duration_boundary_and_laws(tmp_path: Path) -> None:
    site = FIX / "site"
    man = json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))
    only_a = [m for m in man if m["slug"] == "a-clean"]

    def sitemap_with(dur: str) -> Path:
        sp = tmp_path / f"sm-{dur.replace('.', '_')}.xml"
        sp.write_text(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">'
            "<url><loc>https://x.example/a.html</loc><video:video>"
            "<video:thumbnail_loc>https://x.example/media/videos/a-clean.webp"
            "</video:thumbnail_loc><video:title>T</video:title>"
            "<video:content_loc>https://x.example/media/videos/a-clean.mp4"
            "</video:content_loc>"
            f"<video:duration>{dur}</video:duration>"
            "</video:video></url></urlset>",
            encoding="utf-8",
        )
        return sp

    mpath = tmp_path / "manifest.json"
    mpath.write_text(json.dumps(only_a), encoding="utf-8")

    # 0.5 s off -> within 0.51 tolerance -> clean
    p = run_cli("--sitemap", str(sitemap_with("30.5")), "--manifest", str(mpath),
                "--site-root", str(site), "--json")
    assert p.returncode == 0, p.stdout
    assert json.loads(p.stdout)["findings"] == []
    # 0.6 s off -> over tolerance -> duration_mismatch
    p = run_cli("--sitemap", str(sitemap_with("30.6")), "--manifest", str(mpath),
                "--site-root", str(site), "--json")
    assert p.returncode == 2
    codes = [f["code"] for f in json.loads(p.stdout)["findings"]]
    assert codes == ["duration_mismatch"], codes
    # ISO-8601 PT30S parses to 30.0 -> clean
    p = run_cli("--sitemap", str(sitemap_with("PT30S")), "--manifest", str(mpath),
                "--site-root", str(site), "--json")
    assert p.returncode == 0, p.stdout


def test_l4_md_shape_and_json_schema() -> None:
    p = run_cli(*fixture_args())
    assert p.returncode == 2
    md = p.stdout
    for needle in (
        "# Video sitemap schema & URL parity audit",
        "`l3-portfolio/video-sitemap-validator/v1`",
        "## Findings",
        "## Summary",
        "| # | code | slug | detail |",
        "**Coverage:** 5/5",
        "**Status:** FINDINGS (rc 2)",
    ):
        assert needle in md, needle
    q = run_cli(*fixture_args("--json"))
    r = json.loads(q.stdout)
    for key in ("schema", "sitemap", "manifest", "url_entries", "video_entries",
                "manifest_entries", "coverage", "duration_tol_s", "findings",
                "codes", "fatal"):
        assert key in r, key
    assert r["duration_tol_s"] == 0.51


def test_l5_determinism() -> None:
    a = run_cli(*fixture_args())
    b = run_cli(*fixture_args())
    assert a.stdout == b.stdout
    ja = run_cli(*fixture_args("--json"))
    jb = run_cli(*fixture_args("--json"))
    assert ja.stdout == jb.stdout
    assert "2026-" not in a.stdout  # no timestamps -> deterministic


def test_l6_real_dogfood_and_cwd_independence(tmp_path: Path) -> None:
    # real sitemap + real manifest + real site root, from the repo root
    p = run_cli("--json")
    assert p.returncode == 0, p.stdout
    r = json.loads(p.stdout)
    assert r["video_entries"] == 14
    assert r["manifest_entries"] == 14
    assert r["coverage"] == "14/14"
    assert r["findings"] == []
    # cwd independence: absolute args from an unrelated cwd -> identical bytes
    q = run_cli(*fixture_args(), cwd=tmp_path)
    assert q.returncode == 2
    assert q.stdout == run_cli(*fixture_args()).stdout