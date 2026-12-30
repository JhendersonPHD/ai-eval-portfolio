import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
HTML = {n: (SITE / n).read_text(encoding="utf-8") for n in PAGES}

COMMANDS = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]
EXPECT = [
    "SUMMARY: 3 not-reproducible",
    "14 reproduced (0 API keys)",
    "498 passed (0 failed, 0 network calls)",
    "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)",
]


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0
    return html[i:i + 12000]


def _copy_cmd(html):
    m = re.search(r'data-copy-cmd="([^"]+)"', _audit90(html))
    assert m, "missing data-copy-cmd"
    return m.group(1).replace("&#10;", "\n").replace("&amp;", "&")


def test_all_four_pages_share_identical_copy_cmd():
    copies = {_copy_cmd(HTML[n]) for n in PAGES}
    assert len(copies) == 1, copies
    assert copies.pop().splitlines() == COMMANDS


def test_all_four_pages_list_commands_and_expect():
    for name in PAGES:
        seg = _audit90(HTML[name]).replace("&amp;", "&").replace("&middot;", "·")
        for cmd in COMMANDS:
            assert cmd in seg, (name, cmd)
        assert "Expect:" in seg, name
        for frag in EXPECT:
            assert frag in seg, (name, frag)


def test_all_four_pages_air_gap():
    for name in PAGES:
        assert "ZWork" not in HTML[name] and "Probate" not in HTML[name], name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", HTML[name]), name
