"""Wave 437: pre-push scrub gate — synthetic fixtures + live site."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pre_push_scrub_gate as g  # noqa: E402

def _site(tmp_path, files):
    site = tmp_path / "site"
    site.mkdir(parents=True)
    for name, text in files.items():
        (site / name).write_text(text, encoding="utf-8")
    return site


def test_clean_site(tmp_path):
    site = _site(tmp_path, {"index.html": "<p>AI eval portfolio</p>"})
    assert g.check_site(site) == []


def test_flags_each_pattern(tmp_path):
    site = _site(tmp_path, {
        "a.html": "<p>PrivateLaneBrand</p>",
        "b.html": "<p>Consulting services</p>",
        "c.html": '<a href="audit-2026.html">x</a>',
        "d.html": "<p>sign the SOW</p>",
    })
    issues = g.check_site(site)
    assert len(issues) == 4
    assert any("private-lane-brand" in i for i in issues)
    assert any("consulting" in i for i in issues)
    assert any("audit*.html" in i for i in issues)
    assert any("SOW" in i for i in issues)


def test_zero_leak_no_line_echo(tmp_path):
    site = _site(tmp_path, {"a.html": "<p>PrivateLaneBrand SECRET-LINE-123</p>"})
    issues = g.check_site(site)
    assert len(issues) == 1 and "SECRET-LINE-123" not in issues[0]
def test_grant_allowlist(tmp_path):
    site = _site(tmp_path, {
        "phd-grant-eval-crosswalk.html": "<p>State-grant SOW &amp; milestones</p>"})
    assert g.check_site(site) == []
    site2 = _site(tmp_path / "second", {"other.html": "<p>SOW</p>"})
    assert len(g.check_site(site2)) == 1


def test_missing_dir(tmp_path):
    with pytest.raises(ValueError):
        g.check_site(tmp_path / "nope")


def test_cli_exit_codes(tmp_path):
    site = _site(tmp_path, {"a.html": "<p>PrivateLaneBrand</p>"})
    out = subprocess.run([sys.executable, str(HERE / "pre_push_scrub_gate.py"),
                          "--site", str(site), "--json"],
                         capture_output=True, text=True)
    assert out.returncode == 1
    assert json.loads(out.stdout)["clean"] is False
    out2 = subprocess.run([sys.executable, str(HERE / "pre_push_scrub_gate.py"),
                           "--site", str(tmp_path / "nope")],
                          capture_output=True, text=True)
    assert out2.returncode == 2

def test_flags_private_brand_and_l2_nested(tmp_path):
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "deep.html").write_text(
        "<p>Gla\u0073sThorn lane L2-Gla\u0073sThorn</p>")
    issues = g.check_site(site)
    assert any("private-brand" in i for i in issues)
    assert any("L2-private-brand" in i for i in issues)
    assert all("deep.html" in i for i in issues)


def test_flags_leak_in_shipped_text_asset(tmp_path):
    # Wave 536: site/ is the Pages artifact root — a leak in JS ships too.
    site = _site(tmp_path, {"app.js": "const blurb = 'consulting';",
                            "hero.svg": "<svg>fine</svg>"})
    issues = g.check_site(site)
    assert issues == ["app.js: consulting"]


def test_live_site_clean():
    site = HERE.parent  # site/
    assert g.check_site(site) == []
