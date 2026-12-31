"""W581 Expect-line attribution vs footnote scope (see gate docstring).

Non-vacuity: E1 fires on a bare-undisclosed count; the live pages pass ONLY
because each carries the pinned-subset reconciliation sentence, which test_
live_pages_ship_reconciliation pins — delete the sentence from the pages and
this suite goes red naming the rule.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_card_expect_scope_w581 as g  # noqa: E402

CMDS = ("python3 run_all_benchmarks.py --summary\n"
        "pytest -q &amp;&amp; pytest -q matcher-bench/tests\n"
        "python3 ../build/preflight_publish_audit.py --dry-run")
ATTR = f'data-copy-cmd="{CMDS}"'
FOOT = ("bare <code>pytest -q</code> collects more "
        "(6,317 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31)")


def page(expect_lines, footnote="", extra=""):
    blocks = "".join(f"<div>Expect: {e}</div>" for e in expect_lines)
    return (f"<html><button {ATTR}>Copy</button>{blocks}"
            f"<p>Footnote: {footnote}{extra}</p></html>")


TOK = ["<code>SUMMARY: 5 not-reproducible · 14 reproduced</code>",
       "<code>498 passed (0 failed, 0 network calls)</code>",
       "<code>PREFLIGHT AUDIT: findings listed</code>"]


def rules(res):
    return {f["rule"] for f in res["findings"]}


def test_e1_undisclosed_subset_count_fires():
    # 498 != 6317, != 6322, never declared a subset -> contradiction with paste
    res = g.analyze(page(TOK, FOOT))
    assert rules(res) == {"E1"}
    f = res["findings"][0]
    assert f["count"] == 498 and f["expect_index"] == 1


def test_e2_subset_declared_but_denominator_missing():
    res = g.analyze(page(TOK, "", extra=" 498 is the pinned offline-check subset"))
    assert rules(res) == {"E2"}


def test_full_reconciliation_clean():
    res = g.analyze(page(TOK, FOOT, extra=" 498 is the pinned offline-check subset"))
    assert res["findings"] == [] and res["advisories"] == []


def test_denominator_match_clean_without_subset_claim():
    # Expect prints what the paste prints: no subset sentence needed
    res = g.analyze(page([TOK[0], "<code>6,317 passed (0 failed)</code>", TOK[2]], FOOT))
    assert res["findings"] == []


def test_merged_expect_block_pairs_positionally():
    # card/index shape: ONE block, three <code> bodies
    merged = page([" · ".join(TOK)], FOOT,
                  extra=" 498 is the pinned offline-check subset")
    res = g.analyze(merged)
    assert res["findings"] == [] and res["advisories"] == []
    assert [t for t in res["tokens"]] == [
        "SUMMARY: 5 not-reproducible · 14 reproduced",
        "498 passed (0 failed, 0 network calls)",
        "PREFLIGHT AUDIT: findings listed"]


def test_e3_mispair_advisory_and_strict():
    swapped = page(list(reversed(TOK)), FOOT,
                   extra=" 498 is the pinned offline-check subset")
    res = g.analyze(swapped)
    assert res["findings"] == []
    assert {a["rule"] for a in res["advisories"]} == {"E3"}
    root = Path(__file__).resolve().parent.parent
    strict = g.check(root, strict=False)  # real pages: kinds align
    assert strict["advisories"] == []
    assert g.check(root)["escalated"] == 0


def test_input_errors():
    with pytest.raises(g.InputLaw):
        g.analyze("<html><button>no cmd</button></html>")
    with pytest.raises(g.InputLaw):
        g.analyze('<button data-copy-cmd="pytest -q">x</button><div>Expect: 1</div>')
    with pytest.raises(g.InputLaw):
        g.check(Path("/nonexistent-repo-root-w581"))


def test_boundary_refused():
    assert g.main(["--root", "/home/jonathon/ZWork"]) == 3


def test_live_pages_ship_reconciliation():
    # the ONLY reason the 498 Expect is legal on the five carriers
    rep = g.check(Path(__file__).resolve().parent.parent)
    assert rep["findings"] == [] and rep["pages_checked"] == 5
    for pg in rep["pages"]:
        assert 498 in pg["subsets"], pg["page"]
        assert pg["discloses_more"], pg["page"]
        assert any(t == "498 passed (0 failed, 0 network calls)"
                   for t in pg["tokens"]), pg["page"]


def test_deterministic_envelope(tmp_path):
    root = Path(__file__).resolve().parent.parent
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert g.main(["--root", str(root), "--json-out", str(a)]) == 0
    assert g.main(["--root", str(root), "--json-out", str(b)]) == 0
    assert a.read_bytes() == b.read_bytes()
    env = json.loads(a.read_text())
    assert env["schema"] == "l3-portfolio/card-expect-scope/v1"
    assert env["root"] == str(root)
    assert env["pages_checked"] == 5 and env["findings"] == []
