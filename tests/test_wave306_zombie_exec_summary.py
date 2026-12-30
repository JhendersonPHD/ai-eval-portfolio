"""Wave 306 — agent-zombie-trace walkthrough: exec summary + mobile table scroll."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site/agent-zombie-trace-walkthrough.html").read_text(encoding="utf-8")
CSS = (ROOT / "site/style.css").read_text(encoding="utf-8")


def test_exec_summary_present_with_grounded_metrics():
    m = re.search(r'class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary section"
    s = m.group(0)
    assert "<h2 id=\"exec\">Executive Summary</h2>" in s
    for marker in ("<strong>Bottom line:</strong>", "<strong>What:</strong>",
                   "<strong>Evidence:</strong>", "<strong>So what:</strong>",
                   "<strong>Next:</strong>"):
        assert marker in s, marker
    assert "8/8 injected faults caught" in s and "recall 1.0" in s
    assert "agent-zombie-trace --fixture --out report.html" in s
    assert "GlassThorn" not in s and "192.168" not in s


def test_verdict_table_wrapped_for_mobile_scroll():
    assert re.search(r'<div class="tw" tabindex="0" role="region"[^>]*>\s*<table', PAGE), \
        "verdict table not inside a focusable .tw scroll region"
    assert re.search(r'\.tw\{overflow-x:auto', CSS), ".tw must scroll horizontally on mobile"


def test_exec_summary_precedes_hook_section():
    assert PAGE.index('class="exec-summary"') < PAGE.index('<section class="hk12"'), \
        "exec summary must come before the social-hook section"
