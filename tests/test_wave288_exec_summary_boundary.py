"""Wave 288 — test-time-compute exec summaries gain grounded Boundary lines."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def exec_summary(page):
    t = (ROOT / "site" / page).read_text(encoding="utf-8")
    m = re.search(r'<section class="exec-summary".*?</section>', t, re.S)
    assert m, page
    return m.group(0)


def test_memory_summary_has_boundary():
    seg = exec_summary("test-time-compute-memory-eval.html")
    assert "<strong>Bottom line:</strong>" in seg
    assert "<strong>Boundary:</strong>" in seg
    assert "307 live" in seg and "<strong>Next:</strong>" in seg


def test_verifier_summary_has_boundary():
    seg = exec_summary("test-time-compute-verifier-eval.html")
    assert "<strong>Bottom line:</strong>" in seg
    assert "<strong>Boundary:</strong>" in seg
    assert "deterministic synthetic" in seg and "<strong>Next:</strong>" in seg


def test_table_scroll_cli_clean():
    import subprocess
    r = subprocess.run(["python3", "scripts/check_table_scroll_wrap.py"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
