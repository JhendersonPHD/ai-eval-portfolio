"""Wave 199 pins — recruiter-pack benchmark card: commands + metric footnotes aligned."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
HTML = (ROOT / "site" / "recruiter-pack.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")

def test_all_three_audit_commands_exist():
    cmds = ["python3 run_all_benchmarks.py --summary",
            "pytest -q &amp;&amp; pytest -q matcher-bench/tests",
            "python3 ../build/preflight_publish_audit.py --dry-run"]
    for cmd in cmds:
        assert cmd in HTML, cmd
    assert (ROOT / "run_all_benchmarks.py").exists()
    assert (ROOT / "scripts" / "check_leak_hygiene.py").exists()
    assert (ROOT / "matcher-bench" / "tests").is_dir()
    assert (ROOT.parent / "build" / "preflight_publish_audit.py").exists()

def test_metric_footnote_dated_and_styled():
    assert 'class="audit90-note"' in HTML
    assert re.search(r"as of 2026-12-\d\d", HTML) and "36 case studies" in HTML
    assert re.search(r"\d{1,3},\d{3} in tests/", HTML) and re.search(r"measured 2026-12-\d\d", HTML)
    assert "14/14 harnesses" in HTML and "498 offline checks" in HTML
    assert ".audit90-note{margin:8px 0 0" in CSS

def test_no_air_gap_leaks():
    assert "GlassThorn" not in HTML and "192.168" not in HTML
