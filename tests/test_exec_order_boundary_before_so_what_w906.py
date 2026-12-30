"""W906: canonical exec-summary order is Bottom line -> What -> Evidence
-> Boundary -> So what -> Next. 34 pages had So what before Boundary
(case studies already used Boundary first). Pages whose Boundary is
inline (not a standalone <p><strong>Boundary:</strong> paragraph) are
exempt from the order check."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SECTION_RE = re.compile(
    r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</section>', re.S)
STANDALONE_BD = re.compile(r'<p><strong>Boundary:</strong>')


def test_boundary_precedes_so_what_when_both_standalone():
    bad = []
    for page in sorted(SITE.rglob("*.html")):
        for body in SECTION_RE.findall(page.read_text(encoding="utf-8", errors="ignore")):
            if "So what:" in body and STANDALONE_BD.search(body):
                if body.find("Boundary:") > body.find("So what:"):
                    bad.append(str(page.relative_to(SITE)))
    assert not bad, bad


def test_exec_order_bottom_line_first():
    bad = []
    for page in sorted(SITE.rglob("*.html")):
        for body in SECTION_RE.findall(page.read_text(encoding="utf-8", errors="ignore")):
            if "Bottom line:" in body and "What:" in body:
                if body.find("Bottom line:") > body.find("What:"):
                    bad.append(str(page.relative_to(SITE)))
    assert not bad, bad
