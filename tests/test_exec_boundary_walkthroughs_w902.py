"""W902: every <section class="exec-summary"> site-wide carries the full
What / Evidence / Boundary / Next set. The 7 walkthrough pages had
What/Evidence/Next but no Boundary (fixture scope unstated). The one
<div class="exec-summary"> (oss-tools/status.html) uses So what instead
of Boundary/Next and is checked separately."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SECTION_RE = re.compile(
    r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</section>', re.S)
DIV_RE = re.compile(
    r'<div[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</div>', re.S)


def test_section_exec_summaries_have_boundary_and_next():
    missing = []
    for page in sorted(SITE.rglob("*.html")):
        for body in SECTION_RE.findall(page.read_text(encoding="utf-8", errors="ignore")):
            for part in ("What:", "Evidence:", "Boundary:", "Next:"):
                if part not in body:
                    missing.append((str(page.relative_to(SITE)), part))
    assert not missing, missing


def test_walkthrough_exec_summaries_state_fixture_boundary():
    pages = sorted((SITE).glob("*walkthrough*.html"))
    assert len(pages) >= 7, pages
    for page in pages:
        body = SECTION_RE.findall(page.read_text(encoding="utf-8", errors="ignore"))
        assert body, page
        assert "Fixture-scoped" in body[0], page


def test_status_div_exec_keeps_so_what():
    body = DIV_RE.findall((SITE / "oss-tools" / "status.html").read_text(encoding="utf-8"))
    assert body and "What:" in body[0] and "Evidence:" in body[0] and "So what:" in body[0]
