"""Wave 62 — skip-nav focus-outline verifier pins (CSS -> Markdown).

The CLI flags outline-removing declarations whose selector family has no
focus-visible replacement in the same scope and renders a Markdown audit
table. These pins fence the outline-none kind law, the :focus /
:focus-visible replacement law, the base-match law, the box-shadow
replacement law, the comment law, the multi-selector per-part law, the
line law, the MD law, the same-scope law, the string-brace law, rc law,
determinism, the example census and the md-verbatim law.

Offline and deterministic: stdlib only, no network, no browser.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "focus_outline_verifier_pins_mod",
    _REPO / "tools" / "focus_outline_verifier.py")
assert _SPEC is not None and _SPEC.loader is not None
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)

EXAMPLE = _REPO / "tools" / "focus_outline_example.css"

# (line, selector, kind, verdict) the committed example must produce.
CENSUS = [
    (4, ".skip-link", "outline:none", "ok"),
    (8, "a", "outline:none", "flagged"),
    (11, ".tab:focus-visible", "outline:none", "ok"),
    (14, ".card:hover", "outline:none", "flagged"),
    (22, ".mark", "outline:none", "flagged"),
    (22, ".skip-link", "outline:none", "ok"),
    (26, ".mob", "outline:none", "ok"),
    (32, ".mob2", "outline-style:none", "flagged"),
    (37, ".q", "outline:none", "ok"),
    (41, ".w0", "outline-width:0", "flagged"),
]


def _rows(css: str, name: str = "x.css") -> list[dict]:
    return MOD.audit_file(name, css)


def _verdicts(rows: list[dict]) -> dict[str, str]:
    return {r["selector"]: r["verdict"] for r in rows}


# ---------------------------------------------------------------- P1 kinds

def test_p1_outline_none_kind_law():
    rows = _rows("""
a { outline: none; }
b { outline: 0; }
c { outline: 0px; }
d { outline-style: none; }
e { outline-width: 0; }
f { outline: 2px solid red; }
g { outline-width: 2px; }
""")
    assert sorted({(r["selector"], r["kind"]) for r in rows}) == [
        ("a", "outline:none"), ("b", "outline:none"), ("c", "outline:none"),
        ("d", "outline-style:none"), ("e", "outline-width:0")]


# ---------------------------------------------------------------- P2 :focus

def test_p2_focus_replacement_law():
    rows = _rows("a { outline: none; }\na:focus { outline: 3px solid blue; }")
    assert _verdicts(rows) == {"a": "ok"}
    assert rows[0]["replacement"] == "a:focus"


# ---------------------------------------------------------------- P3 :fv

def test_p3_focus_visible_replacement_law():
    rows = _rows("a { outline: none; }\na:focus-visible { outline: 2px solid; }")
    assert _verdicts(rows) == {"a": "ok"}
    # a flagged selector that ALREADY carries :focus is rescued by :focus-visible
    rows = _rows("a:focus { outline: none; }"
                 "a:focus-visible { outline: 2px solid; }")
    assert _verdicts(rows) == {"a:focus": "ok"}


# ---------------------------------------------------------------- P4 base

def test_p4_base_match_law():
    rows = _rows("a:hover { outline: none; }\nb:focus-visible { outline: 2px; }")
    assert _verdicts(rows) == {"a:hover": "flagged"}


# ---------------------------------------------------------------- P5 shadow

def test_p5_box_shadow_replacement_law():
    rows = _rows("a { outline: none; box-shadow: 0 0 0 2px blue; }")
    assert _verdicts(rows) == {"a": "ok"}          # self replacement counts
    rows = _rows("a { outline: none; }\na:focus { box-shadow: 0 0 0 2px blue; }")
    assert _verdicts(rows) == {"a": "ok"}
    rows = _rows("a { outline: none; }\na:focus { box-shadow: none; }")
    assert _verdicts(rows) == {"a": "flagged"}


# ---------------------------------------------------------------- P6 comment

def test_p6_comment_law():
    rows = _rows("/* .foot { outline: none; } */\n.foot { color: red; }")
    assert rows == []


# ---------------------------------------------------------------- P7 multi

def test_p7_multi_selector_law():
    rows = _rows("a { outline: none; }\n.mark, .skip-link { outline: none; }"
                 "\n.skip-link:focus { outline: 2px solid; }")
    v = _verdicts(rows)
    assert v == {"a": "flagged", ".mark": "flagged", ".skip-link": "ok"}


# ---------------------------------------------------------------- P8 line

def test_p8_line_law():
    rows = _rows(EXAMPLE.read_text(), "example.css")
    assert [(r["line"], r["selector"], r["kind"], r["verdict"])
            for r in rows] == CENSUS

# ---------------------------------------------------------------- P9 md

def test_p9_md_law():
    md = MOD.render_md(_rows(EXAMPLE.read_text()))
    assert md.startswith("# Focus-outline verifier - skip-nav audit\n")
    assert "| file | line | selector | kind | verdict | replacement |" in md
    assert md.count("\n| ") == len(CENSUS) + 1      # header row + 10 data rows
    assert "|---|---|---|---|---|---|" in md


# ---------------------------------------------------------------- P10 rc

def test_p10_rc_law(tmp_path):
    ex = tmp_path / "ex.css"
    ex.write_text(EXAMPLE.read_text())
    out = tmp_path / "a.md"
    assert MOD.main(["--css", str(ex), "--out", str(out)]) == 2
    clean = tmp_path / "clean.css"
    clean.write_text("a { outline: none; }\na:focus { outline: 2px solid; }")
    assert MOD.main(["--css", str(clean)]) == 0
    assert MOD.main(["--css", str(tmp_path / "missing.css")]) == 1


# ---------------------------------------------------------------- P11 scope

def test_p11_same_scope_law():
    rows = _rows("""
