"""W1571: mcnemar_gate (W1569) joins the recruiter card's MIT proof.

Card + checker in lockstep at twelve entries; demo quote must match live
stdout, and copy must say twelve / McNemar — not stale eleven counts.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card_mit_proof_w1012 as chk  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "site/recruiter-benchmark-card.html"


def test_twelve_proof_entries_and_checker_clean():
    claims = chk._claims(chk._section(CARD.read_text()))
    assert ("python3 site/oss-tools/mcnemar_gate.py --demo",
            ["chi2=4.2667 p=0.0389"]) in claims
    assert chk.check(ROOT) == []


def test_card_copy_says_twelve_and_mcnemar():
    html = CARD.read_text()
    assert "Fourteen MIT-licensed" in html
    assert "All fourteen are MIT-licensed" in html
    assert "McNemar" in html
    assert "Thirteen MIT-licensed" not in html and "All thirteen are" not in html


def test_mcnemar_demo_quote_is_live():
    r = subprocess.run([sys.executable, "site/oss-tools/mcnemar_gate.py", "--demo"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "chi2=4.2667 p=0.0389" in r.stdout
