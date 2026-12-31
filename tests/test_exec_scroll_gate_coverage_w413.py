"""W413 (mm2): the mobile-table-scroll / exec-lead gate must see EVERY page
and EVERY exec-summary block, not just `site/*.html` and `id="exec"`.

Two measured coverage holes in `scripts/check_all_tables_scroll.py` (W894 +
W897), both fixed in W413:

  1. `site/*.html` is non-recursive, so all 8 pages under
     `site/case-studies/` and `site/oss-tools/` (17 tables) were never held
     to the scroll law.
  2. The exec laws keyed off `id="exec"` only, so 7 of 34
     `class="exec-summary"` pages were never audited — and 6 of them really
     did lack the W897 So what:/Bottom line: marker.

These tests pin COVERAGE, not counts, so they never need re-pinning when a
page is added. They fail loudly if a future wave reintroduces a non-recursive
glob or an id-only zone selector.
"""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_all_tables_scroll", ROOT / "scripts/check_all_tables_scroll.py")
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SITE = ROOT / "site"


def _pages():
    return sorted(p for p in SITE.rglob("*.html") if p.is_file())


def _rel(p):
    return str(p.relative_to(SITE))


def test_gate_passes_site_wide():
    r = subprocess.run([sys.executable, "scripts/check_all_tables_scroll.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "exec sections checked" in r.stdout


def test_every_page_on_disk_is_audited():
    """Recursive: the gate must REPORT every page on disk, subdirs included.

    Asserted against the gate's own stdout count, not by re-auditing here —
    a re-audit passes even when the gate's glob regresses to non-recursive
    (verified: restoring `site/*.html` still gave EXIT 0, since the pages
    are now compliant; only the reported page count moves).
    """
    top = {p.name for p in SITE.glob("*.html")}
    assert {p.name for p in _pages()} - top, "fixture assumption: subdir pages exist"
    r = subprocess.run([sys.executable, "scripts/check_all_tables_scroll.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    m = re.search(r"OK (\d+) pages, (\d+) tables, (\d+) exec sections", r.stdout)
    assert m, r.stdout
    pages, tables, execs = (int(g) for g in m.groups())
    assert pages == len(_pages()), f"gate audited {pages} of {len(_pages())} pages"
    on_disk_tables = sum(p.read_text(encoding="utf-8", errors="replace").count("<table")
                         for p in _pages())
    assert tables == on_disk_tables, f"gate counted {tables} of {on_disk_tables} tables"
    on_disk_execs = sum(len(mod.exec_zones(p.read_text(encoding="utf-8", errors="replace")))
                        for p in _pages())
    assert execs == on_disk_execs, f"gate counted {execs} of {on_disk_execs} exec zones"


def test_every_exec_summary_block_is_an_audited_zone():
    """class=\"exec-summary\" is authoritative; id=\"exec\" alone is not."""
    blocks = 0
    for p in _pages():
        text = p.read_text(encoding="utf-8", errors="replace")
        n_blocks = text.count('class="exec-summary"')
        n_zones = len(mod.exec_zones(text))
        assert n_zones >= n_blocks, f"{_rel(p)}: {n_blocks} blocks, {n_zones} zones"
        blocks += n_blocks
    assert blocks, "no exec-summary blocks found — selector drift, not a clean site"


def test_class_only_exec_block_is_audited():
    """The regression: a class=exec-summary block with NO id=\"exec\"."""
    html = ('<div class="exec-summary" aria-label="Executive summary">'
            '<h2>Executive summary</h2><p>All 8 packages are launch-ready.</p></div>')
    issues = mod.issues_for(html, "t.html")
    assert any("What:" in i for i in issues), issues
    assert any("Evidence:" in i for i in issues), issues
    assert any("So what:" in i for i in issues), issues


def test_subdir_bare_table_is_flagged():
    """A bare table in a subdirectory page must still trip the scroll law."""
    html = "<section><table><tr><td>x</td></tr></table></section>"
    assert any("bare <table>" in i
               for i in mod.issues_for(html, "case-studies/t.html"))


def test_legacy_id_exec_zone_still_audited():
    """Pages with no exec-summary block keep the W894/W897 id=\"exec\" window."""
    html = ('<h2 id="exec">X</h2><p><strong>What:</strong> a</p>'
            '<p><strong>Evidence:</strong> b</p><p><strong>So what:</strong> c</p>')
    assert mod.issues_for(html, "t.html") == []
    assert any("So what:" in i for i in mod.issues_for(html.replace("So what", "Nope"), "t.html"))
