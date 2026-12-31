"""Wave 453: tools/audit_html_css_tokens.py — inline + linked CSS tokens.

Fixtures pin used/unused/undefined, fallback flag, comment/string
neutralisation, style= attributes, and linked-stylesheet resolution.
Real-site test asserts the helper runs over all pages and finds the
known dead --primary token (38 declarations, 0 var() calls).
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "audit_html_css_tokens.py"

_spec = importlib.util.spec_from_file_location("audit_html_css_tokens", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def test_defined_referenced_unused_undefined():
    r = mod.audit_css_text(
        ":root{--used:1; --dead:2} a{color:var(--used)} b{color:var(--missing)}"
    )
    assert r["defined"] == ["--dead", "--used"]
    assert r["referenced"] == ["--missing", "--used"]
    assert r["unused"] == ["--dead"]
    assert r["undefined"] == [{"token": "--missing", "has_fallback": False}]


def test_fallback_flag_and_nested_var():
    r = mod.audit_css_text("a{color:var(--a, var(--b, red))}")
    assert {e["token"]: e["has_fallback"] for e in r["undefined"]} == {
        "--a": True, "--b": True,
    }


def test_comments_and_strings_not_scanned():
    r = mod.audit_css_text(
        '/* --ghost: 1; var(--ghost) */ a{content:"--fake"; color:var(--real)}'
    )
    assert r["defined"] == []
    assert r["referenced"] == ["--real"]


def test_html_style_block_and_style_attribute(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        '<html><head><style>:root{--inline:1; --dead:2}</style></head>'
        '<body><p style="color:var(--inline)">x</p></body></html>'
    )
    r = mod.audit_file(page)
    assert r["unused"] == ["--dead"]
    assert r["undefined"] == []


def test_linked_stylesheet_resolves_definitions(tmp_path):
    (tmp_path / "sheet.css").write_text(":root{--shared:1} a{color:var(--shared)}")
    page = tmp_path / "p.html"
    page.write_text(
        '<html><head><link rel="stylesheet" href="sheet.css">'
        '<style>a{color:var(--shared)}</style></head></html>'
    )
    r = mod.audit_file(page)
    assert r["unused"] == [] and r["undefined"] == []


def test_real_site_finds_dead_primary():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", "site"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 1
    assert "checked 147 page(s)" in result.stdout
    assert "unused token --primary" in result.stdout
