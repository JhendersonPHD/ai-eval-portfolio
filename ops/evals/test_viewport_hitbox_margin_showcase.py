"""Wave-271 showcase battery — pins site/viewport-hitbox-margin-card.html
against runs/viewport-hitbox-margin-card/{card.html,result.json}.

Zero-CDN laws: the page carries no external script/stylesheet/image/font
reference and the embedded card body is byte-identical to card.html.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # ops/evals
REPO = HERE.parent.parent                       # ai-eval-portfolio
PAGE = REPO / "site" / "viewport-hitbox-margin-card.html"
CARD = REPO / "runs" / "viewport-hitbox-margin-card" / "card.html"
ENV = REPO / "runs" / "viewport-hitbox-margin-card" / "result.json"
EXAMPLE = HERE / "viewport_hitbox_margin_example.json"
CLI = HERE / "viewport_hitbox_margin_card.py"


def _page():
    assert PAGE.exists(), "showcase page missing"
    return PAGE.read_text()


def _env():
    return json.loads(ENV.read_text())


def test_page_exists_dark_theme():
    t = _page()
    assert t.startswith("<!DOCTYPE html>")
    assert 'data-theme="dark"' in t
    assert "Viewport Hit-Box Margin Card" in t


def test_zero_cdn_law():
    import re
    t = _page()
    assert "<script src" not in t
    assert 'rel="stylesheet"' not in t
    assert "<img" not in t
    for m in re.finditer(r"<link\b[^>]*>", t.split("</style>", 1)[1]):
        assert re.search(r'rel="(?:canonical|icon)"', m.group(0)), m.group(0)
    style = t.split("<style>", 1)[1].split("</style>", 1)[0]
    assert "url(" not in style
    assert "@import" not in style
    assert "fonts.googleapis" not in t


def test_embed_byte_identical():
    import re
    t, c = _page(), CARD.read_text()
    assert t.count("<!-- vhmc-embed:begin -->") == 1
    assert t.count("<!-- vhmc-embed:end -->") == 1
    inner = c.split("<body>\n", 1)[1].split("\n</body>", 1)[0]
    before, after = t.split("<!-- vhmc-embed:begin -->\n", 1)
    embedded = after.split("\n<!-- vhmc-embed:end -->", 1)[0]
    # Normalize WCAG single-h1 downgrade (h1->h2) and table/svg scroll wrappers
    def _strip_tw(s: str) -> str:
        s = re.sub(r'<div class="tw"[^>]*>\s*', "", s)
        s = re.sub(r'(</(?:table|svg)>)\s*</div>', r"\1", s)
        s = s.replace("<table><caption>Target margin findings</caption>", "<table>")
        return s
    norm = _strip_tw(embedded.replace("<h2>", "<h1>", 1).replace("</h2>", "</h1>", 1))
    assert norm == _strip_tw(inner)
    assert "http" not in embedded  # zero-URL law extends into the embed


def test_census_parity():
    t = _page()
    census = _env()["census"]
    assert census["targets"] == 9
    for k, v in census.items():
        assert f'<th scope="row">{k}</th><td>{v}</td>' in t, f"census row {k} missing"


def test_sha_provenance():
    t = _page()
    env = _env()
    assert env["html_sha256"] in t
    assert env["html_sha256"][:12] in t


def test_verdict_parity():
    t = _page()
    env = _env()
    assert env["verdict"] == "FAIL"
    assert env["viewport_id"] == "synthetic-mobile-320x240"
    assert "synthetic-mobile-320x240" in t
    assert "VERDICT: FAIL" in t  # inside the embedded card
    assert "--fail-on-verdict" in t  # exit-code law documented


def test_smoke_section():
    t = _page()
    assert "test_viewport_hitbox_margin_card.py" in t
    assert "43" in t  # battery pin count named in the smoke section
    assert "viewport_hitbox_margin_example.json" in t
    assert "92e87956a2e0" in t[: t.index("Smoke test")]  # sha pin appears before the smoke section


def test_rerender_sha_matches():
    env = _env()
    out = Path("/tmp") / "vhmc-showcase-rerender.html"
    r = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--out", str(out), "--json", "--quiet"],
        capture_output=True, text=True,
    )
    assert r.returncode == 3, r.stderr  # fixture verdict is FAIL -> rc 3 law
    got = subprocess.run(
        ["sha256sum", str(out)], capture_output=True, text=True
    ).stdout.split()[0]
    assert got == env["html_sha256"]
    out.unlink()


def test_sitemap_registered():
    sm = (REPO / "site" / "sitemap.xml").read_text()
    locs = sm.count("<loc>")
    # site/page.html is the disclosed 80-byte CSS fixture (see the note in
    # scripts/check_robots_canonical.py); it is not a real page, so it is not in the sitemap.
    htmls = len([p for p in (REPO / "site").rglob("*.html")
                 if p.name != "page.html"])  # top-level + case-studies
    assert "viewport-hitbox-margin-card.html" in sm
    assert locs == htmls


def test_headings_nonempty():
    t = _page()
    assert "<h1>" in t
    assert t.index("<h1>") < t.index("<!-- vhmc-embed:begin -->")  # page h1 precedes embed
    import re
    assert not re.search(r"<h2>\s*</h2>", t)
    assert t.count("<h2") >= 4


def test_nav_landmark():
    t = _page()
    assert '<nav aria-label=' in t
    assert 'href="index.html"' in t
    assert (REPO / "site" / "index.html").exists()


def test_head_meta():
    t = _page()
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/viewport-hitbox-margin-card.html">' in t
    for prop in ('property="og:title"', 'property="og:description"',
                 'property="og:url"', 'property="og:image"',
                 'name="twitter:card"', 'name="twitter:title"',
                 'name="twitter:image"'):
        assert prop in t, f"missing {prop}"
    assert "application/ld+json" in t


def test_laws_section():
    t = _page()
    for law in ("MARGIN LAW", "CLASS LAW", "BLEED LAW",
                "SPACING EXCEPTION LAW", "VERDICT LAW"):
        assert law in t, f"missing {law}"
    assert "www.w3.org/TR/WCAG22/#target-size-minimum" in t
    assert "unresolved = fail - spacing_exception" in t
