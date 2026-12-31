#!/usr/bin/env python3
"""test_check_css_custom_properties.py — W207 pins for the CSS custom-property
usage ledger CLI (tools/check_css_custom_properties.py).

34 stdlib pytest pins. tmp_path fixtures only, no dogfood paths, no network,
no clock. Every pin asserts behavior the module docstring promises: the D1-D3
finding laws, the A1-A2 advisories, the measurement laws (comments, strings,
case sensitivity, nesting, per-reference fallbacks, cross-file set semantics),
the exit contract, and the Markdown ledger.
"""
from __future__ import annotations

import importlib.util
import json
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_css_custom_properties.py")


def _load():
    spec = importlib.util.spec_from_file_location("ccp", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ccp = _load()


def css_file(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def audit_text(tmp_path, text, name="s.css"):
    return ccp.audit([css_file(tmp_path, name, text)])


def by_law(env, law):
    return [x for x in env["findings"] + env["advisories"] if x["law"] == law]


def verdict(env, token):
    for t in env["tokens"]:
        if t["token"] == token:
            return t["verdict"]
    return None


def has_token(env, token):
    return any(t["token"] == token for t in env["tokens"])


# --- measurement laws -------------------------------------------------------

def test_declaration_in_root_block_counted_with_depth(tmp_path):
    decls, refs = ccp.scan(":root {\n  --x: 1px;\n}\n")
    assert decls == [("--x", 2, 1)]
    assert refs == []


def test_top_level_declaration_is_a2_advisory(tmp_path):
    env = audit_text(tmp_path, "--x: 1px;\n")
    a2 = by_law(env, "A2_declaration_outside_block")
    assert len(a2) == 1 and a2[0]["line"] == 1


def test_declaration_inside_media_block_is_not_a2(tmp_path):
    env = audit_text(tmp_path,
                     "@media (min-width: 40rem) {\n:root {\n--x: 1px;\n}\n}\n")
    assert by_law(env, "A2_declaration_outside_block") == []


def test_supports_feature_query_counted_as_depth0_approximation(tmp_path):
    env = audit_text(tmp_path, "@supports (--x: 1) {\n.a { color: red; }\n}\n")
    a2 = by_law(env, "A2_declaration_outside_block")
    assert len(a2) == 1  # stated approximation, pinned


def test_commented_var_is_not_a_reference(tmp_path):
    env = audit_text(tmp_path, ".a {/* var(--x) */ color: red;}\n")
    assert not has_token(env, "--x")


def test_commented_declaration_is_not_a_declaration(tmp_path):
    env = audit_text(tmp_path, "/* --x: 1px; */\n.a { color: red; }\n")
    assert not has_token(env, "--x")


def test_string_is_neither_declaration_nor_reference(tmp_path):
    env = audit_text(tmp_path,
                     '.a { content: "--in-string"; color: var("--str"); }\n')
    assert not has_token(env, "--in-string")
    assert not has_token(env, "--str")


def test_case_sensitivity_brand_vs_brand_lower(tmp_path):
    env = audit_text(tmp_path,
                     ":root { --Brand: navy; }\n.a { color: var(--brand); }\n")
    assert verdict(env, "--Brand") == "unused"
    assert verdict(env, "--brand") == "undefined"


def test_whitespace_inside_var_is_tolerated(tmp_path):
    env = audit_text(tmp_path, ".a { color: var( --x , red ); }\n")
    assert verdict(env, "--x") == "undefined-rescued"
    assert by_law(env, "D2_undefined_reference_no_fallback") == []


def test_comma_inside_string_does_not_fake_fallback(tmp_path):
    env = audit_text(tmp_path,
                     '.a { content: var(--x, "a,b"); color: var(--y); }\n')
    assert verdict(env, "--x") == "undefined-rescued"
    assert verdict(env, "--y") == "undefined"


def test_empty_fallback_is_not_a_rescue(tmp_path):
    # MDN: var(--a,) is valid but provides NO value — it resolves to
    # guaranteed-invalid when --a is missing, exactly like an omitted fallback.
    env = audit_text(tmp_path, ".a { color: var(--ghost,); }\n")
    assert verdict(env, "--ghost") == "undefined"
    assert len(by_law(env, "D2_undefined_reference_no_fallback")) == 1
    assert by_law(env, "A1_undefined_reference_with_fallback") == []


def test_unterminated_var_counts_as_reference_no_crash(tmp_path):
    env = audit_text(tmp_path, ".a { color: var(--x\n}\n")
    assert verdict(env, "--x") == "undefined"


def test_empty_value_still_declared(tmp_path):
    env = audit_text(tmp_path,
                     ":root { --x:; }\n.a { color: var(--x); }\n")
    assert verdict(env, "--x") == "ok"


def test_important_value_still_declared(tmp_path):
    env = audit_text(tmp_path,
                     ":root { --x: 1px !important; }\n.a { color: var(--x); }\n")
    assert verdict(env, "--x") == "ok"


def test_line_numbers_are_true(tmp_path):
    env = audit_text(tmp_path, ".a { color: red; }\n.b { margin: 0; }\n"
                     ":root {\n  --x: 1px;\n}\n")
    d1 = by_law(env, "D1_unused_declared_token")
    assert len(d1) == 1 and d1[0]["line"] == 4


# --- laws: findings ----------------------------------------------------------

def test_ok_token_no_findings(tmp_path):
    env = audit_text(tmp_path, ":root { --x: 1px; }\n.a { color: var(--x); }\n")
    assert verdict(env, "--x") == "ok"
    assert env["counts"]["findings"] == 0
    assert env["counts"]["advisories"] == 0


def test_undefined_no_fallback_is_d2(tmp_path):
    env = audit_text(tmp_path, ".a { color: var(--ghost); }\n")
    d2 = by_law(env, "D2_undefined_reference_no_fallback")
    assert len(d2) == 1 and d2[0]["line"] == 1
    assert verdict(env, "--ghost") == "undefined"


def test_undefined_with_fallback_is_a1_not_d2(tmp_path):
    env = audit_text(tmp_path, ".a { color: var(--legacy, #333); }\n")
    assert verdict(env, "--legacy") == "undefined-rescued"
    assert by_law(env, "D2_undefined_reference_no_fallback") == []
    a1 = by_law(env, "A1_undefined_reference_with_fallback")
    assert len(a1) == 1


def test_nested_var_counts_both_references(tmp_path):
    env = audit_text(tmp_path, ".a { outline: var(--g2, var(--g3)); }\n")
    assert verdict(env, "--g2") == "undefined-rescued"   # outer has fallback
    assert verdict(env, "--g3") == "undefined"           # inner: no fallback
    assert len(by_law(env, "D2_undefined_reference_no_fallback")) == 1


def test_duplicate_declaration_is_d3_at_second_line(tmp_path):
    env = audit_text(tmp_path,
                     ":root { --x: 1px; }\n.a { --x: 2px; color: var(--x); }\n")
    assert verdict(env, "--x") == "duplicate"
    d3 = by_law(env, "D3_duplicate_declaration")
    assert len(d3) == 1 and d3[0]["line"] == 2


def test_unused_declaration_is_d1(tmp_path):
    env = audit_text(tmp_path, ":root { --x: 1px; }\n")
    assert verdict(env, "--x") == "unused"
    d1 = by_law(env, "D1_unused_declared_token")
    assert len(d1) == 1 and d1[0]["line"] == 1


def test_all_five_verdicts_reachable(tmp_path):
    env = audit_text(tmp_path,
                     ":root { --ok: 1px; --dup: 1px; --unused: 1px;\n"
                     "          --Brand: navy; }\n"
                     ".a { --dup: 2px; color: var(--ok); background: var(--dup); }\n"
                     ".b { color: var(--ghost); outline: var(--legacy, #333); }\n")
    vs = {t["token"]: t["verdict"] for t in env["tokens"]}
    assert vs["--ok"] == "ok"
    assert vs["--dup"] == "duplicate"
    assert vs["--unused"] == "unused"
    assert vs["--Brand"] == "unused"          # case-sensitive twin
    assert vs["--ghost"] == "undefined"
    assert vs["--legacy"] == "undefined-rescued"


def test_per_reference_fallback_same_line(tmp_path):
    # One token, one line, one fallback ref and one bare ref: the bare ref
    # must still fire D2 and the token must NOT be rescued.
    env = audit_text(tmp_path,
                     ".a { color: var(--g); background: var(--g, #fff); }\n")
    assert verdict(env, "--g") == "undefined"
    assert len(by_law(env, "D2_undefined_reference_no_fallback")) == 1
    assert by_law(env, "A1_undefined_reference_with_fallback") == []


def test_cross_file_declaration_reference_is_ok(tmp_path):
    a = css_file(tmp_path, "a.css", ":root { --shared: 1px; }\n")
    b = css_file(tmp_path, "b.css", ".a { color: var(--shared); }\n")
    env = ccp.audit([a, b])
    t = next(x for x in env["tokens"] if x["token"] == "--shared")
    assert t["verdict"] == "ok"
    assert [d["file"] for d in t["declared_in"]] == [a]
    assert [r["file"] for r in t["referenced_in"]] == [b]


# --- envelope, CLI, rendering -------------------------------------------------

def test_empty_css_is_clean(tmp_path):
    env = audit_text(tmp_path, "")
    assert env["tokens"] == []
    assert env["counts"]["findings"] == 0
    assert env["counts"]["advisories"] == 0


def test_schema_and_counts_keys(tmp_path):
    env = audit_text(tmp_path, ":root { --x: 1px; }\n")
    assert env["schema"] == "l3-portfolio/css-custom-property-audit/v1"
    assert env["tool"] == "tools/check_css_custom_properties.py"
    c = env["counts"]
    assert c["files"] == 1 and c["tokens"] == 1
    assert c["declared_tokens"] == 1 and c["referenced_tokens"] == 0
    assert c["findings"] == len(env["findings"])
    assert c["advisories"] == len(env["advisories"])


def test_determinism_two_runs_identical(tmp_path):
    text = (":root { --b: 1px; --a: 2px; --dead: 3px; }\n"
            ".x { color: var(--b); border: var(--ghost, red); }\n"
            ".y { color: var(--b); }\n")
    p = css_file(tmp_path, "s.css", text)
    e1 = ccp.audit([p])
    e2 = ccp.audit([p])
    assert json.dumps(e1, sort_keys=True) == json.dumps(e2, sort_keys=True)
    laws = [(f["law"], f["line"]) for f in e1["findings"]]
    assert laws == sorted(laws, key=lambda x: (x[0], x[1]))


def test_exit_contract(tmp_path, capsys):
    clean = css_file(tmp_path, "clean.css",
                     ":root { --x: 1px; }\n.a { color: var(--x); }\n")
    dirty = css_file(tmp_path, "dirty.css", ":root { --dead: 1px; }\n")
    assert ccp.main([clean, "--quiet"]) == 0
    assert ccp.main([dirty, "--quiet"]) == 2
    assert ccp.main([str(tmp_path / "missing.css")]) == 1
    assert ccp.main([]) == 1


def test_out_writes_md_and_json(tmp_path, capsys):
    src = css_file(tmp_path, "s.css", ":root { --dead: 1px; }\n")
    out = str(tmp_path / "reports" / "audit.md")
    os.makedirs(os.path.dirname(out))
    rc = ccp.main([src, "--out", out, "--json", "--quiet"])
    assert rc == 2
    md_path = out
    json_path = str(tmp_path / "reports" / "audit.json")
    assert os.path.isfile(md_path) and os.path.isfile(json_path)
    env = json.load(open(json_path, encoding="utf-8"))
    assert env["counts"]["findings"] == 1
    assert "Token ledger" in open(md_path, encoding="utf-8").read()


def test_root_walks_css_only(tmp_path, capsys):
    css_file(tmp_path, "a.css",
             ":root { --x: 1px; }\n.a { color: var(--x); }\n")
    (tmp_path / "b.md").write_text("# hi\n", encoding="utf-8")
    (tmp_path / "c.txt").write_text("x\n", encoding="utf-8")
    rc = ccp.main(["--root", str(tmp_path), "--json", "--quiet"])
    assert rc == 0
    env = json.loads(capsys.readouterr().out)
    assert env["files"] == [str(tmp_path / "a.css")]


def test_md_ledger_and_summary(tmp_path):
    env = audit_text(tmp_path, ":root { --dead: 1px; }\n")
    md = ccp.render_md(env, "Test Audit")
    assert "# Test Audit" in md
    assert "| `--dead` | unused |" in md
    assert "- Findings: 1 | Advisories: 0" in md
    assert "D1_unused_declared_token" in md
    assert "Verdict: FINDINGS" in md


def test_md_clean_says_clean(tmp_path):
    env = audit_text(tmp_path, ":root { --x: 1px; }\n.a { color: var(--x); }\n")
    md = ccp.render_md(env, "Test Audit")
    assert "Verdict: CLEAN" in md
    assert "| ok |" in md


def test_stdlib_only_and_no_clock(tmp_path):
    src = open(TOOL, encoding="utf-8").read()
    for banned in ("datetime", "time.time", "gethostname", "import random"):
        assert banned not in src, banned
    for allowed in ("import argparse", "import json", "import os",
                    "import re", "import sys"):
        assert allowed in src, allowed


def test_example_fixture_plants_exact_laws():
    fixture = os.path.join(HERE, "tools", "css_custom_properties_example.css")
    env = ccp.audit([fixture])
    got = sorted(f["law"] for f in env["findings"])
    assert got == sorted(["D1_unused_declared_token",
                          "D1_unused_declared_token",
                          "D2_undefined_reference_no_fallback",
                          "D2_undefined_reference_no_fallback",
                          "D3_duplicate_declaration"])
    adv = sorted(a["law"] for a in env["advisories"])
    assert adv == sorted(["A1_undefined_reference_with_fallback",
                          "A1_undefined_reference_with_fallback",
                          "A2_declaration_outside_block"])
    toks = {t["token"]: t["verdict"] for t in env["tokens"]}
    assert toks["--dead-token"] == "unused"
    assert toks["--Brand"] == "unused"
    assert toks["--brand"] == "duplicate"
    assert toks["--ghost"] == "undefined"
    assert toks["--unterminated"] == "undefined"
    assert toks["--legacy"] == "undefined-rescued"
    assert toks["--ghost2"] == "undefined-rescued"
    assert toks["--loose"] == "ok"
    assert not has_token(env, "--in-string")
    assert not has_token(env, "--commented-out")
    assert not has_token(env, "--comment-decl")
    assert env["counts"] == {"files": 1, "tokens": 13, "declared_tokens": 9,
                             "referenced_tokens": 11, "findings": 5,
                             "advisories": 3}
