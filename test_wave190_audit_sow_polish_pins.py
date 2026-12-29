"""Wave 190 pins — audit-sow scope clarity, timeline, print stylesheet."""
from pathlib import Path
import re

HTML = (Path(__file__).parent / "site" / "audit-sow.html").read_text(encoding="utf-8")
SHEET = HTML.split('<article class="sow-sheet"')[1].split("</article>")[0]

def test_scope_in_out_present_and_air_gapped():
    assert 'class="sow-scope-io"' in SHEET
    assert "<h3>In scope</h3>" in SHEET and "<h3>Out of scope</h3>" in SHEET
    assert "roadmap only" in SHEET and "separate SOW" in SHEET
    # Strict L2/L3 air-gap: no L2 content leaks into the L3 SOW sheet.
    assert "GlassThorn" not in SHEET and "koopa" not in SHEET.lower()

def test_timeline_five_days_ordered_with_gates():
    days = re.findall(r"<td>(Day [1-5])</td>", SHEET)
    assert days == ["Day 1", "Day 2", "Day 3", "Day 4", "Day 5"]
    for gate in ["Access verified", "Candidate register drafted", "reproduces in", "Draft reviewed internally", "All 3 deliverables handed over"]:
        assert gate in SHEET
    assert SHEET.index("<h2>4. Timeline") < SHEET.index("<h2>5. Mutual Authorization")
    assert "## 4. Timeline" in HTML and "## 5. Mutual Authorization" in HTML

def test_print_stylesheet_covers_new_blocks():
    print_css = HTML.split("@media print{", 1)[1].split("</style>", 1)[0]
    for sel in [".sow-scope-io", ".sow-timeline", "break-inside:avoid", "break-after:avoid", "orphans:3"]:
        assert sel in print_css, sel
    assert ".sow-personalizer" in print_css and "display:none!important" in print_css
