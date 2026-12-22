"""Pins for tools/prompt_pack_exporter.py — wave 199 (wt4_cua_grounding_v2).

24 pins over the multimodal prompt-pack exporter laws: schema/not_object/
bad_json/bad_version/io gates, empty_cards, explicit-vs-synthetic modes
(determinism, synthetic_incomplete, bad_seed, bad_n_cards), card validation
kinds (dup_id, bad_modality, bad_weight incl. bool rejection, bad_rubric,
bad_criterion, bad_exemplar, bad_tags, bad_model_targets, bad_title,
bad_task), modality census sum law, per-card rubric weight_sum disclosure
(no normalization), MD law (no raw `<`, pipe escape, anchor-only TOC),
HTML zero-CDN law (no link/script/src=/@import; every href is #anchor),
escape-exactly-once, TOC<->section-id bijection, rubric table caption +
scope="col"/scope="row" counts, @media print law, footer schema + no-clock,
determinism, --out atomic + stderr receipt + stdout purity, --json envelope
byte law, --format selection, w100 /home leak law.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "prompt_pack_exporter.py"
EXAMPLE = ROOT / "tools" / "prompt_pack_exporter_example.json"
PY = sys.executable


def _load():
    spec = importlib.util.spec_from_file_location("ppe", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ppe = _load()


def _run(inp, *args):
    r = subprocess.run([PY, str(TOOL), str(inp), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def _write(tmp_path, obj, name="pack.json"):
    if isinstance(obj, str):
        p = tmp_path / name
        p.write_text(obj, encoding="utf-8")
        return p
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


def _pack(cards=None, **extra):
    d = {"schema": ppe.SCHEMA, "title": "Test Pack"}
    d.update(extra)
    if cards is not None:
        d["cards"] = cards
    return d


def _card(**over):
    c = {"id": "c-1", "title": "T", "modality": "vision", "task": "Do the thing."}
    c.update(over)
    return c


def _rc2(path, kind, *args):
    rc, out, err = _run(path, *args)
    assert rc == 2, (rc, out, err)
    assert kind in err, (kind, err)
    return err


# --- 01 input gates ---------------------------------------------------------

def test_01_input_gates(tmp_path):
    _rc2(_write(tmp_path, "{not json", name="a.json"), "bad_json")
    _rc2(_write(tmp_path, [1, 2], name="b.json"), "not_object")
    d = _pack(cards=[_card()])
    d["schema"] = "l3-portfolio/other/v1"
    _rc2(_write(tmp_path, d, name="c.json"), "bad_schema")
    d = _pack(cards=[_card()], version=7)
    _rc2(_write(tmp_path, d, name="d.json"), "bad_version")
    _rc2(tmp_path / "missing.json", "io")


# --- 02 empty pack ----------------------------------------------------------

def test_02_empty_cards(tmp_path):
    _rc2(_write(tmp_path, _pack(cards=[])), "empty_cards")
    _rc2(_write(tmp_path, _pack()), "empty_cards")


# --- 03 example fixture smoke ----------------------------------------------

def test_03_example_smoke():
    rc, out, err = _run(EXAMPLE)
    assert rc == 0, err
    assert out.startswith("# Vision-Eval Prompt Pack")
    assert "<!doctype html>" in out
    idx = out.index("<!doctype html>")
    md_part, html_part = out[:idx], out[idx:]
    assert "ve-001" in md_part and "ve-004" in html_part
    assert err == ""


# --- 04 duplicate ids -------------------------------------------------------

def test_04_dup_id(tmp_path):
    _rc2(_write(tmp_path, _pack(cards=[_card(), _card()])), "dup_id")


# --- 05 bad modality --------------------------------------------------------

def test_05_bad_modality(tmp_path):
    _rc2(_write(tmp_path, _pack(cards=[_card(modality="audio")])), "bad_modality")


# --- 06 bad weights (range + bool rejection) --------------------------------

def test_06_bad_weight(tmp_path):
    for w in (1.5, -0.1, True, "0.5", float("nan")):
        c = _card(rubric=[{"criterion": "x", "weight": w}])
        _rc2(_write(tmp_path, _pack(cards=[c]), name=f"w{w}.json"), "bad_weight")


# --- 07 envelope census + weight-sum disclosure -----------------------------

def test_07_envelope_laws():
    rc, out, err = _run(EXAMPLE, "--json")
    assert rc == 0, err
    env = json.loads(out)
    assert env["mode"] == "explicit" and env["n_cards"] == 4
    cen = env["modality_census"]
    assert sum(cen.values()) == 4
    assert cen == {"text": 1, "vision": 2, "multimodal": 1}
    sums = {c["id"]: c["rubric_weight_sum"] for c in env["cards"]}
    assert sums["ve-001"] == 1.0 and sums["ve-004"] == 0.5  # disclosed, NOT normalized
    assert env["n_rubric_items"] == 6 and env["n_failure_exemplars"] == 2


# --- 08 synthetic determinism -----------------------------------------------

def test_08_synthetic_determinism(tmp_path):
    p = _write(tmp_path, _pack(seed=7, n_cards=6), name="s7.json")
    q = _write(tmp_path, _pack(seed=8, n_cards=6), name="s8.json")
    rc1, a1, _ = _run(p)
    rc2, a2, _ = _run(q)
    rc3, a3, _ = _run(p)
    assert rc1 == rc2 == rc3 == 0
    assert a1 == a3                      # byte-identical across runs
    assert a1 != a2                      # seed-sensitive
    assert "syn_001" in a1 and "syn_006" in a1


# --- 09 synthetic gate kinds -------------------------------------------------

def test_09_synthetic_gates(tmp_path):
    _rc2(_write(tmp_path, _pack(seed=7)), "synthetic_incomplete")
    _rc2(_write(tmp_path, _pack(n_cards=3)), "synthetic_incomplete")
    _rc2(_write(tmp_path, _pack(seed="7", n_cards=3)), "bad_seed")
    _rc2(_write(tmp_path, _pack(seed=7, n_cards=0)), "bad_n_cards")
    _rc2(_write(tmp_path, _pack(seed=True, n_cards=3)), "bad_seed")


# --- 10 MD law ---------------------------------------------------------------

def test_10_md_law(tmp_path):
    c = _card(title="Bold <b> & pipe", task="Use a|b carefully.",
              tags=["ocr|scan"], rubric=[{"criterion": "x|y", "weight": 1.0}])
    rc, out, err = _run(_write(tmp_path, _pack(cards=[c])), "--format", "md")
    assert rc == 0, err
    assert "<" not in out and ">" not in out          # no raw angle brackets
    assert "&lt;b&gt;" in out and "&amp;" in out      # escaped exactly once
    assert "ocr\\|scan" in out and "x\\|y" in out      # pipe escaped
    assert "(#card-1)" in out and "http" not in out   # anchor-only TOC


# --- 11 HTML zero-CDN law -----------------------------------------------------

def test_11_html_zero_cdn():
    rc, out, err = _run(EXAMPLE, "--format", "html")
    assert rc == 0, err
    for banned in ("<link", "<script", "src=", "@import"):
        assert banned not in out, banned
    hrefs = re.findall(r'href="([^"]*)"', out)
    assert hrefs and all(h.startswith("#card-") for h in hrefs)


# --- 12 escape exactly once ---------------------------------------------------

def test_12_escape_once(tmp_path):
    c = _card(task="Markup <b>x</b> & <i>y</i>")
    rc, out, err = _run(_write(tmp_path, _pack(cards=[c])), "--format", "html")
    assert rc == 0, err
    assert "&lt;b&gt;x&lt;/b&gt; &amp; &lt;i&gt;y&lt;/i&gt;" in out
    assert "&amp;lt;" not in out and "&amp;amp;" not in out


# --- 13 TOC <-> section id bijection ------------------------------------------

def test_13_toc_bijection():
    rc, out, err = _run(EXAMPLE, "--format", "html")
    assert rc == 0, err
    hrefs = set(re.findall(r'href="#(card-\d+)"', out))
    ids = set(re.findall(r'<section class="ppe-card" id="(card-\d+)"', out))
    assert hrefs == ids and len(ids) == 4


# --- 14 rubric table scopes ----------------------------------------------------

def test_14_rubric_scopes():
    rc, out, err = _run(EXAMPLE, "--format", "html")
    assert rc == 0, err
    assert out.count('<th scope="col">Criterion</th>') == 4   # one per card table
    assert out.count('scope="row"') == 6                      # == n_rubric_items
    assert out.count("<caption>Rubric for") == 4


# --- 15 print CSS law -----------------------------------------------------------

def test_15_print_css():
    rc, out, err = _run(EXAMPLE, "--format", "html")
    assert rc == 0, err
    assert "@media print" in out
    assert "break-inside:avoid" in out and "page-break-inside:avoid" in out


# --- 16 --out receipt + stdout purity --------------------------------------------

def test_16_out_receipt(tmp_path):
    outdir = tmp_path / "wb"
    rc, out, err = _run(EXAMPLE, "--out", str(outdir))
    assert rc == 0, err
    md_p, html_p = outdir / "workbook.md", outdir / "workbook.html"
    assert md_p.exists() and html_p.exists()
    assert not list(outdir.glob("*.tmp"))                 # atomic: no tmp left
    assert f"wrote {md_p}" in err and f"wrote {html_p}" in err
    assert out.startswith("# Vision-Eval")                # stdout stays workbook
    rc, out2, err2 = _run(EXAMPLE, "--out", str(outdir), "--json")
    assert rc == 0, err2
    env = json.loads(out2)                               # stdout JSON-pure
    assert env["out"] == {"md": str(md_p), "html": str(html_p)}


# --- 17 --json byte law -------------------------------------------------------------

def test_17_json_bytes(tmp_path):
    outdir = tmp_path / "wb"
    rc, out, err = _run(EXAMPLE, "--json", "--out", str(outdir))
    assert rc == 0, err
    env = json.loads(out)
    assert env["md_bytes"] == len((outdir / "workbook.md").read_bytes())
    assert env["html_bytes"] == len((outdir / "workbook.html").read_bytes())


# --- 18 --format selection -------------------------------------------------------------

def test_18_format_selection(tmp_path):
    outdir = tmp_path / "mdonly"
    rc, out, err = _run(EXAMPLE, "--format", "md", "--out", str(outdir))
    assert rc == 0, err
    assert (outdir / "workbook.md").exists()
    assert not (outdir / "workbook.html").exists()
    assert "<!doctype" not in out
    outdir2 = tmp_path / "htmlonly"
    rc, out, err = _run(EXAMPLE, "--format", "html", "--out", str(outdir2))
    assert rc == 0, err
    assert (outdir2 / "workbook.html").exists()
    assert not (outdir2 / "workbook.md").exists()
    assert out.startswith("<!doctype html>")


# --- 19 explicit determinism ----------------------------------------------------------------

def test_19_explicit_determinism():
    _, a, _ = _run(EXAMPLE)
    _, b, _ = _run(EXAMPLE)
    assert a == b


# --- 20 w100 /home leak law ------------------------------------------------------------------

def test_20_no_home_leak():
    rc, out, err = _run(EXAMPLE)
    assert rc == 0, err
    assert "/home" not in out
    assert "jonathon" not in out


# --- 21 remaining card-kind gates ----------------------------------------------------------------

def test_21_card_kind_gates(tmp_path):
    cases = [
        (_card(title="  "), "bad_title"),
        (_card(task=5), "bad_task"),
        (_card(rubric="x"), "bad_rubric"),
        (_card(rubric=[{"criterion": "", "weight": 1.0}]), "bad_criterion"),
        (_card(rubric=[{"criterion": "x", "weight": 1.0, "anchors": {"low": 3}}]), "bad_anchors"),
        (_card(failure_exemplars=[{"label": "L", "text": ""}]), "bad_exemplar"),
        (_card(tags=["ok", 3]), "bad_tags"),
    ]
    for i, (c, kind) in enumerate(cases):
        _rc2(_write(tmp_path, _pack(cards=[c]), name=f"k{i}.json"), kind)
    d = _pack(cards=[_card()], model_targets="not-a-list")
    _rc2(_write(tmp_path, d, name="mt.json"), "bad_model_targets")
    d = _pack(cards=[_card()], model_targets=[""])
    _rc2(_write(tmp_path, d, name="mt2.json"), "bad_model_targets")


# --- 22 footer law: schema + determinism + NO CLOCK ----------------------------------------------------------------

def test_22_footer_no_clock():
    rc, out, err = _run(EXAMPLE)
    assert rc == 0, err
    idx = out.index("<!doctype html>")
    md_part, html_part = out[:idx], out[idx:]
    footer_md = md_part.split("---")[-1]
    for part in (footer_md, html_part):
        assert ppe.SCHEMA in part
        assert "deterministic export" in part and "no external assets" in part
        assert not re.search(r"\b(19|20)\d{2}\b", part.split("deterministic export")[0][-120:])


# --- 23 empty-anchors fallback em-dash ----------------------------------------------------------------

def test_23_anchor_fallback():
    rc, out, err = _run(EXAMPLE)
    assert rc == 0, err
    assert "visibility_discipline" in out
    # ve-004 rubric has anchors {} -> both anchor cells render the em-dash fallback
    assert out.count("—") >= 2


# --- 24 tags rendering per format ----------------------------------------------------------------

def test_24_tags_rendering():
    rc, md_out, err = _run(EXAMPLE, "--format", "md")
    assert rc == 0, err
    assert "Tags:** `receipts`, `ocr\\|scan`" in md_out
    rc, html_out, err = _run(EXAMPLE, "--format", "html")
    assert rc == 0, err
    assert ">Tags: receipts, ocr|scan<" in html_out   # HTML escapes once; | is legal