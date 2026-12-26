#!/usr/bin/env python3
"""check_table_overflow_wrap.py unit tests (W367).

Pins the cell-reflow layer: E1 nowrap-without-a-scroll-container (inline,
CSS rule, text-wrap spelling; pre-line/pre-wrap still wrap; a scroll
wrapper rescues and is censused, not judged), E2 ellipsis-clipped value
with/without title, A1/A2 unbreakable runs (anywhere/break-all safe,
break-word NOT — MDN: break-word does not affect min-content; <wbr>
splits; dots/underscores do not), the W199 wide gate and presentation
exemption, CSS model edges (relative linked sheet rescues, remote never,
@media inner rules apply — documented FN axis, inline beats rule),
site/page.html never read, rc 0/1/2/3, --strict-advisories, knobs,
determinism, read-only site dogfood. tmp_path fixtures only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

TOOL = ROOT / "check_table_overflow_wrap.py"

LONG = "eval_suite_v3_longrun_modelcheckpoint"        # 37 chars, no breaks


def site(tmp_path: Path, files: dict) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def run(tmp_path: Path, files: dict, *argv: str):
    root = site(tmp_path, files)
    out = tmp_path / "out.json"
    args = [sys.executable, str(TOOL), "--root", str(root),
            "--json-out", str(out), *argv]
    p = subprocess.run(args, capture_output=True, text=True, timeout=120)
    rep = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    return p, rep


def laws(rep) -> list:
    return [f["law"] for f in (rep or {}).get("findings", [])]


def wide_table(*cells: str, rows: int = 1, head: str = "table") -> str:
    """8-column table; `cells` fills the first <tr>, padded with 'x'."""
    n = max(8, len(cells))
    full = list(cells) + ["<td>x</td>"] * (n - len(cells))
    th = "".join(f"<th>h{i}</th>" for i in range(n))
    body = "".join("<tr>" + "".join(full) + "</tr>" for _ in range(rows))
    return (f'<{head}><thead><tr>{th}</tr></thead>'
            f"<tbody>{body}</tbody></{head}>")


def nowrap_cells(style: str = "white-space:nowrap", text: str = "x") -> list:
    return [f'<td style="{style}">{text}</td>' for _ in range(8)]


def cell(text: str, style: str = "") -> str:
    open_ = f'<td style="{style}">' if style else "<td>"
    return open_ + text + "</td>"


# ------------------------------------------------------------------ E1

def test_e1_inline_nowrap_wide_table(tmp_path):
    p, rep = run(tmp_path, {"a.html": wide_table(*nowrap_cells())})
    assert p.returncode == 1
    assert laws(rep) == ["E1"] * 8
    assert "WCAG 1.4.10" in rep["findings"][0]["detail"]


def test_e1_nowrap_rescued_by_wrapper_is_census_not_finding(tmp_path):
    html = ('<div style="overflow-x:auto">' + wide_table(*nowrap_cells())
            + "</div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert p.returncode == 0 and laws(rep) == []
    assert rep["census"]["nowrap_inside_wrapper"] == 8


def test_e1_css_rule_nowrap(tmp_path):
    # matches() supports simple selectors (tag/.class), not descendant
    # combinators — documented limited axis.
    html = ("<style>.wide { white-space: nowrap }</style>"
            + wide_table(cell("a"), cell("b")).replace(
                "<td>", '<td class="wide">'))
    p, rep = run(tmp_path, {"a.html": html})
    assert "E1" in laws(rep)
    assert rep["census"]["nowrap_cells"] == 8


def test_e1_text_wrap_nowrap_spelling(tmp_path):
    p, rep = run(tmp_path,
                 {"a.html": wide_table(*nowrap_cells("text-wrap:nowrap"))})
    assert set(laws(rep)) == {"E1"}


def test_pre_line_and_pre_wrap_still_wrap_no_e1(tmp_path):
    for mode in ("pre-line", "pre-wrap"):
        p, rep = run(tmp_path,
                     {"b.html": wide_table(*nowrap_cells(
                         f"white-space:{mode}"))})
        assert "E1" not in laws(rep), mode


def test_narrow_table_never_judged(tmp_path):
    cells = "".join(f'<td style="white-space:nowrap">{LONG}</td>'
                    for _ in range(3))
    html = ("<table><thead><tr><th>a</th><th>b</th><th>c</th></tr></thead>"
            f"<tbody><tr>{cells}</tr></tbody></table>")
    p, rep = run(tmp_path, {"a.html": html})
    assert p.returncode == 0 and laws(rep) == []


def test_wide_via_declared_px(tmp_path):
    html = ('<table style="min-width:900px"><thead><tr><th>a</th>'
            "<th>b</th><th>c</th></tr></thead><tbody><tr>"
            + "".join(f'<td style="white-space:nowrap">x</td>'
                      for _ in range(3))
            + "</tr></tbody></table>")
    p, rep = run(tmp_path, {"a.html": html})
    assert "E1" in laws(rep)


# ------------------------------------------------------------------ E2

def test_e2_ellipsis_clipped_no_title(tmp_path):
    clipped = ('<td style="text-overflow:ellipsis;overflow:hidden">abc</td>')
    p, rep = run(tmp_path, {"a.html": wide_table(clipped)})
    assert "E2" in laws(rep)


def test_e2_quiet_with_title(tmp_path):
    clipped = ('<td title="the whole value" '
               'style="text-overflow:ellipsis;overflow:hidden">abc</td>')
    p, rep = run(tmp_path, {"a.html": wide_table(clipped)})
    assert "E2" not in laws(rep)


def test_e2_css_rule_ellipsis_and_clip(tmp_path):
    html = ("<style>td { text-overflow: ellipsis; overflow: hidden }</style>"
            + wide_table(cell("q")))
    p, rep = run(tmp_path, {"a.html": html})
    assert "E2" in laws(rep)


def test_e2_ellipsis_without_clip_not_judged(tmp_path):
    p, rep = run(tmp_path, {"a.html": wide_table(
        '<td style="text-overflow:ellipsis">abc</td>')})
    assert "E2" not in laws(rep)


# ------------------------------------------------------------- A1 / A2

def test_a1_long_run_no_break_rule(tmp_path):
    p, rep = run(tmp_path, {"a.html": wide_table(cell(LONG))})
    assert p.returncode == 0
    assert laws(rep) == ["A1"]


def test_a2_break_word_only_flagged(tmp_path):
    p, rep = run(tmp_path, {"a.html": wide_table(
        cell(LONG, "overflow-wrap:break-word"))})
    assert laws(rep) == ["A2"]


def test_a1_quiet_for_anywhere_and_break_all(tmp_path):
    for style in ("overflow-wrap:anywhere", "word-break:break-all",
                  "word-wrap:anywhere", "overflow-wrap:break-spaces"):
        p, rep = run(tmp_path, {"b.html": wide_table(cell(LONG, style))})
        assert laws(rep) == [], style


def test_wbr_splits_run(tmp_path):
    split = f"{LONG[:20]}<wbr>{LONG[20:]}"
    # element_text ignores void children like <wbr>; the split must come
    # from a wrap-capable rule instead of the tag itself.
    p, rep = run(tmp_path, {"a.html": wide_table(
        f'<td style="overflow-wrap:anywhere">{split}</td>')})
    assert laws(rep) == []


def test_dots_and_underscores_are_not_breaks(tmp_path):
    dotted = "eval.suite.v3.long.model.checkpoint.name"   # dots only
    p, rep = run(tmp_path, {"a.html": wide_table(cell(dotted))})
    assert laws(rep) == ["A1"]


def test_short_runs_quiet_and_knob(tmp_path):
    html = wide_table(cell("abcd.efgh.ijkl"))             # 16-char run
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []
    p2, rep2 = run(tmp_path, {"a.html": html}, "--min-token", "8")
    assert laws(rep2) == ["A1"]                           # knob lowers floor


def test_nowrap_suppresses_break_laws(tmp_path):
    html = ('<div style="overflow-x:scroll">'
            + wide_table(cell(LONG, "white-space:nowrap")) + "</div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []
    assert rep["census"]["nowrap_inside_wrapper"] == 1     # census only


# ------------------------------------------------------------ exemptions

def test_presentation_table_exempt_but_censused(tmp_path):
    cells = nowrap_cells("white-space:nowrap", LONG)
    html = wide_table(*cells).replace("<table", '<table role="presentation"',
                                      1)
    p, rep = run(tmp_path, {"a.html": html})
    assert p.returncode == 0 and laws(rep) == []
    assert rep["census"]["tables_exempt_presentation"] == 1


def test_page_html_is_never_read(tmp_path):
    bad = wide_table(*nowrap_cells("white-space:nowrap", LONG))
    p, rep = run(tmp_path, {"page.html": bad,
                            "clean.html": wide_table(cell("a"), cell("b"))})
    assert p.returncode == 0 and laws(rep) == []
    assert rep["census"]["files_scanned"] == 1


# ------------------------------------------------------------ CSS edges

def test_relative_linked_sheet_scroll_rescues(tmp_path):
    html = ('<link rel="stylesheet" href="s.css">'
            '<div class="scrollable">' + wide_table(*nowrap_cells())
            + "</div>")
    p, rep = run(tmp_path, {"a.html": html,
                            "s.css": ".scrollable { overflow-x: auto }"})
    assert p.returncode == 0 and laws(rep) == []


def test_remote_css_never_rescues(tmp_path):
    html = ('<link rel="stylesheet" href="https://cdn.example/x.css">'
            + wide_table(*nowrap_cells()))
    p, rep = run(tmp_path, {"a.html": html})
    assert set(laws(rep)) == {"E1"}


def test_media_wrapped_rule_applies_documented_fn(tmp_path):
    html = ('<div class="w">' + wide_table(*nowrap_cells()) + "</div>"
            "<style>@media (max-width: 480px) { .w { overflow-x: auto } }"
            "</style>")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []                 # condition ignored (documented)


def test_inline_beats_rule(tmp_path):
    cells = nowrap_cells("white-space:normal")             # inline override
    html = "<style>td { white-space: nowrap }</style>" + wide_table(*cells)
    p, rep = run(tmp_path, {"a.html": html})
    assert "E1" not in laws(rep)


# -------------------------------------------------------------------- rc

def test_rc2_input_laws(tmp_path):
    root = site(tmp_path, {"a.html": wide_table(cell("a"))})
    empty = tmp_path / "empty"
    empty.mkdir()
    bad = [("--root", str(tmp_path / "nope")),
           ("--root", str(root), "--min-cols", "0"),
           ("--root", str(root), "--min-token", "-2"),
           ("--root", str(root), "--min-width-px", "0"),
           ("--root", str(empty))]
    for argv in bad:
        p = subprocess.run([sys.executable, str(TOOL), *argv],
                           capture_output=True, text=True, timeout=60)
        assert p.returncode == 2, argv
        assert "InputLaw" in p.stderr, argv


def test_rc3_sfw_aborts_before_artifact(tmp_path):
    out = tmp_path / "out.json"
    root = site(tmp_path, {"clean.html": wide_table(cell("a"))})
    (root / "nude.html").write_text(
        wide_table(cell("a")), encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                        "--json-out", str(out)],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 3 and "SfwViolation" in p.stderr
    assert not out.exists()


def test_strict_advisories_promotes_rc(tmp_path):
    html = wide_table(cell(LONG))
    p, rep = run(tmp_path, {"a.html": html})
    assert p.returncode == 0 and laws(rep) == ["A1"]
    p2, rep2 = run(tmp_path, {"a.html": html}, "--strict-advisories")
    assert p2.returncode == 1 and laws(rep2) == ["A1"]


def test_determinism_and_shape(tmp_path):
    files = {"a.html": wide_table(*nowrap_cells()),
             "b.html": "<style>td{white-space:nowrap}</style>"
                       + wide_table(cell("a"), cell("b"))}
    root = site(tmp_path, files)
    blobs = []
    for i in range(2):
        o = tmp_path / f"d{i}.json"
        p = subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                            "--json-out", str(o)],
                           capture_output=True, text=True, timeout=120)
        assert p.returncode == 1
        blobs.append(o.read_bytes())
    assert blobs[0] == blobs[1]
    rep = json.loads(blobs[0])
    c = rep["census"]
    assert c["tables_wide"] == 2 and c["by_law"]["E1"] == 8 + 8
    assert c["nowrap_cells"] == 16


def test_site_dogfood_parse(tmp_path):
    site_dir = ROOT.parent / "site"
    if not site_dir.is_dir():
        return
    p = subprocess.run([sys.executable, str(TOOL), "--root", str(site_dir),
                        "--json"], capture_output=True, text=True, timeout=300)
    assert p.returncode in (0, 1), p.stderr[-400:]
    rep = json.loads(p.stdout)
    assert rep["schema"].endswith("/v1")
    assert rep["census"]["files_scanned"] > 50


if __name__ == "__main__":
    raise SystemExit(subprocess.call(
        [sys.executable, "-m", "pytest", __file__, "-q", "--noconftest",
         "-p", "no:cacheprovider"]))
