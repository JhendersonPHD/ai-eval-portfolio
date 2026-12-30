import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[1]
CSS = (ROOT / "site" / "style.css").read_text()
CASES = sorted((ROOT / "site" / "case-studies").glob("*.html"))

def test_w1373_all_scroll_wrappers_get_sticky_headers():
    assert '[class$="-table-scroll"] thead th' in CSS
    assert '[class$="-table-wrap"] thead th' in CSS
    assert ".ocm-wrap thead th" in CSS and ".rifpm-wrap thead th" in CSS

def test_w1373_exec_summary_anchor_and_mobile_heading():
    assert ".exec-summary{scroll-margin-top:24px}" in CSS
    assert ".exec-summary h2{font-size:16px}" in CSS

def test_w1373_case_study_exec_leads_stay_short_and_wrappers_focusable():
    assert CASES, "no case studies found"
    for f in CASES:
        h = f.read_text()
        m = re.search(r'class="exec-summary".*?<p>(.*?)</p>', h, re.S)
        assert m, f"{f.name}: missing exec-summary lead"
        assert len(re.sub("<[^>]+>", "", m.group(1)).split()) <= 40, f"{f.name}: lead >40 words"
        for w in re.finditer(r'<div class="([^"]*(?:tw|oc-wrap)[^"]*)"([^>]*)>', h):
            assert "tabindex" in w.group(2), f"{f.name}: {w.group(1)} not keyboard-focusable"
