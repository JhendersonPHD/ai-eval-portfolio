"""Wave 442: recruiter one-page AI-Eval Systems overview.

One page, single h1, clean h1->h2 outline, strictly SFW/open-source
grounded: no consulting/SOW/L2/fleet terms, no raw LAN IPs, every
headline metric present, every linked path real, no TODOs.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "EVAL-SYSTEMS-OVERVIEW.md"
TEXT = DOC.read_text(encoding="utf-8")
LINES = TEXT.splitlines()

BANNED = ["consulting", "sow", "glassthorn", "l2", "fleet", "koopa", "thor",
          "paiton", "toad", "vexpivot", "probate", "cwu", "todo", "tbd", "lorem"]


def test_one_page_single_h1_clean_outline():
    assert len(LINES) <= 160, f"doc is {len(LINES)} lines (one-page budget 160)"
    assert len(re.findall(r"^# ", TEXT, re.M)) == 1
    assert TEXT.startswith("# AI-Eval Systems")
    levels = [len(m.group(1)) for m in re.finditer(r"^(#+) ", TEXT, re.M)]
    assert levels and levels[0] == 1
    assert all(level <= 2 for level in levels), levels  # no h3+ depth on one page
    assert all(b <= a + 1 for a, b in zip(levels, levels[1:])), levels


def test_strictly_sfw_open_source_air_gap():
    lowered = TEXT.lower()
    for term in BANNED:
        assert not re.search(rf"\b{term}\b", lowered), term
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", TEXT)
    assert "$" not in TEXT  # no pricing / money claims


def test_grounded_metrics_present():
    for receipt in ("8/8", "0/8", "1.4", "4.2", "498", "14/14", "18",
                    "mlflow #20827", "22 tests", "20–50", "100–500", "1,000+"):
        assert receipt in TEXT, receipt


def test_linked_paths_exist_and_no_placeholder():
    for target in re.findall(r"\]\(([^)]+)\)", TEXT):
        if target.startswith("http") or target.startswith("#"):
            continue
        assert (DOC.parent / target).resolve().exists(), target
    assert "TODO" not in TEXT and "FIXME" not in TEXT
