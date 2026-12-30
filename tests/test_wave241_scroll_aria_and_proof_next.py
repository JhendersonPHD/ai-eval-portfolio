"""Wave 241 — proof-matrix exec-summary Next line + scroll-wrapper aria-labels.

proof-matrix's exec-summary was the last one without a Next line or link
(61 words, no action). 67 scroll wrappers also lacked aria-label, so screen
readers announced a bare scrollable region. Every named scroll wrapper
site-wide must now be focusable (W238) and labelled.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))

WRAP = re.compile(r"\b(tw|oc-wrap|ck-table-wrap|ocm-wrap|rifpm-wrap|bro-table-scroll|table-wrap|scroll-wrap)\b")


def test_all_scroll_wrappers_have_aria_label():
    bad = []
    for p in PAGES:
        text = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<(div|section)\b([^>]*)>", text):
            c = re.search(r'class=(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', m.group(2))
            cls = next((g for g in c.groups() if g), "") if c else ""
            if cls and WRAP.search(cls) and 'aria-label=' not in m.group(2) and 'aria-labelledby=' not in m.group(2):
                bad.append((p.name, cls[:60]))
    assert not bad, bad


def test_proof_matrix_exec_summary_has_next_and_link():
    text = (ROOT / "site" / "proof-matrix.html").read_text(encoding="utf-8")
    start = text.index("exec-summary")
    seg = text[start:text.index("</section>", start)]
    assert "Next:" in seg and 'href="#audit-90s"' in seg
