"""W563 mm4 — offline tests for min()/max()/clamp() size detection in
scripts/table_sticky_scroll_axis_cli.py.

Eight tests, stdlib + tmp_path fixtures only: no network, no repo writes.
Before this wave, axis_size_constrained() only recognised a bare length
(`max-height:300px`) and silently dropped every clamp()-style declaration
(`max-width:min(210px,42vw)`, the form site/style.css actually ships at
:424/:467/:857/:1017), so a wrapper whose size came from min()/max()/clamp()
still reported E1 "no height/max-height declared". These tests pin the
positive cases, the still-invisible cases (var()-only args, calc()), and the
keyword-boundary traps (min-content must not be read as the min() function).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "table_sticky_scroll_axis_cli.py"

HDR = "".join(f"<th>h{i}</th>" for i in range(7))
ROW = "".join(f"<td>v{i}</td>" for i in range(7))


def _load():
    spec = importlib.util.spec_from_file_location("w563mod", str(CLI))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def table() -> str:
    return f'<table><tr>{HDR}</tr><tr>{ROW}</tr></table>'


def page(css: str, body: str) -> str:
    return ("<!DOCTYPE html><html lang=en><head><style>" + css
            + "</style></head><body>" + body + "</body></html>")


def run_dir(tmp_path: Path, html: str) -> tuple:
    (tmp_path / "p.html").write_text(html, encoding="utf-8")
    out = tmp_path / "report.json"
    res = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path),
         "--json-out", str(out)],
        capture_output=True, text=True, timeout=120)
    body = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return res, body


def laws(rep: dict, law: str) -> list:
    return [f for f in rep["findings"] if f["law"] == law]


# ------------------------------------------------------- unit level

def test_size_regex_accepts_min_max_clamp_with_lengths():
    m = _load()
    for v in ("min(560px,100%)", "max(0,10px)", "clamp(15.5px,1.65vw,18.5px)",
              "min(210px, 42vw)", "clamp(20rem, 30vw, 40rem)"):
        assert m.SIZE_VALUE_RE.match(v), v
        assert not m.FUNC_VALUE_RE.search(v), v


def test_size_regex_still_invisible_for_custom_prop_and_calc():
    # var()-argument sizes stay unresolvable by a static parser; the FUNC
    # skip keeps them warning instead of guessing.
    # "30vw" leading a multi-token value prefix-matches (pre-existing
    # match() semantics, unchanged by this wave) — excluded here.
    m = _load()
    for v in ("min(var(--a),var(--b))", "calc(100% - 2rem)", "var(--h)",
              "auto", "none"):
        if v in ("auto", "none"):
            assert not m.SIZE_VALUE_RE.match(v), v
            continue
        assert not (m.SIZE_VALUE_RE.match(v)
                    and not m.FUNC_VALUE_RE.search(v)), v


def test_keyword_trap_min_content_is_not_min_function():
    m = _load()
    assert m.SIZE_VALUE_RE.match("min-content")
    assert m.SIZE_VALUE_RE.match("fit-content")
    assert not m.SIZE_VALUE_RE.match("miner")
    assert not m.SIZE_VALUE_RE.match("minimum")
    assert not m.SIZE_VALUE_RE.match("min(560, 100)")   # no units


def test_axis_size_constrained_reads_min_declaration():
    m = _load()
    assert m.axis_size_constrained({"max-height": "min(70vh,520px)"},
                                   ("height", "max-height"))
    assert m.axis_size_constrained({"width": "clamp(320px,90vw,1200px)"},
                                   ("width", "max-width"))
    assert not m.axis_size_constrained({"max-height": "min(var(--a),--b)"},
                                       ("height", "max-height"))


# ------------------------------------------------------- page level

def test_e1_cleared_by_min_max_height(tmp_path):
    css = ".live{overflow-y:auto;max-height:min(70vh,520px)} " \
          ".live th{position:sticky;top:0;background:#fff}"
    res, rep = run_dir(tmp_path, page(css, f'<div class="live">{table()}</div>'))
    assert res.returncode == 0, rep["findings"]
    assert not laws(rep, "E1")
    assert rep["census"]["sticky_cells"] == 7


def test_e1_cleared_by_clamp_width_horizontal_capture(tmp_path):
    css = ".hcap{overflow-x:auto;width:clamp(320px,40vw,900px);} " \
          ".hcap th{position:sticky;left:0;background:#fff}"
    res, rep = run_dir(tmp_path, page(css, f'<div class="hcap">{table()}</div>'))
    assert not laws(rep, "E1"), rep["findings"]


def test_e1_still_fires_when_size_is_var_only(tmp_path):
    # regression guard: the fix must not silence real zero-range captures —
    # a height that only resolves at runtime stays unknown.
    css = ":root{--h:300px} .unk{overflow-y:auto;height:var(--h)} " \
          ".unk th{position:sticky;top:0;background:#fff}"
    res, rep = run_dir(tmp_path, page(css, f'<div class="unk">{table()}</div>'))
    e1 = laws(rep, "E1")
    assert len(e1) == 7
    assert res.returncode == 1

def test_repo_style_css_min_values_parse_as_sizes():
    # site/style.css ships min-width:min(560px,100%) at :424/:467 and
    # max-width:min(210px,42vw) at :857; pin that the VALUE forms parse
    # through axis_size_constrained for the props the law actually reads
    # (width/max-width horizontal, height/max-height vertical).
    m = _load()
    for v in ("min(560px,100%)", "min(480px,100%)", "min(210px,42vw)",
              "min(340px,90vw)", "min(1360px,100%)"):
        assert m.axis_size_constrained({"max-width": v},
                                       ("width", "max-width")), v
        assert m.axis_size_constrained({"height": v},
                                       ("height", "max-height")), v
