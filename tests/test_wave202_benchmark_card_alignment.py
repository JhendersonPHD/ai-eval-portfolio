"""Wave 202 — third audit-90s command resolves from ai-eval-portfolio/."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]
CMD = "python3 ../build/preflight_publish_audit.py --dry-run"

def test_third_command_path_resolves_and_is_uniform():
    assert (ROOT / "build" / "preflight_publish_audit.py").is_file() is False
    assert (ROOT.parent / "build" / "preflight_publish_audit.py").is_file()
    for page in PAGES:
        html = (ROOT / page).read_text(encoding="utf-8")
        assert CMD in html, page
        assert "python3 build/preflight_publish_audit.py" not in html, page
        assert "SQUASH DRY-RUN PASS" not in html, page
        assert "PREFLIGHT AUDIT: findings listed" in html, page

def test_recruiter_footnote_dated_and_path_explained():
    html = (ROOT / "site/recruiter-pack.html").read_text(encoding="utf-8")
    # W389: literal `as of 2026-12-30` here vs the card's `as of 2026-12-29`
    # (UTC vs PST sibling writes) made this red at HEAD and unrecoverable by
    # ops/update_benchmark_counts.py, which only moves the numbers. Same
    # pattern pin as test_benchmark_card_w1317.py; freshness is owned by
    # test_benchmark_card_count_definition_w389.py.
    assert re.search(r"counts above \(36 case studies, 14/14 harnesses, 498 offline checks\) "
                     r"are as of 2026-12-\d\d", html), "recruiter-pack as-of date"
    assert "script lives in ../build/" in html
    assert "GlassThorn" not in html.split('id="audit-90s"')[1].split("</section>")[0]
