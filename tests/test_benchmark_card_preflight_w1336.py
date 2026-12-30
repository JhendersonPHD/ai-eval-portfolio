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


def test_preflight_script_exists_at_card_relative_path():
    # The card's third command is relative to ai-eval-portfolio/, not site/.
    assert (ROOT / ".." / "build" / "preflight_publish_audit.py").is_file()


def test_live_preflight_first_line_matches_expect_shape():
    r = subprocess.run(
        ["python3", "../build/preflight_publish_audit.py", "--dry-run"],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
    )
    assert r.returncode == 1, r.returncode
    first = r.stdout.splitlines()[0]
    assert first.startswith("PREFLIGHT AUDIT: "), first
    assert "findings" in first, first
    # Counts (studies/pages/commits/files) drift with the worktree, so the
    # card pins the shape, not the numbers.
    assert re.search(r"\d+ findings$", first), first


def test_all_pages_expect_loose_preflight_shape():
    for name in PAGES:
        seg = _audit90(HTML[name])
        assert "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)" in seg, name
        assert "third command runs from ai-eval-portfolio/" in seg, name
