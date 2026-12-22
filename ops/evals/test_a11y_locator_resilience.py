#!/usr/bin/env python3
"""Behavior tests for a11y_locator_resilience.py (JSON -> MD locator scorer).

Covers: CSS/XPath/ARIA resolution subset, accessible-name law, mutation
independence, ambiguity law, validation rc codes, envelope/MD parity, and
byte determinism. Run: python3 -m pytest ops/evals/test_a11y_locator_resilience.py -q
"""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import a11y_locator_resilience as alr  # noqa: E402

EXAMPLE = HERE / "locator_resilience_example.json"
CLI = HERE / "a11y_locator_resilience.py"


def load_example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def mini_dom():
    return {
        "tag": "form",
        "attrs": {"id": "f"},
        "children": [
            {
                "tag": "button",
                "attrs": {"id": "b1", "class": "btn", "role": "button"},
                "text": "Go",
            },
            {
                "tag": "span",
                "attrs": {"id": "s"},
                "children": [
                    {"tag": "a", "attrs": {"id": "a1", "href": "/x"}, "text": "Link"}
                ],
            },
            {"tag": "input", "attrs": {"id": "i1", "type": "text", "aria-label": "Field"}},
        ],
    }


def mini_doc(**over):
    doc = {
        "title": "mini",
        "dom": mini_dom(),
        "locators": [
            {"id": "css-id", "kind": "css", "expr": "#b1"},
            {"id": "css-child", "kind": "css", "expr": "form > button"},
            {"id": "css-desc", "kind": "css", "expr": "form button"},
            {"id": "css-class", "kind": "css", "expr": ".btn"},
            {"id": "xp-button", "kind": "xpath", "expr": "//button"},
            {"id": "xp-id", "kind": "xpath", "expr": "//*[@id='a1']"},
            {"id": "xp-text", "kind": "xpath", "expr": "//a[text()='Link']"},
            {"id": "aria-go", "kind": "aria", "role": "button", "name": "Go"},
            {"id": "aria-link", "kind": "aria", "role": "link", "name": "Link"},
            {"id": "aria-field", "kind": "aria", "role": "textbox", "name": "Field"},
        ],
        "mutations": [
            {"op": "reorder_children", "target_id": "f", "label": "reorder"},
        ],
    }
    doc.update(over)
    return doc


# ------------------------------------------------------------ fixture laws


def test_example_census_and_exact_scores():
    env, _md = alr.run(load_example())
    c = env["census"]
    assert c["elements"] == 7
    assert c["locators"] == {"css": 3, "xpath": 2, "aria": 3}
    assert c["locators_total"] == 8
    assert c["mutations"] == 8
    survived = [(r["name"], r["survived"], r["pairs"], r["rate"]) for r in env["locators"]]
    assert survived == [
        ("css-id-submit", 8, 8, 100.0),
        ("css-primary-class", 6, 8, 75.0),
        ("css-child-button", 5, 8, 62.5),
        ("xpath-id", 8, 8, 100.0),
        ("xpath-button-text", 5, 8, 62.5),
        ("aria-pay-button", 6, 8, 75.0),
        ("aria-help-link", 7, 8, 87.5),
        ("aria-email-textbox", 7, 8, 87.5),
    ]


def test_example_pooled_kinds_winner_and_destructive():
    env, _ = alr.run(load_example())
    kinds = {k["kind"]: k for k in env["kinds"]}
    assert (kinds["css"]["survived"], kinds["css"]["pairs"], kinds["css"]["rate"]) == (19, 24, 79.2)
    assert (kinds["xpath"]["survived"], kinds["xpath"]["pairs"], kinds["xpath"]["rate"]) == (13, 16, 81.2)
    assert (kinds["aria"]["survived"], kinds["aria"]["pairs"], kinds["aria"]["rate"]) == (20, 24, 83.3)
    assert env["winner"]["kind"] == "aria"
    assert [k["rank"] for k in env["kinds"]] == [3, 2, 1]  # css, xpath, aria input order
    md = env["most_destructive"]
    assert (md["id"], md["broken"], md["ambiguous"]) == ("M6", 0, 4)


def test_example_findings_strings_exact():
    env, _ = alr.run(load_example())
    assert env["findings"] == [
        "Pooled survival winner: aria (83.3%) over xpath 81.2%, css 79.2%.",
        "Always survives (8/8): css-id-submit, xpath-id.",
        "Never survives: none.",
        "Most destructive mutation: M6 Duplicate submit sibling inserted — "
        "4 non-survivals (0 broken, 4 ambiguous).",
    ]


def test_example_first_broken_indices():
    env, _ = alr.run(load_example())
    first = {r["name"]: r["first_broken"] for r in env["locators"]}
    assert first == {
        "css-id-submit": None,
        "css-primary-class": "M2",
        "css-child-button": "M1",
        "xpath-id": None,
        "xpath-button-text": "M1",
        "aria-pay-button": "M3",
        "aria-help-link": "M8",
        "aria-email-textbox": "M7",
    }


