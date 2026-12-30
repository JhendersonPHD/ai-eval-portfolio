"""Wave 301: exec-summary <=35 words site-wide; no unbreakable A3 tokens."""
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_summary_sentences import long_sentences  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_no_exec_summary_sentence_over_35_words():
    for p in sorted((ROOT / "site").glob("*.html")):
        assert long_sentences(p.read_text(encoding="utf-8", errors="ignore")) == [], p.name


def test_table_scroll_wrap_census_clean():
    out = subprocess.run(
        [sys.executable, "scripts/check_table_scroll_wrap.py", "--root", "site", "--json"],
        cwd=ROOT, capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["census"]["by_law"] == {}


def test_gate_tables_carry_overflow_wrap():
    for name in ("multimodal-reference-purity-and-node-parity-gate.html",
                 "silent-gateway-quota-rot-and-canary-failover.html",
                 "test-suite-production-ledger-pollution-gate.html"):
        text = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert '<table style="overflow-wrap:anywhere">' in text, name
