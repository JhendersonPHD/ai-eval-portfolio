#!/usr/bin/env python3
"""W369 (mm4) — targeted unit tests for check_figure_figcaption_parity.py.

Local tmp_path fixtures only; the tool is import-loaded for law-level tests
and subprocess-run for CLI tests (rc ladder, schema, determinism, --out).
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_figure_figcaption_parity.py"

_spec = importlib.util.spec_from_file_location("cftp", TOOL)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def laws_of(text: str):
    return [(f["law"], f["kind"]) for f in mod.audit_text(text)]


def kinds_of(text: str):
    return [f["kind"] for f in mod.audit_text(text)]


# --- P1 media figure needs a non-empty caption --------------------------

def test_p1_no_caption_media_kinds():
    for frag, tok in (("<img src=\"a.png\">", "P1"),
                      ("<svg viewBox=\"0 0 9 9\"></svg>", "P1"),
                      ("<canvas id=\"c\"></canvas>", "P1"),
                      ("<span role=\"img\">bar</span>", "P1")):
        got = laws_of(f"<figure>{frag}</figure>")
        assert got and got[0][0] == tok, frag
        assert got[0][1] == "no_caption", frag


def test_p1_nonmedia_figure_is_legal_and_captions_rescue():
    assert laws_of("<figure><p>quote</p></figure>") == []
    assert laws_of("<figure><img src=\"a.png\">"
                   "<figcaption>Real caption</figcaption></figure>") == []
    # aria-label on the figure names it (daisy kb: caption optional if named)
    assert laws_of('<figure aria-label="Sales chart">'
                   "<img src=\"a.png\"></figure>") == []
    # labelledby resolving to non-empty text also names it
    assert laws_of('<figure aria-labelledby="t"><img src="a.png"></figure>'
                   '<span id="t">Chart</span>') == []


def test_p1_empty_caption_variants():
    assert kinds_of("<figure><img src=\"a.png\"><figcaption>"
                    "</figcaption></figure>") == ["empty_caption"]
    assert kinds_of("<figure><img src=\"a.png\"><figcaption>   "
                    "</figcaption></figure>") == ["empty_caption"]
    assert kinds_of("<figure><img src=\"a.png\"><figcaption>&nbsp;"
                    "</figcaption></figure>") == ["empty_caption"]
    # empty aria-label does NOT rescue
    assert kinds_of('<figure aria-label=""><img src="a.png">'
                    "</figure>") == ["no_caption"]


def test_p1_labelledby_empty_target_does_not_rescue():
    got = laws_of('<figure aria-labelledby="t"><img src="a.png"></figure>'
                  '<span id="t">   </span>')
    assert ("P1", "no_caption") in got
    assert all(law != "P4" for law, _ in got)  # target exists: not dangling


def test_p1_script_style_never_become_caption_text():
    got = laws_of("<figure><img src=\"a.png\">"
                  "<figcaption><style>.x{content:'hi'}</style>"
                  "<script>var s='hi'</script>"
                  "</figcaption></figure>")
    assert ("P1", "empty_caption") in got


# --- P2 orphan captions ---------------------------------------------------

def test_p2_caption_outside_any_figure():
    got = mod.audit_text("<figcaption>free float</figcaption>")
    assert [(x["law"], x["kind"]) for x in got] == [("P2", "orphan_figcaption")]
    assert "outside any" in got[0]["detail"]


def test_p2_caption_buried_in_div_and_after_close():
    got = laws_of("<figure><div><figcaption>In div</figcaption></div>"
                  "</figure>")
    assert ("P2", "orphan_figcaption") in got
    got = laws_of("<figure><figcaption>Cap</figcaption><div>"
                  "<span>x</span></div></figure>")
    # caption IS the direct first child here -> legal, no P2
    assert got == []


# --- P3/P4 labelling hooks ------------------------------------------------

def test_p3_duplicate_figure_id_scoped_to_figures():
    got = laws_of("<figure id=\"x\"><img src=\"a.png\"><figcaption>A"
                  "</figcaption></figure>\n"
                  "<figure id=\"x\"><img src=\"b.png\"><figcaption>B"
                  "</figcaption></figure>")
    assert got == [("P3", "duplicate_figure_id")]
    # non-figure sharing an id with a figure is not P3 (generic dup is
    # html_dup_id_audit_cli's axis)
    got = laws_of("<figure id=\"x\"><img src=\"a.png\"><figcaption>A"
                  "</figcaption></figure>\n<div id=\"x\"></div>")
    assert got == []


def test_p4_dangling_labelledby():
    got = laws_of('<figure aria-labelledby="ghost"><img src="a.png">'
                  "</figure>")
    assert ("P4", "dangling_labelledby") in got
    assert ("P1", "no_caption") in got  # ghost never resolves


# --- A1/A2/A3 advisories ---------------------------------------------------

def test_a1_midflow_a3_extra_captions():
    got = laws_of("<figure><img src=\"a.png\"><figcaption>Cap</figcaption>"
                  "<div>after</div></figure>")
    assert ("A1", "caption_midflow") in got
    got = kinds_of("<figure><img src=\"a.png\"><figcaption>One"
                   "</figcaption><figcaption>Two</figcaption></figure>")
    assert "extra_caption" in got
    assert "no_caption" not in got  # non-empty direct caption names it


def test_a2_duplicate_caption_text():
    got = laws_of("<figure><img src=\"a.png\"><figcaption>Chart"
                  "</figcaption></figure>\n"
                  "<figure><img src=\"b.png\"><figcaption>chart"
                  "  </figcaption></figure>")
    assert got == [("A2", "duplicate_caption_text")]


# --- parser edge: HTML forbids figure in figure -> siblings ----------------

def test_nested_figure_implicit_close_becomes_siblings():
    got = laws_of("<figure><img src=\"a.png\"><figure><img src=\"b.png\">"
                  "</figure></figure>")
    assert got == [("P1", "no_caption"), ("P1", "no_caption")]


def test_unclosed_caption_and_figure_flushed_at_eof():
    got = laws_of("<figure><img src=\"a.png\"><figcaption>Open")
    assert ("P2", "orphan_figcaption") not in got  # still figure-direct
    assert got == []


# --- CLI: rc ladder, schema, determinism, expansion ------------------------

def site(root: Path, files: dict) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def run(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), str(root), *argv],
        capture_output=True, text=True, timeout=60)


def test_cli_rc_ladder_and_json_schema(tmp_path):
    clean = site(tmp_path / "clean",
                 {"a.html": "<figure><img src=\"a.png\"><figcaption>Real "
                            "caption</figcaption></figure>\n"})
    r = run(clean)
    assert r.returncode == 0, r.stderr
    assert "No findings" in r.stdout

    dirty = site(tmp_path / "dirty",
                 {"a.html": "<figure><img src=\"a.png\"></figure>\n"})
    r = run(dirty)
    assert r.returncode == 1
    r = run(dirty, "--format", "json")
    assert r.returncode == 1
    doc = json.loads(r.stdout)
    assert doc["schema"] == "l3-portfolio/check-figure-figcaption-parity/v1"
    assert doc["census"]["p1"] == 1
    assert doc["findings"][0]["law"] == "P1"

    # Advisory-only page stays rc 0.
    adv = site(tmp_path / "adv", {"a.html":
        "<figure><img src=\"a.png\"><figcaption>Same</figcaption></figure>\n"
        "<figure><img src=\"b.png\"><figcaption>Same</figcaption></figure>\n"})
    r = run(adv)
    assert r.returncode == 0
    assert json.loads(run(adv, "--format", "json").stdout)["census"]["p1"] == 0


def test_cli_determinism_and_out_file(tmp_path):
    root = site(tmp_path, {
        "a.html": "<figure><img src=\"a.png\"></figure>\n",
        "b.html": "<figcaption>orphan</figcaption>\n"})
    r1 = run(root, "--format", "json")
    r2 = run(root, "--format", "json")
    assert r1.stdout == r2.stdout
    out = tmp_path / "report.md"
    r = run(root, "--out", str(out), "--quiet")
    assert r.returncode == 1 and r.stdout == ""
    assert out.exists() and "P1" in out.read_text()


def test_cli_directory_expansion_html_and_htm(tmp_path):
    root = tmp_path / "corpus"
    (root / "z").mkdir(parents=True)
    (root / "a.html").write_text("<figure><img src=\"a.png\"></figure>\n")
    (root / "z" / "b.htm").write_text("<figcaption>x</figcaption>\n")
    (root / "skip.txt").write_text("<figure></figure>\n")
    r = run(root, "--format", "json")
    doc = json.loads(r.stdout)
    files = [f["file"] for f in doc["findings"]]
    assert any(f.endswith("a.html") for f in files)
    assert any(f.endswith("b.htm") for f in files)
    assert doc["census"]["files_total"] == 2


def test_cli_missing_path_rc2(tmp_path):
    r = run(tmp_path / "nope")
    assert r.returncode == 2
    assert "no such file" in r.stderr
