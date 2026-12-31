"""W586: scrollport/print pairing + exec-lead gate (tests).

Every case builds a tiny site in tmp_path — the real site/ tree is only
read by the live-site tests at the bottom. Fixtures cover each law in both
directions: the gate fires on the defect and stays silent on the fixed
shape, so a future wave cannot satisfy it by deleting the law.

Run: python3 -m pytest tests/test_scrollport_print_pairing_w586.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts" / "check_scrollport_print_pairing_w586.py"
sys.path.insert(0, str(ROOT / "scripts"))
import check_scrollport_print_pairing_w586 as w586  # noqa: E402

ROWS = "<tbody>" + "<tr><td>x</td></tr>" * 12 + "</tbody>"


def site(tmp_path, page_html, sheet_css=None, page_name="p.html", sub=""):
    d = tmp_path / "site"
    (d / sub).mkdir(parents=True, exist_ok=True)
    page = d / sub / page_name if sub else d / page_name
    page.write_text(page_html, encoding="utf-8")
    if sheet_css is not None:
        (page.parent / "s.css").write_text(sheet_css, encoding="utf-8")
    return d


def run(d, *extra):
    r = subprocess.run([sys.executable, str(GATE), "--root", str(d), *extra],
                       capture_output=True, text=True)
    return r.returncode, r.stdout


# --------------------------------------------------------------- L1 sticky inert

STICKY_SHEET = ".lab-table-scroll thead th { position: sticky; top: 0; }"
CAP_SHEET = STICKY_SHEET + "\n.lab-table-scroll { max-height: 360px; overflow-y: auto; }"
PRINT_UNCAP = "\n@media print { .lab-table-scroll { max-height: none; overflow: visible; } }"
PAGE = ('<html><head><link href="s.css" rel="stylesheet"></head><body>'
        f'<div class="lab-table-scroll"><table><thead><tr><th>a</th></tr></thead>{ROWS}</table></div>'
        "</body></html>")


def test_l1_sticky_without_scrollport_is_flagged(tmp_path):
    d = site(tmp_path, PAGE, STICKY_SHEET)
    rc, out = run(d)
    assert rc == 1
    assert "p.html:L1_STICKY_INERT:lab-table-scroll" in out


def test_l1_silent_once_the_wrapper_gets_a_scrollport(tmp_path):
    d = site(tmp_path, PAGE, CAP_SHEET + PRINT_UNCAP)
    rc, out = run(d)
    assert rc == 0, out


def test_l1_silent_for_short_tables(tmp_path):
    """A sticky header over a 2-row table is not a long-table scrollport case."""
    short = PAGE.replace(ROWS, "<tbody><tr><td>x</td></tr><tr><td>y</td></tr></tbody>")
    d = site(tmp_path, short, STICKY_SHEET)
    rc, _ = run(d)
    assert rc == 0


# --------------------------------------------------------- L2 capped, no uncap

def test_l2_capped_scrollport_without_print_uncap_is_flagged(tmp_path):
    d = site(tmp_path, PAGE, CAP_SHEET)
    rc, out = run(d)
    assert rc == 1
    assert "p.html:L2_CAPPED_NO_PRINT_UNCAP:lab-table-scroll" in out


def test_l2_silent_when_print_uncaps(tmp_path):
    d = site(tmp_path, PAGE, CAP_SHEET + PRINT_UNCAP)
    rc, out = run(d)
    assert rc == 0, out


def test_print_uncap_only_counts_inside_media_print(tmp_path):
    """max-height:none outside @media print disables the cap on screen — it
    must not buy the L2 pass."""
    d = site(tmp_path, PAGE, CAP_SHEET + "\n.other { max-height: none; }")
    rc, out = run(d)
    assert rc == 1
    assert "L2_CAPPED_NO_PRINT_UNCAP:lab-table-scroll" in out


# ----------------------------------------------------------- L3 exec lead

EXEC = ('<div class="exec-summary"><p><strong>What:</strong> widgets ship.</p>'
        "<p><strong>Evidence:</strong> 41 checks passed.</p></div>")
EXEC_LED = ('<div class="exec-summary"><p><strong>Bottom line:</strong> 8 of 8 green.</p>'
            "<p><strong>Evidence:</strong> 41 checks passed.</p></div>")


def test_l3_exec_lead_without_verdict_is_flagged(tmp_path):
    d = site(tmp_path, "<html><body>" + EXEC + "</body></html>")
    rc, out = run(d)
    assert rc == 1
    assert "L3_EXEC_LEAD_NOT_VERDICT" in out


def test_l3_silent_when_verdict_leads(tmp_path):
    d = site(tmp_path, "<html><body>" + EXEC_LED + "</body></html>")
    rc, out = run(d)
    assert rc == 0, out


def test_l3_defers_case_studies_to_w371(tmp_path):
    """case-studies/ pages are owned by check_case_study_exec_summary_w371;
    this gate must never double-police them."""
    d = site(tmp_path, "<html><body>" + EXEC + "</body></html>",
             page_name="cs.html", sub="case-studies")
    rc, out = run(d)
    assert rc == 0, out


def test_l3_flags_exec_without_any_lead_paragraph(tmp_path):
    d = site(tmp_path, '<html><body><div class="exec-summary">prose only</div></body></html>')
    rc, out = run(d)
    assert rc == 1
    assert "L3_EXEC_NO_LEAD_PARA" in out


# ------------------------------------------------------------------- plumbing

def test_missing_root_is_usage_error(tmp_path):
    rc, _ = run(tmp_path / "nope")
    assert rc == 2


def test_boundary_paths_are_refused():
    """The L3 air-gap: main() refuses any --root under a protected prefix
    before it reads a single file."""
    assert "/home/jonathon/ZWork" in w586.BOUNDARY_MARKERS
    assert "/home/jonathon/Probate" in w586.BOUNDARY_MARKERS
    assert "/mnt/backup" in w586.BOUNDARY_MARKERS
    rc = w586.main(["--root", "/home/jonathon/ZWork"])
    assert rc == 3


def test_allow_partial_reports_but_exits_zero(tmp_path):
    d = site(tmp_path, PAGE, CAP_SHEET)
    rc, out = run(d, "--allow-partial")
    assert rc == 0
    assert "L2_CAPPED_NO_PRINT_UNCAP" in out


def test_table_token_matcher_scope():
    ok = ["tw", "atl-table-scroll", "vql-table-scroll", "bro-table-scroll",
          "ck-table-wrap", "table-wrap", "x_tw", "status-table-wrap"]
    nope = ["wrap", "scrollbox", "table", "panel", "hero", "table-captions"]
    for t in ok:
        assert w586.is_table_wrapper(t), t
    for t in nope:
        assert not w586.is_table_wrapper(t), t


def test_split_rules_tags_nested_print_blocks():
    css = ("@media (max-width:600px){.a{overflow-x:auto}}\n"
           "@media print { .a { max-height: none } }")
    rules = list(w586.split_rules(css))
    screen = [(s, b, p) for s, b, p in rules if not p and "overflow" in b]
    printed = [(s, b, p) for s, b, p in rules if p and "max-height" in b]
    assert screen and printed, rules


# ------------------------------------------------------------- live contracts

def test_live_site_is_clean(tmp_path):
    """The shipped state: every page passes the gate."""
    rc, out = subprocess.run(
        [sys.executable, str(GATE), "--root", str(ROOT / "site")],
        capture_output=True, text=True).returncode, ""
    assert rc == 0, out


def test_fixed_lab_sheets_cap_and_uncap():
    """The two W586 fixes stay paired: the wrapper caps on screen, the header
    sticks inside that scrollport, print uncaps. Sticky lives on the inner
    table's th (`.atl-table th` / `.vql-table th`), not the wrapper."""
    for name, tok, stick_sel in [("agent-trajectory-lab.css", "atl-table-scroll", ".atl-table th"),
                                 ("visual-qa-viewport-lab.css", "vql-table-scroll", ".vql-table th")]:
        css = (ROOT / "site" / name).read_text(encoding="utf-8")
        cap = sticky = uncap = False
        for sel, body, in_print in w586.split_rules(css):
            if not in_print and tok in sel and w586.MAXH_CAP.search(body) and w586.OVY.search(body):
                cap = True
            if not in_print and sel.strip() == stick_sel and w586.STICKY_DECL.search(body):
                sticky = True
            if in_print and tok in sel and w586.MAXH_UNCAP.search(body):
                uncap = True
        assert cap and sticky and uncap, name


def test_status_page_exec_leads_with_verdict():
    text = (ROOT / "site" / "oss-tools" / "status.html").read_text(encoding="utf-8")
    m = text.find('<div class="exec-summary"')
    first_p = text.find("<p>", m)
    seg = text[first_p:first_p + 60]
    assert "<strong>Bottom line:</strong>" in seg
