"""Wave 385: site-wide exec Bottom-line clarity (<=200 chars, digit, label order)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_exec_bottomline import issues_for  # noqa: E402


def _page(lead, labels=("Bottom line", "What", "Evidence", "Boundary", "So what", "Next")):
    paras = "".join(
        f"<p><strong>Bottom line:</strong> {lead}</p>" if l == "Bottom line"
        else f"<p><strong>{l}:</strong> x</p>" for l in labels)
    return (f'<section class="exec-summary" aria-labelledby="exec">'
            f"<h2 id=\"exec\">In 60 seconds</h2>" + paras + "</section>")

def test_clean_lead_passes():
    assert issues_for(_page("5 of 6 gates pass on 42 cases."), "x.html") == []


def test_long_lead_flagged():
    assert any("chars" in i for i in issues_for(_page("9 " * 110), "x.html"))


def test_digitless_lead_flagged():
    assert any("no digit" in i for i in issues_for(_page("all gates pass cleanly."), "x.html"))


def test_out_of_order_labels_flagged():
    page = _page("5 gates pass.", labels=("What", "Bottom line", "Evidence", "Boundary", "So what", "Next"))
    assert any("out of order" in i for i in issues_for(page, "x.html"))


def test_site_wide_no_defects():
    pages = sorted((ROOT / "site").rglob("*.html"))
    assert pages
    bad = {}
    for page in pages:
        iss = issues_for(page.read_text(encoding="utf-8"), page.name)
        if iss:
            bad[page.name] = iss
    assert bad == {}, f"exec Bottom-line defects: {bad}"
