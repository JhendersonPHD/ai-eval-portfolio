"""W928: standalone card Copy-All must equal displayed <pre> and JSON.

W1378 pinned copy-all == <pre> on the 4 audit-90s pages only; the
standalone recruiter-benchmark-card.html (W300) had no such law, so a
stale data-copy-cmd passed check_recruiter_benchmark_card.py and the
JSON builder (which reads only <pre>). Distinct from W899/W862 (audit
pages) and W920 (JSON counts).
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_recruiter_benchmark_card as checker  # noqa: E402

PAGE = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
REF = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text(encoding="utf-8"))


def _copy(text):
    m = re.search(r'id="recruiter-card-copy-all"[^>]*data-copy-cmd="([^"]*)"', text)
    return html.unescape(m.group(1)).strip() if m else None


def _pre(text):
    m = re.search(r"<pre[^>]*>(.*?)</pre>", text, re.S)
    return html.unescape(re.sub(r"</?code>", "", m.group(1))).strip() if m else None


def test_real_card_copy_all_matches_pre_and_json():
    assert _copy(PAGE) == _pre(PAGE)
    assert _copy(PAGE).splitlines() == DATA["commands"]
    assert checker.check_page(PAGE, REF) == []


def test_stale_copy_all_flagged():
    mutated = PAGE.replace("run_all_benchmarks.py --summary",
                           "run_all_benchmarks.py --only cs05", 1)
    assert any("data-copy-cmd differs" in i for i in checker.check_page(mutated, REF))


def test_missing_copy_all_flagged():
    mutated = re.sub(r'<button type="button" id="recruiter-card-copy-all"[^>]*>.*?</button>', "", PAGE, flags=re.S)
    assert any("Copy-All button" in i for i in checker.check_page(mutated, REF))


def test_cli_rc_zero():
    assert checker.main(["--root", str(ROOT)]) == 0
