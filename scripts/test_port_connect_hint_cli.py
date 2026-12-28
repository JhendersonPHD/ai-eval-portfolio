#!/usr/bin/env python3
"""test_port_connect_hint_cli.py — W456 connect-hint gate (offline, tmp_path only)."""
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
REPO = SCRIPT_DIR.parent

import port_connect_hint_cli as cli  # noqa: E402


def _scan(tmp_path: Path, body: str, origin=None, max_pre=6):
    page = tmp_path / "p.html"
    page.write_text("<!doctype html><html><head>\n" + body + "\n</head><body></body></html>",
                    encoding="utf-8")
    findings, hints = cli.scan_page(str(page), page.read_text(encoding="utf-8"), origin, max_pre)
    return {f["law"] for f in findings}, hints, findings


def test_clean_head_is_quiet_and_counts_hints(tmp_path):
    laws, hints, _ = _scan(tmp_path,
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link rel="preload" as="font" href="https://fonts.gstatic.com/a.woff2" crossorigin>')
    assert laws == set()
    assert hints == 1  # the preload is not a connect hint


def test_cors_font_handoff_and_invalid_target_are_errors(tmp_path):
    laws, _, findings = _scan(tmp_path,
        '<link rel="preconnect" href="https://cdn.example.org">'
        '<link rel="dns-prefetch" href="//">'
        '<link rel="preload" as="font" href="https://cdn.example.org/a.woff2">')
    assert {"E1", "E2"} <= laws
    # crossorigin on the preconnect clears the handoff error only
    ok, _, _ = _scan(tmp_path,
        '<link rel="preconnect" href="https://cdn.example.org" crossorigin>'
        '<link rel="preload" as="font" href="https://cdn.example.org/a.woff2">')
    assert "E2" not in ok
    assert all(f["level"] == "error" for f in findings if f["law"] in ("E1", "E2"))


def test_duplicate_pair_and_beyond_origin_href(tmp_path):
    laws, _, _ = _scan(tmp_path,
        '<link rel="preconnect" href="https://dup.example.com">'
        '<link rel="dns-prefetch" href="https://dup.example.com">'
        '<link rel="preconnect" href="https://x.example.com/s/font.css">')
    assert {"A1", "A2"} <= laws


def test_placement_self_origin_and_budget_advisories(tmp_path):
    laws, _, _ = _scan(tmp_path,
        '<link rel="stylesheet" href="/a.css">'
        '<link rel="preconnect" href="https://late.example.com">',
        origin=None)
    assert "A3" in laws
    laws, _, _ = _scan(tmp_path,
        '<link rel="preconnect" href="https://mysite.example">', origin="https://mysite.example")
    assert "A4" in laws
    many = "".join(f'<link rel="preconnect" href="https://o{i}.example.com">' for i in range(4))
    laws, _, _ = _scan(tmp_path, many, max_pre=3)
    assert "A5" in laws
    laws, _, _ = _scan(tmp_path, many, max_pre=6)
    assert "A5" not in laws


def test_cli_exit_codes_and_incumbents_are_blind(tmp_path):
    page = tmp_path / "bad.html"
    page.write_text('<html><head><link rel="preconnect" href="//">'
                    '<link rel="preload" as="font" href="https://c.example/f.woff2">'
                    '<link rel="preconnect" href="https://c.example"></head></html>',
                    encoding="utf-8")
    assert cli.main(["--page", str(page)]) == 1
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2
    assert cli.main(["--page", str(page), "--origin", "not-an-origin"]) == 2
    laws, hints, findings = _scan(tmp_path,
        '<link rel="preconnect" href="https://dup.example.com">'
        '<link rel="dns-prefetch" href="https://dup.example.com">'
        '<link rel="preconnect" href="//">')
    assert {"A1", "E1"} <= laws and hints == 3
    assert all(f["page"].endswith("p.html") for f in findings)
    clean = tmp_path / "ok.html"
    clean.write_text('<html><head><link rel="preconnect" href="https://c.example" crossorigin>'
                     '<link rel="preload" as="font" href="https://c.example/f.woff2" crossorigin>'
                     '</head></html>', encoding="utf-8")
    assert cli.main(["--page", str(clean), "--strict"]) == 0
    # incumbents scan the SAME broken page and cannot report connect hints at all
    red = tmp_path / "red"
    red.mkdir()
    (red / "index.html").write_text(
        '<html><head><link rel="preconnect" href="https://c.example">'
        '<link rel="preconnect" href="https://c.example">'
        '<link rel="dns-prefetch" href="//"></head><body></body></html>', encoding="utf-8")
    for rel in ("tools/check_preload_font_budget.py", "scripts/font_preload_coverage_cli.py"):
        proc = subprocess.run([sys.executable, str(REPO / rel), "--root", str(red)],
                              capture_output=True, text=True, timeout=120)
        blob = (proc.stdout + proc.stderr).lower()
        assert "preconnect" not in blob and "dns-prefetch" not in blob, rel
