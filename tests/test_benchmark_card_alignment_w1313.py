import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = {n: (SITE / n).read_text(encoding="utf-8")
         for n in ("index.html", "proof-matrix.html", "recruiter-pack.html")}


def test_headline_numbers_aligned_across_pages():
    for name, html in PAGES.items():
        assert "36" in html, f"{name} missing 36 studies"
        assert "14/14" in html, f"{name} missing 14/14"
        assert "498" in html, f"{name} missing 498 checks"


def test_proof_matrix_commands_have_expect_footnote():
    html = PAGES["proof-matrix.html"]
    assert "run_all_benchmarks.py --summary" in html
    assert "pytest -q" in html
    assert "14 reproduced" in html and "498 passed" in html and "PREFLIGHT AUDIT: findings listed" in html


def test_air_gap_no_l2_paths_or_lan_ips():
    for name, html in PAGES.items():
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
