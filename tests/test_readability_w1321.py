import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
HTML = {n: (SITE / n).read_text(encoding="utf-8") for n in PAGES}


def _first_block(html, marker, end="</section>"):
    assert marker in html, marker
    return html.split(marker, 1)[1].split(end, 1)[0]


def test_exec_summaries_short_and_plain():
    for name in ("index.html", "eval-reproduction-guide.html"):
        block = _first_block(HTML[name], 'class="exec-summary"')
        assert len(block.split()) <= 120, (name, len(block.split()))
        assert "ZWork" not in block and "Probate" not in block, name


def test_banners_carry_what_evidence_boundary():
    for name in ("index.html", "proof-matrix.html", "recruiter-pack.html"):
        block = _first_block(HTML[name], 'class="pm-exec-banner"', end="</p>")
        assert len(block.split()) <= 120, (name, len(block.split()))
        for frag in ("36", "14/14", "498"):
            assert frag in block, (name, frag)
        assert "ZWork" not in block and "Probate" not in block, name


def test_all_tables_mobile_wrapped():
    for name, html in HTML.items():
        for m in re.finditer(r"<table\b", html):
            ctx = html[max(0, m.start() - 300):m.start()]
            assert re.search(r'class="[^"]*\n?tw\b[^"]*" tabindex="0"', ctx) or \
                   re.search(r'class="[^"]*\btw\b[^"]*" tabindex="0"', ctx), (name, m.start())