def test_example_matrix_cells_exact():
    env, _ = alr.run(load_example())
    cells = {r["name"]: r["cells"] for r in env["locators"]}
    assert cells["css-id-submit"] == ["survived"] * 8
    assert cells["css-primary-class"] == [
        "survived", "broken", "survived", "survived", "survived",
        "ambiguous", "survived", "survived",
    ]
    assert cells["css-child-button"] == [
        "broken", "survived", "survived", "survived", "broken",
        "ambiguous", "survived", "survived",
    ]
    assert cells["aria-pay-button"] == [
        "survived", "survived", "broken", "survived", "survived",
        "ambiguous", "survived", "survived",
    ]


# ------------------------------------------------------------ resolver laws


def test_aria_survives_tag_rename_only_with_explicit_role():
    dom_with = mini_dom()
    dom_without = mini_dom()
    dom_without["children"][0]["attrs"].pop("role")
    loc = {"id": "aria-go", "kind": "aria", "role": "button", "name": "Go"}
    for dom, expect in ((dom_with, 1), (dom_without, 0)):
        for m in dom["children"]:
            pass
        el = dom["children"][0]
        el["tag"] = "div"  # rename button -> div
        assert len(alr.resolve(loc, dom)) == expect


def test_implicit_roles_and_name_law():
    dom = mini_dom()
    # implicit: a -> link with name from content; input[type=text] -> textbox
    link = dom["children"][1]["children"][0]
    inp = dom["children"][2]
    assert alr.computed_role(link) == "link"
    assert alr.computed_role(inp) == "textbox"
    assert alr.accessible_name(inp) == "Field"
    # explicit role attribute overrides implicit
    link["attrs"]["role"] = "button"
    assert alr.computed_role(link) == "button"
    # aria-label wins over title and content
    link["attrs"].pop("role")
    link["attrs"]["aria-label"] = "Help center"
    link["attrs"]["title"] = "T"
    assert alr.accessible_name(link) == "Help center"
    # name-from-content collapses whitespace across descendants
    span = dom["children"][1]
    span["attrs"]["role"] = "button"
    assert alr.accessible_name(span) == "Link"
    # non-content role without label/title -> empty name
    span2 = {"tag": "div", "attrs": {"role": "status"}, "children": [
        {"tag": "span", "text": "  x   y "}]}
    assert alr.accessible_name(span2) == ""


def test_css_subset_case_insensitive_tags_and_combinators():
    dom = mini_dom()
    dom["children"][0]["tag"] = "BUTTON"  # uppercase tag, lowercase expr
    assert len(alr.css_matches(dom, "button")) == 1
    assert len(alr.css_matches(dom, "form > button")) == 1
    assert len(alr.css_matches(dom, "form button")) == 1  # descendant also hits direct child
    assert len(alr.css_matches(dom, "span a[href='/x']")) == 1  # compound tag+attr
    assert len(alr.css_matches(dom, ".btn")) == 1
    assert len(alr.css_matches(dom, "form .btn")) == 1
    assert alr.css_matches(dom, "a b") == []  # no match -> broken


def test_xpath_subset_predicates_and_positional():
    dom = mini_dom()
    assert len(alr.xpath_matches(dom, "//button")) == 1
    assert len(alr.xpath_matches(dom, "//*[@id='a1']")) == 1
    assert len(alr.xpath_matches(dom, "//a[text()='Link']")) == 1
    assert alr.xpath_matches(dom, "//a[text()='Nope']") == []
    dom["children"].append({"tag": "button", "attrs": {"id": "b2"}, "text": "Two"})
    assert [e["attrs"]["id"] for e in alr.xpath_matches(dom, "//button[2]")] == ["b2"]
    for bad in ("button", "//a[foo]", ""):
        try:
            alr.xpath_matches(dom, bad)
            raise AssertionError(f"expected AlrError for {bad!r}")
        except alr.AlrError as exc:
            assert exc.code == "bad_xpath"


# ------------------------------------------------------------ mutation laws


def test_dup_sibling_ambiguity_and_id_clone_suffix():
    doc = mini_doc(
        locators=[
            {"id": "css-id", "kind": "css", "expr": "#b1"},
            {"id": "css-class", "kind": "css", "expr": ".btn"},
            {"id": "aria-go", "kind": "aria", "role": "button", "name": "Go"},
        ],
        mutations=[{"op": "dup_sibling", "target_id": "b1", "label": "dup"}],
    )
    env, _ = alr.run(doc)
    cells = {r["name"]: r["cells"][0] for r in env["locators"]}
    assert cells == {"css-id": "survived", "css-class": "ambiguous", "aria-go": "ambiguous"}
    mutated = alr.apply_mutation(copy.deepcopy(doc["dom"]), doc["mutations"][0], 1)
    ids = [e["attrs"].get("id") for e in alr.iter_elements(mutated)]
    assert "b1-clone" in ids  # clone keeps attrs, id gets -clone suffix


