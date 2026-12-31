"""Wave 98 pins — tools/shortcut_cheat_sheet_html.py (web-app shortcut map,
JSON -> accessible, printable dark-theme HTML reference panel).

Laws pinned: KEY-VOCAB (every token is a canonical W3C KeyboardEvent.key value
or a single printable character; the tool never guesses a synonym, so Cmd /
Esc / Del / Left / Ctrl / Spacebar are bad_key, not silently rewritten);
MODIFIER-ORDER (Control, Alt, Shift, Meta fixed order, other tokens keep
declared order); CONFLICT (two DIFFERENT actions on one (scope, chord) is an
ambiguous binding and marks BOTH rows — the disclosed divergence from wave-97's
duplicate-first-wins, with an identical repeated record still collapsing as
redundant data); SCOPE (conflicts are per (scope, chord), so an editor binding
shadows rather than conflicts with the same global chord); CHARACTER-KEY
(WCAG 2.1.4 Level A — a shortcut whose every step is one bare printable
character, INCLUDING a sequence of them, must declare remedy off/remap/focus);
violation kinds bad_json / bad_record / bad_keys / bad_key / bad_axis /
bad_scope / bad_remedy / conflict / character_key_unmitigated / empty_input
sorted by (kind, action, chord); explicit group order + first-appearance
overflow; table accessibility (one table per group with caption, th scope,
outer <kbd> with one nested <kbd> per key and a spoken aria-label); PRINT
(@media print inverts to ink-safe black on white, no break inside a row);
zero external; determinism; rc 0/1/2; leak law.

Search grounding pinned in the tool docstring: MDN's <kbd> reference supplies
the outer-plus-nested pattern for a multi-key input and confirms <kbd> has no
implicit ARIA role; MDN "Key values for keyboard events" (mirroring W3C REC
uievents-key 2025-04-22) supplies the canonical vocabulary and the legacy
spellings this tool refuses to guess; W3C WAI "Understanding SC 2.1.4" supplies
the off/remap/focus triad and states that a SEQUENCE of character keys is still
a character-key shortcut.
"""
from __future__ import annotations

import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from shortcut_cheat_sheet_html import (
    DEFAULT_TITLE,
    KEYS,
    MODIFIER_ORDER,
    REMEDIES,
    SCHEMA,
    build_report,
    canonical_step,
    chord_text,
    is_character_key,
    is_printable_char,
    parse_input,
    parse_steps,
    spoken_text,
)

TOOL = Path(__file__).with_name("shortcut_cheat_sheet_html.py")
EXAMPLE = Path(__file__).with_name("shortcut_cheat_sheet_example.json")

BASE = {
    "shortcuts": [
        {"action": "Palette", "keys": "Control+K", "group": "Global",
         "scope": "global"},
        {"action": "New", "keys": "Control+Shift+N", "group": "Global",
         "scope": "global"},
        {"action": "Help", "keys": "F1", "group": "Editor", "scope": "editor"},
    ]
}


def doc(**over):
    d = json.loads(json.dumps(BASE))
    d.update(over)
    return d


def one(action, keys, **extra):
    rec = {"action": action, "keys": keys}
    rec.update(extra)
    return {"shortcuts": [rec]}


