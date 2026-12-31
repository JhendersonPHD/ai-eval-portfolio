"""W184 pins — scripts/check_dialog_focus_trap.py (synthetic dialog HTML only)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "scripts" / "check_dialog_focus_trap.py"
_spec = importlib.util.spec_from_file_location("ftrap", SCRIPT)
ftrap = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ftrap)


HOOKS = """
<script>
  const lastFocus = document.activeElement;
  drawer.addEventListener('focusin', (e) => trap(e));
  drawer.addEventListener('keydown', (e) => { if (e.key === 'Tab') cycle(e); });
  close.addEventListener('click', () => { drawer.hidden = true; lastFocus.focus(); });
</script>
"""

CLEAN = (
    '<button id="open">Open</button>'
    '<div id="deep" role="dialog" aria-modal="true" aria-labelledby="t" tabindex="-1">'
    '<h2 id="t">Deep dive</h2>'
    '<button type="button" class="drawer-close" aria-label="Close deep dive">&times;</button>'
    '<a href="#more">More</a>'
    "</div>" + HOOKS
)


def laws(page: dict) -> list[str]:
    return sorted(f["law"] for f in page["findings"])


def adv(page: dict) -> list[str]:
    return sorted(a["law"] for a in page["advisories"])


def audit(html: str) -> dict:
    return ftrap.audit_page("synthetic.html", html)


def dialog(**attrs) -> str:
    parts = " ".join('%s="%s"' % (k.replace("_", "-"), v) for k, v in attrs.items())
    return "<div %s>%s</div>" % (parts, attrs.pop("_inner", ""))


def run(tmp_path: Path, html: str, *extra: str) -> subprocess.CompletedProcess:
    p = tmp_path / "page.html"
    p.write_text(html, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(p), *extra], capture_output=True, text=True
    )


# ---------- clean ----------

def test_clean_dialog_has_no_findings_and_no_advisories():
    page = audit(CLEAN)
    assert page["findings"] == [] and page["advisories"] == []
    assert page["dialogs"] == 1


def test_clean_dialog_row_reports_role_modal_and_counts():
    row = audit(CLEAN)["rows"][0]
    assert row["role"] == "dialog" and row["aria_modal"] == "true"
    assert row["id"] == "deep" and row["labelled_by"] == "t"
    assert row["focusable_descendants"] == 2 and row["close_controls"] == 1


# ---------- X1 ----------

def test_page_without_any_dialog_is_x1():
    assert laws(audit("<main><button>Open</button></main>")) == ["X1"]


def test_empty_document_is_x1():
    assert laws(audit("")) == ["X1"]


def test_role_menu_is_not_a_dialog_surface():
    assert laws(audit('<div role="menu"><button>Close</button></div>')) == ["X1"]


# ---------- F1 / F2 ----------

def test_role_dialog_without_aria_modal_is_f1():
    html = ('<div role="dialog" aria-label="D"><button aria-label="Close">x</button>'
            "</div>" + HOOKS)
    assert laws(audit(html)) == ["F1"]


def test_native_dialog_without_aria_modal_is_exempt_from_f1():
    html = ('<dialog id="d" aria-labelledby="t"><h2 id="t">T</h2>'
            '<button aria-label="Close">x</button></dialog>' + HOOKS)
    assert laws(audit(html)) == []


def test_aria_modal_on_a_plain_div_without_role_is_f2():
    html = ('<div id="d" aria-modal="true" aria-label="D">'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == ["F2"]


def test_aria_modal_on_native_dialog_is_not_f2():
    html = ('<dialog id="d" aria-modal="true" aria-label="D">'
            '<button aria-label="Close">x</button></dialog>' + HOOKS)
    assert "F2" not in laws(audit(html))


def test_alertdialog_role_satisfies_the_role_law():
    html = ('<div role="alertdialog" aria-modal="true" aria-label="D">'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == []


# ---------- F3 / F4 ----------

def test_dialog_without_any_name_is_f3():
    html = ('<div id="d" role="dialog" aria-modal="true">'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == ["F3"]


def test_aria_label_alone_satisfies_the_name_law():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="Deep dive">'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert "F3" not in laws(audit(html))


def test_dangling_labelledby_is_f4_and_names_the_id():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-labelledby="ghost">'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    f4 = [f for f in audit(html)["findings"] if f["law"] == "F4"][0]
    assert "ghost" in f4["detail"]


def test_labelledby_resolving_in_the_same_document_is_clean():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-labelledby="t">'
            '<h2 id="t">Deep dive</h2>'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == []


def test_space_separated_labelledby_resolves_every_id():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-labelledby="a b">'
            '<h2 id="a">A</h2><span id="b">B</span>'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == []


def test_labelledby_with_one_missing_id_is_f4():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-labelledby="a gone">'
            '<h2 id="a">A</h2>'
            '<button aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == ["F4"]


# ---------- F5 / F6 ----------

def test_dialog_without_a_close_control_is_f5():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<a href="#x">More</a></div>' + HOOKS)
    assert laws(audit(html)) == ["F5"]


def test_close_control_detected_by_data_close():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button data-close aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == []


def test_close_control_detected_by_id_token():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button id="deep-close" aria-label="Close">x</button></div>' + HOOKS)
    assert laws(audit(html)) == []


def test_unnamed_close_control_is_f6():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button class="drawer-close">&times;</button></div>' + HOOKS)
    assert laws(audit(html)) == ["F6"]


def test_close_control_named_by_its_own_text_is_named():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button data-close>Close</button></div>' + HOOKS)
    assert laws(audit(html)) == []


def test_a_non_close_button_does_not_satisfy_f5():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button aria-label="Ask">Ask</button></div>' + HOOKS)
    assert "F5" in laws(audit(html))


# ---------- F7 ----------

def test_dialog_with_no_focusable_descendant_is_f7():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            "<p>Read only</p></div>" + HOOKS)
    assert laws(audit(html)) == ["F5", "F7"]


def test_disabled_button_is_not_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button disabled data-close aria-label="Close">x</button></div>' + HOOKS)
    assert "F7" in laws(audit(html))


def test_aria_hidden_descendant_is_not_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<span aria-hidden="true"><button data-close aria-label="Close">x</button>'
            "</span></div>" + HOOKS)
    assert "F7" in laws(audit(html))


def test_anchor_without_href_is_not_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<a data-close aria-label="Close">x</a></div>' + HOOKS)
    assert "F7" in laws(audit(html))


def test_input_type_hidden_is_not_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<input type="hidden" data-close aria-label="Close"></div>' + HOOKS)
    assert "F7" in laws(audit(html))


def test_tabindex_zero_span_is_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<span tabindex="0" data-close aria-label="Close">x</span></div>' + HOOKS)
    assert laws(audit(html)) == []


def test_tabindex_negative_span_is_not_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<span tabindex="-1" data-close aria-label="Close">x</span></div>' + HOOKS)
    assert "F7" in laws(audit(html))


def test_inert_ancestor_makes_a_control_unfocusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<div inert><button data-close aria-label="Close">x</button></div>'
            "</div>" + HOOKS)
    assert "F7" in laws(audit(html))


def test_video_with_controls_is_focusable():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<video controls></video></div>' + HOOKS)
    assert laws(audit(html)) == ["F5"]


# ---------- advisories ----------

def test_missing_return_focus_hook_is_a1_advisory_only():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button data-close aria-label="Close">x</button></div>')
    page = audit(html)
    assert page["findings"] == []
    assert "A1" in adv(page) and "A2" in adv(page)


def test_focus_call_alone_satisfies_a1():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<button data-close aria-label="Close">x</button></div>'
            '<script>function open(){ d.focus(); }</script>')
    assert "A1" not in adv(audit(html))


def test_focusin_in_external_bundle_is_not_visible_but_inline_handler_is():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D" '
            'onkeydown="cycle(event)">'
            '<button data-close aria-label="Close">x</button></div>')
    page = audit(html)
    assert "A2" not in adv(page) and "A1" in adv(page)


def test_dialog_without_id_is_a3():
    html = ('<div role="dialog" aria-modal="true" aria-label="D">'
            '<button data-close aria-label="Close">x</button></div>' + HOOKS)
    assert adv(audit(html)) == ["A3"]


def test_advisories_never_move_rc(tmp_path):
    html = ('<div role="dialog" aria-modal="true" aria-label="D">'
            '<button data-close aria-label="Close">x</button></div>')
    assert run(tmp_path, html, "--quiet").returncode == 0


# ---------- multi-dialog / multi-page ----------

def test_two_dialogs_each_get_their_own_findings():
    html = (
        '<div id="a" role="dialog" aria-modal="true" aria-labelledby="ta">'
        '<h2 id="ta">A</h2><button data-close aria-label="Close">x</button></div>'
        '<div id="b" role="dialog"><button data-close aria-label="Close">x</button></div>'
        + HOOKS
    )
    page = audit(html)
    assert page["dialogs"] == 2
    # dialog 0 is fully conformant; dialog 1 lacks aria-modal and any name
    assert [f["dialog"] for f in page["findings"]] == [1, 1]
    assert laws(page) == ["F1", "F3"]


def test_nested_dialog_controls_count_for_the_outer_surface():
    html = ('<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            '<section><div><button data-close aria-label="Close">x</button></div>'
            "</section></div>" + HOOKS)
    assert laws(audit(html)) == []


def test_close_control_outside_the_dialog_does_not_count():
    html = ('<button data-close aria-label="Close">x</button>'
            '<div id="d" role="dialog" aria-modal="true" aria-label="D">'
            "<p>body</p></div>" + HOOKS)
    assert "F5" in laws(audit(html))


def test_build_report_aggregates_by_law_across_pages():
    a = audit('<div role="dialog"><button data-close aria-label="Close">x</button></div>')
    b = audit("<main>no dialog</main>")
    report = ftrap.build_report([a, b])
    assert report["pages"] == 2 and report["dialogs"] == 1
    assert report["by_law"] == {"F1": 1, "F3": 1, "X1": 1}
    assert {f["file"] for f in report["findings"]} == {"synthetic.html"}


def test_findings_sort_deterministically():
    html = ('<div role="dialog"><button data-close aria-label="Close">x</button></div>'
            '<div role="dialog" aria-labelledby="ghost">'
            '<button data-close aria-label="Close">x</button></div>')
    keys = [(f["law"], f["dialog"], f["line"]) for f in audit(html)["findings"]]
    assert keys == sorted(keys)


# ---------- cli ----------

def test_cli_clean_page_exits_zero(tmp_path):
    assert run(tmp_path, CLEAN, "--quiet").returncode == 0


def test_cli_findings_exit_two_and_write_reports(tmp_path):
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    r = run(tmp_path, "<main>no dialog</main>", "--quiet", "--json", str(j), "--md", str(m))
    assert r.returncode == 2
    payload = json.loads(j.read_text())
    assert payload["schema"] == ftrap.SCHEMA and payload["by_law"] == {"X1": 1}
    assert m.read_text().startswith("# Dialog focus-trap parity audit")


def test_cli_missing_input_exits_one(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "nope.html")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "unreadable" in r.stderr


def test_cli_accepts_a_directory(tmp_path):
    (tmp_path / "a.html").write_text(CLEAN, encoding="utf-8")
    (tmp_path / "b.html").write_text(CLEAN, encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), "--quiet"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_cli_output_is_deterministic_across_runs(tmp_path):
    outs = []
    for _ in range(2):
        j = tmp_path / "r.json"
        run(tmp_path, "<main>no dialog</main>", "--quiet", "--json", str(j))
        outs.append(j.read_text())
    assert outs[0] == outs[1]


def test_shipped_drawer_markup_shape_passes_every_finding_law():
    # the site's own drawer contract, transcribed as synthetic markup
    html = (
        '<div class="drawer-scrim" id="drawer-scrim" hidden></div>'
        '<aside class="deep-drawer" id="deep-drawer" role="dialog" aria-modal="true" '
        'aria-labelledby="deep-title" hidden>'
        '<button type="button" class="drawer-close" id="deep-close" '
        'aria-label="Close deep dive">&times;</button>'
        '<div class="drawer-inner" id="deep-inner"><h2 id="deep-title">Deep dive</h2>'
        '<a href="#evidence">Evidence</a></div>'
        "</aside>" + HOOKS
    )
    assert laws(audit(html)) == []
