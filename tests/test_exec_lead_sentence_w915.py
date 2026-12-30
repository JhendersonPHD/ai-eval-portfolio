"""W915: exec-summary lead clarity — first sentence <= 30 words,
every sentence <= 35 words (site-wide, via check_all_tables_scroll).

Six Bottom-line leads ran 31-33 words as a single breath under the
old 320-word zone cap; all six were split, preserving every number.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_all_tables_scroll as chk  # noqa: E402

FIXED = [
    "architecture-map.html", "recruiter-pack.html",
    "adversarial-guardrail-rag-eval.html", "pass-at-k-confidence-bands.html",
    "eval-benchmark-reproducibility.html",
    "meta-mcp-tool-discovery-firewall.html",
]


def test_sitewide_exec_lead_laws_clean():
    assert chk.main() == 0


def test_fixed_pages_clean():
    for name in FIXED:
        text = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert chk.issues_for(text, name) == [], name


def test_long_first_sentence_flagged():
    zone = ('<section class="exec-summary"><h2 id="exec">Executive Summary</h2>'
            "<p><strong>Bottom line:</strong> " + "word " * 31 + "end.</p>"
            "<p><strong>What:</strong> x.</p><p><strong>Evidence:</strong> y.</p>"
            "</section>")
    assert any("first sentence" in i for i in chk.issues_for(zone, "fixture.html"))


def test_long_sentence_flagged():
    zone = ('<section class="exec-summary"><h2 id="exec">Executive Summary</h2>'
            "<p><strong>Bottom line:</strong> short lead.</p>"
            "<p><strong>What:</strong> " + "word " * 36 + "end.</p>"
            "<p><strong>Evidence:</strong> y.</p></section>")
    assert any("sentence 37" in i or "words > 35" in i
               for i in chk.issues_for(zone, "fixture.html"))
