import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
HTML = {n: (SITE / n).read_text(encoding="utf-8") for n in PAGES}


def _decode(s):
    return s.replace("&#10;", "\n").replace("&amp;", "&").replace("&middot;", "·")


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0
    return _decode(html[i:i + 12000])


def _live_summary_line():
    out = subprocess.run(
        ["python3", "run_all_benchmarks.py", "--summary"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, check=True,
    ).stdout
    lines = [ln for ln in out.splitlines() if ln.startswith("SUMMARY: ")]
    assert len(lines) == 1, lines
    return lines[0]


def test_live_summary_line_verbatim_on_all_four_pages():
    live = _live_summary_line()
    assert live == "SUMMARY: 3 not-reproducible · 14 reproduced", live
    for name in PAGES:
        assert live in _audit90(HTML[name]), (name, live)


def test_zero_key_claim_retained_outside_expect_code():
    # The zero-key property is real (eyebrow/headline prose); it just is not
    # part of the printed SUMMARY line, so it must not sit inside Expect code.
    for name in PAGES:
        seg = _audit90(HTML[name])
        assert "Zero-Key" in seg or "zero-key" in seg, name
        assert "14 reproduced (0 API keys)" not in seg, name


def test_expect_footnoted_as_pinned_subset_on_all_pages():
    for name in PAGES:
        seg = _audit90(HTML[name])
        assert "498 passed (0 failed, 0 network calls)" in seg, name
        assert "pinned offline-check subset" in seg, name
        assert "498" in seg and "14 reproduced" in seg, name
