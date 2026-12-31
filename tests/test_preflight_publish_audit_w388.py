"""Wave 388 — preflight_publish_audit aggregates the readability gates."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "preflight", ROOT / "scripts" / "preflight_publish_audit.py")
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)

CLEAN = """<section class="exec-summary"><p><strong>Bottom line:</strong> 12 checks pass.</p>
<p><strong>What:</strong> audit ran.</p><p><strong>Evidence:</strong> 12 passed.</p>
<p><strong>Boundary:</strong> offline only.</p><p><strong>So what:</strong> publish.</p>
<p><strong>Next:</strong> ship.</p></section>
<div class="tw" tabindex="0" role="region" aria-label="Data table"><table></table></div>
<div class="tw x-table-wrap" tabindex="0" role="region" aria-label="Data table"><table></table></div>"""
DIRTY = CLEAN.replace('role="region" aria-label="Data table"><table></table></div>\n<div class="tw x-table-wrap"',
                      'aria-label="Data table"><table></table></div>\n<div class="tw x-table-wrap"')
DIRTY = DIRTY.replace('<div class="tw x-table-wrap" tabindex="0" role="region" aria-label="Data table">',
                      '<div class="tw x-table-wrap" tabindex="0" aria-label="Data table">')
DIRTY = DIRTY.replace('<div class="tw" tabindex="0"', '<div class="plain" tabindex="0"', 1)


def _root(tmp_path, html):
    site = tmp_path / "site"
    site.mkdir()
    (site / "page.html").write_text(html)
    return tmp_path


def test_clean_site_passes(tmp_path):
    assert P.run_gates(_root(tmp_path, CLEAN)) == []


def test_dirty_site_flags_both_gates(tmp_path):
    findings = P.run_gates(_root(tmp_path, DIRTY))
    assert any("exec_clarity" in f for f in findings), findings
    assert any("table_wrap_region" in f for f in findings), findings


def test_missing_site_dir(tmp_path):
    assert P.run_gates(tmp_path) and "missing site dir" in P.run_gates(tmp_path)[0]


def test_cli_exit_codes(tmp_path):
    _root(tmp_path, CLEAN)
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "preflight_publish_audit.py"),
                        "--root", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and "PREFLIGHT AUDIT: OK" in r.stdout
    (tmp_path / "site" / "page.html").write_text(DIRTY)
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "preflight_publish_audit.py"),
                        "--root", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 1 and "PREFLIGHT AUDIT:" in r.stdout
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "preflight_publish_audit.py"),
                        "--root", str(tmp_path / "nope")], capture_output=True, text=True)
    assert r.returncode == 2


def test_real_site_clean():
    assert P.run_gates(ROOT) == []
