"""W1578: token_f1_gate (hardened W1577) joins the recruiter card's MIT proof.

Card + checker in lockstep at fourteen entries; demo quote must match live
stdout, and copy must say fourteen / token-F1 — not stale thirteen counts.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card_mit_proof_w1012 as chk  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "site/recruiter-benchmark-card.html"


def test_fourteen_proof_entries_and_checker_clean():
    claims = chk._claims(chk._section(CARD.read_text()))
    assert len(claims) == 14
    assert ("python3 site/oss-tools/token_f1_gate.py --demo",
            ["mean token F1=0.8364"]) in claims
    assert chk.check(ROOT) == []


def test_card_copy_says_fourteen_and_token_f1():
    html = CARD.read_text()
    assert "Fourteen MIT-licensed" in html
    assert "All fourteen are MIT-licensed" in html
    assert "token-F1" in html
    assert "Thirteen MIT-licensed" not in html and "All thirteen are" not in html


def test_token_f1_demo_quote_is_live():
    r = subprocess.run([sys.executable, "site/oss-tools/token_f1_gate.py", "--demo"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "mean token F1=0.8364" in r.stdout
