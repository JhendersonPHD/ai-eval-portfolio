#!/usr/bin/env python3
"""test_check_font_family_stacks.py — W314 pins for the CSS font-family stack
auditor CLI (tools/check_font_family_stacks.py).

5 stdlib pytest pins, tmp_path fixtures only, no network, no clock. Cover the
G1-G4 finding laws, A1/A2 advisories, the measurement laws (comments, quotes,
@font-face exclusion, CSS-wide skip, var() fail-open, generic-is-unquoted-only),
the 0/2/1 exit contract, and the Markdown ledger.
"""
from __future__ import annotations

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_font_family_stacks.py")


def _load():
    spec = importlib.util.spec_from_file_location("ccfs", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ccfs = _load()


def _audit(tmp_path, text, **kw):
    p = tmp_path / "s.css"
    p.write_text(text, encoding="utf-8")
    return ccfs.audit([str(p)], **kw)


def _laws(env):
    return sorted(x["law"] for x in env["findings"] + env["advisories"])


def test_finding_laws_g1_g2_g3_g4(tmp_path):
    env = _audit(tmp_path, "\n".join([
        "body { font-family: 'Inter', 'Helvetica Neue'; }",
        "h1 { font-family: Times New Roman, serif; }",
        ".dup { font-family: Arial, Verdana, arial, sans-serif; }",
    ]), max_families=2)
    assert _laws(env) == [
        "G1_missing_generic_fallback",
        "G2_unquoted_multiword_font",
        "G3_excessive_family_count",
        "G4_duplicate_family_name",
    ]
    g1 = env["findings"][0]
    assert g1["line"] == 1  # only body lacks a generic tail
    g2 = [f for f in env["findings"]
          if f["law"] == "G2_unquoted_multiword_font"][0]
    assert g2["line"] == 2  # Times New Roman unquoted multi-identifier


def test_advisories_a1_a2_and_generic_requires_unquoted(tmp_path):
    env = _audit(tmp_path, "\n".join([
        ".early { font-family: Georgia, serif, 'Apple Color Emoji'; }",
        ".themed { font-family: var(--brand-font), system-ui; }",
        ".quoted-generic { font-family: Arial, 'sans-serif'; }",
    ]))
    assert _laws(env) == [
        "A1_generic_not_last", "A2_unanalyzable_var",
        "G1_missing_generic_fallback",
    ]
    g1 = [f for f in env["findings"]
          if f["law"] == "G1_missing_generic_fallback"][0]
    assert g1["line"] == 3  # "sans-serif" quoted is a NAME, not a generic
    # var() stack is unjudged: it appears in the ledger with no laws
    themed = [d for d in env["declarations"] if d["line"] == 2]
    assert themed == []  # A2 rows are advisories only, ledger holds judged ones


def test_measurement_laws_comments_fontface_csswide_quotes(tmp_path):
    env = _audit(tmp_path, "\n".join([
        "@font-face { font-family: GlassThorn Display; }",
        "/* body { font-family: Fake, Broken; } */",
        ".x { font-family: inherit; }",
        ".y { font-family: \"Fira, Mono\", monospace; }",
    ]))
    assert env["counts"]["font_face_descriptors"] == 1  # descriptor excluded
    assert env["counts"]["css_wide_values"] == 1        # inherit skipped
    assert env["findings"] == [] and env["advisories"] == []
    assert _laws(env) == []
    # the comma inside the quote did NOT split: one stack, generic last
    assert env["counts"]["stacks"] == 1
    d = env["declarations"][0]
    assert d["generic"] == "monospace" and d["families"] == 2


def test_cli_exit_contract_and_ledger(tmp_path):
    p = tmp_path / "bad.css"
    p.write_text("a{font-family: Times New Roman}\n", encoding="utf-8")
    clean = tmp_path / "ok.css"
    clean.write_text("a{font-family: Georgia, serif}\n", encoding="utf-8")
    out = tmp_path / "r.md"
    assert ccfs.main([str(clean), "--quiet", "--out", str(out)]) == 0
    rc = ccfs.main([str(p), "--quiet", "--out", str(out)])
    assert rc == 2  # findings move the exit code
    assert "G2_unquoted_multiword_font" in out.read_text(encoding="utf-8")
    j = tmp_path / "r2.md"
    assert ccfs.main([str(p), "--json", "--out", str(j)]) == 2
    envelope = tmp_path / "r2.json"
    assert envelope.exists()  # --out X.md + --json writes X.md and X.json
    env = json.loads(envelope.read_text(encoding="utf-8"))
    assert env["schema"] == ccfs.SCHEMA


def test_example_fixture_ships_every_law():
    ex = os.path.join(HERE, "tools", "font_family_stacks_example.css")
    env = ccfs.audit([ex])
    assert _laws(env) == [
        "A1_generic_not_last", "A2_unanalyzable_var",
        "G1_missing_generic_fallback", "G1_missing_generic_fallback",
        "G2_unquoted_multiword_font", "G3_excessive_family_count",
        "G4_duplicate_family_name",
    ]
    md = ccfs.render_md(env, "example")
    for law in _laws(env):
        assert law in md
