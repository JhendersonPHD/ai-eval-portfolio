"""W554: mobile table-scroll parity for the three lab pages the W404 clamp
sweep missed, plus the Bottom-line lead on the two test-time-compute pages.

Defect A: client-kit.html, kappa-calculator.html and viewport-hitbox-margin-
card.html all ship class="tw" scroll wrappers, but none of them links
style.css and their own stylesheets carried zero `.tw` rules (kappa/client-kit
relied on inline `overflow-x:auto` only; viewport had a bare
`.tw{overflow-x:auto}`). A recruiter on a phone got no contained overscroll,
no sticky header, no focus ring and no width clamp on those tables.
Grounding: NN/g mobile tables + Simon Willison's mobile-tables demo — the
standard is overflow-x wrapper + sticky header + visible scroll affordance.

Defect B: the two test-time-compute case studies led with method prose
("Measured directly from…", "Using a deterministic synthetic testbed…");
a recruiter scanning on mobile got the finding only after a 5-bullet list.
Both now lead with a plain-English "Bottom line:" paragraph. proof-matrix/
videos/architecture keep their "In one sentence" lead (W840/W843 pin it) —
that IS their BLUF, so this test accepts either token there.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

TW_TOKENS = (
    r"\.tw\s*\{[^}]*overflow-x:\s*auto",
    r"\.tw\s*\{[^}]*overscroll-behavior-x:\s*contain",
    r"\.tw\s*\{[^}]*scrollbar-width:\s*thin",
    r"\.tw table\s*\{[^}]*min-width:\s*min\(480px,\s*100%\)",
    r"\.tw thead th\s*\{[^}]*position:\s*sticky",
    r"\.tw:focus-visible\s*\{[^}]*outline:\s*2px",  # 4.5:1 focus ring
)


def _combined_css(page: str) -> str:
    """The page's inline <style> blocks plus every locally-linked stylesheet."""
    html = (SITE / page).read_text(encoding="utf-8")
    css = "\n".join(re.findall(r"<style>(.*?)</style>", html, re.S))
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+\.css)"', html):
        f = SITE / href
        if f.exists():
            css += "\n" + f.read_text(encoding="utf-8")
    return css


def test_lab_pages_style_tw_wrappers_parity():
    for page in ("client-kit.html", "kappa-calculator.html",
                 "viewport-hitbox-margin-card.html"):
        css = _combined_css(page)
        for tok in TW_TOKENS:
            assert re.search(tok, css), (page, tok)


def test_lab_pages_wrappers_are_focusable_regions():
    for page in ("client-kit.html", "kappa-calculator.html",
                 "viewport-hitbox-margin-card.html"):
        html = (SITE / page).read_text(encoding="utf-8")
        wrappers = re.findall(r'<div class="tw"[^>]*>', html)
        assert wrappers, page
        for w in wrappers:
            assert 'tabindex="0"' in w and 'role="region"' in w, (page, w[:70])


def test_bluf_leads_the_test_time_pages():
    for page in ("test-time-compute-memory-eval.html",
                 "test-time-compute-verifier-eval.html"):
        html = (SITE / page).read_text(encoding="utf-8")
        m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
        assert m, page
        lead = re.search(r"</h2>\s*<p><strong>Bottom line:</strong>", m.group(0))
        assert lead, f"{page}: exec-summary does not lead with Bottom line"


def test_bluf_keeps_budgets_and_needles():
    needles = {
        "test-time-compute-memory-eval.html":
            ["307 live", "559,927", "47.9%", "61.1%", "57/75 (76.0%)",
             "50.0% cliff", "46.52", "3.29", "Next:"],
        "test-time-compute-verifier-eval.html":
            ["600", "N=1..64", "84.17%", "43.83%", "+40.34 pp", "4.00%",
             "14.33%", "1.0 \u2192 0.5971", "76.67% vs 54.67%", "Next:"],
    }
    for page, ns in needles.items():
        html = (SITE / page).read_text(encoding="utf-8")
        sec = re.search(r'<section class="exec-summary".*?</section>', html, re.S).group(0)
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sec))
        assert len(text.split()) <= 300, (page, len(text.split()))
        for n in ns:
            assert n in text, (page, n)
        # every BLUF sentence stays under the site-wide 35-word split cap
        bluf = re.search(r"<strong>Bottom line:</strong>\s*(.*?)</p>", sec, re.S).group(1)
        bluf = re.sub(r"<[^>]+>", " ", bluf)
        for s in re.split(r"(?<=[.!?])\s+", bluf.strip()):
            assert len(s.split()) <= 35, (page, s)


def test_w554_files_air_gap():
    for f in ("site/client-kit.css", "site/kappa-calculator.css",
              "site/viewport-hitbox-margin-card.html",
              "site/test-time-compute-memory-eval.html",
              "site/test-time-compute-verifier-eval.html"):
        t = (ROOT / f).read_text(encoding="utf-8")
        assert "ZWork" not in t and "Probate" not in t, f
        assert ".ts.net" not in t and "op://" not in t, f
        assert not re.search(r"\b192\.168\.\d", t) and not re.search(r"\b10\.0\.\d", t), f
