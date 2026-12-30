"""W845: benchmark-card command snippets stay aligned across all 4 cards.

Footnote counts are owned by test_benchmark_card_live_count_w1352.py and
ops/update_benchmark_counts.py. This pins the other half: the copy-all
button, the visible <pre> block, and the footnote's "3 commands" claim
must all name the same three commands, and every script they name must
exist on disk (strict L2/L3 air-gap: paths relative to ai-eval-portfolio/).
"""
import html as html_mod
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
CANONICAL = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]


def _page(name):
    return (ROOT / "site" / name).read_text(encoding="utf-8")


def test_copy_all_button_matches_canonical_commands():
    for name in PAGES:
        m = re.search(r'id="audit-90s-copy-all"[^>]*data-copy-cmd="([^"]*)"', _page(name))
        assert m, name
        assert html_mod.unescape(m.group(1)).split("\n") == CANONICAL, name


def test_visible_pre_block_matches_canonical_commands():
    # index/proof-matrix/guide render one combined <pre>; recruiter-pack
    # renders three single-command <pre> blocks. Flatten all pre lines and
    # keep only lines starting with a canonical command prefix.
    for name in PAGES:
        blocks = re.findall(r"<pre[^>]*><code[^>]*>(.*?)</code></pre>", _page(name), re.S)
        lines = [html_mod.unescape(l).strip() for b in blocks for l in b.splitlines() if l.strip()]
        kept = [l for l in lines if l in CANONICAL]
        assert kept == CANONICAL, (name, kept)


def test_footnote_claims_three_commands_and_scripts_exist():
    for name in PAGES:
        h = _page(name)
        assert "re-run the 3 commands" in h, name
        assert "third command runs from ai-eval-portfolio/" in h, name
    assert (ROOT / "run_all_benchmarks.py").is_file()
    assert (ROOT.parent / "build" / "preflight_publish_audit.py").is_file()
    assert (ROOT / "matcher-bench" / "tests").is_dir()
