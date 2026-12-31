"""W340 mm2 — offline tests for css_theme_fallback_parity_cli.py.

Stdlib + tmp_path fixtures only: no network, no repo writes, no clock, no
pixels. Pure helpers (norm_color, peel_var) are imported directly; the CLI
is driven as a subprocess so the rc mapping ships-tested. Every fixture CSS
lives in a ``site/`` subdir so the report path is never inside a scanned
root (the tool rejects that with rc 2).

Semantics grounding (retrieved 2026-12-28): MDN var() — the fallback is used
only when the referenced custom property has no usable value (never declared,
set to initial, or guaranteed-invalid); css-variables-1 invalid-at-computed-
value-time. A literal fallback therefore PINS whichever theme its color
belongs to — the axis this CLI grades.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "css_theme_fallback_parity_cli.py"

_spec = importlib.util.spec_from_file_location("tfp", CLI)
assert _spec and _spec.loader
tfp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tfp)


def site(tmp_path: Path) -> Path:
    d = tmp_path / "site"
    d.mkdir(exist_ok=True)
    return d


def run_cli(out_dir: Path, *args: str) -> tuple:
    out = out_dir / "report.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--json-out", str(out), *args],
        capture_output=True, text=True, timeout=60)
    rep = None
    if out.exists():
        rep = json.loads(out.read_text(encoding="utf-8"))
    return proc, rep


# ------------------------------------------------------------- pure helpers

def test_norm_color_equivalences():
    nc = tfp.norm_color
    assert nc("#FFF") == "#ffffff"
    assert nc("#fff ") == "#ffffff"
    assert nc("#FF0000FF") == "#ff0000"          # opaque alpha dropped
    assert nc("#ff000080") == "#ff000080"        # translucent kept as #rrggbbaa
    assert nc("rgb(255, 0, 0)") == "#ff0000"
    assert nc("rgba(255,0,0,1)") == "#ff0000"
    assert nc("rgb(0 0 0 / 100%)") == "#000000"
    assert nc("RGB(50%, 0%, 0%)") == "#800000"   # legacy percentages
    assert nc("white") == "#ffffff"
    assert nc("Black") == "#000000"
    assert nc("transparent") is None             # alpha-0: never guessed
    assert nc("rgb(255 0 0 / 50%)") == "#ff000080"  # alpha survives
    assert nc("light-dark(#fff, #000)") is None
    assert nc("rebeccapurple") == "#663399"
    assert nc("notacolor") is None


def test_peel_var_chain_and_terminal():
    peel = tfp.peel_var
    assert peel("#FFF") == ([], "#FFF")
    names, term = peel("var(--a, var(--b, red))")
    assert names == ["--a", "--b"] and term == "red"
    names, term = peel("var(--a)")
    assert names == ["--a"] and term is None             # no fallback arg
    names, term = peel("var(--a,)")               # empty fallback per MDN
    assert names == ["--a"] and term is None             # empty fallback var(--a,)
    names, term = peel("var(--x, rgb(0 0 0 / 50%))")
    assert term == "rgb(0 0 0 / 50%)"             # slash inside, comma split ok


# ----------------------------------------------------------------- law fires

def test_tf2_scope_contradiction_and_tf1_unmatched(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(
        ":root { --bg: #ffffff; --fg: #111111; }\n"
        "@media (prefers-color-scheme: dark) {"
        " :root { --bg: #0b0b0c; --fg: #f5f5f7; } }\n"
        ".card { background: var(--bg, #0b0b0c); }\n"     # base <- dark = TF2
        ".dark .inv { color: var(--fg, #ffffff); }\n",    # dark <- non-dark = TF1
        encoding="utf-8")
    proc, rep = run_cli(tmp_path, "--root", str(d))
    assert proc.returncode == 1
    laws = {r["token"]: r["law"] for r in rep["findings"]}
    assert laws == {"--bg": "TF2", "--fg": "TF1"}        # TF1 never on TF2 site
    assert rep["counts"]["errors"] == 2
    # site lines are true source lines
    bg = next(r for r in rep["findings"] if r["token"] == "--bg")
    assert bg["line"] == 3 and bg["consumer_scope"] == "base"
    fg = next(r for r in rep["findings"] if r["token"] == "--fg")
    assert fg["line"] == 4 and fg["consumer_scope"] == "dark"


def test_equal_and_noncolor_fallbacks_census_only(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(
        ":root { --bg: #ffffff; --w: 2px; --k: #eeeeee; }\n"
        ".a { background: var(--bg, white); } "            # equal (named) only
        ".b { width: var(--w, 2px); } "                    # noncolor only
        ".c { color: var(--k, inherit); } "                # keyword only
        ".d { color: var(--bg); }\n",                      # no fallback
        encoding="utf-8")
    proc, rep = run_cli(tmp_path, "--root", str(d))
    assert proc.returncode == 0 and rep["findings"] == []
    c = rep["census"]
    assert c["var_sites"] == 4 and c["equal_fallbacks"] == 1
    assert c["noncolor_fallbacks"] == 1 and c["keyword_fallbacks"] == 1
    assert c["nofallback_sites"] == 1


def test_a1_stale_literal_and_a2_themed_only(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(
        ":root { --solo: #123456; }\n"
        ".x { outline-color: var(--solo, #ff0000); }\n"      # A1
        "@media (prefers-color-scheme: dark) {"
        " :root { --night: #0a0a0a; } }\n"
        ".y { background: var(--night, #ffffff); }\n",       # A2 (no base decl)
        encoding="utf-8")
    proc, rep = run_cli(tmp_path, "--root", str(d))
    assert proc.returncode == 0                              # advisory-only
    assert {r["law"] for r in rep["findings"]} == {"A1", "A2"}
    proc2, rep2 = run_cli(tmp_path, "--root", str(d), "--strict-advisories")
    assert proc2.returncode == 1 and rep2["rc"] == 1


def test_lightdark_base_forces_literal_pin(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(
        ":root { --surface: light-dark(#ffffff, #111111); }\n"
        ".card { background: var(--surface, #ffffff); }\n",
        encoding="utf-8")
    proc, rep = run_cli(tmp_path, "--root", str(d))
    # light-dark() normalizes to nothing => literal matches NO declared value
    assert proc.returncode == 1
    r = rep["findings"][0]
    assert r["law"] == "TF1" and r["token"] == "--surface"
    assert rep["census"]["lightdark_bases"] == 1


def test_html_style_block_and_inline_attr_scoped(tmp_path):
    d = site(tmp_path)
    (d / "p.html").write_text(
        "<!DOCTYPE html><html><head><style>\n"
        ":root { --bg: #fff; }\n"
        "@media (prefers-color-scheme: dark) { :root { --bg: #000; } }\n"
        "</style></head><body>\n"
        "<!-- var(--bg, #000000) is commented out, must NOT count -->\n"
        "<div style=\"background: var(--bg, #000000)\">x</div>\n"
        "</body></html>\n", encoding="utf-8")
    proc, rep = run_cli(tmp_path, "--root", str(d))
    assert proc.returncode == 1
    r = rep["findings"][0]
    assert r["law"] == "TF2" and r["consumer_scope"] == "base"
    assert r["line"] == 6                                    # attr line true
    assert rep["census"]["var_sites"] == 1                   # comment ignored


def test_chain_fallback_terminal_graded(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(
        ":root { --a: #ffffff; --b: #777777; }\n"
        "@media (prefers-color-scheme: dark) { :root { --a: #000000; } }\n"
        ".z { color: var(--a, var(--missing, #123abc)); }\n",
        encoding="utf-8")
    proc, rep = run_cli(tmp_path, "--root", str(d))
    assert proc.returncode == 1
    r = rep["findings"][0]
    assert r["law"] == "TF1" and r["normalized"] == "#123abc"
    assert rep["census"]["chain_sites"] == 1


# ---------------------------------------------------------------- rc 2 / rc 3

def test_rc2_input_laws(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(":root { --x: #fff; }\n", encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    (tmp_path / "notes.txt").write_text("hi", encoding="utf-8")
    p, _ = run_cli(tmp_path)                     # no root/file
    assert p.returncode == 2 and "no --root/--file" in p.stderr
    p, _ = run_cli(tmp_path, "--root", str(tmp_path / "nope"))
    assert p.returncode == 2
    p, _ = run_cli(tmp_path, "--file", str(tmp_path / "notes.txt"))
    assert p.returncode == 2 and "extension" in p.stderr
    p, _ = run_cli(tmp_path, "--root", str(empty))
    assert p.returncode == 2 and "no .css" in p.stderr       # vacuous != green
    nodir = site(tmp_path) / "sub"
    nodir.mkdir()
    (nodir / "plain.css").write_text("p { color: red }\n", encoding="utf-8")
    p, _ = run_cli(tmp_path, "--root", str(nodir))
    assert p.returncode == 2 and "zero custom properties" in p.stderr
    p, _ = run_cli(tmp_path, "--root", str(d), "--max-examples", "0")
    assert p.returncode == 2
    out = d / "in-root.json"                     # self-audit guard
    p2 = subprocess.run([sys.executable, str(CLI), "--root", str(d),
                         "--json-out", str(out)], capture_output=True, text=True)
    assert p2.returncode == 2 and "inside a scanned root" in p2.stderr


def test_rc3_boundary_laws(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(":root { --x: #fff; }\n", encoding="utf-8")
    p, _ = run_cli(tmp_path, "--root", "/home/jonathon/ZWork/anything")
    assert p.returncode == 3 and "protected" in p.stderr
    assert "ZWork" not in p.stderr.split("protected")[0]     # path not echoed
    p, _ = run_cli(tmp_path, "--root", "192.168.1.20")
    assert p.returncode == 3 and "LAN" in p.stderr
    p, _ = run_cli(tmp_path, "--file", "/mnt/backup/x.css")
    assert p.returncode == 3


def test_markdown_output_shape(tmp_path):
    d = site(tmp_path)
    (d / "t.css").write_text(
        ":root { --c: #ffffff; }\n"
        "@media (prefers-color-scheme: dark) { :root { --c: #000000; } }\n"
        ".k { color: var(--c, #0000ff); }\n", encoding="utf-8")
    md = tmp_path / "report.md"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(d),
         "--json-out", str(tmp_path / "r.json"),
         "--md-out", str(md)], capture_output=True, text=True)
    assert proc.returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "TF1" in text and "--c" in text and "color_fallbacks" in text