class Cap(HTMLParser):
    """Tag/attr/text capture. <kbd> nesting depth is tracked so the
    outer-vs-inner distinction the MDN pattern requires can be asserted
    without a regex or an index heuristic."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[dict] = []
        self.cells: list[dict] = []
        self.heads: list[dict] = []
        self.captions: list[str] = []
        self.kbds: list[dict] = []
        self.tables: list[dict] = []
        self.texts: list[str] = []
        self._cell: dict | None = None
        self._head: dict | None = None
        self._caption = False
        self._caption_buf = ""
        self._kbd_depth = 0
        self._table: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append(a)
        if tag == "td":
            self._cell = {"attrs": a, "text": ""}
        elif tag == "th":
            self._head = {"attrs": a, "text": ""}
        elif tag == "caption":
            self._caption = True
            self._caption_buf = ""
        elif tag == "table":
            self._table = {"attrs": a, "caption": "", "rows": 0}
        elif tag == "tr" and self._table is not None:
            self._table["rows"] += 1
        elif tag == "kbd":
            self.kbds.append({"attrs": a, "nested": self._kbd_depth > 0})
            self._kbd_depth += 1

    def handle_endtag(self, tag):
        if tag == "td" and self._cell is not None:
            self.cells.append(self._cell)
            self._cell = None
        elif tag == "th" and self._head is not None:
            self.heads.append(self._head)
            self._head = None
        elif tag == "caption":
            self._caption = False
            self.captions.append(self._caption_buf)
            if self._table is not None:
                self._table["caption"] = self._caption_buf
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None
        elif tag == "kbd":
            self._kbd_depth = max(0, self._kbd_depth - 1)

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"] += data
        if self._head is not None:
            self._head["text"] += data
        if self._caption:
            self._caption_buf += data
        self.texts.append(data)


def cap_of(html_text: str) -> Cap:
    c = Cap()
    c.feed(html_text)
    return c


def env_of(payload, title=None, src=None):
    return build_report(payload, title, source_path=src)


def kinds(viol):
    return [v["kind"] for v in viol]


# ------------------------------------------------------------------ fixture


def test_example_fixture_renders_clean():
    html_text, env, rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")),
                                src=EXAMPLE)
    assert rc == 0
    assert env["violations"] == []
    assert env["schema"] == SCHEMA
    assert html_text.startswith("<!DOCTYPE html>")


def test_example_census_is_self_consistent():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert env["n_shortcuts"] == sum(env["group_counts"].values())
    assert env["n_shortcuts"] == sum(1 for r in env["rows"])
    assert env["n_groups"] == len(env["groups"]) == len(env["group_counts"])
    assert env["character_key_count"] == len(
        env["character_key_shortcuts"])
    assert env["conflict_count"] == 0


def test_example_exercises_both_keys_spellings():
    """The list form exists so a literal ``+`` key is expressible; the
    fixture must actually contain one, or the law is never exercised."""
    recs = json.loads(EXAMPLE.read_text(encoding="utf-8"))["shortcuts"]
    assert any(isinstance(r["keys"], list) for r in recs)
    assert any(isinstance(r["keys"], str) for r in recs)
    flat = [t for r in recs if isinstance(r["keys"], list)
            for st in r["keys"] for t in st]
    assert "+" in flat, "no literal + key in the fixture"


# ------------------------------------------------------------- KEY-VOCAB


@pytest.mark.parametrize("tok", ["Cmd", "Ctrl", "Esc", "Del", "Left", "Up",
                                 "Spacebar", "Return", "PgDn", "command",
                                 "meta", "control"])
def test_key_vocab_rejects_synonyms(tok):
    valid, _g, viol = parse_input(one("a", f"Control+{tok}"))
    assert valid == []
    assert kinds(viol) == ["bad_key"]
    assert tok in viol[0]["detail"]


def test_key_vocab_detail_names_the_canonical_set():
    _v, _g, viol = parse_input(one("a", "Cmd+K"))
    assert "KeyboardEvent.key" in viol[0]["detail"]


def test_key_vocab_accepts_every_canonical_named_key():
    recs = [{"action": f"a{i}", "keys": k} for i, k in enumerate(KEYS)
            if k != " "]
    valid, _g, viol = parse_input({"shortcuts": recs})
    assert viol == []
    assert len(valid) == len(KEYS) - 1


def test_key_vocab_accepts_the_canonical_space():
    valid, _g, viol = parse_input(one("a", " "))
    assert viol == []
    assert valid[0]["steps"] == [[" "]]
    assert valid[0]["chord"] == "Space"


def test_key_vocab_accepts_single_printable_characters():
    for tok in ("K", "?", "/", "7", "+"):
        valid, _g, viol = parse_input(one("a", [["Control"], [tok]]))
        assert viol == [], tok
        assert len(valid) == 1


def test_key_vocab_rejects_multi_character_non_canonical_token():
    _v, _g, viol = parse_input(one("a", "Control+SuperDuper"))
    assert kinds(viol) == ["bad_key"]


def test_key_vocab_rejects_whitespace_padded_token():
    _v, _g, viol = parse_input(one("a", "Control+ K"))
    assert kinds(viol) == ["bad_key"]


def test_is_printable_char_excludes_named_keys_and_space():
    assert is_printable_char("K") and is_printable_char("?")
    assert not is_printable_char(" ")
    assert not is_printable_char("Control")
    assert not is_printable_char("KK")


def test_canonical_key_list_matches_the_w3c_recommendation():
    """Spot-check the vocabulary the module claims to implement."""
    for k in ("Control", "Alt", "Shift", "Meta", "AltGraph", "Enter", "Tab",
              " ", "ArrowLeft", "PageDown", "Backspace", "Delete", "Escape",
              "ContextMenu", "F12"):
        assert k in KEYS
    assert len(set(KEYS)) == len(KEYS)


# ------------------------------------------------------------ keys parsing


def test_string_form_splits_on_plus_and_then():
    steps, err = parse_steps("Control+Shift+K")
    assert err is None and steps == [["Control", "Shift", "K"]]
    steps, err = parse_steps("G then A")
    assert err is None and steps == [["G"], ["A"]]


def test_list_form_keeps_a_literal_plus_key():
    steps, err = parse_steps([["Control"], ["Shift"], ["+"]])
    assert err is None and steps == [["Control"], ["Shift"], ["+"]]


def test_string_form_cannot_express_a_literal_plus_key():
    steps, err = parse_steps("Control++")
    assert steps is None and err is not None
    assert "list form" in err


def test_literal_plus_is_one_simultaneous_chord_not_a_sequence():
    """Wave-98 visual-proof fix: a three-step list ``[[Control], [Shift],
    [+]`` renders "Control then Shift then +", which misstates a
    simultaneous chord as a sequence. The list form's steps are simultaneous
    presses within a step; a literal + key belongs INSIDE one step."""
    steps, err = parse_steps([["Control", "Shift", "+"]])
    assert err is None
    assert len(steps) == 1
    assert chord_text(steps) == "Control+Shift++"
    assert spoken_text(steps) == "Control plus Shift plus +"
    rec = json.loads(EXAMPLE.read_text(encoding="utf-8"))["shortcuts"]
    plus = [r for r in rec if isinstance(r["keys"], list)
            and "+" in [t for st in r["keys"] for t in st]]
    assert len(plus) == 1
    assert len(plus[0]["keys"]) == 1


def test_parse_steps_rejects_non_string_non_list():
    for raw in (1, None, {}, [], [[]], [["Control"], []]):
        steps, err = parse_steps(raw)
        assert steps is None and err is not None


def test_parse_steps_rejects_non_string_token():
    steps, err = parse_steps([["Control", 1]])
    assert steps is None and err is not None


def test_bad_keys_violation_carries_action():
    _v, _g, viol = parse_input(one("Palette", 7))
    assert kinds(viol) == ["bad_keys"]
    assert viol[0]["action"] == "Palette"


# --------------------------------------------------------- MODIFIER-ORDER


def test_modifier_order_is_fixed():
    assert canonical_step(["Shift", "Control", "K"]) == ["Control", "Shift",
                                                         "K"]
    assert canonical_step(["Meta", "Shift", "Alt", "Control"]) == list(
        MODIFIER_ORDER)


def test_modifier_order_preserves_non_modifier_order():
    assert canonical_step(["Shift", "A", "Control", "B"]) == [
        "Control", "Shift", "A", "B"]


def test_modifier_order_makes_one_binding_print_one_way():
    a, _e1 = parse_steps("Shift+Control+K")
    b, _e2 = parse_steps("Control+Shift+K")
    assert chord_text([canonical_step(a[0])]) == chord_text(
        [canonical_step(b[0])])


def test_modifier_order_does_not_reorder_sequences():
    steps, _e = parse_steps("G then Control+Shift+K")
    canon = [canonical_step(s) for s in steps]
    assert canon == [["G"], ["Control", "Shift", "K"]]


def test_chord_and_spoken_text():
    steps = [["Control", "Shift"], ["K"]]
    assert chord_text(steps) == "Control+Shift then K"
    assert spoken_text(steps) == "Control plus Shift then K"


def test_spoken_text_names_the_space_key():
    assert spoken_text([[" "]]) == "Space"


# --------------------------------------------------------------- CONFLICT


def test_conflict_marks_both_rows():
    _h, env, rc = env_of({"shortcuts": [
        {"action": "Palette", "keys": "Control+K", "scope": "global"},
        {"action": "Search", "keys": "Control+K", "scope": "global"},
    ]})
    assert rc == 2
    assert kinds(env["violations"]) == ["conflict", "conflict"]
    by_action = {r["action"]: r["conflicts_with"] for r in env["rows"]}
    assert by_action["Palette"] == ["Search"]
    assert by_action["Search"] == ["Palette"]
    assert env["conflict_count"] == 2


def test_conflict_is_reported_even_when_orders_differ():
    _h, env, _rc = env_of({"shortcuts": [
        {"action": "Palette", "keys": "Control+Shift+K", "scope": "global"},
        {"action": "Search", "keys": "Shift+Control+K", "scope": "global"},
    ]})
    assert env["conflict_count"] == 2


def test_identical_repeated_record_is_not_a_conflict():
    """Redundant DATA is not an ambiguous BINDING — the divergence from
    wave-97's duplicate law is about two different actions, not about a
    double-pasted row."""
    rec = {"action": "Palette", "keys": "Control+K", "scope": "global"}
    _h, env, rc = env_of({"shortcuts": [rec, dict(rec)]})
    assert rc == 0
    assert env["n_shortcuts"] == 1
    assert env["conflict_count"] == 0


def test_same_chord_different_scope_shadows_not_conflicts():
    _h, env, rc = env_of({"shortcuts": [
        {"action": "Palette", "keys": "Control+K", "scope": "global"},
        {"action": "Palette (editor)", "keys": "Control+K", "scope": "editor"},
    ]})
    assert rc == 0
    assert env["conflict_count"] == 0
    assert env["n_chords"] == 2


def test_same_action_different_chord_is_not_a_conflict():
    _h, env, rc = env_of({"shortcuts": [
        {"action": "Palette", "keys": "Control+K", "scope": "global"},
        {"action": "Palette", "keys": "Control+P", "scope": "global"},
    ]})
    assert rc == 0 and env["conflict_count"] == 0


def test_conflict_is_visible_in_the_rendered_row_text():
    html_text, _env, _rc = env_of({"shortcuts": [
        {"action": "Palette", "keys": "Control+K", "scope": "global"},
        {"action": "Search", "keys": "Control+K", "scope": "global"},
    ]})
    assert html_text.count("conflicts with") == 2


# --------------------------------------------------------- CHARACTER-KEY


def test_single_bare_character_is_a_character_key_shortcut():
    assert is_character_key([["K"]])


def test_sequence_of_bare_characters_is_still_a_character_key_shortcut():
    """WCAG 2.1.4 note: a shortcut based on a SEQUENCE of character keys
    still relies on character keys."""
    assert is_character_key([["G"], ["A"]])


def test_modified_shortcut_is_not_a_character_key_shortcut():
    assert not is_character_key([["Control", "K"]])
    assert not is_character_key([["Control", "Shift"], ["K"]])


def test_named_key_step_is_not_a_character_key_shortcut():
    assert not is_character_key([["Alt"], ["ArrowDown"]])
    assert not is_character_key([["F1"]])


def test_character_key_without_remedy_is_a_violation():
    _h, env, rc = env_of(one("Go", [["G"], ["A"]], scope="global"))
    assert rc == 2
    assert kinds(env["violations"]) == ["character_key_unmitigated"]


@pytest.mark.parametrize("remedy", REMEDIES)
def test_character_key_with_each_remedy_is_clean(remedy):
    _h, env, rc = env_of(one("Go", [["G"], ["A"]], remedy=remedy))
    assert rc == 0
    assert env["character_key_count"] == 1
    assert env["character_key_shortcuts"] == ["Go"]


def test_bad_remedy_is_rejected_even_on_a_modified_shortcut():
    _v, _g, viol = parse_input(one("a", "Control+K", remedy="disable"))
    assert kinds(viol) == ["bad_remedy"]
    assert "off" in viol[0]["detail"]


def test_remedy_on_a_non_character_key_shortcut_is_harmless():
    _h, env, rc = env_of(one("a", "Control+K", remedy="off"))
    assert rc == 0
    assert env["character_key_count"] == 0


def test_character_key_remedy_is_printed_in_text():
    html_text, _env, _rc = env_of(one("Go", [["G"], ["A"]], remedy="focus"))
    assert "character-key shortcut" in html_text
    assert "only active while its control has focus" in html_text


def test_unmitigated_character_key_says_so_in_text():
    html_text, _env, _rc = env_of(one("Go", [["G"], ["A"]]))
    assert "no turn-off / remap / focus mechanism declared" in html_text


# ------------------------------------------------------- other violations


def test_bad_json_root():
    valid, _g, viol = parse_input([1, 2, 3])
    assert valid == [] and kinds(viol) == ["bad_json"]


def test_bad_record_missing_keys():
    _v, _g, viol = parse_input({"shortcuts": [{"action": "a"}]})
    assert kinds(viol) == ["bad_record"] and viol[0]["action"] == "a"


def test_bad_record_non_object():
    _v, _g, viol = parse_input({"shortcuts": ["nope"]})
    assert kinds(viol) == ["bad_record"]


def test_bad_record_empty_action():
    _v, _g, viol = parse_input({"shortcuts": [{"action": "", "keys": "F1"}]})
    assert kinds(viol) == ["bad_record"]


def test_shortcuts_not_a_list():
    _v, _g, viol = parse_input({"shortcuts": {"a": 1}})
    assert kinds(viol) == ["bad_record"]


def test_bad_axis():
    _v, _g, viol = parse_input({"groups": "Global",
                                "shortcuts": BASE["shortcuts"]})
    assert "bad_axis" in kinds(viol)


def test_bad_axis_empty_string_group():
    _v, _g, viol = parse_input({"groups": [""],
                                "shortcuts": BASE["shortcuts"]})
    assert "bad_axis" in kinds(viol)


def test_bad_scope():
    _v, _g, viol = parse_input(one("a", "F1", scope=""))
    assert kinds(viol) == ["bad_scope"]


def test_scope_defaults_to_global():
    valid, _g, _viol = parse_input(one("a", "F1"))
    assert valid[0]["scope"] == "global"


def test_group_defaults_to_ungrouped():
    valid, _g, _viol = parse_input(one("a", "F1"))
    assert valid[0]["group"] == "Ungrouped"


def test_empty_input_violation():
    _h, env, rc = env_of({"shortcuts": []})
    assert rc == 2
    assert kinds(env["violations"]) == ["empty_input"]
    assert env["n_shortcuts"] == 0
    assert env["rows"] == []


def test_empty_input_still_renders_a_document():
    html_text, _env, _rc = env_of({"shortcuts": []})
    assert html_text.startswith("<!DOCTYPE html>")
    assert "</html>" in html_text


def test_violations_are_sorted_by_kind_action_chord():
    _h, env, _rc = env_of({"shortcuts": [
        {"action": "ok", "keys": "F5", "scope": "global"},
        {"action": "z", "keys": "Cmd+K", "scope": "global"},
        {"action": "a", "keys": "Ctrl+K", "scope": "global"},
        {"action": "m", "keys": "F1", "scope": 1},
    ]})
    keys = [(v["kind"], v["action"], v["chord"]) for v in env["violations"]]
    assert keys == sorted(keys)
    assert [k[0] for k in keys] == ["bad_key", "bad_key", "bad_scope"]
    assert [k[1] for k in keys] == ["a", "z", "m"]


def test_envelope_violation_shape():
    _h, env, _rc = env_of(one("a", "Cmd+K"))
    v = env["violations"][0]
    assert set(v) == {"kind", "action", "chord", "detail"}


# ---------------------------------------------------------------- grouping


def test_explicit_group_order_is_honoured():
    _h, env, _rc = env_of(doc(groups=["Editor", "Global"]))
    assert env["groups"] == ["Editor", "Global"]


def test_first_appearance_overflow_appends_after_explicit_axis():
    _h, env, _rc = env_of({"groups": ["Global"], "shortcuts": [
        {"action": "a", "keys": "F1", "group": "Zeta"},
        {"action": "b", "keys": "F2", "group": "Global"},
        {"action": "c", "keys": "F3", "group": "Alpha"},
    ]})
    assert env["groups"] == ["Global", "Zeta", "Alpha"]


def test_explicit_group_with_no_rows_is_dropped():
    _h, env, _rc = env_of(doc(groups=["Ghost", "Global"]))
    assert "Ghost" not in env["groups"]
    assert env["groups"][0] == "Global"
    assert env["groups"] == ["Global", "Editor"]


def test_group_order_without_explicit_axis_is_first_appearance():
    _h, env, _rc = env_of({"shortcuts": [
        {"action": "a", "keys": "F1", "group": "Zeta"},
        {"action": "b", "keys": "F2", "group": "Alpha"},
    ]})
    assert env["groups"] == ["Zeta", "Alpha"]


def test_rows_are_sorted_within_a_group():
    _h, env, _rc = env_of({"shortcuts": [
        {"action": "zebra", "keys": "F1", "group": "G"},
        {"action": "alpha", "keys": "F2", "group": "G"},
    ]})
    assert [r["action"] for r in env["rows"]] == ["alpha", "zebra"]


def test_group_counts_match_rows():
    _h, env, _rc = env_of(doc())
    for g, n in env["group_counts"].items():
        assert n == sum(1 for r in env["rows"] if r["group"] == g)


def test_n_chords_counts_distinct_scope_chord_pairs():
    _h, env, _rc = env_of({"shortcuts": [
        {"action": "a", "keys": "Control+K", "scope": "global"},
        {"action": "b", "keys": "Control+K", "scope": "global"},
        {"action": "c", "keys": "Control+K", "scope": "editor"},
    ]})
    assert env["n_chords"] == 2


def test_n_keys_counts_distinct_tokens():
    _h, env, _rc = env_of({"shortcuts": [
        {"action": "a", "keys": "Control+K"},
        {"action": "b", "keys": "Control+P"},
    ]})
    assert env["n_keys"] == 3


# ----------------------------------------------------------- accessibility


def test_document_shape():
    html_text, env, _rc = env_of(doc())
    assert html_text.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in html_text
    assert '<meta charset="utf-8">' in html_text
    assert env["title"] in html_text


def test_default_title_used_when_absent():
    _h, env, _rc = env_of({"shortcuts": BASE["shortcuts"]})
    assert env["title"] == DEFAULT_TITLE


def test_title_override_wins():
    _h, env, _rc = env_of(doc(title="Ignored"), "Chosen")
    assert env["title"] == "Chosen"


def test_one_table_per_group_with_a_caption():
    html_text, env, _rc = env_of(doc())
    cap = cap_of(html_text)
    assert len(cap.tables) == env["n_groups"]
    for t in cap.tables:
        assert t["caption"]
        assert t["attrs"].get("aria-label")


def test_caption_states_the_join_and_sequence_key():
    """Wave-97 lesson carried forward: no value keyed only by a tooltip."""
    html_text, _env, _rc = env_of(doc())
    cap = cap_of(html_text)
    assert cap.captions
    for c in cap.captions:
        assert '"then" separates sequential steps' in c
        assert '"+" joins keys pressed together' in c


def test_every_table_has_column_and_row_headers():
    html_text, _env, _rc = env_of(doc())
    cap = cap_of(html_text)
    scopes = [h["attrs"].get("scope") for h in cap.heads]
    assert scopes.count("col") >= 4 * len(cap.tables)
    assert scopes.count("row") == 3


def test_every_chord_is_an_outer_kbd_with_one_nested_kbd_per_key():
    _h, env, _rc = env_of(doc())
    cap = cap_of(_h)
    outer = [k for k in cap.kbds if not k["nested"]]
    inner = [k for k in cap.kbds if k["nested"]]
    assert len(outer) == env["n_shortcuts"]
    assert len(inner) == sum(len(st) for r in env["rows"] for st in r["steps"])


def test_every_outer_kbd_carries_a_spoken_aria_label():
    _h, env, _rc = env_of(doc())
    cap = cap_of(_h)
    outer = [k for k in cap.kbds if not k["nested"]]
    labels = [k["attrs"].get("aria-label") for k in outer]
    assert all(labels)
    assert sorted(labels) == sorted(r["spoken"] for r in env["rows"])


def test_multi_key_chord_label_says_plus_and_sequence_says_then():
    html_text, _env, _rc = env_of({"shortcuts": [
        {"action": "a", "keys": "Control+Shift+K"},
        {"action": "b", "keys": [["G"], ["A"]], "remedy": "off"},
    ]})
    cap = cap_of(html_text)
    labels = {k["attrs"].get("aria-label") for k in cap.kbds if not k["nested"]}
    assert "Control plus Shift plus K" in labels
    assert "G then A" in labels


def test_join_characters_are_marked_up_not_bare_text():
    html_text, _env, _rc = env_of(doc())
    assert '<span class="join">+</span>' in html_text


def test_summary_is_a_status_region():
    html_text, _env, _rc = env_of(doc())
    assert 'role="status"' in html_text


def test_summary_reports_the_census_in_text():
    html_text, env, _rc = env_of(doc())
    assert f'{env["n_shortcuts"]} shortcuts' in html_text
    assert f'{env["n_chords"]} distinct' in html_text


def test_violation_count_appears_in_the_summary():
    """A one-bad-record input yields no valid rows, so the envelope carries
    bad_key + empty_input; the summary must print the real count."""
    html_text, env, _rc = env_of(one("a", "Cmd+K"))
    assert f'{len(env["violations"])} violation(s)' in html_text
    assert len(env["violations"]) == 2


def test_summary_omits_the_violation_clause_when_clean():
    html_text, env, _rc = env_of(doc())
    assert env["violations"] == []
    assert "violation(s)" not in html_text


def test_keys_are_escaped():
    html_text, _env, _rc = env_of(one("a <b> & \"c\"", "F1"))
    assert "a &lt;b&gt; &amp; &quot;c&quot;" in html_text
    assert "<b>" not in html_text


def test_note_is_rendered_when_present():
    html_text, _env, _rc = env_of(one("a", "F1", note="hello note"))
    assert "hello note" in html_text


# ------------------------------------------------------------------ PRINT


def test_print_stylesheet_exists_and_inverts_the_theme():
    html_text, _env, _rc = env_of(doc())
    style = html_text.split("<style>")[1].split("</style>")[0]
    assert "@media print" in style
    print_block = style.split("@media print")[1]
    assert "background:#fff" in print_block
    assert "color:#000" in print_block


def test_print_stylesheet_keeps_keys_readable():
    html_text, _env, _rc = env_of(doc())
    print_block = html_text.split("@media print")[1]
    assert "kbd>kbd{background:#fff;border:1px solid #000" in print_block


def test_print_stylesheet_avoids_breaking_a_row():
    html_text, _env, _rc = env_of(doc())
    assert "break-inside:avoid" in html_text.split("@media print")[1]


def test_dark_theme_is_the_screen_default():
    html_text, _env, _rc = env_of(doc())
    style = html_text.split("<style>")[1].split("</style>")[0]
    assert style.split("@media print")[0].count("background:#0d1b2a") == 1


# -------------------------------------------------------- zero external etc


def test_no_external_references():
    html_text, _env, _rc = env_of(doc())
    for bad in ("http://", "https://", "<script", "<link", "<img", "src="):
        assert bad not in html_text


def test_no_private_home_root_in_output():
    html_text, _env, _rc = env_of(doc(), src=EXAMPLE)
    assert "/home/" not in html_text


def test_leak_law_input_is_repo_relative():
    _h, env, _rc = env_of(doc(), src=EXAMPLE)
    assert env["input"] == "tools/shortcut_cheat_sheet_example.json"


def test_leak_law_outside_repo_is_null():
    _h, env, _rc = env_of(doc(), src=Path("/etc/hostname"))
    assert env["input"] is None


def test_determinism():
    a = env_of(doc(), src=EXAMPLE)
    b = env_of(doc(), src=EXAMPLE)
    assert a[0] == b[0]
    assert json.dumps(a[1], sort_keys=True) == json.dumps(b[1], sort_keys=True)


def test_envelope_announces_the_vocabulary_it_enforces():
    _h, env, _rc = env_of(doc())
    assert env["modifiers"] == list(MODIFIER_ORDER)
    assert env["remedies"] == list(REMEDIES)


def test_app_field_is_carried_through():
    _h, env, _rc = env_of(doc(app="VexPivot"))
    assert env["app"] == "VexPivot"
    assert _h.count("VexPivot") >= 1


def test_app_absent_is_empty_string():
    _h, env, _rc = env_of(doc())
    assert env["app"] == ""


# --------------------------------------------------------------------- CLI


def test_cli_rc_zero_on_clean_fixture(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                        "--out", str(tmp_path)], capture_output=True,
                       text=True)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "cheat-sheet.html").exists()
    assert (tmp_path / "results.json").exists()


def test_cli_rc_two_on_violations(tmp_path):
    src = tmp_path / "bad.json"
    src.write_text(json.dumps(one("a", "Cmd+K")), encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), str(src), "--out",
                        str(tmp_path / "o")], capture_output=True, text=True)
    assert p.returncode == 2


def test_cli_rc_one_on_unreadable_input(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL),
                        str(tmp_path / "missing.json"), "--out",
                        str(tmp_path / "o")], capture_output=True, text=True)
    assert p.returncode == 1
    assert "error:" in p.stderr


def test_cli_rc_one_on_malformed_json(tmp_path):
    src = tmp_path / "bad.json"
    src.write_text("{not json", encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), str(src), "--out",
                        str(tmp_path / "o")], capture_output=True, text=True)
    assert p.returncode == 1


def test_cli_json_flag_prints_the_envelope(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(tmp_path), "--json"], capture_output=True,
                       text=True)
    assert p.returncode == 0
    env = json.loads(p.stdout)
    assert env["schema"] == SCHEMA


def test_cli_written_json_matches_stdout(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(tmp_path), "--json"], capture_output=True,
                       text=True)
    assert (tmp_path / "results.json").read_text(encoding="utf-8") == p.stdout


def test_cli_rerender_is_byte_identical(tmp_path):
    for sub in ("a", "b"):
        subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(tmp_path / sub)], capture_output=True, text=True)
    assert (tmp_path / "a" / "cheat-sheet.html").read_bytes() == \
        (tmp_path / "b" / "cheat-sheet.html").read_bytes()


def test_committed_artefacts_are_present_and_leak_free():
    out = TOOL.parent.parent / "runs" / "shortcut-cheat-sheet"
    for name in ("cheat-sheet.html", "results.json"):
        body = (out / name).read_text(encoding="utf-8")
        assert body
        assert "/home/" not in body
        assert "http://" not in body and "https://" not in body
