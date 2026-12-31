"""W1561: auroc_gate (W1560) joins the recruiter card's MIT proof.

The card and its checker must stay in lockstep: six entries, the
auroc demo quote must match live stdout, and the card copy must say
six / ranking — not the stale five.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card_mit_proof_w1012 as chk  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "site/recruiter-benchmark-card.html"


def test_eleven_proof_entries_and_checker_clean():
    html = CARD.read_text()
    claims = chk._claims(chk._section(html))
    assert len(claims) == 13  # W1568: logloss joined; MCC landed via other lane  # W1565: brier joined; ece/bootstrap landed via other lanes
    assert ("python3 site/oss-tools/auroc_gate.py --demo", ["AUROC 0.875"]) in claims
    assert chk.check(ROOT) == []


def test_card_copy_says_eleven_and_ranking():
    html = CARD.read_text()
    assert "Thirteen MIT-licensed" in html
    assert "All thirteen are MIT-licensed" in html
    assert "ranking, calibration" in html
    assert "Ten MIT-licensed" not in html and "Six MIT-licensed" not in html


def test_auroc_demo_quote_is_live():
    r = subprocess.run([sys.executable, "site/oss-tools/auroc_gate.py", "--demo"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "AUROC 0.875" in r.stdout
