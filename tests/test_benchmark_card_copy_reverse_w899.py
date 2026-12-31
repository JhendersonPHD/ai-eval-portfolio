"""W899: every data-copy-cmd in the audit-90s card must be one of the
pinned 3 commands or the combined block — a stale extra button fails."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_benchmark_card", ROOT / "scripts" / "check_benchmark_card.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CMDS = mod.EXPECTED_COMMANDS
COMBINED = "\n".join(CMDS)


def _card(extra_copy=None):
    copies = [COMBINED, *CMDS] + ([extra_copy] if extra_copy else [])
    btns = "".join(f'<button data-copy-cmd="{c}">Copy</button>' for c in copies)
    pres = "".join(f"<pre>{c}</pre>" for c in CMDS)
    return (
        '<section id="audit-90s"><h2>3 Commands</h2>'
        f"{btns}{pres}"
        '<p>Expect: <code>SUMMARY: 5 not-reproducible · 14 reproduced</code> '
        '<code>498 passed (0 failed, 0 network calls)</code></p>'
        '<p>Copy-All: all 3 verification commands</p>'
        '<p>Footnote: 498 is the pinned offline-check subset verified '
        '2026-12-30; bare pytest -q collects more (5,791 in tests/ + 5 in '
        'matcher-bench/tests, measured 2026-12-30)</p></section></main>'
    )

def test_clean_card_has_no_reverse_issue():
    issues, _ = mod.check_page(_card())
    assert not [i for i in issues if "data-copy-cmd not a pinned" in i], issues

def test_stale_extra_button_flagged():
    issues, _ = mod.check_page(_card("python3 run_all_benchmarks.py --only cs05"))
    assert any("data-copy-cmd not a pinned" in i and "--only cs05" in i for i in issues)


def test_real_pages_pass_reverse_law():
    for page in mod.PAGES:
        issues, _ = mod.check_page((ROOT / page).read_text(encoding="utf-8"))
        assert not [i for i in issues if "data-copy-cmd not a pinned" in i], (page, issues)