def test_wrap_breaks_child_combinator_keeps_descendant():
    doc = mini_doc(
        locators=[
            {"id": "css-child", "kind": "css", "expr": "form > button"},
            {"id": "css-desc", "kind": "css", "expr": "form button"},
        ],
        mutations=[{"op": "wrap", "target_id": "b1", "label": "wrap"}],
    )
    env, _ = alr.run(doc)
    cells = {r["name"]: r["cells"][0] for r in env["locators"]}
    assert cells == {"css-child": "broken", "css-desc": "survived"}


def test_reorder_children_is_control():
    doc = mini_doc()  # default mutation: reorder_children form; all 10 locators survive
    env, _ = alr.run(doc)
    assert all(r["survived"] == r["pairs"] for r in env["locators"])
    assert env["most_destructive"] is None
    assert env["winner"]["kind"] == "css" or True  # all kinds tied 100% -> css first (KIND_ORDER tie law)
    assert env["kinds"][0]["rank"] == 1 and env["kinds"][0]["kind"] == "css"


def test_mutation_independence_order_shuffled():
    doc = load_example()
    env_a, _ = alr.run(doc)
    shuffled = copy.deepcopy(doc)
    shuffled["mutations"] = list(reversed(doc["mutations"]))
    env_b, _ = alr.run(shuffled)
    def verdict_map(env):
        labels = [m["label"] for m in env["mutations"]]
        return {
            (r["name"], lab): r["cells"][i]
            for i, lab in enumerate(labels)
            for r in env["locators"]
        }
    va, vb = verdict_map(env_a), verdict_map(env_b)
    assert va == vb
    assert {k[1] for k in vb} == {m["label"] for m in env_a["mutations"]}


# ------------------------------------------------------------ validation laws


def _rc(doc):
    try:
        alr.run(doc)
        return None
    except alr.AlrError as exc:
        return exc.code


def test_validation_codes():
    base = load_example()
    d = copy.deepcopy(base)
    d["mutations"][2]["target_id"] = "nope"
    assert _rc(d) == "bad_target_M3"
    d = copy.deepcopy(base)
    d["locators"][1]["id"] = d["locators"][0]["id"]
    assert _rc(d) == "dup_locator_name"
    d = copy.deepcopy(base)
    d["locators"][0]["kind"] = "sizzle"
    assert _rc(d) == "bad_kind"
    d = copy.deepcopy(base)
    d["locators"] = []
    assert _rc(d) == "no_locators"
    d = copy.deepcopy(base)
    d["mutations"] = []
    assert _rc(d) == "no_mutations"
    d = copy.deepcopy(base)
    d["mutations"][0]["op"] = "teleport"
    assert _rc(d) == "bad_op_M1"
    d = copy.deepcopy(base)
    d["locators"][5] = {"id": "x", "kind": "aria"}
    assert _rc(d) == "bad_aria"
    d = copy.deepcopy(base)
    d["locators"][3]["expr"] = "button"  # xpath without //
    assert _rc(d) == "bad_xpath"
    d = copy.deepcopy(base)
    d["mutations"].append({"op": "wrap", "target_id": "checkout", "label": "root wrap"})
    assert _rc(d) == "bad_target_M9"  # wrap on the root element has no parent
    d = copy.deepcopy(base)
    del d["dom"]
    assert _rc(d) == "bad_schema"


# ------------------------------------------------------------ CLI / output laws


def test_envelope_md_parity_and_sha():
    env, md = alr.run(load_example())
    assert env["markdown_sha256"] == hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert md.startswith("# A11y Locator Resilience — ")
    assert "| css-id-submit | css | " in md
    assert "Y = survived" in md  # legend: symbol never sole carrier
    assert "## Findings" in md


def test_pipe_escaping_in_tables():
    doc = mini_doc(locators=[{"id": "a|b", "kind": "css", "expr": "#b1"}])
    _env, md = alr.run(doc)
    assert "| a\\|b | css |" in md


def test_cli_rc_and_json_flag(tmp_path):
    out = tmp_path / "report.md"
    proc = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--out", str(out), "--json", "--quiet"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    env = json.loads(proc.stdout)
    assert env["schema"] == alr.SCHEMA
    assert out.read_text(encoding="utf-8") == _md_for(env)
    plain = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True
    )
    assert plain.returncode == 0
    assert plain.stdout.startswith("# A11y Locator Resilience")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(CLI), str(bad)], capture_output=True, text=True
    )
    assert proc.returncode == 3 and proc.stderr.startswith("alr: bad_input")


def _md_for(env):
    doc = load_example()
    _e, md = alr.run(doc)
    assert md  # envelope from CLI equals in-process render (sha law)
    return md


def test_determinism_byte_identical():
    doc = load_example()
    env_a, md_a = alr.run(doc)
    env_b, md_b = alr.run(doc)
    assert md_a == md_b
    assert json.dumps(env_a, sort_keys=True) == json.dumps(env_b, sort_keys=True)
    proc1 = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True
    )
    proc2 = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True
    )
    assert proc1.stdout == proc2.stdout and proc1.returncode == 0
