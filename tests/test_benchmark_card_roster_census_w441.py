"""W969->W441: benchmark-card roster census — C1 completeness, C2 landing, C3 prose.

Pins the law the five-way gates (W950/W953/W956, hard-coded 5-page list)
cannot state: the roster must equal the CONTENT-DERIVED census of pages
carrying the commands, anchors must land the recruiter on the card, and
the card's own prose cardinality must equal the roster.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_benchmark_card_roster_census_w441 as w441  # noqa: E402

CARD = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())
C1_CMD, C2_CMD, C3_CMD = CARD["commands"]


def test_live_site_clean():
    assert w441.check_all(ROOT) == []


def test_census_carrier_outside_roster_flagged(tmp_path):
    """A 6th page copying the snippet: every five-way gate stays green; C1 does not."""
    card = dict(CARD)
    found = {f"site/{e.split('#', 1)[0]}" for e in card["audit_90s_pages"]} \
        | {card["source"], "site/rogue-copy.html"}
    issues = w441.check_census(card, found)
    assert any("rogue-copy" in i and "carrier not in roster" in i for i in issues)


def test_roster_page_without_snippet_flagged(tmp_path):
    card = dict(CARD)
    found = {f"site/{e.split('#', 1)[0]}" for e in card["audit_90s_pages"]} \
        - {"site/index.html"} | {card["source"]}
    issues = w441.check_census(card, found)
    assert any("index.html" in i and "missing snippet" in i for i in issues)


def _mkpage(anchors=1, footnote_delta=600, pre_before=False):
    pre = "<pre>%s</pre>" % C1_CMD
    anchor = '<div id="audit-90s"></div>'
    body = (pre + anchor * anchors) if pre_before else (anchor * anchors + pre)
    gap = "x" * max(0, footnote_delta - len(body))
    return f"<html><body>{body}{gap}<p>Footnote: census (1 in tests/ + 1 in matcher-bench/tests, measured 2026-01-01)</p></body></html>"


def _mini_root(tmp_path, page_html):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "p.html").write_text(page_html, encoding="utf-8")
    return tmp_path


def _card_for(page):
    return {**CARD, "audit_90s_pages": [f"{page}#audit-90s"]}


def test_duplicate_anchor_flagged(tmp_path):
    root = _mini_root(tmp_path, _mkpage(anchors=2))
    issues = w441.check_landing(_card_for("p.html"), root)
    assert any("2 audit-90s anchors" in i for i in issues)


def test_command_block_before_anchor_flagged(tmp_path):
    root = _mini_root(tmp_path, _mkpage(pre_before=True))
    issues = w441.check_landing(_card_for("p.html"), root)
    assert any("BEFORE the anchor" in i for i in issues)


def test_footnote_too_far_after_anchor_flagged(tmp_path):
    root = _mini_root(tmp_path, _mkpage(footnote_delta=w441.ANCHOR_PROX + 500))
    issues = w441.check_landing(_card_for("p.html"), root)
    assert any("Footnote" in i and "after anchor" in i for i in issues)


def test_suffixed_ids_are_not_anchors(tmp_path):
    """Regression: id="audit-90s-copy-all"/"-status" must NOT count as landing anchors."""
    page = ('<div id="audit-90s-copy-all"></div><div id="audit-90s-status"></div>'
            + _mkpage()[len("<html><body>"):-len("</body></html>")])
    root = _mini_root(tmp_path, f"<html><body>{page}</body></html>")
    assert not any("anchors, want 1" in i for i in w441.check_landing(_card_for("p.html"), root))


def test_prose_cardinality_mismatch_and_digits():
    assert any("five audit-90s" in i for i in
               w441.check_prose("five audit-90s cards", CARD))
    assert w441.check_prose("4 audit-90s pages", CARD) == []


def test_prose_vacuous_flagged():
    assert any("vacuous" in i for i in w441.check_prose("no count here", CARD))


def test_cli_rc0_on_live_tree():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_benchmark_card_roster_census_w441.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "ROSTER_CENSUS_OK" in r.stdout


def test_cli_rc2_on_bad_root():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_benchmark_card_roster_census_w441.py"),
                        "--root", "/nonexistent-w441"], capture_output=True, text=True)
    assert r.returncode == 2 and "INPUT LAW" in r.stdout
