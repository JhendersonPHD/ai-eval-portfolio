"""Wave 876 pins — case-study tables scroll at all widths; exec summaries
stay 4-part (What/Evidence/Boundary/Next) and L2/L3 air-gap strict."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
PAGES = sorted((ROOT / "site" / "case-studies").glob("*.html"))
assert len(PAGES) == 6, [p.name for p in PAGES]


def test_every_table_wrapped_in_focusable_tw():
    for p in PAGES:
        t = p.read_text(encoding="utf-8")
        tables = len(re.findall(r"<table\b", t))
        wrapped = len(re.findall(r'<div class="tw" tabindex="0"[^>]*>\s*<table\b', t))
        assert tables > 0 and wrapped == tables, (p.name, tables, wrapped)


def test_exec_summary_four_part_order():
    for p in PAGES:
        t = p.read_text(encoding="utf-8")
        m = re.search(r'<section class="exec-summary".*?</section>', t, re.S)
        assert m, p.name
        idx = [m.group(0).find(f"<strong>{k}:</strong>")
               for k in ("What", "Evidence", "Boundary", "Next")]
        assert all(i >= 0 for i in idx), (p.name, idx)
        assert idx == sorted(idx), (p.name, idx)


def test_case_study_air_gap():
    for p in PAGES:
        t = p.read_text(encoding="utf-8")
        assert "GlassThorn" not in t and "192.168." not in t, p.name
