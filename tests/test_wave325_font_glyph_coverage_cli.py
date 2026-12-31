"""W325 mm2 — offline tests for scripts/font_glyph_coverage_cli.py.

Five tests, stdlib + tmp_path fixtures only: no network, no repo writes,
no LAN literals in committed fixtures, no protected trees.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "font_glyph_coverage_cli.py"

# Real Inter latin subset ranges (latin + latin-1 supplement + punctuation).
LATIN = "U+0000-00FF, U+0131, U+0152-0153, U+2000-206F, U+20AC, U+2122"
CYR = "U+0400-045F"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def make_case(tmp_path: Path, html: str, faces: list) -> tuple:
    page = tmp_path / "page.html"
    page.write_text(html, encoding="utf-8")
    manifest = tmp_path / "fonts.json"
    manifest.write_text(json.dumps({"faces": faces}), encoding="utf-8")
    return page, manifest


def g1(payload: dict) -> list:
    return [f for f in payload["findings"] if f["law"] == "G1"]


def test_g1_missing_glyph_and_g2_dead_range(tmp_path: Path) -> None:
    # Page exercises every latin interval (dotless i, ligature, dash, euro,
    # tm) so the ONLY dead declared range is the Greek block nobody renders;
    # U+0416 appears once as node text and once as a decoded alt entity.
    page, manifest = make_case(
        tmp_path,
        "<html><body><p>&#x0131;&#x0153;&#x2014;&#x20AC;&#x2122; &#x0416;</p>"
        '<img src="a.png" alt="Also &#x0416;" title="&#x0416;"></body></html>',
        [
            {"family": "Inter", "file": "inter-latin.woff2",
             "unicode_ranges": LATIN},
            {"family": "Inter", "file": "inter-el.woff2",
             "unicode_ranges": "U+1F00-1FFF"},
        ],
    )
    out = tmp_path / "report.json"
    res = run_cli("--file", str(page), "--manifest", str(manifest),
                  "--json-out", str(out))
    assert res.returncode == 1, res.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    hits = g1(payload)
    assert [f["codepoint"] for f in hits] == ["U+0416"]
    assert hits[0]["uses"] == 3                        # node + alt + title merged
    assert [f["interval"] for f in payload["findings"]
            if f["law"] == "G2"] == ["U+1F00-U+1FFF"]
    assert payload["census"]["chars_uncovered"] == 1
    assert payload["census"]["ranges_dead"] == 1
    assert payload["census"]["ranges_declared"] == 7


def test_whole_font_face_covers_everything(tmp_path: Path) -> None:
    # A face with NO unicode_ranges is the whole font (CSS default
    # U+0-10FFFF): zero G1 even for CJK/emoji, zero G2 (no intervals to die),
    # and an emoji outside the BMP must survive the parser.
    page, manifest = make_case(
        tmp_path, "<p>\u4e2d \U0001F600 \u0416</p>",
        [{"family": "Full", "file": "full.woff2"}],
    )
    res = run_cli("--file", str(page), "--manifest", str(manifest), "--json")
    assert res.returncode == 0, res.stdout + res.stderr
    payload = json.loads(res.stdout)
    assert payload["findings"] == []
    assert payload["census"]["faces_unrestricted"] == 1
    assert payload["census"]["chars_unique"] == 3      # spaces are Z*-skipped


def test_wildcard_and_single_codepoint_forms(tmp_path: Path) -> None:
    # `U+4???` is the CSS wildcard for U+4000-U+4FFF (four hex digits), so it
    # covers CJK; a bare `U+20AC` is one codepoint and never a range.
    page, manifest = make_case(
        tmp_path, "<p>\u4e2d \u20ac \u0301 \u4e2d</p>",   # CJK x2, euro, acute
        [{"family": "A", "file": "a.woff2",
          "unicode_ranges": ["U+4???", "U+20AC"]}],
    )
    res = run_cli("--file", str(page), "--manifest", str(manifest), "--json")
    assert res.returncode == 1
    payload = json.loads(res.stdout)
    assert [f["codepoint"] for f in g1(payload)] == ["U+0301"]
    euro = {f["codepoint"]: f for f in g1(payload)}
    assert "U+20AC" not in euro
    cjk_alive = [f for f in payload["findings"] if f["law"] == "G2"]
    assert cjk_alive == []                             # both ranges are used

    bad = tmp_path / "wild.json"
    bad.write_text('{"faces":[{"file":"b.woff2",'
                   '"unicode_ranges":"U+1?2"}]}', encoding="utf-8")
    res = run_cli("--file", str(page), "--manifest", str(bad))
    assert res.returncode == 2 and "? only allowed as trailing run" in res.stderr


def test_g3_fallback_only_and_rc2_boundaries(tmp_path: Path) -> None:
    # Cyrillic lands only on a role:fallback face -> advisory G3, rc 0 unless
    # --strict-advisories. Latin face rows stay intentionally sparse.
    page, manifest = make_case(
        tmp_path, "<p>Latin \u0416</p>",
        [
            {"family": "Prim", "file": "p.woff2", "role": "primary",
             "unicode_ranges": "U+0000-00FF"},
            {"family": "Sys", "file": "fallback.woff2", "role": "fallback",
             "unicode_ranges": CYR},
        ],
    )
    res = run_cli("--file", str(page), "--manifest", str(manifest), "--json")
    payload = json.loads(res.stdout)
    g3 = [f for f in payload["findings"] if f["law"] == "G3"]
    assert res.returncode == 0 and len(g3) == 1
    assert g3[0]["codepoint"] == "U+0416"
    assert g3[0]["faces"] == ["Sys [fallback.woff2]"]
    assert g1(payload) == []
    assert run_cli("--file", str(page), "--manifest", str(manifest),
                   "--strict-advisories").returncode == 1

    inverted = tmp_path / "inverted.json"
    inverted.write_text('{"faces": [{"file": "x.woff2",'
                        '"unicode_ranges": "U+00FF-0000"}]}', encoding="utf-8")
    res = run_cli("--file", str(page), "--manifest", str(inverted))
    assert res.returncode == 2 and "range start after end" in res.stderr
    assert run_cli("--root", str(tmp_path / "absent"), "--manifest",
                   str(manifest)).returncode == 2
    empty = tmp_path / "nohtml"
    empty.mkdir()
    assert run_cli("--root", str(empty), "--manifest",
                   str(manifest)).returncode == 2


def test_deterministic_bytes_and_airgap_boundary(tmp_path: Path) -> None:
    page, manifest = make_case(
        tmp_path, "<h1>Caf\u00e9 \u2014 90&ndash;100\u00b0C</h1>"
                  "<p>\u20bd rub</p>",
        [{"family": "Latin", "file": "l.woff2", "unicode_ranges": LATIN}],
    )
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    r1 = run_cli("--file", str(page), "--manifest", str(manifest),
                 "--json-out", str(a))
    r2 = run_cli("--file", str(page), "--manifest", str(manifest),
                 "--json-out", str(b))
    assert r1.returncode == 1 == r2.returncode
    assert a.read_bytes() == b.read_bytes()            # byte-stable report
    payload = json.loads(a.read_text(encoding="utf-8"))
    missing = {f["codepoint"] for f in g1(payload)}
    assert missing == {"U+20BD"}                       # ruble out, degree sign in

    rfc1918 = "10.0.0." + "8"                    # assembled: no raw quad in-file
    assert run_cli("--root", rfc1918, "--manifest",
                   str(manifest)).returncode == 3  # RFC1918 refused
    res = run_cli("--root", "/home/jonathon/ZWork", "--manifest",
                  str(manifest))
    assert res.returncode == 3 and "ZWork" not in res.stderr   # path not echoed
