"""W338 — pins for scripts/check_css_var_usage.py (l3-portfolio/css-var-usage/v1).

Five tests, each on an axis the two sibling token auditors (W176
check_css_custom_props.py, W269 css_unused_custom_prop_cli.py) do not emit:

1. the per-file resolution ladder — one var() reference classified local /
   A1 resolved_cross_file / A2 declared_outside_css (HTML style= attr and JS
   setProperty) / A3 fallback_only / F1 dangling_no_fallback, and the rc
   ladder 0/1/2 (InputLaw: missing root, file root, dir with zero CSS).
2. nested var() inside a fallback is its own reference site (W269 counts the
   outer only for fallback credit); comment/string sites blanked IN PLACE so
   line numbers survive (var(--dead) inside /* */ or "…" never fires).
3. F2 conditional_scope_gap: declared only under @media, referenced outside
   every conditional at-rule -> gate; an unconditional declaration, a
   reference inside a condition, or @property initial-value all clear it.
   @property never counts as conditional and is never a dangling target.
4. var( boundary: calc(var(--x)) counts ( '(' before var is not an ident
   boundary) while xvar( / -var( do not; names case-sensitive (--FOO does
   not resolve --foo — css-variables-1).
5. the CLI end to end: two consecutive runs produce cmp-identical Markdown +
   JSON bytes, schema key set stable, and by_law/by_advisory census sums
   equal len(findings)/len(advisories).

Pure tmp_path fixtures; no network, no clock, nothing under site/ touched.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_css_var_usage.py"


def load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("w338", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(tmp: Path, *extra: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp), *extra],
        capture_output=True, text=True, timeout=60)


def write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_resolution_ladder_and_rc(tmp_path):
    m = load()
    write(tmp_path, "a.css",
          ":root{--local:1px;--shared:2px}\n"
          ".x{width:var(--local);margin:var(--shared)}")
    write(tmp_path, "b.css",
          ".y{padding:var(--shared);gap:var(--runtime);"
          "color:var(--never);border:var(--never,2px)}")
    write(tmp_path, "p.html",
          '<style>:root{--pageonly:9px}</style>\n'
          '<div style="--runtime:3px">hi</div>')
    write(tmp_path, "j.js",
          "el.style.setProperty('--runtime','4px');")
    payload = m.summarize(tmp_path)
    laws = {(f["file"], f["law"], f["name"]) for f in payload["findings"]}
    adv = {(a["file"], a["law"], a["name"]) for a in payload["advisories"]}
    # a.css: --local local, --shared cross-file advisory (declared in a.css)
    assert ("b.css", "resolved_cross_file", "--shared") in adv
    # b.css: --runtime resolvable only outside CSS (style= attr / setProperty)
    assert ("b.css", "declared_outside_css", "--runtime") in adv
    # --never: fallback site -> A3 advisory; bare site -> F1 finding
    assert ("b.css", "fallback_only", "--never") in adv
    assert laws == {("b.css", "dangling_no_fallback", "--never")}
    # a token declared only in an HTML <style> block is never a false gate
    write(tmp_path, "c.css", ".z{color:var(--pageonly)}\n")
    payload2 = m.summarize(tmp_path)
    assert not [f for f in payload2["findings"]
                if f["name"] == "--pageonly"]
    assert ("c.css", "declared_outside_css", "--pageonly") in {
        (a["file"], a["law"], a["name"]) for a in payload2["advisories"]}
    (tmp_path / "c.css").unlink()
    rows = {r["file"]: r for r in payload["files"]}
    assert rows["a.css"]["local"] == 2 and rows["a.css"]["cross_file"] == 0
    assert rows["b.css"] == {"file": "b.css", "declared": 0, "referenced": 3,
                             "local": 0, "cross_file": 1,
                             "outside_css": 1, "dangling": 2}
    r = run(tmp_path)
    assert r.returncode == 1  # F1 present
    bad = run(tmp_path / "missing")
    assert bad.returncode == 2 and "InputLaw" in bad.stderr
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run(empty).returncode == 2 and "zero CSS" in run(empty).stderr
    write(empty, "x.txt", "not css")
    assert run(empty).returncode == 2
    assert run(tmp_path, *[]).returncode == 1


def test_nested_fallback_and_blank_lines(tmp_path):
    m = load()
    css = (".a{margin:var(--outer, var(--inner))}\n"
           "/* var(--commented) and --fake: 1px */\n"
           ".b{content:\"var(--stringed)\";color:var(--real)}\n"
           ":root{--outer:0;--inner:0;--real:red}\n")
    write(tmp_path, "n.css", css)
    payload = m.summarize(tmp_path)
    assert payload["findings"] == []
    sites = payload["pages"][0]["referenced"]
    names = [s["name"] for s in sites]
    # nested fallback var(--inner) is its own site (line 1)
    assert ("--inner" in names) and ("--commented" not in names)
    assert ("--stringed" not in names)
    inner = next(s for s in sites if s["name"] == "--inner")
    assert inner["line"] == 1
    # blanked in place: declaration on line 4 still reports line 4
    decls = {d["name"]: d["line"] for d in payload["pages"][0]["declared"]}
    assert decls["--real"] == 4 and "--fake" not in decls


def test_conditional_scope_gap(tmp_path):
    m = load()
    write(tmp_path, "dark.css",
          ":root{--page:#fff}\n"
          "@media (prefers-color-scheme: dark){:root{--accent:#0ff;"
          "--page:#111}}\n"
          ".btn{color:var(--accent);background:var(--page)}\n")
    payload = m.summarize(tmp_path)
    gaps = [f for f in payload["findings"]
            if f["law"] == "conditional_scope_gap"]
    assert [(g["name"], g["line"]) for g in gaps] == [("--accent", 3)]
    assert gaps[0]["declared_in"] == ["dark.css"]
    # reference inside a condition is not unconditional
    write(tmp_path, "ok.css",
          "@media print{.z{color:var(--onlyprint)}}\n"
          "@media (prefers-color-scheme: dark){:root{--onlyprint:#000}}\n")
    p2 = m.summarize(tmp_path)
    assert not [f for f in p2["findings"]
                if f["law"] == "conditional_scope_gap"
                and f["name"] == "--onlyprint"]
    # @property registered token: never dangling, never a scope gap
    write(tmp_path, "reg.css",
          "@property --reg { syntax: '<length>'; initial-value: 4px; }\n"
          ".q{width:var(--reg)}\n")
    p3 = m.summarize(tmp_path)
    assert not [f for f in p3["findings"] if f["name"] in
                ("--reg", "--onlyprint")]


def test_var_boundary_and_case(tmp_path):
    m = load()
    write(tmp_path, "b.css",
          ":root{--FOO:1px}\n"
          ".c{width:calc(var(--FOO) + 2px)}\n"
          ".d{transition:xvar(--NOPE) -var(--NOPE2)}\n")
    payload = m.summarize(tmp_path)
    names = [s["name"] for s in payload["pages"][0]["referenced"]]
    assert names == ["--FOO"]  # calc( boundary counts; xvar(/-var( do not)
    assert payload["findings"] == []
    # case-sensitive: var(--foo) does not resolve --FOO
    write(tmp_path, "c2.css", ".e{color:var(--foo)}\n")
    payload2 = m.summarize(tmp_path)
    assert ("c2.css", "dangling_no_fallback", "--foo") in {
        (f["file"], f["law"], f["name"]) for f in payload2["findings"]}
    # W269-style near-miss stays F1 here too (no case heuristic)
    assert any(a["law"] == "dangling_no_fallback"
               for a in payload2["findings"])


def test_cli_determinism_and_schema(tmp_path):
    write(tmp_path, "d.css",
          ":root{--x:1px}\n.k{a:var(--x);b:var(--miss)}\n")
    md1, json1 = tmp_path / "r1.md", tmp_path / "r1.json"
    md2, json2 = tmp_path / "r2.md", tmp_path / "r2.json"
    r = run(tmp_path, "--md-out", str(md1), "--json-out", str(json1))
    assert r.returncode == 1
    assert "css-var-usage:" in r.stdout
    r2 = run(tmp_path, "--md-out", str(md2), "--json-out", str(json2))
    assert r2.returncode == 1
    assert md1.read_bytes() == md2.read_bytes()
    assert json1.read_bytes() == json2.read_bytes()
    payload = json.loads(json1.read_text())
    assert payload["schema"] == "l3-portfolio/css-var-usage/v1"
    assert {"schema", "root", "summary", "findings", "advisories",
            "files", "pages"} <= set(payload)
    s = payload["summary"]
    assert sum(s["by_law"].values()) == len(payload["findings"]) == 1
    assert sum(s["by_advisory"].values()) == len(payload["advisories"])
    assert s["clean"] is False
    md = md1.read_text()
    assert md.count("|d.css|") == 2  # one findings row + one ledger row
    assert "|d.css|1|2|1|0|0|1|" in md
    assert "dangling_no_fallback|--miss" in md
