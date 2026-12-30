import importlib.util, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("csl", HERE / "tools" / "check_case_study_landmarks.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

GOOD = ('<a class="skip-link" href="#main">Skip</a><header><nav aria-label="Primary"></nav></header>'
        '<main id="main"><h1>T</h1><h2>S</h2><h3>Sub</h3><h2>S2</h2>'
        '<div class="tw" tabindex="0"><table></table></div></main><footer></footer>')

def test_good_fixture_clean():
    assert mod.audit(GOOD) == []

def test_skip_link_and_main_id():
    assert "skip-link href=#main missing" in mod.audit(GOOD.replace('href="#main"', 'href="#top"'))
    assert 'main id="main" missing' in mod.audit(GOOD.replace('id="main"', 'id="content"'))

def test_heading_rules():
    assert "first heading h2 != h1" in mod.audit(GOOD.replace("<h1>T</h1>", "<h2>T</h2>"))
    assert "heading skip h1 -> h3" in mod.audit(GOOD.replace("<h2>S</h2><h3>Sub</h3>", "<h3>Sub</h3>"))
    assert "h1 count 2 != 1" in mod.audit(GOOD.replace("<h2>S</h2>", "<h1>Again</h1>"))

def test_nav_header_footer():
    assert "nav without aria-label/labelledby" in mod.audit(GOOD.replace(' aria-label="Primary"', ""))
    assert "header missing" in mod.audit(GOOD.replace("<header>", "").replace("</header>", ""))
    assert "footer missing" in mod.audit(GOOD.replace("<footer></footer>", ""))

def test_nested_tw_and_air_gap():
    nested = GOOD.replace('<div class="tw" tabindex="0"><table></table></div>',
                          '<div class="tw" tabindex="0"><div class="tw" tabindex="0"><table></table></div></div>')
    assert "nested .tw wrapper" in mod.audit(nested)
    assert "air-gap leak" in mod.audit(GOOD + "<p>192.168.1.20</p>")

def test_all_real_case_studies_clean():
    pages = sorted((HERE / "site" / "case-studies").glob("*.html"))
    assert len(pages) == 6
    for p in pages:
        assert mod.audit(p.read_text(encoding="utf-8")) == [], p.name
