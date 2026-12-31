"""W1565: brier_gate (W1564) joins the recruiter card's MIT proof.

Card + checker in lockstep at nine entries (ece and bootstrap landed
via other lanes after W1561's six); brier demo quote must match live
stdout, and copy must say nine / Brier-score — not stale counts.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card_mit_proof_w1012 as chk  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "site/recruiter-benchmark-card.html"


def test_eleven_proof_entries_and_checker_clean():
    claims = chk._claims(chk._section(CARD.read_text()))
    assert len(claims) == 14  # W1568: logloss joined; MCC landed via other lane
    assert ("python3 site/oss-tools/brier_gate.py --demo", ["Brier 0.025"]) in claims
    assert chk.check(ROOT) == []


def test_card_copy_says_eleven_and_brier():
    html = CARD.read_text()
    assert "Fourteen MIT-licensed" in html
    assert "All fourteen are MIT-licensed" in html
    assert "Brier-score" in html
    assert "Thirteen MIT-licensed" not in html and "All thirteen are" not in html


def test_brier_demo_quote_is_live():
    r = subprocess.run([sys.executable, "site/oss-tools/brier_gate.py", "--demo"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "Brier 0.025" in r.stdout
