#!/usr/bin/env python3
"""test_build_csp_policy.py — targeted unit tests for build_csp_policy.py.

Covers the 14 laws of the CSP policy builder CLI: schema, directive/name/
source validation, unquoted-keyword fail-open, empty sources with boolean
exemption, duplicate first-wins, input order, header assembly, markdown
escaping, strict-mode warnings, rc law (0/1/2), --out byte-parity, --json
payload shape, and determinism (no clock).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
CLI = TOOLS / "build_csp_policy.py"


def _load():
    spec = importlib.util.spec_from_file_location("build_csp_policy", CLI)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bcp = _load()


def make_spec(directives, **extra):
    spec = {"schema": bcp.SCHEMA, "site": "test-site", "directives": directives}
    spec.update(extra)
    return spec


STRICT_CLEAN = make_spec(
    [
        {"name": "default-src", "sources": ["'self'"]},
        {"name": "script-src", "sources": ["'self'"]},
        {"name": "style-src", "sources": ["'self'"]},
        {"name": "img-src", "sources": ["'self'", "data:"]},
        {"name": "object-src", "sources": ["'none'"]},
        {"name": "frame-ancestors", "sources": ["'none'"]},
        {"name": "base-uri", "sources": ["'self'"]},
        {"name": "form-action", "sources": ["'self'"]},
        {"name": "upgrade-insecure-requests", "sources": []},
    ],
    strict=True,
)


# --- law 1: schema -----------------------------------------------------------


def test_schema_mismatch_rc2():
    with pytest.raises(bcp.SpecError, match="schema"):
        bcp.build_policy({"schema": "other/v1", "directives": [{"name": "default-src", "sources": ["'self'"]}]})


def test_schema_missing_rc2():
    with pytest.raises(bcp.SpecError):
        bcp.build_policy({"directives": []})


def test_non_dict_spec_rc2():
    with pytest.raises(bcp.SpecError, match="expected a JSON object"):
        bcp.build_policy(["default-src"])


# --- law 2: directive count --------------------------------------------------


def test_zero_directives_rc2():
    with pytest.raises(bcp.SpecError, match="1..40"):
        bcp.build_policy(make_spec([]))


def test_forty_one_directives_rc2():
    entries = [{"name": "default-src", "sources": ["'self'"]}] * 40
    entries.append({"name": "img-src", "sources": ["'self'"]})
    # 40 default-src duplicates still parse; count law fires at 41
    with pytest.raises(bcp.SpecError, match="1..40"):
        bcp.build_policy(make_spec(entries))


def test_exactly_forty_ok():
    entries = [{"name": "default-src", "sources": ["'self'"]}] + [
        {"name": "img-src", "sources": ["'self'"]}
    ] * 39
    state = bcp.build_policy(make_spec(entries))
    assert state["counts"]["directives"] == 40


# --- law 3: known names ------------------------------------------------------


def test_unknown_directive_violation():
    state = bcp.build_policy(make_spec([{"name": "src-attr", "sources": ["'self'"]}]))
    kinds = {f["kind"] for f in state["findings"]}
    assert "unknown_directive" in kinds
    assert state["counts"]["violations"] == 1


def test_all_known_names_accepted():
    entries = [{"name": n, "sources": ["'self'"]} for n in sorted(bcp.KNOWN_DIRECTIVES)]
    entries = entries[: bcp.MAX_DIRECTIVES]
    state = bcp.build_policy(make_spec(entries))
    assert state["counts"]["violations"] == 0


def test_empty_name_rc2():
    with pytest.raises(bcp.SpecError, match="non-empty string"):
        bcp.build_policy(make_spec([{"name": "  ", "sources": ["'self'"]}]))


def test_pair_form_accepted():
    state = bcp.build_policy(make_spec([["default-src", ["'self'"]]]))
    assert state["header"] == "default-src 'self'"


# --- law 4: source syntax ----------------------------------------------------


@pytest.mark.parametrize(
    "source",
    ["'self'", "'none'", "'unsafe-inline'", "'nonce-abc123'", "'sha256-Abc='", "data:", "https:",
     "*.example.com", "example.com", "example.com:8443", "example.com/x", "*", "blob:"],
)
def test_valid_sources(source):
    state = bcp.build_policy(make_spec([{"name": "img-src", "sources": [source]}]))
    assert state["counts"]["violations"] == 0


@pytest.mark.parametrize("source", ["SELF", "self'", "'self", "ex ample.com", "-bad", "", "nope!"])
def test_bad_sources(source):
    state = bcp.build_policy(make_spec([{"name": "img-src", "sources": [source]}]))
    kinds = [f["kind"] for f in state["findings"] if f["directive"] == "img-src"]
    assert "bad_source" in kinds


# --- law 5: unquoted keywords ------------------------------------------------


@pytest.mark.parametrize("kw", ["self", "none", "unsafe-inline", "unsafe-eval", "unsafe-hashes", "strict-dynamic"])
def test_unquoted_keyword_violation(kw):
    state = bcp.build_policy(make_spec([{"name": "script-src", "sources": [kw]}]))
    assert "unquoted_keyword" in {f["kind"] for f in state["findings"]}


def test_quoted_keyword_no_violation():
    state = bcp.build_policy(make_spec([{"name": "script-src", "sources": ["'self'"]}]))
    assert "unquoted_keyword" not in {f["kind"] for f in state["findings"]}


# --- law 6: empty sources ----------------------------------------------------


def test_empty_sources_violation():
    state = bcp.build_policy(make_spec([{"name": "default-src", "sources": []}]))
    assert "empty_sources" in {f["kind"] for f in state["findings"]}


@pytest.mark.parametrize("boolean", ["upgrade-insecure-requests", "block-all-mixed-content"])
def test_boolean_directives_exempt(boolean):
    state = bcp.build_policy(make_spec([{"name": boolean, "sources": []}]))
    assert "empty_sources" not in {f["kind"] for f in state["findings"]}
    assert state["header"] == boolean


# --- law 7: duplicates, first wins -------------------------------------------


def test_duplicate_first_wins_and_dropped():
    state = bcp.build_policy(
        make_spec(
            [
                {"name": "default-src", "sources": ["'self'"]},
                {"name": "default-src", "sources": ["*"]},
            ]
        )
    )
    kinds = {f["kind"] for f in state["findings"]}
    assert "duplicate_directive" in kinds
    assert state["header"] == "default-src 'self'"
    assert len(state["directives"]) == 2
    assert [d["emitted"] for d in state["directives"]] == [True, False]

def test_input_order_preserved():
    state = bcp.build_policy(
        make_spec(
            [
                {"name": "img-src", "sources": ["'self'"]},
                {"name": "default-src", "sources": ["'self'"]},
                {"name": "font-src", "sources": ["'self'"]},
            ]
        )
    )
    names = [d["name"] for d in state["directives"]]
    assert names == ["img-src", "default-src", "font-src"]
    assert state["header"].startswith("img-src 'self'; default-src")


def test_dict_form_preserves_insertion_order():
    spec = {"schema": bcp.SCHEMA, "directives": {"font-src": ["'self'"], "img-src": ["'self'"]}}
    state = bcp.build_policy(spec)
    names = [d["name"] for d in state["directives"]]
    assert names == ["font-src", "img-src"]


# --- law 9: header assembly --------------------------------------------------


def test_header_join_law():
    state = bcp.build_policy(
        make_spec(
            [
                {"name": "default-src", "sources": ["'self'"]},
                {"name": "img-src", "sources": ["'self'", "data:", "*.cdn.example"]},
            ]
        )
    )
    assert state["header"] == "default-src 'self'; img-src 'self' data: *.cdn.example"


def test_header_no_trailing_space_for_boolean_mix():
    state = bcp.build_policy(
        make_spec(
            [
                {"name": "block-all-mixed-content", "sources": []},
                {"name": "base-uri", "sources": ["'self'"]},
            ]
        )
    )
    assert state["header"] == "block-all-mixed-content; base-uri 'self'"


# --- law 11: strict warnings -------------------------------------------------


def test_strict_missing_frame_ancestors_and_base_uri():
    state = bcp.build_policy(make_spec([{"name": "default-src", "sources": ["'self'"]}], strict=True))
    kinds = {f["kind"] for f in state["findings"]}
    assert {"missing_frame_ancestors", "missing_base_uri"} <= kinds


def test_strict_unsafe_script_keyword_warns():
    state = bcp.build_policy(
        make_spec([{"name": "script-src", "sources": ["'self'", "'unsafe-inline'"]}], strict=True)
    )
    assert "unsafe_script_keyword" in {f["kind"] for f in state["findings"]}


def test_strict_object_src_not_none_warns():
    state = bcp.build_policy(
        make_spec([{"name": "object-src", "sources": ["'self'"]}], strict=True)
    )
    assert "object_src_not_none" in {f["kind"] for f in state["findings"]}


def test_strict_wildcard_and_http_warn():
    state = bcp.build_policy(
        make_spec([{"name": "img-src", "sources": ["*", "https://cdn.example", "http://a.example"]}], strict=True)
    )
    kinds = {f["kind"] for f in state["findings"]}
    assert {"wildcard_source", "http_source"} <= kinds


def test_strict_clean_policy_has_no_warnings():
    state = bcp.build_policy(STRICT_CLEAN)
    assert state["counts"]["warnings"] == 0
    assert state["counts"]["violations"] == 0


def test_force_strict_flag_matches_spec_strict():
    spec = make_spec([{"name": "default-src", "sources": ["'self'"]}])
    a = bcp.build_policy(spec, force_strict=True)
    b = bcp.build_policy(dict(spec, strict=True))
    assert a["strict"] and b["strict"]
    assert a["counts"] == b["counts"]


def test_non_strict_emits_no_strict_warnings():
    state = bcp.build_policy(make_spec([{"name": "img-src", "sources": ["*"]}]))
    kinds = {f["kind"] for f in state["findings"]}
    assert "wildcard_source" not in kinds


# --- law 12/13/14: CLI, rc, --out, --json ------------------------------------


def _run(*extra, spec_text=None, spec_path=None):
    if spec_path is None:
        spec_path = "-"
    cmd = [sys.executable, str(CLI), str(spec_path), *extra]
    proc = subprocess.run(cmd, capture_output=True, text=True, input=spec_text if spec_text is not None else "")
    return proc


def test_cli_clean_rc0(tmp_path):
    proc = _run("--format", "header", spec_text=json.dumps(STRICT_CLEAN))
    assert proc.returncode == 0
    assert proc.stdout.startswith("default-src 'self';")


def test_cli_violation_rc1(tmp_path):
    proc = _run("--format", "header", spec_text=json.dumps(make_spec([{"name": "img-src", "sources": ["nope!"]}])) )
    assert proc.returncode == 1
    assert proc.stdout.strip() == "img-src nope!"  # header mode still emits, rc carries the verdict
    proc2 = _run("--json", spec_text=json.dumps(make_spec([{"name": "img-src", "sources": ["nope!"]}])) )
    assert proc2.returncode == 1
    assert json.loads(proc2.stdout)["counts"]["violations"] == 1


def test_cli_bad_json_rc2():
    proc = _run(spec_text="{not json")
    assert proc.returncode == 2
    assert "invalid JSON" in proc.stderr


def test_cli_missing_file_rc2(tmp_path):
    proc = _run(spec_path=str(tmp_path / "absent.json"))
    assert proc.returncode == 2


def test_cli_empty_input_rc2():
    proc = _run(spec_text="   ")
    assert proc.returncode == 2


def test_cli_md_render(tmp_path):
    proc = _run(spec_text=json.dumps(STRICT_CLEAN))
    assert proc.returncode == 0
    assert "# test-site CSP policy" in proc.stdout
    assert "## Content-Security-Policy header" in proc.stdout
    assert "_schema l3-portfolio/csp-policy/v1" in proc.stdout


def test_cli_txt_render_no_pipes(tmp_path):
    proc = _run("--format", "txt", spec_text=json.dumps(make_spec([{"name": "img-src", "sources": ["'self'"]}], strict=True)))
    assert proc.returncode == 0
    assert "Content-Security-Policy header:" in proc.stdout
    assert "|" not in proc.stdout  # txt format never uses pipes
    assert "Findings:" in proc.stdout


def test_cli_pipe_escaping(tmp_path):
    spec = make_spec([{"name": "img-src", "sources": ["'self'"], "note": "a|b\nc"}])
    proc = _run(spec_text=json.dumps(spec))
    assert "a\\|b c" in proc.stdout  # markdown cell escape law


def test_cli_out_writes_and_matches_stdout(tmp_path):
    out = tmp_path / "nested" / "csp.md"
    proc = _run("--out", str(out), spec_text=json.dumps(STRICT_CLEAN))
    assert proc.returncode == 0
    stdout_proc = _run(spec_text=json.dumps(STRICT_CLEAN))
    assert out.read_text() == stdout_proc.stdout
    assert out.stat().st_size > 0


def test_cli_strict_flag_forces_strict(tmp_path):
    spec = make_spec([{"name": "default-src", "sources": ["'self'"]}])
    proc = _run("--strict", "--json", spec_text=json.dumps(spec))
    assert json.loads(proc.stdout)["strict"] is True


def test_cli_title_override(tmp_path):
    proc = _run("--title", "Custom Title", spec_text=json.dumps(STRICT_CLEAN))
    assert proc.stdout.startswith("# Custom Title")


def test_cli_json_payload_schema(tmp_path):
    proc = _run("--json", spec_text=json.dumps(STRICT_CLEAN))
    body = json.loads(proc.stdout)
    assert body["schema"] == "l3-portfolio/csp-policy/payload/v1"
    assert body["counts"] == {"directives": 9, "violations": 0, "warnings": 0}
    assert isinstance(body["directives"], list) and len(body["directives"]) == 9


# --- determinism -------------------------------------------------------------


def test_determinism_no_clock():
    spec_text = json.dumps(make_spec([{"name": "img-src", "sources": ["'self'", "data:"]}], strict=True))
    a = _run(spec_text=spec_text).stdout
    b = _run(spec_text=spec_text).stdout
    assert a == b


def test_no_timestamp_leak():
    for fmt in ("md", "txt", "header"):
        proc = _run("--format", fmt, spec_text=json.dumps(STRICT_CLEAN))
        for token in ("2026", "UTC", "generated"):
            assert token not in proc.stdout


# --- fixture (the committed example) -----------------------------------------


def test_example_fixture_ships_clean_and_strict():
    fixture = json.loads((TOOLS / "csp_policy_example.json").read_text())
    state = bcp.build_policy(fixture)
    assert state["counts"]["violations"] == 0
    assert state["counts"]["warnings"] == 0
    assert state["strict"] is True
    assert state["header"].startswith("default-src 'self'")
    assert "frame-ancestors 'none'" in state["header"]


def test_example_fixture_dogfood_matches(tmp_path):
    dogfood = TOOLS.parent / "runs" / "csp-policy" / "csp_policy.md"
    fixture = TOOLS / "csp_policy_example.json"
    state = bcp.build_policy(json.loads(fixture.read_text()))
    assert dogfood.read_text() == bcp.render_md(state)


def test_cli_on_fixture_rc0():
    proc = subprocess.run(
        [sys.executable, str(CLI), str(TOOLS / "csp_policy_example.json"), "--format", "header"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert proc.stdout.startswith("default-src 'self'; script-src 'self';")
    assert proc.stdout.endswith("\n")
