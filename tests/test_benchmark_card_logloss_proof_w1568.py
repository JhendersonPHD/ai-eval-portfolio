"""W1568: logloss_gate (W1567) joins the recruiter card's MIT proof.

Card + checker in lockstep at eleven entries (MCC landed via another
lane after W1565's nine); logloss demo quote must match live stdout,
and copy must say eleven / log-loss — not stale counts.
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
    assert len(claims) == 14
    assert ("python3 site/oss-tools/logloss_gate.py --demo", ["Log-loss 0.1643"]) in claims
    assert chk.check(ROOT) == []


def test_card_copy_says_eleven_and_logloss():
    html = CARD.read_text()
    assert "Fourteen MIT-licensed" in html
    assert "All fourteen are MIT-licensed" in html
    assert "log-loss" in html
    assert "Thirteen MIT-licensed" not in html and "All thirteen are" not in html


def test_logloss_demo_quote_is_live():
    r = subprocess.run([sys.executable, "site/oss-tools/logloss_gate.py", "--demo"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "Log-loss 0.1643" in r.stdout
