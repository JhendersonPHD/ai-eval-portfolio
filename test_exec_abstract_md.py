#!/usr/bin/env python3
"""test_exec_abstract_md.py — pins for the executive-abstract Markdown CLI.

16 pin functions (L1-L16); the L2 fail-closed pin is parametrized over 5
violation kinds, so the suite collects 20 pytest items. Mirrors the
w277 benchmark_bars_svg pin structure (L1 schema .. L16 dogfood drift).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "exec_abstract_md.py"
EXAMPLE = REPO / "tools" / "exec-abstract-example.json"
DOGFOOD = REPO / "runs" / "exec-abstract" / "exec_abstract.md"

SCHEMA = "l3-portfolio/exec-abstract/v1"


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import exec_abstract_md
    return exec_abstract_md


def _proj(pid="p1", title="Project One", problem="The problem.",
          approach="The approach.", risk="The risk.", **kw):
    p = {"id": pid, "title": title, "problem": problem, "approach": approach,
         "delta": {"metric": "hit rate", "baseline": 44.2, "value": 98.3,
                   "unit": "%", "direction": "higher"},
         "risk_mitigated": risk}
    p.update(kw)
    return p


def _doc(projects=None, **kw):
    doc = {"schema": SCHEMA, "projects": projects or [_proj()]}
    doc.update(kw)
    return doc


def _example():
    return json.loads(EXAMPLE.read_text())


# L1 — schema contract: a clean doc renders with zero violations and an H1.
def test_schema_contract():
    mod = _mod()
    assert mod.SCHEMA == "l3-portfolio/exec-abstract/v1"
    md, viol = mod.build_md(_example())
    assert viol == []
    assert md.startswith("# ")
    assert md.count("\n## ") == 3  # every card heading is preceded by a newline


# L2 — fail-closed violations (rc 2, kinds on stderr, nothing on stdout).
@pytest.mark.parametrize("doc,kind", [
    ({"schema": SCHEMA, "projects": []}, "empty_projects"),
    (_doc([_proj(problem="")]), "missing:problem"),
    (_doc([_proj(delta=None)]), "bad-delta"),
    (_doc([_proj(delta={"metric": "m", "value": 1, "direction": "up"})]),
     "bad-direction"),
    (_doc([_proj(pid="same"), _proj(pid="same", title="Two")]), "dup-id"),
])
def test_fail_closed(doc, kind, tmp_path):
    mod = _mod()
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc))
    p = _run(["--input", str(src)])
    assert p.returncode == 2
    assert kind in p.stderr
    assert p.stdout == ""


# L3 — rc laws: 0 render, 2 violations, 1 usage/IO.
def test_rc_laws(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_example()))
    assert _run(["--input", str(src)]).returncode == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": SCHEMA, "projects": []}))
    assert _run(["--input", str(bad)]).returncode == 2
    assert _run(["--input", str(tmp_path / "missing.json")]).returncode == 1
    junk = tmp_path / "junk.json"
    junk.write_text("{not json")
    assert _run(["--input", str(junk)]).returncode == 1


# L4 — delta law: signed pct vs baseline, absolute when baseline==0, bare when absent.
def test_delta_laws():
    mod = _mod()
    line = mod.delta_line({"metric": "click hit rate", "baseline": 44.2,
                           "value": 98.3, "unit": "%", "direction": "higher"})
    assert "click hit rate 44.2% -> 98.3% (+122.4%, rose, improved)" in line
    lower = mod.delta_line({"metric": "failures", "baseline": 9, "value": 0,
                            "direction": "lower"})
    assert "(-100.0%, fell, improved)" in lower
    zero = mod.delta_line({"metric": "new", "baseline": 0, "value": 5})
    assert zero == "new: +5 (from 0)"
    bare = mod.delta_line({"metric": "rows", "value": 9, "unit": " rows"})
    assert bare == "rows: 9 rows"


# L5 — input-order law: projects render in input order, never re-sorted.
def test_input_order_law():
    mod = _mod()
    md, viol = mod.build_md(_doc([_proj(pid="z", title="Zeta card"),
                                  _proj(pid="a", title="Alpha card")]))
    assert viol == []
    assert md.index("Zeta card") < md.index("Alpha card")


# L6 — lead-word + card-order law: bold leads in fixed order per card.
def test_lead_word_and_order_laws():
    mod = _mod()
    md, _ = mod.build_md(_example())
    card = md.split("## VLM grounding spatial snap")[1].split("## ")[0]
    i_prob = card.index("**Problem.**")
    i_appr = card.index("**Approach.**")
    i_delta = card.index("**Measured delta.**")
    i_risk = card.index("**Risk mitigated.**")
    assert i_prob < i_appr < i_delta < i_risk


# L7 — escape/normalization law: whitespace collapses; no embedded newlines.
def test_normalization_laws():
    mod = _mod()
    md, viol = mod.build_md(_doc([_proj(problem="a  b\n\tc   d",
                                        approach="x\ny")]))
    assert viol == []
    assert "**Problem.** a b c d" in md
    assert "**Approach.** x y" in md


# L8 — tag law: backtick-wrapped, input order, deduped first-wins, inner backticks stripped.
def test_tag_laws():
    mod = _mod()
    md, _ = mod.build_md(_doc([_proj(tags=["zeta", "alpha", "zeta", "a`b"])]))
    assert "`zeta` · `alpha` · `ab`" in md
    line = [l for l in md.splitlines() if "`zeta`" in l][0]
    assert line.index("`zeta`") < line.index("`alpha`")


# L9 — href law: [evidence](href) after tags; ")" escaped; absent when empty.
def test_href_laws():
    mod = _mod()
    md, _ = mod.build_md(_doc([_proj(tags=["t"], href="runs/x)y/"),
                               _proj(pid="p2", title="Two", tags=[], href="")]))
    assert "[evidence](runs/x\\)y/)" in md
    assert md.count("[evidence](") == 1


# L10 — title override law: --title wins over the document title.
def test_title_override_law(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_example()))
    p = _run(["--input", str(src), "--title", "Custom Doc H1"])
    assert p.returncode == 0
    assert p.stdout.startswith("# Custom Doc H1\n")
    assert "Executive abstract — AI eval portfolio (synthetic)" not in p.stdout


# L11 — markdown-only law: no script, no style block, no raster images.
def test_markdown_only_laws():
    mod = _mod()
    md, _ = mod.build_md(_example())
    assert "<script" not in md
    assert "<style" not in md
    assert "![" not in md


# L12 — determinism: same input -> byte-identical Markdown.
def test_determinism_law(tmp_path):
    mod = _mod()
    a, _ = mod.build_md(_example())
    b, _ = mod.build_md(_example())
    assert a == b
    p1 = _run(["--input", str(EXAMPLE)])
    p2 = _run(["--input", str(EXAMPLE)])
    assert p1.stdout == p2.stdout


# L13 — --out writes the render; --json payload is sha256/bytes/cards only.
def test_out_and_json_laws(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(EXAMPLE.read_text())
    plain = _run(["--input", str(src)])
    out = tmp_path / "sub" / "card.md"
    p = _run(["--input", str(src), "--out", str(out), "--json"])
    assert p.returncode == 0
    assert out.read_text() == plain.stdout
    payload = json.loads(p.stdout)
    assert set(payload) == {"schema", "sha256", "bytes", "cards"}
    assert payload["cards"] == 3
    assert payload["bytes"] == len(plain.stdout.encode("utf-8"))
    assert "## " not in p.stdout


# L14 — heading law: exactly one "# " doc title; one "## " per project card.
def test_heading_laws():
    mod = _mod()
    md, _ = mod.build_md(_example())
    lines = md.splitlines()
    h1 = [l for l in lines if l.startswith("# ")]
    h2 = [l for l in lines if l.startswith("## ")]
    assert len(h1) == 1
    assert len(h2) == 3


# L15 — verdict law: regressed and held render the plain-English verdicts.
def test_verdict_laws():
    mod = _mod()
    reg = mod.delta_line({"metric": "latency", "baseline": 10, "value": 20,
                          "direction": "lower"})
    assert "(+100.0%, rose, regressed)" in reg
    held = mod.delta_line({"metric": "score", "baseline": 5, "value": 5})
    assert "(+0.0%, held, no change)" in held
    lower_regressed = mod.delta_line({"metric": "errors", "baseline": 3,
                                      "value": 6, "direction": "lower"})
    assert "(+100.0%, rose, regressed)" in lower_regressed


# L16 — dogfood drift: committed render == fresh render of the example.
def test_dogfood_drift(tmp_path):
    assert DOGFOOD.exists(), f"missing {DOGFOOD}"
    mod = _mod()
    md, viol = mod.build_md(_example())
    assert viol == []
    assert md == DOGFOOD.read_text()
    out = tmp_path / "fresh.md"
    p = _run(["--input", str(EXAMPLE), "--out", str(out)])
    assert p.returncode == 0
    assert out.read_text() == DOGFOOD.read_text()