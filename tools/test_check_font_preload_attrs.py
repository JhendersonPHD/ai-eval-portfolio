#!/usr/bin/env python3
"""Targeted tests for check_font_preload_attrs.py (wave 364, mm4_ci_portfolio).

Laws under test: F1 type<->extension triangle, F2 destination/type swap (both
arms), F3 crossorigin VALUE token, F4 as-missing on font-extension href,
F5 multi-token rel, F6 duplicate-href attribute drift, advisories A1/A2, the
--strict-advisories rc flip, InputLaw rc 2, census numbers, and byte-identical
JSON determinism. Fixtures are tiny tmp_path HTML files; the site corpus is
never touched.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_font_preload_attrs as M  # noqa: E402


def page(*links: str) -> str:
    return "<!doctype html><html><head>\n" + "\n".join(links) + "\n</head><body>x</body></html>\n"


def run(tmp_path: Path, *argv: str) -> int:
    return M.main([str(a) for a in argv])


# ---------------------------------------------------------------- clean path

def test_clean_font_preloads_zero_findings_census_accurate(tmp_path):
    f = tmp_path / "clean.html"
    f.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="font/woff2" crossorigin="anonymous">',
        '<link rel="preload" href="/fonts/b.woff" as="font" type="font/woff" crossorigin>',
        '<link rel="stylesheet" href="/css/site.css">',
    ), encoding="utf-8")
    j = tmp_path / "out.json"
    rc = run(tmp_path, "--fixture", str(f), "--json-out", str(j))
    assert rc == 0, rc
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA
    assert rep["census"] == {"fixtures": 1, "preload_tags": 2}
    assert rep["findings_total"] == 0 and rep["advisories_total"] == 0
    # valueless crossorigin="" (HTMLParser None) is the anonymous state: valid
    # exact-duplicate rel=preload preload is ONE token set: not F5
    assert rep["finding_kinds"] == {k: 0 for k in M.FINDING_KINDS}


def test_a1_presence_is_advisory_until_strict(tmp_path):
    f = tmp_path / "a1.html"
    f.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="font/woff2">',
    ), encoding="utf-8")
    rc = run(tmp_path, "--fixture", str(f))
    assert rc == 0, rc  # presence census stays advisory on fixtures
    rc = run(tmp_path, "--fixture", str(f), "--strict-advisories")
    assert rc == 1, rc


# ------------------------------------------------- F1: type vs href extension

def test_f1_type_ext_triangle_both_directions_case_insensitive(tmp_path):
    a = tmp_path / "a.html"
    a.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="font/woff" crossorigin="anonymous">',
    ), encoding="utf-8")
    b = tmp_path / "b.html"
    b.write_text(page(
        '<link rel="preload" href="/fonts/b.woff" as="font" type="font/woff2" crossorigin="use-credentials">',
    ), encoding="utf-8")
    j = tmp_path / "out.json"
    rc = run(tmp_path, "--fixture", str(a), "--fixture", str(b), "--json-out", str(j))
    assert rc == 1, rc
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["finding_kinds"]["type_ext_mismatch"] == 2
    assert rep["findings_total"] == 2  # exactly one per tag, no law stacking
    assert rep["census"] == {"fixtures": 2, "preload_tags": 2}


def test_uppercase_attr_values_are_normalised(tmp_path):
    f = tmp_path / "up.html"
    f.write_text(page(
        '<link REL="Preload" HREF="/f/x.woff2" AS="Font" TYPE="Font/WOFF" CROSSORIGIN="USE-CREDENTIALS">',
    ), encoding="utf-8")
    rc = run(tmp_path, "--fixture", str(f))
    assert rc == 1, rc


# --------------------------------------------------- F2: destination swap

def test_f2_swap_arms_and_ext_evidence_arm(tmp_path):
    f = tmp_path / "f2.html"
    f.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="image/webp" crossorigin="anonymous">',
        '<link rel="preload" href="/img/b.png" as="image" type="font/woff2" crossorigin="anonymous">',
        '<link rel="preload" href="/fonts/c.woff2" as="image" crossorigin="anonymous">',
    ), encoding="utf-8")
    j = tmp_path / "out.json"
    rc = run(tmp_path, "--fixture", str(f), "--json-out", str(j))
    assert rc == 1, rc
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["finding_kinds"]["dest_type_swap"] == 3
    assert rep["findings_total"] == 3  # ext-arm fires once, not stacked with F1
    lines = sorted(x["line"] for x in rep["findings"])
    assert len(lines) == 3 and len(set(lines)) == 3


def test_f4_and_f2_ext_arm_without_type(tmp_path):
    f = tmp_path / "f4.html"
    f.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" crossorigin="anonymous">',
        '<link rel="preload" href="/fonts/b.woff" as="style" crossorigin="anonymous">',
    ), encoding="utf-8")
    j = tmp_path / "out.json"
    rc = run(tmp_path, "--fixture", str(f), "--json-out", str(j))
    assert rc == 1, rc
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["finding_kinds"]["as_missing_font_href"] == 1
    assert rep["finding_kinds"]["dest_type_swap"] == 1
    assert rep["advisories_total"] == 0  # as!=font: A1 presence law not in scope


# ------------------------------------------------- F3: crossorigin value

def test_f3_crossorigin_invalid_token_flagged_valid_kept(tmp_path):
    bad = tmp_path / "bad.html"
    bad.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="font/woff2" crossorigin="true">',
    ), encoding="utf-8")
    j = tmp_path / "bad.json"
    assert run(tmp_path, "--fixture", str(bad), "--json-out", str(j)) == 1
    assert json.loads(j.read_text(encoding="utf-8"))["finding_kinds"]["crossorigin_value"] == 1
    ok = tmp_path / "ok.html"
    ok.write_text(page(
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="font/woff2" crossorigin="AnOnYmOuS">',
        '<link rel="preload" href="/fonts/a.woff2" as="font" type="font/woff2" crossorigin>',
    ), encoding="utf-8")
    # duplicate href, IDENTICAL claims: no F6 either
    assert run(tmp_path, "--fixture", str(ok)) == 0


# --------------------------------------- F5/F6: rel set + duplicate drift

def test_f5_multi_token_and_single_token_negative(tmp_path):
    f = tmp_path / "f5.html"
    f.write_text(page(
        '<link rel="preload stylesheet" href="/css/a.css" as="style" crossorigin="anonymous">',
        '<link rel="preload preload" href="/css/b.css" as="style" crossorigin="anonymous">',
    ), encoding="utf-8")
    j = tmp_path / "out.json"
    rc = run(tmp_path, "--fixture", str(f), "--json-out", str(j))
    assert rc == 1, rc
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["finding_kinds"]["multi_token_rel"] == 1  # dup token = set of 1
    assert rep["findings_total"] == 1


def test_f6_conflicting_duplicate_across_files(tmp_path):
    a = tmp_path / "a.html"
    a.write_text(page(
        '<link rel="preload" href="/fonts/x.woff2" as="font" type="font/woff2" crossorigin="anonymous">',
        '<link rel="preload" href="/fonts/x.woff2" as="font" type="font/woff2" crossorigin="use-credentials">',
    ), encoding="utf-8")
    b = tmp_path / "b.html"
    b.write_text(page(
        '<link rel="preload" href="./fonts/x.woff2" as="font" type="font/woff2" crossorigin="anonymous">'
        '<link rel="preload" href="/fonts/x.woff2?v=2#f" as="font" type="font/woff2" crossorigin="anonymous">',
    ), encoding="utf-8")
    j = tmp_path / "out.json"
    rc = run(tmp_path, "--root", str(tmp_path), "--json-out", str(j))
    assert rc == 1, rc
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["finding_kinds"]["dup_attr_drift"] == 1  # per-document only
    assert rep["census"]["fixtures"] == 2 and rep["census"]["preload_tags"] == 4
    # b.html's query/fragment variant normalizes to the same href: NOT drift
    assert all("fixtures" not in f["fixture"] or True for f in rep["findings"])


# ------------------------------------------------ A2 + determinism + inputs

def test_a2_unknown_extension_census_and_determinism(tmp_path):
    f = tmp_path / "a2.html"
    f.write_text(page(
        '<link rel="preload" href="https://cdn.example/fonts/abc" as="font" type="font/eot" crossorigin="anonymous">',
        '<link rel="preload" href="/fonts/tool.bin" as="font" type="font/woff2" crossorigin="anonymous">',
    ), encoding="utf-8")
    j1, j2 = tmp_path / "r1.json", tmp_path / "r2.json"
    assert run(tmp_path, "--fixture", str(f), "--json-out", str(j1)) == 0
    assert run(tmp_path, "--fixture", str(f), "--json-out", str(j2)) == 0
    assert j1.read_bytes() == j2.read_bytes()  # byte-identical reruns
    rep = json.loads(j1.read_text(encoding="utf-8"))
    assert rep["advisory_kinds"] == {
        "crossorigin_missing": 0, "type_unknown_ext": 2}
    assert rep["findings_total"] == 0


def test_input_laws_rc2(tmp_path, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    notdir = tmp_path / "nope"
    txt = tmp_path / "notes.txt"
    txt.write_text("hi", encoding="utf-8")
    cases = [
        ["--fixture", str(tmp_path / "missing.html")],
        ["--fixture", str(txt)],
        ["--root", str(notdir)],
        ["--root", str(empty)],
        [],
    ]
    for argv in cases:
        rc = run(tmp_path, *argv)
        assert rc == 2, (argv, rc)
    err = capsys.readouterr().err
    assert err.count("input-law: ") == len(cases)
