#!/usr/bin/env python3
"""Tests for port_sitemap_lastmod_parity_cli (W459). Offline, tmp_path only."""
import importlib.util
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
MODULE = HERE / "port_sitemap_lastmod_parity_cli.py"

spec = importlib.util.spec_from_file_location("pslp", MODULE)
pslp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pslp)

HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n' \
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
TAIL = "</urlset>\n"


def _site(tmp_path, *pages):
    root = tmp_path / "site"
    for rel in pages:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("<!doctype html><title>x</title>", encoding="utf-8")
    return root


def _sitemap(tmp_path, body):
    path = tmp_path / "sitemap.xml"
    path.write_text(HEAD + body + TAIL, encoding="utf-8")
    return path


def _run(root, sitemap, *extra):
    return subprocess.run(
        [sys.executable, str(MODULE), "--root", str(root),
         "--sitemap", str(sitemap), *extra],
        capture_output=True, text=True, check=False)


def test_clean_document_passes_and_matches_inventory(tmp_path):
    root = _site(tmp_path, "index.html", "about/index.html")
    sitemap = _sitemap(tmp_path, (
        "  <url><loc>https://ex.example/index.html</loc>"
        "<lastmod>2026-12-01</lastmod></url>\n"
        "  <url><loc>https://ex.example/about/</loc>"
        "<lastmod>2026-12-02</lastmod></url>\n"))
    proc = _run(root, sitemap, "--md")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "No findings." in proc.stdout
    assert "entries=2 inventory_routes=2 lastmods_judged=2 routes_matched=2" \
        in proc.stdout


def test_duplicate_lastmod_child_is_found_and_fully_validated(tmp_path):
    """Every <lastmod> child is judged; incumbents read only the first."""
    root = _site(tmp_path, "index.html")
    sitemap = _sitemap(tmp_path, (
        "  <url><loc>https://ex.example/index.html</loc>"
        "<lastmod>2026-12-01</lastmod>"
        "<lastmod>2026-13-45</lastmod></url>\n"))
    findings, stats = pslp.audit(sitemap.read_text(encoding="utf-8"),
                                 pslp.load_inventory(root))
    laws = sorted(f["law"] for f in findings)
    assert laws == ["L1", "R1"], findings
    assert stats["lastmods_judged"] == 2
    assert any("2026-13-45" in f["detail"] for f in findings)
    assert _run(root, sitemap).returncode == 1


def test_traversal_and_alias_collision_are_separate_laws(tmp_path):
    root = _site(tmp_path, "index.html", "a/b.html")
    sitemap = _sitemap(tmp_path, (
        "  <url><loc>https://ex.example/../secret.html</loc>"
        "<lastmod>2026-12-01</lastmod></url>\n"
        "  <url><loc>https://ex.example/a/b.html</loc>"
        "<lastmod>2026-12-01</lastmod></url>\n"
        "  <url><loc>https://ex.example/%61/b.html</loc>"
        "<lastmod>2026-12-02</lastmod></url>\n"))
    findings, _ = pslp.audit(sitemap.read_text(encoding="utf-8"),
                             pslp.load_inventory(root))
    laws = sorted(f["law"] for f in findings)
    assert laws == ["R2", "R3", "R4"], findings


def test_calendar_and_time_validity_edges(tmp_path):
    root = _site(tmp_path, "index.html")
    inventory = pslp.load_inventory(root)
    bad = ["2026-02-30", "2026-13-01", "2026-12-01T24:00:00Z",
           "2026-12-01T12:00:00", "2026-12-01T12:00:00+24:00",
           "01/12/2026", "2026-12-1", ""]
    for value in bad:
        assert pslp.parse_lastmod(value) is None, value
    good = {
        "2024-02-29": (2024, 2, 29),
        "2026-12-01T12:00:00Z": (2026, 12, 1),
        "2026-12-01T12:00Z": (2026, 12, 1),
        "2026-12-01T12:00:00.123456-05:00": (2026, 12, 1),
    }
    for value, expected in good.items():
        parsed = pslp.parse_lastmod(value)
        assert parsed is not None, value
        assert (parsed.year, parsed.month, parsed.day) == expected, value
    assert pslp.parse_lastmod("2026-12-01").isoformat() == "2026-12-01"
    findings, _ = pslp.audit(HEAD + TAIL, inventory)
    assert [f["law"] for f in findings] == ["X1"]


def test_fail_closed_inputs_and_json_payload(tmp_path):
    root = _site(tmp_path, "index.html")
    assert _run(root, tmp_path / "nope.xml").returncode == 2
    sitemap = _sitemap(tmp_path, (
        "  <url><loc>https://ex.example/index.html</loc>"
        "<lastmod>2026-12-01</lastmod></url>\n"
        "  <url><loc>https://ex.example/INDEX.HTML</loc>"
        "<lastmod>2026-12-01T00:00:00Z</lastmod></url>\n"))
    out = tmp_path / "report.json"
    proc = _run(root, sitemap, "--strict", "--json", str(out))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema"] == pslp.SCHEMA
    assert payload["advisories"] == 2
    assert sorted(f["law"] for f in payload["findings"]) == ["A1", "A2"]
    assert _run(root, sitemap).returncode == 0
