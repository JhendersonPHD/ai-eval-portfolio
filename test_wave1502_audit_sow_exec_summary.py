"""Wave 1502 et1: audit-sow exec-summary — six moves, numeric lead, tables wrapped."""
from __future__ import annotations
import re
from pathlib import Path
ROOT = Path(__file__).parent
PAGE = (ROOT / "site" / "audit-sow.html").read_text(encoding="utf-8")

def test_audit_sow_exec_summary_six_moves():
    m = re.search(r'<section class="exec-summary"[^>]*>(.*?)</section>', PAGE, re.S)
    assert m, "audit-sow.html missing exec-summary"
    assert re.findall(r"<strong>([^<]+)</strong>", m.group(1)) == [
        "Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:"]
    assert len(re.sub(r"<[^>]+>", " ", m.group(1)).split()) <= 300
    lead = re.findall(r"<p>(.*?)</p>", m.group(1), re.S)[0]
    assert re.search(r"\d", lead), "lead must carry a number"
    assert "$4,500" in lead and "five-business-day" in lead

def test_audit_sow_tables_wrapped():
    assert PAGE.count("<table") >= 1
    for tb in re.findall(r"<table.*?</table>", PAGE, re.S):
        start = PAGE.index(tb)
        pre = PAGE[max(0, start - 400):start]
        assert re.search(r"<div[^>]*class=['\"]tw['\"][^>]*tabindex", pre), "bare table"
