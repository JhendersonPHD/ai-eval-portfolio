"""W959: canonical == filename URL (index.html -> bare root), unique, LD url matches."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_canonical_filename_w959 import check_page, expected_canonical  # noqa: E402


def _page(canon, extra=""):
    return f'<link rel="canonical" href="{canon}">' + extra


def test_real_site_clean():
    for p in sorted((ROOT / "site").rglob("*.html")):
        rel = p.relative_to(ROOT / "site").as_posix()
        assert check_page(p.read_text(encoding="utf-8", errors="ignore"), rel) == [], rel


def test_expected_canonical_index_exception():
    assert expected_canonical("index.html") == "https://jonathonhendersonphd.com/"
    assert expected_canonical("case-studies/x.html") == \
        "https://jonathonhendersonphd.com/case-studies/x.html"


def test_good_page_passes():
    assert check_page(_page("https://jonathonhendersonphd.com/foo.html"), "foo.html") == []


def test_wrong_filename_flagged():
    assert any("!= filename URL" in i for i in
               check_page(_page("https://jonathonhendersonphd.com/bar.html"), "foo.html"))


def test_index_with_html_suffix_flagged():
    assert check_page(_page("https://jonathonhendersonphd.com/index.html"), "index.html")


def test_missing_and_duplicate_canonical():
    assert check_page("<p>none</p>", "foo.html") == ["no canonical link"]
    dup = _page("https://jonathonhendersonphd.com/foo.html") * 2
    assert any("exactly 1" in i for i in check_page(dup, "foo.html"))


def test_ld_url_mismatch_flagged():
    ld = ('<script type="application/ld+json">'
          '{"@context": "https://schema.org", "@type": "WebPage", '
          '"url": "https://jonathonhendersonphd.com/other.html"}</script>')
    assert any("JSON-LD url" in i for i in
               check_page(_page("https://jonathonhendersonphd.com/foo.html", ld), "foo.html"))


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_canonical_filename_w959.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "checked 148 pages" in r.stdout
