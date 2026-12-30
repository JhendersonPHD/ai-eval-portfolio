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
STEP_EXPECT = [
    "SUMMARY: 3 not-reproducible · 14 reproduced (0 API keys)",
    "498 passed (0 failed, 0 network calls)",
    "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)",
]


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0
    return html[i:i + 12000]


def _decode(s):
    return s.replace("&#10;", "\n").replace("&amp;", "&").replace("&middot;", "·")


def test_recruiter_pack_step_cards_match_combined_cmd():
    seg = _decode(_audit90(HTML["recruiter-pack.html"]))
    combined = re.findall(r'data-copy-cmd="([^"]+)"', seg)
    assert len(combined) == 4, combined  # 1 combined + 3 step cards
    combined_lines = combined[0].splitlines()
    assert combined_lines == COMMANDS
    steps = combined[1:]
    assert steps == COMMANDS, steps
    # Each step card displays exactly its copy-cmd in <code> and its Expect footnote.
    flat = seg.split('<div class="audit90-card">')[1:]
    assert len(flat) == 3, len(flat)
    for card, cmd, expect in zip(flat, COMMANDS, STEP_EXPECT):
        assert f"<code>{cmd}</code>" in card, cmd
        assert f'data-copy-cmd="{cmd}"' in card, cmd
        assert f"Expect: {expect}" in card, expect


def test_other_pages_have_only_combined_copy_cmd():
    for name in ("index.html", "proof-matrix.html", "eval-reproduction-guide.html"):
        seg = _decode(_audit90(HTML[name]))
        combined = re.findall(r'data-copy-cmd="([^"]+)"', seg)
        assert len(combined) == 1, (name, combined)
        assert combined[0].splitlines() == COMMANDS, name
        assert "Expect:" in seg and "498 passed" in seg, name


def test_recruiter_pack_air_gap():
    html = HTML["recruiter-pack.html"]
    assert "ZWork" not in html and "Probate" not in html
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html)
