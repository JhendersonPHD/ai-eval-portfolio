"""W811: exec-summary readability + mobile/keyboard table scroll pins."""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
CSS = (SITE / "style.css").read_text(encoding="utf-8")

def test_css_exec_summary_and_tw_rules():
    assert ".exec-summary{max-width:68ch}" in CSS
    assert ".exec-summary>p:first-of-type" in CSS and "line-height:1.6" in CSS
    assert ".tw thead th{position:sticky" in CSS
    assert "@media (max-width:640px)" in CSS and ".tw table{min-width:min(480px,100%)}" in CSS  # W404 clamp
    assert "scrollbar-width:thin" in CSS

def test_all_exec_sections_classed():
    checked = 0
    for p in SITE.glob("*.html"):
        t = p.read_text(encoding="utf-8", errors="ignore")
        if '<h2 id="exec">Executive Summary' in t:
            checked += 1
            assert re.search(r'<section[^>]*class="exec-summary"[^>]*aria-labelledby="exec"', t), p.name
    assert checked >= 8, checked

def test_tw_wrappers_focusable_and_bare_tables_wrapped():
    for name in ("tradeoff-calculator.html",):
        t = (SITE / name).read_text(encoding="utf-8")
        assert '<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table">' in t, name
    # every .tw in style.css pages is focusable
    for p in SITE.glob("*.html"):
        t = p.read_text(encoding="utf-8", errors="ignore")
        if "style.css" not in t: continue
        assert not re.search(r'<div class="tw">', t), p.name

def test_transform_idempotent(tmp_path):
    src = SITE / "tradeoff-calculator.html"
    dst = tmp_path / "tradeoff-calculator.html"
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    # run transform on a copy via import
    sys.path.insert(0, str(ROOT / "ops"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("w811", ROOT / "ops" / "w811_exec_table_polish.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert mod.transform(dst) == 0  # already polished
