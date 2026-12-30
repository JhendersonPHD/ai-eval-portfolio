"""Wave 328 — long-table scrollport + exec-summary distinctness."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_long_table_scrollport import (  # noqa: E402
    check_exec_distinct, check_long_tables, check_page, main,
)

ROOT = Path(__file__).resolve().parents[1]


def _tw(rows, classes="tw"):
    body = "".join(f"<tr><td>{i}</td></tr>" for i in range(rows))
    return f'<div class="{classes}" tabindex="0" role="region" aria-label="t"><table>{body}</table></div>'


def test_long_unmarked_flagged():
    assert check_long_tables(_tw(10))


def test_long_marked_clean():
    assert check_long_tables(_tw(10, "tw max-h")) == []
    assert check_long_tables(_tw(27, "tw") .replace('class="tw"', 'class="tw" data-long-table')) == []


def test_short_unmarked_clean():
    assert check_long_tables(_tw(9)) == []


def test_exec_so_what_repeat_flagged():
    page = ('<section class="exec-summary"><p><strong>Bottom line:</strong> '
            'the judge is biased by position and verbosity in every run.</p>'
            '<p><strong>Evidence:</strong> 36 run-pairs show the bias.</p>'
            '<p><strong>So what:</strong> the judge is biased by position and '
            'verbosity in every run.</p></section>')
    assert any("repeats Bottom line" in i for i in check_exec_distinct(page))


def test_exec_evidence_ungrounded_flagged():
    page = ('<section class="exec-summary"><p><strong>Bottom line:</strong> '
            'the gate works well for everyone.</p>'
            '<p><strong>Evidence:</strong> it is a very good gate.</p>'
            '<p><strong>So what:</strong> teams can trust it more.</p></section>')
    assert any("ungrounded" in i for i in check_exec_distinct(page))


def test_exec_grounded_by_pointer_clean():
    page = ('<section class="exec-summary"><p><strong>Bottom line:</strong> '
            'the gate works well for everyone.</p>'
            '<p><strong>Evidence:</strong> the receipt below records 8/8 hits.</p>'
            '<p><strong>So what:</strong> teams can trust it more.</p></section>')
    assert check_exec_distinct(page) == []


def test_site_clean():
    assert main(["--root", str(ROOT)]) == 0
    assert check_page((ROOT / "site/recruiter-benchmark-card.html").read_text()) == []
