"""W269 — tests for scripts/css_unused_custom_prop_cli.py (l3-portfolio/css-unused-custom-prop/v1).

Five tests, one per behaviour the tool exists to add over
scripts/check_css_custom_props.py (W176), which never opens ``.js``, credits a
``var()`` mention anywhere in the raw bytes as usage, and ``sub("")``s comments
away so its line numbers come from a different document:

1. masking honesty — a var() inside a multi-line comment and one inside a quoted
   string are NOT usage, and every reported line is the real line
2. liveness is a fixed point over consumer references — ``--b: var(--dead)``
   cannot keep ``--dead`` alive (L3 chain vs L1 bare, and the alive chain passes)
3. the dangling split: L2 (no fallback -> invalid at computed-value time),
   A1 (survives on its fallback), L4 (case-variant declared, names are
   case-sensitive)
4. JS and inline surfaces: setProperty declares dynamically, a template-literal
   reference keeps a stylesheet token alive (``--no-js`` re-creates the W176
   false-unused), style attributes declare element-scoped tokens
5. the CLI end to end: exit-code matrix, byte-identical reruns, --token filter

Pure tmp_path fixtures; no network, no clock, no repo files read.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "css_unused_custom_prop_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("w269", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


W269 = load()


def names(rows, rule):
    return sorted(r["name"] for r in rows if r["rule"] == rule)


def write(root: Path, files: dict) -> Path:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return root


def test_masking_and_real_line_numbers(tmp_path):
    """Commented-out and stringified var() calls are not usage; lines are true."""
    write(tmp_path, {"a.css": """\
:root{
/*
  a multi-line comment that mentions var(--ink) and --alsodead:
  and even --alsodead again so a raw-bytes scanner credits it
*/
  --ink: #111;
  --alsodead: #222;
  --keep: #333;
}
.a{color: var(--keep); content: "var(--ink)"; background: url(x.png?v=--keep)}
"""})
    rep = W269.build(tmp_path)
    assert names(rep["findings"], "L1 unused_declared") == ["--alsodead", "--ink"]
    rows = {r["name"]: r for r in rep["findings"]}
    text = (tmp_path / "a.css").read_text().splitlines()
    for name, row in rows.items():
        assert text[row["line"] - 1].strip().startswith(f"{name}:"), (
            f"{name} reported on line {row['line']}: {text[row['line'] - 1]!r}")
    assert rep["census"]["multiline_comment_spans"] == 1
    assert rep["census"]["string_spans"] >= 1
    assert rep["rc"] == 1


def test_liveness_is_a_fixed_point_over_consumers(tmp_path):
    """A var() inside a DEAD token's value is not usage; inside a live one is."""
    write(tmp_path, {"a.css": """\
:root{
  --dead-a: var(--dead-b);
  --dead-b: #1;
  --alive-src: var(--alive-deep);
  --alive-deep: #2;
}
.x{color: var(--alive-src)}
"""})
    rep = W269.build(tmp_path)
    assert names(rep["findings"], "L3 dead_reference_chain") == ["--dead-b"]
    assert names(rep["findings"], "L1 unused_declared") == ["--dead-a"]
    live = rep["tokens"]["live"]
    assert "--alive-src" in live and "--alive-deep" in live
    chain = [r for r in rep["findings"] if r["name"] == "--dead-b"][0]
    assert chain["via"] == "--dead-a"
    assert chain["declared_at"].endswith(":3")
    assert rep["census"]["value_only_sites"] == 2


def test_dangling_split_no_fallback_fallback_case(tmp_path):
    """L2 vs A1 vs L4: the three answers to 'referenced, never declared'."""
    write(tmp_path, {"a.css": """\
:root{--Foo: #1}
.a{border: 1px solid var(--miss)}
.b{color: var(--miss2, red)}
.c{color: var(--foo)}
.d{outline-color: var(--Foo)}
.e{font-family: var(--serif, "Times, serif")}
.f{background: var(--bg, url(texture.png))}
.g{color: var(--blank,)}
.h{color: var(--cmt, /* x */)}
.i{color: var(--cmt2, /* multi
       line */)}
"""})
    rep = W269.build(tmp_path)
    assert names(rep["findings"], "L2 dangling_no_fallback") == [
        "--blank", "--cmt", "--cmt2", "--miss"]
    a1 = names(rep["advisories"], "A1 dangling_with_fallback")
    assert a1 == ["--bg", "--miss2", "--serif"]
    mismatch = rep["findings"]
    assert names(mismatch, "L4 case_mismatch_reference") == ["--foo"]
    row = [r for r in mismatch if r["name"] == "--foo"][0]
    assert row["candidates"] == ["--Foo"]
    assert "case-sensitive" in row["detail"]
    # --Foo is genuinely used, so it is not an unused declaration
    assert "--Foo" in rep["tokens"]["live"]
    assert rep["rule_counts"]["advisory"]["A1 dangling_with_fallback"] == 3


