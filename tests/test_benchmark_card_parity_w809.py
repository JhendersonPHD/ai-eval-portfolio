import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGES = {n: (HERE.parent / "site" / n).read_text()
         for n in ("index.html", "proof-matrix.html", "recruiter-pack.html", "eval-reproduction-guide.html")}


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0
    return html[i:i + 12000]


def test_all_four_pages_share_copy_cmd_and_expect():
    copies = set()
    for name, html in PAGES.items():
        seg = _audit90(html)
        m = re.search(r'data-copy-cmd="([^"]+)"', seg)
        assert m, name
        copies.add(m.group(1).replace("&#10;", "\n").replace("&amp;", "&"))
        for cmd in ("python3 run_all_benchmarks.py --summary",
                    "pytest -q && pytest -q matcher-bench/tests",
                    "python3 ../build/preflight_publish_audit.py --dry-run"):
            assert cmd.replace("&", "&amp;") in seg, (name, cmd)
        assert "SUMMARY: 3 not-reproducible" in seg and "14 reproduced" in seg, name
        assert "498 passed (0 failed, 0 network calls)" in seg, name
        assert "PREFLIGHT AUDIT: findings listed" in seg and "exit 1 = scrub needed" in seg, name
    assert len(copies) == 1, copies


def test_no_stale_14_of_14_title():
    for name, html in PAGES.items():
        assert "Recompute 14/14 Harnesses" not in html, name


def test_air_gap():
    for name, html in PAGES.items():
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
