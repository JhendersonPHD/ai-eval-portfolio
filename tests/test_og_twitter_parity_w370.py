"""Wave 370 — OpenGraph / Twitter Card parity."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_og_twitter_parity_w370 import check_dir, check_text, main, parity_ok  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_og_twitter_parity_w370.py"
GOOD = ('<meta property="og:title" content="Eval Lab"><meta property="og:description" content="d">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<meta name="twitter:title" content="Eval Lab — AI Eval Portfolio">'
        '<meta name="twitter:description" content="d2">')


def test_good_page_and_parity_rule():
    assert check_text("x.html", GOOD) == []
    assert parity_ok("Eval Lab — AI Eval Portfolio", "Eval Lab")
    assert not parity_ok("Other Lab", "Eval Lab")


def test_missing_meta_flagged():
    assert "x.html:OG_TITLE_MISSING" in check_text("x.html", "<html></html>")
    assert "x.html:TWITTER_CARD_MISSING" in check_text("x.html", "<html></html>")
    no_tw = GOOD.replace('<meta name="twitter:title" content="Eval Lab — AI Eval Portfolio">', "")
    assert check_text("x.html", no_tw) == ["x.html:TWITTER_TITLE_MISSING"]


def test_check_dir_and_cli(tmp_path):
    (tmp_path / "good.html").write_text(GOOD, encoding="utf-8")
    (tmp_path / "bad.html").write_text("<html></html>", encoding="utf-8")
    assert any("bad.html" in f for f in check_dir(tmp_path))
    assert main(["--dir", str(tmp_path)]) == 1
    assert main(["--dir", str(tmp_path / "missing")]) == 2


def test_real_site_parity():
    site = Path(__file__).resolve().parents[1] / "site"
    assert check_dir(site) == []
    r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0 and "OG_TWITTER_PARITY_OK" in r.stdout
