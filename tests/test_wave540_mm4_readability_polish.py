"""W540 mm4 — case-study readability polish pins.

Two deliverables judged by structure, not vibes:
1. mobile sticky row-header column (style.css @media 640 block) so wide-table
   row identity survives horizontal scroll — with the z-order invariant
   (thead pins over tbody) and the opaque-background requirement.
2. exec-summary label/heading parity across the six case studies (drift
   guard: every case study keeps What/Evidence/Boundary/Next + "In 15 seconds").

Offline, repo-file reads only, no network/clock/browser. Run:
  cd l3-portfolio/ai-eval-portfolio && python3 -m pytest \
      tests/test_wave540_mm4_readability_polish.py -q -p no:cacheprovider
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CSS = (REPO / "site" / "style.css").read_text(encoding="utf-8")
CS_DIR = REPO / "site" / "case-studies"

CASE_STUDIES = sorted(p.name for p in CS_DIR.glob("*.html"))
LABELS = ("What:", "Evidence:", "Boundary:", "Next:")


def media640_blocks():
    # closing brace sits at column 0 in this file; non-greedy \} would cut
    # at the first nested declaration brace instead.
    return re.findall(r"@media \(max-width:640px\)\{(.+?)\n\}", CSS, re.S)


# ------------------------------------------------ sticky row-header column
def test_sticky_left_rule_present_and_in_mobile_block():
    blocks = media640_blocks()
    hit = [b for b in blocks if ".tw tbody th" in b and "position:sticky;left:0" in b]
    assert hit, "row-header column must pin left only inside the <=640px block"


def test_sticky_column_background_is_opaque():
    rule = re.search(r"\.tw tbody th\{([^}]*)\}", CSS)
    assert rule, "sticky column rule lost"
    body = rule.group(1)
    if "background:color-mix" in body:
        pct = re.search(r"(\d+)%", body)
        assert pct and int(pct.group(1)) >= 90, f"mix must be >=90% opaque, got {body}"
    else:
        assert "background:var(--panel2)" in body or "background:var(--panel)" in body, (
            f"pinned column needs an opaque background, got {body}"
        )
    assert "box-shadow" in body, "edge separator so the pinned column reads as pinned"


def test_z_order_header_row_outranks_row_column():
    # thead sticky-top needs the higher z-index or the left-pinned column
    # paints over the header cells at the corner.
    assert re.search(r"\.tw thead th\{position:sticky;top:0;z-index:1[;}]", CSS)
    blocks = media640_blocks()
    assert any(re.search(r"\.tw thead th\{z-index:([2-9])\}", b) for b in blocks), \
        "mobile block must lift thead z above the sticky row column"


def test_cs26_budget_table_uses_row_headers():
    page = (CS_DIR / "realtime-multimodal-agent-chat-and-fleet-orchestration.html").read_text(encoding="utf-8")
    rows = re.findall(r'<th scope="row">', page)
    assert len(rows) >= 5, "lat-table stage names must be scope=row headers to pin"


# ------------------------------------------------------- exec-summary parity
def test_six_case_studies_present():
    assert len(CASE_STUDIES) == 6, CASE_STUDIES


def test_every_case_study_has_the_four_exec_labels_exactly_once():
    for name in CASE_STUDIES:
        page = (CS_DIR / name).read_text(encoding="utf-8")
        m = re.search(r'class="exec-summary".*?</section>', page, re.S)
        assert m, f"{name}: exec-summary section lost"
        for lab in LABELS:
            n = len(re.findall(rf"<strong>{re.escape(lab)}</strong>", m.group(0)))
            assert n == 1, f"{name}: label {lab} seen {n}x, want exactly 1"


def test_every_case_study_heading_is_the_15_second_contract():
    for name in CASE_STUDIES:
        page = (CS_DIR / name).read_text(encoding="utf-8")
        m = re.search(r'class="exec-summary"[^>]*>\s*<h2[^>]*>([^<]*)<', page)
        assert m and m.group(1).strip() == "In 15 seconds", f"{name}: {m and m.group(1)}"


def test_no_exec_label_bloated_past_scannability():
    # the 15-second promise breaks if a label line runs past a short paragraph
    for name in CASE_STUDIES:
        page = (CS_DIR / name).read_text(encoding="utf-8")
        m = re.search(r'class="exec-summary".*?</section>', page, re.S)
        for lab, body in re.findall(r"<strong>(\w+:)</strong> (.*?)</p>", m.group(0), re.S):
            words = len(re.sub(r"<[^>]+>", "", body).split())
            assert words <= 40, f"{name}: {lab} runs {words} words"
