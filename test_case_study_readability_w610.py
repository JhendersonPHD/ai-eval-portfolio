"""Wave 610 pins — exec-summary lead clarity + mobile .tw scroll (case-studies)."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
PAGES = sorted((ROOT / "site" / "case-studies").glob("*.html"))
assert len(PAGES) == 6

def _mobile_block():
    i = CSS.rfind("@media (max-width:640px){", 0, CSS.index(".tw thead th:first-child"))
    return CSS[i:CSS.index("\n}\n", i)]

def test_mobile_tw_clamped_and_touch_action():
    block = _mobile_block()
    assert ".tw{max-width:100%;touch-action:pan-x pan-y}" in block

def test_mobile_exec_summary_tightened():
    assert ".exec-summary{margin:16px 0;padding:12px 14px}" in _mobile_block()

def test_exec_summary_lead_short_and_plain():
    for p in PAGES:
        m = re.search(r'<section class="exec-summary".*?</section>', p.read_text(encoding="utf-8"), re.S)
        assert m, p.name
        first = re.sub(r"<[^>]+>", "", re.findall(r"<p[^>]*>(.*?)</p>", m.group(0), re.S)[0])
        assert len(first.split()) <= 35, (p.name, len(first.split()))
        assert len(re.split(r"[.!?]", first)[0].split()) <= 20, p.name

def test_single_outer_tw_per_table():
    for p in PAGES:
        t = p.read_text(encoding="utf-8")
        assert len(re.findall(r"<table\b", t)) == len(
            re.findall(r'<div class="tw" tabindex="0"[^>]*>\s*<table\b', t)), p.name
