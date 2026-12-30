"""Wave 1380: every .tw scroll wrapper is a labelled, focusable region."""
import glob, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def test_all_tw_wrappers_are_labelled_regions():
    total = 0
    for f in glob.glob(str(ROOT / "site" / "**" / "*.html"), recursive=True):
        h = Path(f).read_text(errors="ignore")
        for m in re.finditer(r"<div[^>]*class=['\"][^'\"]*\btw\b[^'\"]*['\"][^>]*>", h):
            total += 1
            assert 'role="region"' in m.group(0), f"{f}: {m.group(0)[:120]}"
            assert "aria-label" in m.group(0), f
            assert "tabindex" in m.group(0), f
    assert total >= 50, total
