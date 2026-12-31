#!/usr/bin/env python3
"""test_port_html_head_doc_cli.py — W453 head-document contract gate (offline)."""
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import port_html_head_doc_cli as cli  # noqa: E402

FIX = SCRIPT_DIR / "fixtures" / "port_html_head_doc_cli"


def _laws(findings):
    return sorted(f.law for f in findings)


def test_laws_are_declared_and_severity_split_is_stable():
    assert cli.SUPPORTED_LAWS == ("G1", "G2", "G3", "G4", "G5", "G6", "G7",
                                  "A1", "A2", "A3", "A4")
    assert cli.ERROR_LAWS == frozenset({"G1", "G2", "G3", "G4", "G5", "G6", "G7"})
    assert set(cli.LAW_TITLES) == set(cli.SUPPORTED_LAWS)
    assert cli.SNIFF_WINDOW == 1024


def test_clean_fixture_passes_with_no_findings():
    findings = []
    kind = cli.scan_text("01-clean.html", (FIX / "01-clean.html").read_bytes(), findings)
    assert kind == "page"
    assert findings == []


def test_missing_charset_is_g2_even_when_only_commented_out():
    # Commented-out charset must NOT count: the prescan skips comments, and
    # a template that comments its charset out is a real mojibake risk.
    findings = []
    cli.scan_text("02-no-charset.html", (FIX / "02-no-charset.html").read_bytes(), findings)
    assert _laws(findings) == ["G2"]
    assert findings[0].severity == "error"
    html = (b"<!DOCTYPE html><html lang=\"en\"><head>"
            b"<!-- <meta charset=\"utf-8\"> -->"
            b"<title>t</title></head><body>x</body></html>")
    f2 = []
    cli.scan_text("comment.html", html, f2)
    assert _laws(f2) == ["G2"]


def test_main_rc_and_determinism_across_reruns(tmp_path):
    target = tmp_path / "dup.html"
    target.write_text(
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<title>One</title><title>Two</title></head><body>x</body></html>",
        encoding="utf-8")
    rc1 = cli.main(["--root", str(tmp_path)])
    rc2 = cli.main(["--root", str(tmp_path)])
    assert rc1 == 1 and rc2 == 1          # G6 error -> rc 1
    report = tmp_path / "r.md"
    assert cli.main(["--page", str(target), "--md", str(report)]) == 1
    text = report.read_text(encoding="utf-8")
    assert "`G6`" in text and "errors|1|" in text


def test_svg_titles_are_foreign_content_not_duplicates():
    # Inline SVG ships an accessible <title> per figure: those must never
    # count as document titles (live site has 6 in one index.html <svg>s).
    html = (b"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            b"<title>Doc</title></head><body>"
            b"<svg><title>Curve</title><rect/></svg>"
            b"<svg><title>Bars</title></svg>"
            b"</body></html>")
    findings, stats = [], {}
    cli.scan_text("svg.html", html, findings, stats)
    assert findings == []                  # no G6/A2 from svg titles
    assert stats["svg_titles"] == 2