def test_js_and_inline_surfaces(tmp_path):
    """setProperty declares, template-literal var() consumes, style= is inline."""
    write(tmp_path, {
        "a.css": ":root{--dyn:#1}\n.a{color: var(--dyn); background: var(--js-only)}\n",
        "app.js": "el.style.setProperty('--js-only', '9px');\n"
                  "svg = '<rect style=\"fill:var(--fromjs)\"></rect>';\n"
                  "el.style.color = 'var(--dyn)';\n",
        "b.html": "<link rel=\"stylesheet\" href=\"a.css\">"
                  "<div style=\"--only-inline:2px; padding:var(--only-inline)\">x</div>",
    })
    rep = W269.build(tmp_path)
    assert rep["census"]["declared_dynamic"] == 1
    assert rep["census"]["declared_inline"] == 1
    assert names(rep["advisories"], "A4 inline_only_declared") == ["--only-inline"]
    assert names(rep["advisories"], "A5 declared_only_dynamically") == ["--js-only"]
    # --dyn is referenced from JS as well as CSS: still live, not unused
    assert "--dyn" in rep["tokens"]["live"]
    # --fromjs lives only inside a JS string: dangling with no fallback
    assert names(rep["findings"], "L2 dangling_no_fallback") == ["--fromjs"]
    # W176's blind spot: drop the JS surface and the setProperty declaration
    # vanishes, so the stylesheet consumer becomes a dangling reference
    rep_nojs = W269.build(tmp_path, include_js=False)
    assert "--js-only" in rep_nojs["tokens"]["dangling"]
    assert "--js-only" not in rep_nojs["tokens"]["dead"]
    assert names(rep_nojs["findings"], "L2 dangling_no_fallback") == ["--js-only"]
    assert not [r for r in rep_nojs["advisories"]
                if r["rule"] == "A5 declared_only_dynamically"]


def test_cli_exit_codes_and_determinism(tmp_path):
    """rc matrix (0/1/2), byte-identical reruns, --token filter, --strict."""
    clean = tmp_path / "clean"
    write(clean, {"a.css": ":root{--ok:#1}\n.a{color:var(--ok)}\n"})
    dirty = tmp_path / "dirty"
    write(dirty, {"a.css": ":root{--nope:#1}\n.a{color:var(--ghost)}\n"})
    adv_only = tmp_path / "adv"
    write(adv_only, {"a.css": ":root{--x: 1px}\n.a{margin: var(--x, 1px)}\n"})
    def run(*args):
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              capture_output=True, text=True)
    assert run("--root", str(clean)).returncode == 0
    assert run("--root", str(dirty)).returncode == 1
    assert run("--root", str(tmp_path / "nope")).returncode == 2
    assert run("--root", str(adv_only)).returncode == 0
    assert run("--root", str(adv_only), "--strict-advisories").returncode == 1
    adv_rep = W269.build(adv_only)
    assert names(adv_rep["findings"], "L2 dangling_no_fallback") == []
    assert names(adv_rep["advisories"], "A2 redundant_fallback") == ["--x"]
    assert run("--root", str(dirty), "--json-out", str(tmp_path / "r1.json"),
               "--quiet").returncode == 1
    run("--root", str(dirty), "--json-out", str(tmp_path / "r2.json"), "--quiet")
    a = (tmp_path / "r1.json").read_bytes()
    assert a == (tmp_path / "r2.json").read_bytes()
    assert a == json.dumps(json.loads(a.decode()), indent=1,
                           sort_keys=True).encode() + b"\n"
    doc = json.loads(a.decode())
    assert doc["schema"] == "l3-portfolio/css-unused-custom-prop/v1"
    assert [(f["rule"][:2], f["name"]) for f in doc["findings"]] == [
        ("L1", "--nope"), ("L2", "--ghost")]
    assert doc["census"]["advisories"] == 0 and doc["rc"] == 1
    filt = run("--root", str(dirty), "--token", "--unrelated", "--quiet",
               "--json-out", str(tmp_path / "f.json"))
    assert filt.returncode == 0
    fdoc = json.loads((tmp_path / "f.json").read_text())
    assert fdoc["findings"] == [] and fdoc["census"]["distinct_declared"] == 1
