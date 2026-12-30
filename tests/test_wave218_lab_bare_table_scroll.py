"""Wave 218 — lab pages load only their own CSS, so style.css's bare-table
mobile-scroll rule (W204/W209) never reached them. Every page with bare
tables now carries the W218 rule (in its CSS, style.css, or inline <style>):
<=640px block scroll, sticky thead, wrapped (.tw/.oc-wrap/...) tables excluded."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "site"
WRAP_RE = re.compile(r'class="[^"]*\b(?:tw|oc-wrap|bro-table-scroll|ck-table-wrap|ar-scroll)\b')
CSS_RE = re.compile(r'<link[^>]*href="([^"]+\.css)"')

def bare_table_pages():
    out = []
    for p in sorted(ROOT.glob("*.html")):
        t = p.read_text(errors="ignore")
        if len(re.findall(r"<table\b", t)) > len(WRAP_RE.findall(t)):
            out.append(p)
    return out

def test_every_bare_table_page_loads_w218_rule():
    pages = bare_table_pages()
    assert pages, "expected bare-table pages to exist"
    for p in pages:
        t = p.read_text(errors="ignore")
        covered = "W218: bare-table mobile scroll" in t  # inline <style>
        if not covered:
            for c in CSS_RE.findall(t):
                if (ROOT / c).exists():
                    ct = (ROOT / c).read_text(errors="ignore")
                    if "W218: bare-table mobile scroll" in ct or (
                        c == "style.css" and "main table:not(.tw table)" in ct):
                        covered = True
        assert covered, p.name

def test_w218_rule_shape_and_no_duplicates():
    for css in ROOT.glob("*.css"):
        t = css.read_text(errors="ignore")
        if "W218: bare-table mobile scroll" not in t:
            continue
        assert t.count("W218: bare-table mobile scroll") == 1, css.name
        block = t[t.index("W218: bare-table mobile scroll"):]
        assert "@media (max-width:640px)" in block
        assert "overflow-x:auto" in block and "display:block" in block
        assert "thead th{position:sticky" in block
        assert ".tw table" in block and ".bro-table-scroll table" in block