@media (max-width: 600px) {
  .mob { outline: none; }
  .mob:focus { outline: 2px dotted; }
}
@media (max-width: 600px) {
  .mob2 { outline-style: none; }
}
.tab2:focus-visible { outline: 2px solid; }
""")
    v = _verdicts(rows)
    assert v == {".mob": "ok", ".mob2": "flagged"}


# ---------------------------------------------------------------- P12 string

def test_p12_string_brace_law():
    rows = _rows('.q { content: "}"; outline: none; }\n'
                 '.q:focus { outline: 2px solid; }\n'
                 '.after { outline: none; }')
    assert _verdicts(rows) == {".q": "ok", ".after": "flagged"}


# ---------------------------------------------------------------- P13 determ

def test_p13_determinism_law(tmp_path):
    ex = tmp_path / "ex.css"
    ex.write_text(EXAMPLE.read_text())
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    MOD.main(["--css", str(ex), "--out", str(a)])
    MOD.main(["--css", str(ex), "--out", str(b)])
    assert a.read_bytes() == b.read_bytes()


# ---------------------------------------------------------------- P14 census

def test_p14_example_census_law():
    rows = _rows(EXAMPLE.read_text())
    flagged = sorted(r["selector"] for r in rows if r["verdict"] == "flagged")
    ok = sorted(r["selector"] for r in rows if r["verdict"] == "ok")
    assert flagged == [".card:hover", ".mark", ".mob2", ".w0", "a"]
    assert set(ok) == {".skip-link", ".tab:focus-visible", ".mob", ".q"}
    assert len(rows) == 10


# ---------------------------------------------------------------- P15 verbatim

def test_p15_md_verbatim_law():
    rows = _rows(EXAMPLE.read_text())
    md = MOD.render_md(rows)
    for r in rows:
        assert f"| {r['line']} | {r['selector']} |" in md
        cell = r["replacement"] or "-"
        assert f"| {r['verdict']} | {cell} |" in md