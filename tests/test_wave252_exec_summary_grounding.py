"""Wave 252 — exec-summary grounding: every exec-summary carries a digit
(grounded number) and a Boundary:/Next:/In-one-sentence cue, so a reader
gets evidence and a next step, not vibes."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))


def _exec_summary(text):
    m = re.search(r'<section[^>]*exec-summary.*?</section>', text, re.S)
    return re.sub(r"<[^>]+>", " ", m.group(0)) if m else None


def test_every_exec_summary_has_digit_and_cue():
    bad = []
    for p in PAGES:
        sec = _exec_summary(p.read_text(encoding="utf-8", errors="ignore"))
        if sec is None:
            continue
        if not re.search(r"\d", sec):
            bad.append((p.name, "no digit"))
        if not any(k in sec for k in ("Boundary:", "Next:", "In one sentence")):
            bad.append((p.name, "no Boundary/Next cue"))
    assert not bad, bad


def test_exec_summaries_present_on_case_studies():
    missing = []
    for p in sorted((ROOT / "site" / "case-studies").glob("*.html")):
        if _exec_summary(p.read_text(encoding="utf-8", errors="ignore")) is None:
            missing.append(p.name)
    assert not missing, missing
