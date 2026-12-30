import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site" / "kappa-calculator.html"


def test_kappa_exec_summary_present_grounded_and_ordered():
    text = PAGE.read_text(encoding="utf-8")
    assert text.index('<section class="exec-summary"') > text.index("<h1>")
    assert 'aria-labelledby="exec"' in text and '<h2 id="exec">' in text
    for cue in ("Bottom line:", "What:", "Evidence:", "So what:", "Boundary:", "Next:"):
        assert cue in text, cue
    # grounded in the on-page prevalence-paradox preset, not invented
    assert "p<sub>o</sub>=1.000" in text and "&kappa;=0.000" in text
    block = re.sub(r"<[^>]+>", " ", text.split('aria-labelledby="exec"')[1].split("</section>")[0])
    for sentence in re.split(r"[.!?]\s+", block):
        assert len(sentence.split()) <= 35, sentence
def test_kappa_summary_table_labelled_and_scroll_wrapped():
    text = PAGE.read_text(encoding="utf-8")
    assert '<table class="kc-summary-table" aria-label="Confusion matrix summary by rater pair">' in text
    assert '<div class="tw" tabindex="0" role="region" aria-label="Table, scrollable"' in text


def test_site_checkers_clean():
    for script in ("check_exec_summary_sentences.py", "check_table_a11y.py",
                   "check_heading_outline.py", "check_exec_bottom_line.py"):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / script)],
                           capture_output=True, text=True)
        assert r.returncode == 0, f"{script}: {r.stdout} {r.stderr}"
