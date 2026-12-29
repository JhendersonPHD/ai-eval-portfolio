import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
INDEX = (SITE / "index.html").read_text(encoding="utf-8")
CSS = (SITE / "style.css").read_text(encoding="utf-8")


def test_all_index_tables_wrapped_for_mobile_scroll():
    for m in re.finditer(r"<table", INDEX):
        assert 'class="tw"' in INDEX[max(0, m.start() - 200):m.start()] or \
               'class="oc-wrap"' in INDEX[max(0, m.start() - 200):m.start()], \
            f"unwrapped table at offset {m.start()}"


def test_tw_css_has_touch_scroll_and_focus():
    assert "-webkit-overflow-scrolling:touch" in CSS
    assert ".tw:focus-visible" in CSS


def test_exec_summary_plain_language_and_air_gap():
    assert 'class="exec-summary"' in INDEX
    block = INDEX.split('class="exec-summary"', 1)[1].split("</section>", 1)[0]
    assert len(block.split()) <= 120
    assert "ZWork" not in block and "Probate" not in block
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
