"""Wave 353 — Bottom-line standalone (no positional deictics)."""
import importlib.util, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "bl_standalone_w353", ROOT / "scripts/check_exec_bottom_line_standalone.py")
bl = importlib.util.module_from_spec(spec)
sys.modules["bl_standalone_w353"] = bl
spec.loader.exec_module(bl)


def _page(text: str) -> str:
    return f"<p><strong>Bottom line:</strong> {text}</p>"


def test_standalone_bottom_line_clean():
    assert bl.bottom_line_deictics(_page("Verifier rerank wins at every budget.")) == []


def test_numeric_below_baseline_allowed():
    assert bl.bottom_line_deictics(
        _page("Voting collapses below the baseline on hard problems.")) == []


def test_deictics_flagged():
    assert bl.bottom_line_deictics(_page("See the storyboards below.")) == ["below"]
    assert bl.bottom_line_deictics(_page("As shown in this section, it wins.")) == [
        "As shown", "this section"]


def test_no_bottom_line_ignored():
    assert bl.bottom_line_deictics("<p>no verdict</p>") == []


def test_real_site_clean():
    assert bl.main(["--root", str(ROOT)]) == 0
