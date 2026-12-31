"""W958: at most one fetchpriority=high per page; high implies not lazy."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_img_fetchpriority_w958 import check_page  # noqa: E402


def test_real_site_known_drifts_only():
    flagged = {p.name for p in sorted((ROOT / "site").rglob("*.html"))
               if check_page(p.read_text(encoding="utf-8", errors="ignore"))}
    assert flagged == {"h3-social-gallery.html", "videos.html"}


def test_single_high_eager_passes():
    page = '<img src="a.webp" fetchpriority="high" loading="eager">' \
           '<img src="b.webp" loading="lazy">'
    assert check_page(page) == []


def test_no_high_passes():
    assert check_page('<img src="a.webp" loading="lazy">') == []


def test_two_highs_flagged():
    page = '<img src="a.webp" fetchpriority="high"><img src="b.webp" fetchpriority="high">'
    assert any("max 1" in i for i in check_page(page))


def test_high_and_lazy_flagged():
    assert any("high and loading=lazy" in i for i in
               check_page('<img src="a.webp" fetchpriority="high" loading="lazy">'))


def test_cli_rc_one_with_two_drifts():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_img_fetchpriority_w958.py")],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stdout + r.stderr
    assert r.stdout.count("DRIFT ") == 2
    assert "checked 148 pages" in r.stdout
