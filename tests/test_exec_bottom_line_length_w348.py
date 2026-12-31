"""Wave 348 — Bottom-line block length with baseline ratchet."""
import importlib.util, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "bl_len_w348", ROOT / "scripts/check_exec_bottom_line_length.py")
bl = importlib.util.module_from_spec(spec)
sys.modules["bl_len_w348"] = bl
spec.loader.exec_module(bl)


def _page(words: int) -> str:
    return f"<p><strong>Bottom line:</strong> {'word ' * words}</p>"


def test_short_bottom_line_clean():
    assert bl.check_text("site/x.html", _page(35)) == []


def test_new_page_over_cap_fails():
    issues = bl.check_text("site/new.html", _page(36))
    assert len(issues) == 1 and "new page over cap" in issues[0]


def test_baseline_page_may_shrink_not_grow():
    rel = "site/playground.html"  # baseline 44
    assert bl.check_text(rel, _page(44)) == []
    assert bl.check_text(rel, _page(40)) == []
    assert len(bl.check_text(rel, _page(45))) == 1


def test_no_bottom_line_ignored():
    assert bl.check_text("site/x.html", "<p>no verdict here</p>") == []


def test_real_site_clean():
    assert bl.main(["--root", str(ROOT)]) == 0
