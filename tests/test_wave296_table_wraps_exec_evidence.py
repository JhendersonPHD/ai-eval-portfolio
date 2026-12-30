"""Wave 296: tables scroll on mobile; exec-summaries cite a number."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_table_wraps import check_page as check_tables  # noqa: E402
from check_exec_summary_sentences import exec_summary_issues  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_all_site_tables_wrapped():
    for p in sorted((ROOT / "site").glob("*.html")):
        assert check_tables(p.read_text(encoding="utf-8", errors="ignore")) == [], p.name


def test_bare_table_flagged_and_wrapped_table_clean():
    assert check_tables("<table><tr><td>x</td></tr></table>") == [1]
    assert check_tables('<div class="tw" tabindex="0"><table></table></div>') == []
    assert check_tables('<div class="bro-table-scroll"><table></table></div>') == []


def test_exec_summary_without_number_flagged():
    assert exec_summary_issues(
        '<section class="exec-summary"><p>Strong results, great quality.</p></section>')
    assert exec_summary_issues(
        '<section class="exec-summary"><p>Alpha 0.83 to 0.41 on the fixture.</p></section>') == []


def test_all_exec_summaries_cite_a_number():
    for p in sorted((ROOT / "site").glob("*.html")):
        assert exec_summary_issues(p.read_text(encoding="utf-8", errors="ignore")) == [], p.name
