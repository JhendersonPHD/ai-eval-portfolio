import json
import subprocess
import sys
from pathlib import Path

from tools.og_meta_bundle_cli import audit_html

CLI = Path(__file__).with_name("og_meta_bundle_cli.py")
GOOD = """<html><head>
<title>Case Study: Eval Results</title>
<meta name="description" content="A grounded case study.">
<link rel="canonical" href="https://example.com/case">
<meta property="og:title" content="Case Study: Eval Results">
<meta property="og:description" content="A grounded case study.">
<meta property="og:image" content="https://example.com/og.png">
<meta property="og:url" content="https://example.com/case">
<meta name="twitter:card" content="summary_large_image">
</head></html>"""


def _kinds(html):
    findings, _ = audit_html(html)
    return [f["kind"] for f in findings]


def test_clean_bundle():
    assert _kinds(GOOD) == []


def test_missing_and_empty():
    assert "title-missing" in _kinds("<html><head></head></html>")
    assert "description-missing" in _kinds(GOOD.replace(
        '<meta name="description" content="A grounded case study.">', ""))
    assert "og-image-empty" in _kinds(GOOD.replace(
        'content="https://example.com/og.png"', 'content="  "'))


def test_consistency_and_card_rules():
    assert "og-title-mismatch" in _kinds(GOOD.replace(
        'property="og:title" content="Case Study: Eval Results"',
        'property="og:title" content="Other Title"'))
    assert "og-url-mismatch" in _kinds(GOOD.replace(
        'property="og:url" content="https://example.com/case"',
        'property="og:url" content="https://example.com/other"'))
    assert "twitter-card-unknown" in _kinds(GOOD.replace(
        'content="summary_large_image"', 'content="huge"'))
    assert "large-image-needs-og-image" in _kinds(GOOD.replace(
        '<meta property="og:image" content="https://example.com/og.png">', ""))
    assert "duplicate" in _kinds(GOOD.replace(
        "</head>", '<meta name="description" content="dup"></head>'))


def test_cli_exit_codes_and_json(tmp_path):
    page = tmp_path / "case.html"
    page.write_text(GOOD)
    r = subprocess.run([sys.executable, str(CLI), str(page)], capture_output=True, text=True)
    assert r.returncode == 0 and "0 findings" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(page), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["clean"] is True
    r = subprocess.run([sys.executable, str(CLI), "-"], input="<html></html>", capture_output=True, text=True)
    assert r.returncode == 1
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "missing.html")], capture_output=True, text=True)
    assert r.returncode == 2
