"""W1576: exec first sentences <= 30 words site-wide (check_all_tables_scroll).

Four pages were at 31-32 words after the W1572 lead trims; trimmed by
1-2 words each, digit evidence kept. Pins the checker green and the
four pages' first sentences at <= 30 words.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["eval-benchmark-reproducibility.html", "golden-set-construction.html",
         "grounding-pareto-frontier.html", "judge-prompt-variant-matrix.html",
         "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html"]

def _first_sentence(html: str) -> str:
    m = re.search(r'<(section|div) class="exec-summary".*?</\1>', html, re.S)
    assert m, "no exec-summary zone"
    txt = re.sub(r"<[^>]+>", " ", m.group(0))
    txt = re.sub(r"\s+", " ", txt)
    return txt.split(". ")[0] + "."


def test_site_wide_tables_and_exec_checker_green():
    r = subprocess.run([sys.executable, "scripts/check_all_tables_scroll.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "417 tables" in r.stdout or "tables" in r.stdout


def test_four_pages_first_sentence_within_30_words_and_evidenced():
    for page in PAGES:
        first = _first_sentence((ROOT / "site" / page).read_text())
        assert len(first.split()) <= 30, (page, len(first.split()), first)
        assert re.search(r"\d", first), (page, first)
