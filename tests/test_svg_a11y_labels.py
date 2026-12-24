"""tests for scripts/check_svg_a11y_labels.py (mm2 wave 114) — 6 pins.

In-process importlib load (W112/W113 idiom): fixtures under tmp_path only, no
repo copy, no network, no browser, no writes outside tmp_path.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import sys
from contextlib import redirect_stderr
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_svg_a11y_labels.py"


def _load():
    spec = _ilu.spec_from_file_location("w114_sval", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    mod.__name__ = "w114_sval"
    sys.modules.setdefault("w114_sval", mod)
    spec.loader.exec_module(mod)
    return mod


sval = _load()

PAGE = "<!doctype html><html><head><title>t</title></head><body>{}</body></html>"


def run_cli(args: List[str]) -> Tuple[int, str, str]:
    buf, err = io.StringIO(), io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        with redirect_stderr(err):
            rc = sval.main(args)
    finally:
        sys.stdout = old
    return rc, buf.getvalue(), err.getvalue()


def by_law(rep: dict):
    out: dict = {}
    for f in rep["findings"]:
        out.setdefault(f["law"], []).append(f)
    return out


def site(root: Path, files: dict, pages: dict) -> Path:
    for name, body in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    for name, body in pages.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(PAGE.format(body), encoding="utf-8")
    (root / "keep.txt").write_text("x", encoding="utf-8")
    return root


def test_file_root_matrix(tmp_path):
    # informative+title+desc -> clean; no role/title -> E1; role=img empty title -> E2;
    # presentation -> exempt.  All referenced so no A4 noise.
    root = site(tmp_path / "m", {
        "a.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img"><title>Alpha '
                 'chart</title><desc>about alpha</desc><rect/></svg>',
        "b.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><rect/></svg>',
        "c.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img">'
                 '<title>   </title><rect/></svg>',
        "d.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="presentation">'
                 '<rect/></svg>',
    }, {"i.html": '<img src="a.svg" alt="Alpha chart"><img src="b.svg" alt="b">'
                  '<img src="c.svg" alt="c"><img src="d.svg" alt="deco">'})
    rep = sval.check(root)
    L = by_law(rep)
    assert [f["file"] for f in L["E1"]] == ["b.svg"] and L["E1"][0]["line"] == 1
    assert L["E2"][0]["file"] == "c.svg" and L["E2"][0]["kind"] == "svg_root_unnamed"
    named = {f["file"] for f in rep["findings"]}
    assert "a.svg" not in named and "d.svg" not in named   # clean / exempt
    assert rep["totals"]["decorative"] == 1
    assert rep["totals"]["named_informative"] == 1
    assert rep["exit_code"] == 2


def test_labelledby_resolution_and_dangling(tmp_path):
    # in-file resolvable label names the root (no E2); dangling ids do NOT name it.
    root = site(tmp_path / "lb", {
        "ok.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
                  'aria-labelledby="t1"><title id="t1">Latency by tier</title>'
                  "<desc>d</desc><rect/></svg>",
        "bad.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
                   'aria-labelledby="ghost"><rect/></svg>',
    }, {"i.html": '<img src="ok.svg" alt="Latency by tier">'
                  '<img src="bad.svg" alt="bad chart">'})
    rep = sval.check(root)
    L = by_law(rep)
    assert all(f["file"] == "bad.svg" for f in L["E2"])
    assert any("ghost" in f["detail"] for f in L["E2"])   # dangling id reported
    ok = next(f for f in rep["files"] if f["file"] == "ok.svg")
    assert ok["named_by"] == "aria-labelledby"
    dbl = L["A2"]
    assert all(f["file"] == "i.html" for f in dbl)
    assert any("identical text" in f["detail"] for f in dbl)


def test_img_side_laws(tmp_path):
    # no alt -> E3 (in-file name is dead through <img>);
    # alt="" + named file -> A6; unnamed file + alt host is fine (no E2).
    root = site(tmp_path / "im", {
        "n.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img">'
                 "<title>Internal name</title><desc>d</desc></svg>",
        "u.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4"><rect/></svg>',
    }, {"i.html": '<img src="n.svg">'                    # E3
                  '<img src="n.svg" alt="">'             # A6
                  '<img src="u.svg" alt="Host only">'})  # host-named, file ambiguous
    rep = sval.check(root)
    L = by_law(rep)
    assert len(L["E3"]) == 1 and "DEAD" in L["E3"][0]["detail"]
    assert len(L["A6"]) == 1 and 'alt=""' in L["A6"][0]["detail"]
    assert "E2" not in L                                 # u.svg has no informative role
    assert [f["file"] for f in L["E1"]] == ["u.svg"]      # ambiguous root
    assert rep["totals"]["errors"] == 2                  # E3 + E1


def test_title_order_desc_and_unreferenced(tmp_path):
    # title not first child -> A1; named-without-desc -> A3; orphan -> A4.
    root = site(tmp_path / "td", {
        "late.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img"><rect/>'
                    "<title>Late title</title></svg>",
        "orphan.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img">'
                      "<title>Orphan</title></svg>",
    }, {"i.html": '<img src="late.svg" alt="Late title">'})
    rep = sval.check(root)
    L = by_law(rep)
    assert [f["file"] for f in L["A1"]] == ["late.svg"]
    assert "child #2" in L["A1"][0]["detail"]
    assert {f["file"] for f in L["A3"]} == {"late.svg", "orphan.svg"}
    assert [f["file"] for f in L["A4"]] == ["orphan.svg"]
    assert rep["totals"]["errors"] == 0 and rep["exit_code"] == 1


def test_determinism_and_sfw_fail_closed(tmp_path):
    root = site(tmp_path / "dt", {
        "a.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img"><title>X</title>'
                 "<desc>d</desc></svg>",
    }, {"i.html": '<img src="a.svg" alt="X"><img src="gone.svg" alt="y">'})
    j1, m1 = tmp_path / "a.json", tmp_path / "a.md"
    rc1, _o, _e = run_cli(["--root", str(root), "--json", str(j1),
                           "--md-out", str(m1), "--quiet"])
    assert rc1 == 2 and "gone.svg" in m1.read_text()      # E4 target missing
    j2, m2 = tmp_path / "b.json", tmp_path / "b.md"
    rc2, _o, _e = run_cli(["--root", str(root), "--json", str(j2),
                           "--md-out", str(m2), "--quiet"])
    assert (j1.read_bytes() == j2.read_bytes()) and (m1.read_bytes() == m2.read_bytes())
    # SFW fail-closed: banned word inside a host alt -> rc 3, ZERO writes
    (root / "i.html").write_text(
        PAGE.format('<img src="a.svg" alt="see porn chart">'), encoding="utf-8")
    j3, m3 = tmp_path / "c.json", tmp_path / "c.md"
    rc3, _o, err = run_cli(["--root", str(root), "--json", str(j3),
                            "--md-out", str(m3), "--quiet"])
    assert rc3 == 3 and "porn" in err
    assert not j3.exists() and not m3.exists()


def test_exit_codes_and_flags(tmp_path):
    clean = site(tmp_path / "cx", {
        "a.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img">'
                 "<title>A</title><desc>about A</desc></svg>",
    }, {"i.html": '<img src="a.svg" alt="A">'})
    # only an A2 advisory => rc 1; strict promotes it => rc 2
    rc, out, _e = run_cli(["--root", str(clean)])
    assert rc == 1 and "errors=0" in out and "advisories=1" in out
    rc, _o, _e = run_cli(["--root", str(clean), "--strict-advisories", "--quiet"])
    assert rc == 2
    # icon-only file: A5 only, exempt from E1 => advisory-only
    icons = site(tmp_path / "ic", {
        "fav.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">'
                   "<rect/></svg>",
    }, {"i.html": '<link rel="icon" href="fav.svg">'})
    rep = sval.check(icons)
    assert set(by_law(rep)) == {"A5"} and rep["totals"]["errors"] == 0
    # page filter narrows the scanned page set
    two = site(tmp_path / "pf", {
        "u.svg": '<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>',
    }, {"a.html": '<img src="u.svg" alt="a">', "b.html": '<img src="u.svg" alt="b">'})
    assert sval.check(two, page_filter="a.html")["counts"]["pages_total"] == 1
    assert sval.check(two)["counts"]["pages_total"] == 2
    rc, _o, _e = run_cli(["--root", str(tmp_path / "nope"), "--quiet"])
    assert rc == 4
