import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = {n: (SITE / n).read_text(encoding="utf-8")
         for n in ("proof-matrix.html", "recruiter-pack.html")}
CMDS = ("python3 run_all_benchmarks.py --summary",
        "pytest -q && pytest -q matcher-bench/tests",
        "python3 ../build/preflight_publish_audit.py --dry-run")


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0
    return html[i:i + 6000]


def test_copy_cmd_identical_on_both_pages():
    copies = set()
    for name, html in PAGES.items():
        m = re.search(r'data-copy-cmd="([^"]+)"', _audit90(html))
        assert m, name
        copies.add(m.group(1).replace("&#10;", "\n").replace("&amp;", "&"))
    assert len(copies) == 1
    assert copies.pop().splitlines() == list(CMDS)


def test_pre_blocks_list_all_three_commands():
    for name, html in PAGES.items():
        seg = _audit90(html)
        for cmd in CMDS:
            assert cmd.replace("&", "&amp;") in seg, (name, cmd)


def test_expect_footnotes_aligned_with_live_summary():
    # Live: `python3 run_all_benchmarks.py --summary` -> SUMMARY: 3 not-reproducible · 14 reproduced
    for name, html in PAGES.items():
        seg = _audit90(html)
        assert "3 not-reproducible" in seg and "14 reproduced" in seg, name
        assert "498 passed" in seg and "PREFLIGHT AUDIT: findings listed" in seg, name
    assert "0 API keys" in _audit90(PAGES["proof-matrix.html"])
    assert "exit 1 = scrub needed" in _audit90(PAGES["proof-matrix.html"])
    assert "498 passed (0 failed, 0 network calls)" in _audit90(PAGES["recruiter-pack.html"])
