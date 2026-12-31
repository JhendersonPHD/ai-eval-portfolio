"""W832: every <table> on every site page has a mobile scroll path.

Coverage sources (any one suffices):
  - style.css pages: the W218 bare-table media rule in style.css
  - lab pages: the same rule in their own linked CSS file
  - a wrapper div (.tw / .table-wrap / *-scroll) immediately before it
  - an inline overflow-x on the wrapper
"""
import glob, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
WRAPPER = re.compile(
    r'class="[^"]*(?:tw|table-wrap|table-scroll|lab-table-scroll|oc-wrap|'
    r'ar-scroll|ck-table-wrap|bro-table-scroll|scroll-wrap)[^"]*"[^>]*>\s*$', re.S)
def _has_bare_table_rule(css_text):
    return bool(re.search(r"main table[^\{]*\{[^}]*overflow-x\s*:\s*auto", css_text))

def test_every_table_has_scroll_coverage():
    style_css = (SITE / "style.css").read_text(encoding="utf-8", errors="ignore")
    assert _has_bare_table_rule(style_css), "style.css lost its W218 rule"
    uncovered = []
    for f in sorted(glob.glob(str(SITE / "**/*.html"), recursive=True)):
        t = open(f, encoding="utf-8", errors="ignore").read()
        if "<table" not in t:
            continue
        if "style.css" in t and _has_bare_table_rule(style_css):
            continue
        # lab page: own linked CSS with the bare-table rule?
        covered_by_css = any(
            (Path(f).parent / href).is_file()
            and _has_bare_table_rule(open(Path(f).parent / href,
                                          encoding="utf-8", errors="ignore").read())
            for href in re.findall(r'<link[^>]*href="([^"]+\.css)"', t))
        if covered_by_css:
            continue
        for m in re.finditer(r"<table\b", t):
            if not WRAPPER.search(t[max(0, m.start() - 250):m.start()]):
                uncovered.append((Path(f).name, t[:m.start()].count("\n") + 1))
    assert uncovered == [], uncovered
