#!/usr/bin/env python3
"""test_check_css_custom_props_w343.py — 23 pins for check_css_custom_props.py.

Laws under test (see the tool docstring):
  * ```css fenced blocks AND bare ``` fences are scanned (info-string first
    word, case-insensitive; bare = token-sheet law, w343-2); other info words
    (js/text/sh/json...) and ~~~ fences ignored
  * CSS comments /* ... */ stripped before matching; line numbers stay exact
  * definitions = `--name:`; references = every `var(--name` occurrence,
    INCLUDING fallbacks and nested vars; a fallback never rescues undefined
  * tokens CASE-SENSITIVE; scope PER FILE; findings PER TOKEN at the first
    line, sorted by (line, token)
  * exit codes 0 clean / 2 findings / 1 CLI misuse or IO; NO CLOCK; --out parity
Run:  python3 -m pytest ops/qa/test_check_css_custom_props_w343.py -q
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_css_custom_props.py"
FIXTURE = HERE / "css_props_fixture"
GOOD = str(FIXTURE / "good.md")
BAD = str(FIXTURE / "bad.md")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_css_custom_props", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CCP = _load_module()


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True,
        text=True,
    )


def _check(text: str) -> dict:
    return CCP.check_file("fixture.md", text)


# ---------------------------------------------------------------- fixture laws

def test_bad_fixture_rc_and_finding_lines():
    proc = _run(BAD)
    assert proc.returncode == 2, proc.stderr
    out = proc.stdout
    assert "line 6 -> --unused-one" in out
    assert "line 10 -> --pad" in out
    assert "line 12 -> --missing-fallback" in out
    assert out.count("  - line ") == 3


def test_good_fixture_clean():
    proc = _run(GOOD)
    assert proc.returncode == 0, proc.stderr
    assert "- unused: none" in proc.stdout
    assert "- undefined: none" in proc.stdout
    assert "CLEAN" in proc.stdout


def test_fixture_totals_exact():
    result = _check(Path(BAD).read_text(encoding="utf-8"))
    assert result["definitions"] == 2  # --brand, --unused-one (comment stripped)
    assert result["references"] == 3  # --pad, --brand, --missing-fallback
    assert result["unused"] == [{"token": "--unused-one", "line": 6}]
    assert result["undefined"] == [
        {"token": "--pad", "line": 10},
        {"token": "--missing-fallback", "line": 12},
    ]


def test_commented_definition_and_reference_never_count():
    result = _check(
        "```css\n:root { /* --ghost: 1px; */ }\n.a { color: var(--ghost2); }\n```\n"
    )
    assert result["definitions"] == 0
    assert result["unused"] == []
    assert result["undefined"] == [{"token": "--ghost2", "line": 3}]


def test_multiline_comment_strips_with_exact_linenos():
    result = _check(
        "```css\n:root {\n/* start\n--in-comment: 1px;\nend */\n--real: var(--x);\n}\n```\n"
    )
    assert result["definitions"] == 1
    assert result["unused"] == [{"token": "--real", "line": 6}]
    assert result["undefined"] == [{"token": "--x", "line": 6}]


def test_case_sensitive_tokens():
    result = _check(
        "```css\n:root { --Color: red; }\n.a { color: var(--color); }\n```\n"
    )
    assert result["unused"] == [{"token": "--Color", "line": 2}]
    assert result["unused"] != result["undefined"]
    assert result["undefined"] == [{"token": "--color", "line": 3}]


def test_fallback_counts_as_reference_but_never_rescues():
    result = _check(
        "```css\n:root { --brand: red; }\n"
        ".a { color: var(--brand, blue); border: var(--nope, 1px); }\n```\n"
    )
    assert result["unused"] == []  # --brand referenced via fallback
    assert result["undefined"] == [{"token": "--nope", "line": 3}]


def test_nested_var_references_both_tokens():
    result = _check("```css\n.a { color: var(--a, var(--b)); }\n```\n")
    assert result["undefined"] == [
        {"token": "--a", "line": 2},
        {"token": "--b", "line": 2},
    ]


def test_non_css_fences_and_prose_ignored():
    result = _check(
        "Prose --prose: 1px and var(--prose2).\n"
        "```js\nvar(--js);\n```\n"
        "```CSS\n:root { --upper: 1px; }\n.a { color: var(--upper); }\n```\n"
    )
    assert result["definitions"] == 1  # only the ```CSS block (info case-insensitive)
    assert result["references"] == 1
    assert result["unused"] == []
    assert result["undefined"] == []


def test_tilde_fence_ignored():
    result = _check("~~~css\n:root { --tilde: 1px; }\n~~~\n")
    assert result["definitions"] == 0
    assert result["css_lines"] == 0


def test_unclosed_fence_scans_to_eof():
    result = _check("```css\n:root { --open: 1px; }\n")
    assert result["definitions"] == 1
    assert result["unused"] == [{"token": "--open", "line": 2}]


def test_duplicate_definitions_deduped_but_counted():
    result = _check(
        "```css\n:root { --dup: 1px; }\n.b { --dup: 2px; color: var(--dup); }\n```\n"
    )
    assert result["definitions"] == 2
    assert result["unused"] == []


def test_self_reference_counts_as_reference():
    result = _check("```css\n:root { --loop: var(--loop); }\n```\n")
    assert result["unused"] == []
    assert result["undefined"] == []


def test_per_file_scope_cross_file_never_rescues():
    a = _check("```css\n:root { --shared: 1px; }\n```\n")
    b = _check("```css\n.x { color: var(--shared); }\n```\n")
    assert a["unused"] == [{"token": "--shared", "line": 2}]
    assert b["undefined"] == [{"token": "--shared", "line": 2}]


def test_findings_sorted_by_line_then_token():
    result = _check(
        "```css\n:root { --zeta: 1px; --alpha: 2px; }\n"
        ".a { color: var(--omega); border: var(--beta); }\n```\n"
    )
    assert [f["token"] for f in result["unused"]] == ["--alpha", "--zeta"]
    assert [f["token"] for f in result["undefined"]] == ["--beta", "--omega"]


# ------------------------------------------------------------------ CLI laws

def test_cli_report_totals_and_verdict():
    proc = _run(BAD)
    out = proc.stdout
    assert "- custom-property definitions: 2" in out
    assert "- var() references: 3" in out
    assert "- unused (defined, never referenced): 1" in out
    assert "- undefined (referenced, never defined): 2" in out
    assert "FINDINGS — 1 unused + 2 undefined" in out
    assert "schema: l3-portfolio/check-css-custom-props/v1" in out


def test_cli_json_payload_schema_and_totals():
    proc = _run("--json", BAD)
    assert proc.returncode == 2, proc.stderr
    body = proc.stdout
    idx = body.rindex("\n{\n")  # payload is appended last; sort_keys puts "files" first
    payload = json.loads(body[idx + 1 :])
    assert payload["schema"] == "l3-portfolio/check-css-custom-props/v1"
    assert payload["totals"] == {
        "definitions": 2,
        "files": 1,
        "references": 3,
        "undefined": 2,
        "unused": 1,
    }


def test_cli_byte_determinism_and_out_parity(tmp_path):
    proc_a = _run(BAD)
    proc_b = _run(BAD)
    assert proc_a.stdout == proc_b.stdout
    out_file = tmp_path / "report.md"
    proc = _run("--out", str(out_file), BAD)
    assert out_file.read_text(encoding="utf-8") == proc.stdout


def test_cli_unreadable_file_rc1(tmp_path):
    missing = str(tmp_path / "nope.md")
    proc = _run(missing)
    assert proc.returncode == 1
    assert missing in proc.stderr


def test_cli_misuse_rc1():
    proc = _run()
    assert proc.returncode == 1


def test_cli_multi_file_order_preserved():
    proc = _run(GOOD, BAD)
    out = proc.stdout
    assert out.index("### %s" % GOOD) < out.index("### %s" % BAD)
    assert proc.returncode == 2


def test_cli_empty_md_clean(tmp_path):
    empty = tmp_path / "empty.md"
    empty.write_text("", encoding="utf-8")
    proc = _run(str(empty))
    assert proc.returncode == 0
    assert "CLEAN" in proc.stdout


def test_bare_fence_is_css_candidate():
    """w343-2 law: a bare ``` fence counts as css (token-sheet convention)."""
    res = _check(
        "# t\n\n```\n--sheet-token: 4px;\n.box { margin: var(--sheet-token); }\n```\n"
    )
    assert res["definitions"] == 1
    assert res["references"] == 1
    assert res["unused"] == [] and res["undefined"] == []
    # bare-fence def resolves a css-fence reference (same file, any fence kind)
    res2 = _check(
        "```\n--sheet-token: 4px;\n```\n\n"
        "```css\n.box { margin: var(--sheet-token); }\n```\n"
    )
    assert res2["undefined"] == []
    proc = _run(GOOD)
    assert proc.returncode == 0, proc.stdout  # good.md stays CLEAN with its bare block
