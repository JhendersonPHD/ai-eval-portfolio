import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_case_study_table_scroll_w1019 as chk

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site/style.css").read_text()
RULE = ("@media (max-width: 720px){\n"
        "  table:not([class]){display:block;overflow-x:auto}\n"
        "  table.wt-tbl{display:block;overflow-x:auto}\n}")


def _fixture(tmp_path, html, css=RULE):
    (tmp_path / "site/case-studies").mkdir(parents=True)
    (tmp_path / "site/style.css").write_text(css)
    (tmp_path / "site/case-studies/demo.html").write_text(html)
    return tmp_path


def test_real_pages_covered():
    assert chk.check(ROOT) == []


def test_covered_classes_parsed():
    assert {"wt-tbl", "cs25-table", "lat-table"} <= chk._covered_classes(CSS)


def test_classless_ok(tmp_path):
    assert chk.check(_fixture(tmp_path, "<table><tr><td>1</td></tr></table>")) == []


def test_uncovered_class_flagged(tmp_path):
    issues = chk.check(_fixture(tmp_path, '<table class="mystery"><tr><td>1</td></tr></table>'))
    assert any("mystery" in i for i in issues)


def test_missing_rule_flagged(tmp_path):
    assert chk.check(_fixture(tmp_path, "<table></table>", css="body{}"))
