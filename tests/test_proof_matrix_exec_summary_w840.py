"""W840: proof-matrix exec summary + all table wrappers keyboard-focusable."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_proof_matrix_has_exec_summary():
    html = (SITE / "proof-matrix.html").read_text(encoding="utf-8")
    m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
    assert m, "exec-summary section missing"
    assert "In one sentence" in m.group(0)
    for claim in ("36 case studies", "14/14", "498"):
        assert claim in m.group(0), claim


def test_exec_summary_follows_header():
    html = (SITE / "proof-matrix.html").read_text(encoding="utf-8")
    assert html.index("</header>") < html.index('class="exec-summary"')


def test_every_table_wrapper_is_keyboard_focusable():
    for p in sorted(SITE.rglob("*.html")):
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<table", html):
            pre = html[max(0, m.start() - 250):m.start()]
            assert "tabindex" in pre or 'class="tw' in pre, (p.name, pre[-100:])
