#!/usr/bin/env python3
"""Offline tests for port_video_tag_gate_cli.py (W457).

tmp_path fixtures only: no site/ writes, no network, no clock. Five tests
covering the clean contract, dimension grammar, boolean presence, the
markup<->disk join, and rc/JSON semantics.
"""
from __future__ import annotations

import importlib.util
import json
import struct
from pathlib import Path

CLI = Path(__file__).with_name("port_video_tag_gate_cli.py")
spec = importlib.util.spec_from_file_location("port_video_tag_gate_cli", CLI)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def _png(width: int, height: int) -> bytes:
    """Minimal PNG header carrying the IHDR width/height."""
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + struct.pack(
        ">II", width, height) + b"\x08\x02\x00\x00\x00"


def _write_page(tmp_path: Path, html: str, name: str = "page.html") -> Path:
    page = tmp_path / name
    page.write_text(html, encoding="utf-8")
    return page


def _laws(report: dict) -> list[str]:
    return [f["law"] for p in report["pages"] for f in p["findings"]]


def _run(tmp_path: Path, html: str, extra: list[str] | None = None) -> tuple[int, dict]:
    page = _write_page(tmp_path, html)
    rc = cli.main([str(page), "--json", "--quiet", *(extra or [])])
    # --quiet suppresses stdout; re-run through audit_html for the report.
    report = cli.audit_html(html, str(page), tmp_path, None, 0.02)
    return rc, {"pages": [report]}


def test_clean_block_with_disk_join_is_rc0(tmp_path):
    (tmp_path / "poster.png").write_bytes(_png(1280, 720))
    (tmp_path / "captions.vtt").write_text(
        "WEBVTT\n\n00:00.000 --> 00:01.000\nHello.\n", encoding="utf-8")
    html = (
        '<video width="1280" height="720" poster="poster.png" '
        'playsinline preload="none">'
        '<track kind="captions" src="captions.vtt" srclang="en" '
        'label="English" default></video>')
    rc, report = _run(tmp_path, html)
    assert rc == 0
    assert report["pages"][0]["videos"] == 1
    assert report["pages"][0]["findings"] == []


def test_dimension_grammar_and_half_declared(tmp_path):
    html = (
        '<video width="480px" height="270" poster="x.webp" playsinline>'
        '<track kind="captions" src="c.vtt" srclang="en"></video>'
        '<video width="1280" poster="x.webp" playsinline>'
        '<track kind="captions" src="c.vtt" srclang="en"></video>'
        '<video poster="x.webp" playsinline>'
        '<track kind="captions" src="c.vtt" srclang="en"></video>')
    rc, report = _run(tmp_path, html)
    laws = _laws(report)
    assert rc == 1
    assert laws.count("E4") == 1   # "480px" is not a digit integer
    assert laws.count("E5") == 1   # width only
    assert laws.count("E3") == 1   # neither
    assert cli.is_positive_int("0") is False
    assert cli.is_positive_int("640") is True
    assert cli.is_positive_int("50%") is False


def test_boolean_false_string_and_playsinline(tmp_path):
    html = (
        '<video width="1280" height="720" poster="x.webp" '
        'playsinline="false" muted="false">'
        '<track kind="captions" src="c.vtt" srclang="en"></video>'
        '<video width="1280" height="720" poster="x.webp">'
        '<track kind="captions" src="c.vtt" srclang="en"></video>')
    rc, report = _run(tmp_path, html)
    laws = _laws(report)
    assert rc == 1
    assert laws.count("E11") == 2  # presence is true: both spellings lie
    assert "A2" not in laws         # no autoplay anywhere


def test_disk_join_poster_and_track(tmp_path):
    (tmp_path / "bad.vtt").write_text("WEBVTTX\n\n00:00.000 --> 00:01.000\nHi\n",
                                      encoding="utf-8")
    (tmp_path / "x.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBP")  # non-empty, undecodable -> no A3
    html = (
        '<video width="1280" height="720" poster="missing.webp" playsinline>'
        '<track kind="captions" src="gone.vtt" srclang="en"></video>'
        '<video width="1280" height="720" poster="x.webp" playsinline>'
        '<track kind="captions" src="bad.vtt" srclang="en"></video>'
        '<video width="1280" height="720" poster="https://cdn.example/p.webp" '
        'playsinline><track kind="captions" src="https://cdn.example/c.vtt" '
        'srclang="en"></video>')
    rc, report = _run(tmp_path, html)
    laws = _laws(report)
    assert rc == 1
    assert laws.count("E2") == 1   # missing.webp
    assert laws.count("E7") == 1   # gone.vtt
    assert laws.count("E8") == 1   # WEBVTTX is not a header
    assert laws.count("A4") == 2   # remote poster + remote track, unjoined
    assert cli.is_webvtt_header(b"WEBVTT\n") is True
    assert cli.is_webvtt_header(b"WEBVTTX\n") is False


def test_json_schema_and_rc_semantics(tmp_path):
    page = _write_page(tmp_path, "<p>no video here</p>")
    assert cli.main([str(page), "--json", "--quiet"]) == 0
    assert cli.main([str(tmp_path / "nope.html"), "--json", "--quiet"]) == 2
    assert cli.main(["--json", "--quiet"]) == 2
    # Advisory-only page: rc 0 normally, rc 1 under --strict.
    (tmp_path / "poster.png").write_bytes(_png(1280, 720))
    (tmp_path / "c.vtt").write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nHi\n",
                                    encoding="utf-8")
    advisory = _write_page(
        tmp_path,
        '<video width="1280" height="720" poster="poster.png">'
        '<track kind="captions" src="c.vtt" srclang="en"></video>',
        name="advisory.html")
    assert cli.main([str(advisory), "--json", "--quiet"]) == 0
    assert cli.main([str(advisory), "--json", "--quiet", "--strict"]) == 1
    # --out JSON carries the schema and sorted findings.
    out = tmp_path / "report.json"
    assert cli.main([str(advisory), "--json", "--out", str(out),
                     "--quiet"]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["schema"] == "l3-portfolio/video-tag-gate/v1"
    assert report["totals"]["videos"] == 1
    assert report["totals"]["advisories"] == 1
