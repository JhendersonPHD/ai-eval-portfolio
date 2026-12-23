"""W182 pins — scripts/check_keyboard_parity.py (synthetic HTML only)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "scripts" / "check_keyboard_parity.py"
_spec = importlib.util.spec_from_file_location("kbp", SCRIPT)
kb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kb)


def run(tmp_path: Path, body: str, *extra: str) -> subprocess.CompletedProcess:
    p = tmp_path / "page.html"
    p.write_text(body, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(p), *extra], capture_output=True, text=True
    )


def audit(body: str) -> dict:
    return kb.audit_page("p.html", body)


def laws(card: dict) -> list[str]:
    return sorted(f["law"] for f in card["findings"])


def adv_laws(card: dict) -> list[str]:
    return sorted(a["law"] for a in card["advisories"])


CLEAN = """<html><body>
<p>Press Escape to close the deep dive.</p>
<button aria-label="Close deep dive">x</button>
<aside role="dialog" aria-modal="true" aria-label="Deep dive">
  <video aria-label="Explainer" controls></video>
</aside>
<script>document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });</script>
</body></html>
"""


# ---------- L1 accessible name ----------

def test_aria_label_names_a_control():
    assert kb.audit_page("p", '<button aria-label="Close">x</button>')["controls_unnamed"] == 0


def test_text_content_names_a_control():
    card = audit("<button>Close</button>")
    assert card["findings"] == [] and card["controls"] == 1


def test_unnamed_button_is_l1():
    card = audit("<button></button>")
    assert laws(card) == ["L1"]
    assert card["findings"][0]["tag"] == "button"


def test_whitespace_only_aria_label_is_not_a_name():
    # no text content either: the label is the only candidate name and it is blank
    assert laws(audit('<button aria-label="   "></button>')) == ["L1"]


def test_text_content_names_a_button_whose_aria_label_is_blank():
    assert laws(audit('<button aria-label="   ">Close</button>')) == []


def test_aria_labelledby_counts_as_a_name():
    assert laws(audit('<button aria-labelledby="t"></button><h2 id="t">Title</h2>')) == []


def test_title_attribute_is_the_last_resort_name():
    assert laws(audit('<button title="Close"></button>')) == []


def test_anchor_without_href_is_not_a_control():
    card = audit('<a name="top"></a>')
    assert card["controls"] == 0 and card["findings"] == []


def test_anchor_with_href_is_a_control_and_needs_a_name():
    assert laws(audit('<a href="/x"></a>')) == ["L1"]


def test_role_button_div_is_a_control():
    assert laws(audit('<div role="button"></div>')) == ["L1"]


def test_input_without_label_is_l1():
    assert laws(audit('<input type="text">')) == ["L1"]


def test_video_without_name_is_l1():
    card = audit("<video controls></video>")
    assert laws(card) == ["L1"] and card["findings"][0]["tag"] == "video"


def test_audio_without_name_is_l1():
    assert laws(audit("<audio controls></audio>")) == ["L1"]


def test_l1_fires_per_unnamed_control():
    card = audit("<button></button><button></button><button>ok</button>")
    assert len([f for f in card["findings"] if f["law"] == "L1"]) == 2


def test_div_without_role_is_not_a_control():
    assert audit("<div></div>")["controls"] == 0


# ---------- T1 tabindex ----------

def test_positive_tabindex_is_t1():
    card = audit('<div tabindex="1">x</div>')
    assert laws(card) == ["T1"]
    assert "reorders" in card["findings"][0]["detail"]


def test_zero_and_negative_tabindex_are_not_t1():
    assert laws(audit('<div tabindex="0">a</div><div tabindex="-1">b</div>')) == []


def test_non_integer_tabindex_is_t1():
    card = audit('<div tabindex="foo">x</div>')
    assert laws(card) == ["T1"]
    assert "not an integer" in card["findings"][0]["detail"]


def test_empty_tabindex_is_t1():
    assert laws(audit('<div tabindex="">x</div>')) == ["T1"]


def test_negative_tabindex_on_control_is_a2_advisory_only():
    card = audit('<button tabindex="-1">ok</button>')
    assert card["findings"] == []
    assert adv_laws(card) == ["A2"]


def test_negative_tabindex_on_non_control_is_not_advisory():
    assert adv_laws(audit('<div tabindex="-1">x</div>')) == []


def test_tabindex_attr_count_is_recorded():
    assert audit('<div tabindex="0"></div><div tabindex="-1"></div>')["tabindex_attrs"] == 2


# ---------- E1 escape documentation ----------

def test_dismissible_surface_without_escape_prose_is_e1():
    card = audit('<aside role="dialog" aria-modal="true"><button>ok</button></aside>')
    assert laws(card) == ["E1"]
    assert card["escape_documented"] is False


def test_escape_word_in_visible_text_satisfies_e1():
    card = audit('<p>Press Escape to close.</p><div role="dialog"><button>ok</button></div>')
    assert [f for f in card["findings"] if f["law"] == "E1"] == []
    assert card["escape_documented"] is True


def test_esc_abbreviation_counts_as_documented():
    card = audit('<p>Press Esc to close.</p><dialog><button>ok</button></dialog>')
    assert card["escape_documented"] is True


def test_escape_mention_inside_script_does_not_document_it():
    card = audit(
        '<script>if (e.key === "Escape") close();</script>'
        '<div role="dialog"><button>ok</button></div>'
    )
    assert laws(card) == ["E1"]


def test_escape_mention_inside_style_does_not_document_it():
    card = audit('<style>.esc{}</style><dialog><button>ok</button></dialog>')
    assert card["escape_documented"] is False


def test_escape_substring_is_not_a_whole_word_match():
    # "escapee"/"unescaped" must not satisfy the prose law via substring drift
    card = audit("<p>unescaped markup</p><dialog><button>ok</button></dialog>")
    assert card["escape_documented"] is False


def test_native_dialog_element_counts_as_a_surface():
    assert audit("<dialog><button>ok</button></dialog>")["dismissible_surfaces"] == 1


def test_alertdialog_role_counts_as_a_surface():
    assert audit('<div role="alertdialog"><button>ok</button></div>')["dismissible_surfaces"] == 1


def test_aria_modal_true_counts_as_a_surface():
    assert audit('<aside aria-modal="true"><button>ok</button></aside>')["dismissible_surfaces"] == 1


def test_no_surface_means_no_e1_even_without_escape_prose():
    card = audit("<button>ok</button>")
    assert laws(card) == [] and card["dismissible_surfaces"] == 0


def test_e1_reports_the_surface_count():
    card = audit('<div role="dialog"><button>a</button></div><dialog><button>b</button></dialog>')
    e1 = [f for f in card["findings"] if f["law"] == "E1"][0]
    assert "2 dismissible surface(s)" in e1["detail"]


# ---------- A1 escape handler ----------

def test_a1_advisory_when_no_inline_escape_handler():
    card = audit('<p>Press Escape.</p><dialog><button>ok</button></dialog>')
    assert adv_laws(card) == ["A1"]
    assert card["escape_handler_inline"] is False


def test_inline_escape_key_handler_satisfies_a1():
    card = audit(
        '<p>Press Escape.</p><dialog><button>ok</button></dialog>'
        "<script>if (e.key === 'Escape') close();</script>"
    )
    assert adv_laws(card) == [] and card["escape_handler_inline"] is True


def test_keycode_27_handler_is_recognised():
    card = audit(
        '<p>Escape.</p><dialog><button>ok</button></dialog>'
        "<script>if (e.keyCode === 27) close();</script>"
    )
    assert card["escape_handler_inline"] is True


def test_a1_never_moves_rc_even_when_present():
    card = audit('<p>Press Escape.</p><dialog><button>ok</button></dialog>')
    assert card["findings"] == []


# ---------- whole-page / report ----------

def test_clean_page_has_no_findings_and_no_advisories():
    card = audit(CLEAN)
    assert card["findings"] == [] and card["advisories"] == []
    assert card["controls"] == 2 and card["dismissible_surfaces"] == 1


def test_findings_are_sorted_by_law_tag_line():
    body = ('<button></button><div tabindex="2"></div>'
            '<div role="dialog"><button></button></div>')
    card = audit(body)
    keys = [(f["law"], f["tag"], f["line"]) for f in card["findings"]]
    assert keys == sorted(keys)


def test_build_report_tallies_across_pages():
    pages = [kb.audit_page("a.html", "<button></button>"),
             kb.audit_page("b.html", '<div tabindex="3"></div>')]
    r = kb.build_report(pages)
    assert r["by_law"] == {"L1": 1, "T1": 1}
    assert r["pages"] == 2 and r["findings_total"] == 2
    assert r["schema"] == kb.SCHEMA


def test_render_md_emits_card_row_and_findings():
    md = kb.render_md(kb.build_report([audit("<button></button>")]))
    assert "| p.html |" in md and "## Findings" in md and "`L1`" in md


def test_cli_clean_page_exits_zero(tmp_path):
    r = run(tmp_path, CLEAN, "--quiet")
    assert r.returncode == 0, r.stderr


def test_cli_findings_exit_two_and_write_reports(tmp_path):
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    r = run(tmp_path, "<button></button>", "--quiet", "--json", str(j), "--md", str(m))
    assert r.returncode == 2
    payload = json.loads(j.read_text())
    assert payload["schema"] == kb.SCHEMA and payload["by_law"] == {"L1": 1}
    assert m.read_text().startswith("# Interactive-media keyboard parity audit")


def test_cli_advisory_only_page_exits_zero(tmp_path):
    r = run(tmp_path, '<p>Escape.</p><dialog><button>ok</button></dialog>', "--quiet")
    assert r.returncode == 0


def test_cli_missing_input_exits_one(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "nope.html")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "not a file" in r.stderr


def test_cli_multiple_inputs_are_all_audited(tmp_path):
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    a.write_text("<button>ok</button>", encoding="utf-8")
    b.write_text("<button></button>", encoding="utf-8")
    j = tmp_path / "r.json"
    r = subprocess.run([sys.executable, str(SCRIPT), str(a), str(b), "--quiet", "--json", str(j)],
                       capture_output=True, text=True)
    assert r.returncode == 2
    assert json.loads(j.read_text())["pages"] == 2


def test_cli_output_is_deterministic_across_runs(tmp_path):
    body = '<button></button><div tabindex="4"></div><dialog><button>x</button></dialog>'
    outs = []
    for _ in range(2):
        j = tmp_path / "r.json"
        run(tmp_path, body, "--quiet", "--json", str(j))
        outs.append(j.read_text())
    assert outs[0] == outs[1]


def test_unclosed_tags_still_yield_findings():
    # html.parser is forgiving; a truncated page must not silently audit clean
    card = audit('<div role="dialog"><button>')
    assert "L1" in laws(card)
