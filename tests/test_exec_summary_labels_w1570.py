"""Wave 1570 (et1): exec-summary labels ordered/distinct + mobile table scroll."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_exec_summary_labels.py"
sys.path.insert(0, str(ROOT / "scripts"))
from check_exec_summary_labels import check_labels, check_mobile_table_scroll  # noqa: E402

GOOD = """<section class="exec-summary"><h2>In 15 seconds</h2>
<p><strong>Bottom line:</strong> 36 case studies, every number re-runnable offline in 90 seconds.</p>
<p><strong>What:</strong> a hiring-ready portfolio for AI Eval roles with runnable harnesses.</p>
<p><strong>Evidence:</strong> 14/14 harnesses reproduce byte-for-byte, 498 checks.</p>
<p><strong>Boundary:</strong> no client data, no API keys.</p>
<p><strong>So what:</strong> hiring managers shortlist on measured judge agreement.</p>
<p class="exec-next"><strong>Next:</strong> run the 3 audit commands below.</p></section>"""


def test_index_and_css_pass():
    r = subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_good_fixture_passes():
    assert check_labels(GOOD) == []


def test_duplicate_so_what_flagged():
    bad = GOOD.replace(
        "hiring managers shortlist on measured judge agreement.",
        "every number re-runnable offline in 90 seconds.")
    assert any("near-duplicate" in i for i in check_labels(bad))


def test_wrong_order_flagged():
    bad = GOOD.replace("<strong>What:</strong>", "<strong>Evidence:</strong>").replace(
        "<strong>Evidence:</strong> 14/14", "<strong>What:</strong> 14/14", 1)
    assert any("label order" in i for i in check_labels(bad))


def test_what_without_role_family_flagged():
    bad = GOOD.replace("for AI Eval roles", "for generalist roles")
    assert any("role family" in i for i in check_labels(bad))


def test_mobile_table_scroll_rule_present():
    css = (ROOT / "site" / "style.css").read_text()
    assert check_mobile_table_scroll(css) == []
    assert check_mobile_table_scroll("main table:not(.tw table){color:red}") != []
