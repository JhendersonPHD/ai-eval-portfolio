"""Wave 418: card-claim coverage gate (scripts/check_card_claim_coverage.py).

The gate derives CARD pages (dated pinned-subset footnote) and CLAIM pages
(bare "498 offline checks" prose) from site/*.html itself, then binds:
claims -> dated provenance (C1), gate PAGES registries -> full card set
(C2), card pages -> Expect + collect census (C3), one canonical date (C4).
These fixtures exercise every rule against a tmp_path site so the rules
themselves are pinned, plus one live-repo pass so the real site stays clean.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_card_claim_coverage as cov  # noqa: E402

GATE = ROOT / "scripts" / "check_card_claim_coverage.py"
DATE = "2026-12-30"

CARD_HTML = f"""<!doctype html><html><head><title>card</title></head><body>
<h2>Executive summary</h2>
<p>498 passed (0 failed) on the pinned subset.</p>
<p>498 is the pinned offline-check subset verified {DATE}.</p>
<p>Collect census: (5,878 in tests/ + 5 in matcher-bench/tests, measured {DATE}).</p></body></html>"""


def make_site(tmp_path, *, card_html=CARD_HTML, claim_body, gate_pages=None,
              gate_exception=False, card2_html=None, card2_name="card2.html"):
    (tmp_path / "site").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scripts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "site" / "card.html").write_text(card_html, encoding="utf-8")
    if claim_body is not None:
        (tmp_path / "site" / "claim.html").write_text(
            f"<html><body>{claim_body}</body></html>", encoding="utf-8")
    if card2_html is not None:
        (tmp_path / "site" / card2_name).write_text(card2_html, encoding="utf-8")
    if gate_pages is not None:
        exc = "# card-coverage-exception: standalone page, audited elsewhere\n" if gate_exception else ""
        (tmp_path / "scripts" / "check_gate_x.py").write_text(
            f"{exc}PAGES = {gate_pages!r}\ndef run():\n    return PAGES\n", encoding="utf-8")
    return tmp_path


SANCTIONED = ('<a href="card.html">498 offline checks</a> as of ' + DATE)
BARE = "<p>498 offline checks, zero credentials.</p>"
LINKED_STALE = '<a href="card.html">498 offline checks</a> verified 2026-12-01'


def rules(findings):
    return {f["rule"] for f in findings}


def test_sanctioned_claim_and_full_registry_pass(tmp_path):
    root = make_site(tmp_path, claim_body=SANCTIONED,
                     gate_pages=["site/card.html"])
    cards, claims, registry, findings = cov.scan(root)
    assert cards and claims == {"claim.html": claims["claim.html"]}
    assert findings == []
    assert registry["check_gate_x.py"]["listed"] == ["card.html"]


def test_bare_claim_without_card_link_flagged(tmp_path):
    root = make_site(tmp_path, claim_body=BARE)
    _, _, _, findings = cov.scan(root)
    assert rules(findings) == {"C1-UNLINKED-CLAIM"}
    assert findings[0]["page"] == "claim.html"


def test_stale_provenance_date_flagged(tmp_path):
    root = make_site(tmp_path, claim_body=LINKED_STALE)
    _, _, _, findings = cov.scan(root)
    assert rules(findings) == {"C1-UNLINKED-CLAIM"}
    assert "2026-12-01" in findings[0]["detail"] and DATE in findings[0]["detail"]


def test_link_outside_provenance_window_still_flagged(tmp_path):
    far = '<a href="card.html">the benchmark card</a>' + "x" * 1300 + \
          "<p>498 offline checks verified " + DATE + "</p>"
    root = make_site(tmp_path, claim_body=far)
    _, _, _, findings = cov.scan(root)
    assert rules(findings) == {"C1-UNLINKED-CLAIM"}


def test_gate_pages_missing_a_card_flagged(tmp_path):
    root = make_site(tmp_path, claim_body=None, card2_html=CARD_HTML,
                     gate_pages=["site/card.html"])
    _, _, _, findings = cov.scan(root)
    assert rules(findings) == {"C2-STALE-PAGES"}
    assert "card2.html" in findings[0]["detail"]


def test_explicit_exception_comment_silences_c2(tmp_path):
    root = make_site(tmp_path, claim_body=None, card2_html=CARD_HTML,
                     gate_pages=["site/card.html"], gate_exception=True)
    _, _, registry, findings = cov.scan(root)
    assert findings == []
    assert "standalone page" in registry["check_gate_x.py"]["exception"]


def test_card_page_missing_expect_and_census_flagged(tmp_path):
    thin = CARD_HTML.replace("<p>498 passed (0 failed) on the pinned subset.</p>", "")
    thin = thin.replace("<p>Collect census: (5,878 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30).</p>", "")
    root = make_site(tmp_path, card_html=thin, claim_body=SANCTIONED)
    _, _, _, findings = cov.scan(root)
    assert rules(findings) == {"C3-INCOMPLETE-CARD"}
    assert "Expect" in findings[0]["detail"] and "census" in findings[0]["detail"]


def test_split_canonical_dates_flagged(tmp_path):
    stale = CARD_HTML.replace("verified 2026-12-30", "verified 2026-12-01")
    root = make_site(tmp_path, claim_body=None, card2_html=stale)
    _, _, _, findings = cov.scan(root)
    assert "C4-DATE-SPLIT" in rules(findings)


def test_cli_rc_and_json_schema(tmp_path):
    root = make_site(tmp_path, claim_body=BARE)
    out = tmp_path / "cov.json"
    proc = subprocess.run([sys.executable, str(GATE), "--root", str(root),
                           "--json", str(out)], capture_output=True, text=True)
    assert proc.returncode == 1 and "1 finding(s)" in proc.stdout
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["schema"] == "l3-portfolio/card-claim-coverage/v1"
    assert doc["cards"] == ["card.html"] and doc["claims"] == ["claim.html"]
    assert doc["findings"][0]["rule"] == "C1-UNLINKED-CLAIM"


def test_live_site_has_zero_findings():
    proc = subprocess.run([sys.executable, str(GATE)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "0 finding(s)" in proc.stdout
