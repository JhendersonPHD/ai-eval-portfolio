"""W960: exec lead carries a digit in sentence 1; every table has a scroll ancestor."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_exec_lead_number_w960 import check_page as exec_check  # noqa: E402
from check_table_ancestry_scroll_w960 import check_page as tbl_check  # noqa: E402

EXEC_DRIFTS = {
    "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
    "dom-action-replay-validator.html",
    "eval-benchmark-reproducibility.html",
    "eval-reproduction-guide.html",
    "golden-set-construction.html",
    "grounding-pareto-frontier.html",
    "judge-prompt-variant-matrix.html",
    "live-search-eval-explainer.html",
    "test-time-compute-memory-eval.html",
    "test-time-compute-verifier-eval.html",
}


def test_exec_real_site_known_drifts_only():
    flagged = {p.name for p in sorted((ROOT / "site").rglob("*.html"))
               if exec_check(p.read_text(encoding="utf-8", errors="ignore"))}
    assert flagged == EXEC_DRIFTS


def test_exec_digit_in_first_sentence_passes():
    page = '<section class="exec-summary"><p>Bottom line: 42% faster.</p></section>'
    assert exec_check(page) == []


def test_exec_digit_only_in_second_sentence_flagged():
    page = ('<section class="exec-summary"><p>Bottom line: it works better. '
            'Measured at 42%.</p></section>')
    assert len(exec_check(page)) == 1


def test_exec_no_block_passes():
    assert exec_check("<p>no exec here</p>") == []


def test_table_real_site_clean():
    for p in sorted((ROOT / "site").rglob("*.html")):
        assert tbl_check(p.read_text(encoding="utf-8", errors="ignore")) == [], p.name


def test_table_in_tw_wrapper_passes():
    assert tbl_check('<div class="tw"><table><tr><td>x</td></tr></table></div>') == []


def test_bare_table_flagged():
    assert len(tbl_check('<table><tr><td>x</td></tr></table>')) == 1


def test_table_inline_overflow_passes():
    assert tbl_check('<div style="overflow-x:auto"><table></table></div>') == []


def test_cli_rcs():
    r1 = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_exec_lead_number_w960.py")],
                        capture_output=True, text=True)
    assert r1.returncode == 1 and r1.stdout.count("DRIFT ") == 10
    r2 = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_table_ancestry_scroll_w960.py")],
                        capture_output=True, text=True)
    assert r2.returncode == 0 and "checked 148 pages" in r2.stdout
