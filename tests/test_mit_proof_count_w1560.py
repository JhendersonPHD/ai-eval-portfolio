"""W453 — proof-section count law (inner w1560).

Pass@k joined the benchmark card at W409 and Wilson at W412 while the
intro copy still read "Two MIT-licensed ... CLIs" and the close "Both
are MIT-licensed". check_card() names every tool so it stayed green;
nothing compared the prose count to the bullets. Pinned here.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_mit_tool_proof_w406 import WORDS, check_count, main  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

BULLET = ('<li><code>python3 site/oss-tools/{name} --demo</code> — '
          'demo prints <code>{out}</code>.</li>')
NAMES = [("judge_kappa_gate.py", "kappa=0.5238"),
         ("retry_latency_budget.py", "p90=4500.0ms"),
         ("pass_at_k_gate.py", "pass@3=0.3542"),
         ("wilson_ci_gate.py", "Wilson CI [0.7149, 0.9166]")]


def card(word_intro="Four", word_close="four", keep=(0, 1, 2, 3)):
    lis = "\n".join(BULLET.format(name=n, out=o) for n, o in
                    (NAMES[i] for i in keep))
    return ("<h2>MIT OSS tool proof</h2>\n"
            f"<p>{word_intro} MIT-licensed, stdlib-only CLIs back the claims:</p>\n"
            f"<ul>\n{lis}\n</ul>\n"
            f"<p>All {word_close} are MIT-licensed and zero-leak.</p>\n"
            "</section>")


def test_real_card_passes_count_law():
    text = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(
        encoding="utf-8")
    assert check_count(text, 4) == []
    assert main([]) == 0


def test_stale_two_vs_four_bullets_flagged():
    issues = check_count(card(word_intro="Two", word_close="both"), 4)
    assert any("'Two MIT-licensed'" in i for i in issues)
    assert any("close says 'All both are'" in i or
               "close line not found" in i for i in issues)


def test_bullet_count_must_equal_tools():
    issues = check_count(card(keep=(0, 1, 2)), 4)
    assert any("3 <li> bullets, TOOLS names 4" in i for i in issues)


def test_missing_close_line_flagged():
    html = card().replace("<p>All four are MIT-licensed", "<p>MIT-licensed")
    assert any("close line not found" in i for i in check_count(html, 4))


def test_no_section_is_fatal_for_the_law():
    assert check_count("<p>nothing here</p>", 4) == \
        ["proof section not found for count check"]


def test_words_table_extends():
    assert WORDS[6] == "six"
    issues = check_count(card(word_intro="Six", word_close="six",
                              keep=(0, 1, 2, 3)), 6)
    assert any("4 <li> bullets" in i for i in issues)
    assert not any("intro" in i for i in issues)
