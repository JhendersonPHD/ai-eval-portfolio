"""W336 mm2 — offline tests for scripts/font_family_face_join_cli.py.

Nine tests, stdlib + tmp_path fixtures only: no network, no repo writes, no
raw LAN quads in committed fixtures (the boundary test assembles one from
octets), no protected trees touched.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "font_family_face_join_cli.py"
EXAMPLE = ROOT / "scripts" / "font_family_face_join_example.css"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def write(tmp_path: Path, name: str, css: str) -> Path:
    p = tmp_path / name
    p.write_text(css, encoding="utf-8")
    return p


def payload(tmp_path: Path, *args: str) -> tuple:
    out = tmp_path / "report.json"
    res = run_cli(*args, "--json-out", str(out))
    body = json.loads(out.read_text(encoding="utf-8")) \
        if out.exists() else {}
    return res, body


def codes(rep: dict, law: str) -> list:
    return [f for f in rep["findings"] + rep["advisories"]
            if f["law"] == law]


FACE = ('@font-face { font-family: "Real Web"; src: url(real.woff2) '
        'format("woff2"); font-display: swap; }\n')


def test_j1_orphan_primary_fires_and_exemptions_hold(tmp_path):
    css = (FACE +
           '.a { font-family: "Inter", "Real Web"; }\n'          # J1 Inter
           '.b { font-family: Arial, "Real Web"; }\n'            # known-local
           '.c { font-family: "Real Web", sans-serif; }\n'       # declared
           '.d { font-family: monospace; }\n'                    # generic
           '.e { font-family: "sans-serif"; }\n')                # J1 quoted
    f, rep = payload(tmp_path, str(write(tmp_path, "a.css", css)))
    assert f.returncode == 1
    names = {x["family"] for x in codes(rep, "J1")}
    assert names == {"Inter", "sans-serif"}, names
    assert rep["rc"] == 1


def test_j2_dead_face_advisory_only(tmp_path):
    css = (FACE +
           '@font-face { font-family: "Ghost"; src: url(g.woff2); }\n'
           '.x { font-family: "Real Web", sans-serif; }\n')
    f, rep = payload(tmp_path, str(write(tmp_path, "a.css", css)))
    assert f.returncode == 0, rep["findings"]        # advisory: rc stays 0
    dead = codes(rep, "J2")
    assert [d["family"] for d in dead] == ["Ghost"]
    f2, rep2 = payload(tmp_path, str(write(tmp_path, "a.css", css)),
                       "--strict-advisories")
    assert f2.returncode == 1 and rep2["rc"] == 1    # strict flips rc


def test_j3_foit_genericless_pair(tmp_path):
    css = ('@font-face { font-family: "Foit"; src: url(f.woff2); }\n' + FACE +
           '.a { font-family: "Foit"; }\n'                      # J3
           '.b { font-family: "Foit", sans-serif; }\n'          # generic ok
           '.c { font-family: "Real Web"; }\n')                 # swap: adv J3
    f, rep = payload(tmp_path, str(write(tmp_path, "a.css", css)))
    assert f.returncode == 1
    errs = [x["line"] for x in codes(rep, "J3")
            if x["code"] == "foit_genericless"]
    assert errs == [3]
    assert any(x["code"] == "genericless_swap_ua_default"
               and x["line"] == 5 for x in rep["advisories"])


def test_font_shorthand_path_visible(tmp_path):
    """`font:` shorthand stacks are parsed; the incumbent font-family-only
    regex misses them entirely — this pins the divergence."""
    css = ('.a { font: 600 0.78rem/1.2 "Phantom X"; }\n'
           '.b { font: 16px/1.5 "Phantom Y", sans-serif; }\n'
           '.c { font: menu; }\n')
    f, rep = payload(tmp_path, str(write(tmp_path, "a.css", css)))
    assert f.returncode == 1
    orphans = {x["family"] for x in codes(rep, "J1")}
    assert orphans == {"Phantom X", "Phantom Y"}, orphans
    assert rep["census"]["stacks"]["font_shorthand_decls"] == 3
    assert rep["census"]["families"]["system_class_primaries"] == 1
    # incumbent-blindness pin: a font-family-only scan finds zero decls
    assert css.count("font-family:") == 0


def test_rc2_input_laws(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "x.css").write_text("body { color: red; }\n", encoding="utf-8")
    res, _ = payload(tmp_path, str(empty))
    assert res.returncode == 2                       # vacuous refused
    res = run_cli(str(tmp_path / "nope.css"))
    assert res.returncode == 2                       # missing path
    res = run_cli()
    assert res.returncode == 2                       # no paths
    good = write(tmp_path, "g.css", FACE +
                 '.x { font-family: "Real Web", sans-serif; }\n')
    res = run_cli(str(good), "--max-examples", "0")
    assert res.returncode == 2                       # bad knob


def test_rc3_boundary_before_io(tmp_path):
    prot = "/home/jonathon/ZWork/x.css"
    res = run_cli(prot)
    assert res.returncode == 3
    assert "ZWork" not in res.stderr                 # path never echoed
    lan = "192." + "168.1.9/style.css"               # quad assembled
    res = run_cli(lan)
    assert res.returncode == 3
    size = write(tmp_path, "sz.css",
                 '.x { font-family: 10.5pt; }\n')    # must NOT trip
    f, rep = payload(tmp_path, str(size))
    assert f.returncode in (0, 1)                    # parsed as a stack


def test_determinism_bytes(tmp_path):
    src = write(tmp_path, "d.css", EXAMPLE.read_text(encoding="utf-8"))
    _, o1 = payload(tmp_path, str(src))
    _, o2 = payload(tmp_path, str(src))
    assert json.dumps(o1, sort_keys=True) == json.dumps(o2, sort_keys=True)
    assert o1["rc"] == 1


def test_example_fixture_codes(tmp_path):
    _, rep = payload(tmp_path, str(EXAMPLE))
    got = {law: len(v) for law, v in (
        ("J1", codes(rep, "J1")), ("J2", codes(rep, "J2")),
        ("J3", codes(rep, "J3")))}
    assert got == {"J1": 2, "J2": 1, "J3": 4}, got
    assert rep["census"]["stacks"]["font_shorthand_decls"] >= 2


def test_html_style_and_unanalyzable(tmp_path):
    html = ('<html><style>\n' + FACE +
            '.a { font-family: "Phantom Z"; }\n'
            '.b { font-family: var(--x, "Phantom W"); }\n'
            '.c { font-family: inherit; }\n'
            '</style></html>\n')
    f, rep = payload(tmp_path, str(write(tmp_path, "p.html", html)))
    assert f.returncode == 1
    assert {x["family"] for x in codes(rep, "J1")} == {"Phantom Z"}
    assert rep["census"]["stacks"]["unanalyzable"] == 1
    assert rep["census"]["stacks"]["css_wide"] == 1
