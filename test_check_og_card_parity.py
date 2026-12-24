"""W258 pins for scripts/check_og_card_parity.py (stdlib, offline, tmp fixtures)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "ogparity", ROOT / "scripts" / "check_og_card_parity.py")
og = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
sys.modules["ogparity"] = og
_spec.loader.exec_module(og)

BASE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta property="og:title" content="T">
%(extra)s
</head><body><h1>T</h1></body></html>"""


def page(tmp: Path, name: str, extra: str) -> Path:
    site = tmp / "site"
    site.mkdir(exist_ok=True)
    (site / name).write_text(BASE % {"extra": extra}, encoding="utf-8")
    return site


def run(site: Path) -> tuple[int, dict]:
    import json
    out = site.parent / "payload.json"
    rc = og.build(["--site", str(site), "--out-json", str(out), "--quiet"])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def test_f1_og_url_missing_is_finding(tmp_path):
    site = page(tmp_path, "a.html",
                '<meta property="og:type" content="website">')
    rc, p = run(site)
    kinds = {f["kind"] for f in p["findings"]}
    assert rc == 1
    assert "og_url_missing" in kinds
    row = next(f for f in p["findings"] if f["kind"] == "og_url_missing")
    assert row["law"] == "F1" and row["page"] == "a.html"
    assert row["severity"] == "finding"


def test_f2_relative_og_url(tmp_path):
    site = page(tmp_path, "b.html",
                '<meta property="og:url" content="/b.html">')
    rc, p = run(site)
    row = next((f for f in p["findings"]
                if f["kind"] == "og_url_not_absolute"), None)
    assert rc == 1 and row is not None and row["law"] == "F2"
    assert row["value"] == "/b.html"


def test_f3_video_group_needs_video_type(tmp_path):
    site = page(tmp_path, "v.html",
                '<meta property="og:type" content="article">'
                '<meta property="og:video" content="https://x/v.mp4">'
                '<meta property="og:video:type" content="video/mp4">')
    rc, p = run(site)
    row = next((f for f in p["findings"]
                if f["kind"] == "video_object_type_mismatch"), None)
    assert rc == 1 and row is not None and row["law"] == "F3"
    assert row["required"] == "og:type=video.*"
    # the right type silences it
    (site / "v.html").write_text(BASE % {"extra": (
        '<meta property="og:url" content="https://x/v.html">'
        '<meta property="og:type" content="video.other">'
        '<meta property="og:video" content="https://x/v.mp4">')},
        encoding="utf-8")
    rc2, p2 = run(site)
    assert not [f for f in p2["findings"]
                if f["kind"] == "video_object_type_mismatch"]
    assert rc2 == 0


def test_f4_f5_card_requirements(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "pl.html").write_text(BASE % {"extra": (
        '<meta property="og:url" content="https://x/pl.html">'
        '<meta name="twitter:card" content="player">')}, encoding="utf-8")
    (site / "ap.html").write_text(BASE % {"extra": (
        '<meta property="og:url" content="https://x/ap.html">'
        '<meta name="twitter:card" content="app">')}, encoding="utf-8")
    rc, p = run(site)
    kinds = {f["kind"] for f in p["findings"]}
    assert rc == 1
    assert "player_card_incomplete" in kinds and "app_card_incomplete" in kinds
    pl = next(f for f in p["findings"] if f["kind"] == "player_card_incomplete")
    assert "twitter:player" in pl["required"]


def test_f6_duplicates_and_advisories(tmp_path):
    site = page(tmp_path, "d.html",
                '<meta property="og:url" content="https://x/d.html">'
                '<meta property="og:url" content="https://x/other.html">'
                '<meta property="og:site_name" content="J">'
                '<meta property="og:site_name" content="J">'
                '<meta name="twitter:site" content="bad">'
                '<meta name="twitter:card" content="summary_large_image">'
                '<meta property="og:image" content="https://x/i.png">')
    rc, p = run(site)
    assert rc == 1
    assert any(f["kind"] == "duplicate_surface_conflict" for f in p["findings"])
    adv = {a["kind"] for a in p["advisories"]}
    assert "duplicate_identical" in adv      # same value -> advisory, not finding
    assert "handle_malformed" in adv         # twitter:site 'bad'
    assert "large_card_without_alt" in adv   # big card, image, no alt
    assert any(a["law"] == "A1" and a["kind"] == "large_card_without_alt"
               for a in p["advisories"])


def test_clean_page_and_fail_closed(tmp_path):
    site = page(tmp_path, "ok.html",
                '<meta property="og:url" content="https://x/ok.html">'
                '<meta property="og:type" content="website">'
                '<meta name="twitter:card" content="summary">')
    rc, p = run(site)
    assert rc == 0 and p["verdict"] == "PASS" and p["findings"] == []
    assert p["stats"]["pages_judged"] == 1
    # vendored/draft trees are skipped by the W293 path law
    (site / "node_modules").mkdir()
    (site / "node_modules" / "junk.html").write_text(
        BASE % {"extra": ""}, encoding="utf-8")
    rc2, p2 = run(site)
    assert rc2 == 0 and p2["stats"]["pages_judged"] == 1
    # fail closed: missing root -> 2
    assert og.build(["--site", str(tmp_path / "nope"), "--quiet"]) == 2
