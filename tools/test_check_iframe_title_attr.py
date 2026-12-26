#!/usr/bin/env python3
"""W371 (mm4) — targeted unit tests for check_iframe_title_attr.py.

Each FAIL law (I1-I4) and advisory (A1-A3) is exercised with an exact
assertion, plus the exemption/scope boundaries and the CLI contract.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_iframe_title_attr as mod  # noqa: E402

TOOL = HERE / "check_iframe_title_attr.py"


def laws(html: str, **kw) -> list[str]:
    return [f["law"] for f in mod.audit_text(html, **kw)]


def one(html: str, law: str, **kw) -> dict:
    hits = [f for f in mod.audit_text(html, **kw) if f["law"] == law]
    assert len(hits) == 1, f"{law} expected once, got {hits}"
    return hits[0]


# ---------------------------------------------------------------- clean docs

def test_clean_title_only():
    assert laws('<iframe src="d.html" title="Latency histogram"></iframe>') == []


def test_clean_with_sandbox():
    assert laws('<iframe src="https://x.example/e" title="Demo player" '
                'sandbox="allow-scripts"></iframe>') == []


def test_clean_relative_src_no_sandbox_is_not_external():
    assert laws('<iframe src="media/deep-dive.html" title="Deep dive"></iframe>') == []


def test_clean_sandbox_empty_means_max_restriction():
    assert laws('<iframe src="a" title="Chart" sandbox></iframe>') == []


# ------------------------------------------------------------------------ I1

def test_i1_missing_title():
    f = one('<iframe src="deep.html"></iframe>', "I1")
    assert f["kind"] == "no_title_attr"


def test_i1_two_untitled_frames():
    assert laws('<iframe src="a"></iframe><iframe src="b"></iframe>') == ["I1", "I1"]


# ------------------------------------------------------------------------ I2

def test_i2_empty_title():
    assert one('<iframe src="a" title=""></iframe>', "I2")["kind"] == "empty_title"


def test_i2_whitespace_and_nbsp_title():
    assert one('<iframe src="a" title="  &nbsp; "></iframe>', "I2")[
        "kind"] == "empty_title"


# ------------------------------------------------------------------------ I3

def test_i3_duplicate_title():
    html = ('<iframe src="a" title="Deep dive"></iframe>'
            '<iframe src="b" title="deep   DIVE"></iframe>')
    hits = [f for f in mod.audit_text(html) if f["law"] == "I3"]
    assert len(hits) == 2, hits
    assert "2 iframes" in hits[0]["detail"]


def test_i3_distinct_titles_clean():
    html = ('<iframe src="a" title="Deep dive: latency"></iframe>'
            '<iframe src="b" title="Deep dive: cost"></iframe>')
    assert laws(html) == []


def test_i3_placeholder_duplicates_still_reported():
    html = ('<iframe src="a" title="video"></iframe>'
            '<iframe src="b" title="Video"></iframe>')
    assert sorted(laws(html)) == ["A1", "A1", "I3", "I3"]


# ------------------------------------------------------------------------ I4

def test_i4_scripts_plus_same_origin():
    f = one('<iframe src="x" title="T" '
            'sandbox="allow-scripts allow-same-origin"></iframe>', "I4")
    assert "remove its own sandbox" in f["detail"]


def test_i4_case_insensitive_tokens():
    assert "I4" in laws('<iframe src="x" title="T" '
                        'sandbox="ALLOW-SCRIPTS Allow-Same-Origin"></iframe>')


def test_i4_each_token_alone_is_clean():
    assert laws('<iframe src="x" title="T" sandbox="allow-scripts"></iframe>') == []
    assert laws('<iframe src="x" title="T" sandbox="allow-same-origin"></iframe>') == []


# ------------------------------------------------------------------ advisories

def test_a1_placeholder_title():
    assert one('<iframe src="a" title="iframe"></iframe>', "A1")[
        "kind"] == "placeholder_title"


def test_a1_url_title():
    assert one('<iframe src="a" title="https://x.example/e"></iframe>', "A1")[
        "kind"] == "placeholder_title"


def test_a1_src_filename_title():
    assert one('<iframe src="/media/deep-dive.html" title="Deep-Dive.html"></iframe>',
               "A1")["kind"] == "placeholder_title"


def test_a2_unsandboxed_external():
    f = one('<iframe src="https://player.example/v/1" title="Demo"></iframe>', "A2")
    assert "player.example" in f["detail"]


def test_a2_protocol_relative_counts():
    assert "A2" in laws('<iframe src="//cdn.example/e" title="Demo"></iframe>')


def test_a2_same_origin_host_opt_out():
    html = '<iframe src="https://jonathonhendersonphd.com/x" title="Demo"></iframe>'
    assert laws(html) == ["A2"]                      # default: unknown host
    assert laws(html, same_origin_hosts=frozenset({"jonathonhendersonphd.com"})) == []


def test_a3_unknown_sandbox_token():
    f = one('<iframe src="a" title="T" sandbox="allow-script allow-forms"></iframe>',
            "A3")
    assert "allow-script" in f["detail"]


def test_a3_known_tokens_only():
    assert laws('<iframe src="a" title="T" '
                'sandbox="allow-forms allow-popups allow-presentation"></iframe>') == []


# --------------------------------------------------------------- exemptions

def test_hidden_iframe_exempt_from_title_laws():
    html = '<iframe src="a" aria-hidden="true"></iframe>'
    assert laws(html) == []


def test_hidden_attr_exempt():
    assert laws('<iframe src="a" hidden></iframe>') == []


def test_presentation_role_exempt():
    assert laws('<iframe src="a" role="presentation"></iframe>') == []


def test_hidden_iframe_still_sandbox_audited():
    html = ('<iframe src="x" aria-hidden="true" '
            'sandbox="allow-scripts allow-same-origin"></iframe>')
    assert laws(html) == ["I4"]


def test_iframe_inside_script_ignored():
    assert laws('<script>var s = \'<iframe src="a"></iframe>\';</script>') == []


def test_iframe_inside_template_ignored():
    assert laws('<template><iframe src="a"></iframe></template>') == []


def test_frame_ancestor_elements_not_audited():
    assert laws('<video src="a.webm"></video><object data="a"></object>') == []


def test_line_numbers_are_source_lines():
    html = '<p>x</p>\n\n<iframe src="a"></iframe>\n'
    assert one(html, "I1")["line"] == 3


def test_finding_order_deterministic():
    html = ('<iframe src="a" title="T" sandbox="allow-scripts allow-same-origin"></iframe>'
            '<iframe src="b"></iframe>')
    first = mod.audit_text(html)
    assert first == mod.audit_text(html)
    assert [f["law"] for f in first] == ["I1", "I4"]  # same line -> law order


# ---------------------------------------------------------------------- CLI

def _run(args):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True)


def test_cli_rc0_on_clean(tmp_path):
    d = tmp_path / "a.html"
    d.write_text('<iframe src="a" title="Latency chart"></iframe>', encoding="utf-8")
    r = _run([str(d)])
    assert r.returncode == 0, r.stdout


def test_cli_rc1_and_json_schema(tmp_path):
    d = tmp_path / "a.html"
    d.write_text('<iframe src="a"></iframe>', encoding="utf-8")
    r = _run([str(d), "--format", "json"])
    assert r.returncode == 1
    rep = json.loads(r.stdout)
    assert rep["schema"] == "l3-portfolio/check-iframe-title-attr/v1"
    assert rep["census"]["i1"] == 1
    assert rep["census"]["iframes_total"] == 1
    assert rep["findings"][0]["law"] == "I1"


def test_cli_advisory_only_is_rc0(tmp_path):
    d = tmp_path / "a.html"
    d.write_text('<iframe src="a" title="video"></iframe>', encoding="utf-8")
    r = _run([str(d), "--format", "json"])
    assert r.returncode == 0
    assert json.loads(r.stdout)["census"]["advisories"] == 1


def test_cli_rc2_missing_path(tmp_path):
    r = _run([str(tmp_path / "nope.html")])
    assert r.returncode == 2
    assert "no such file" in r.stderr


def test_cli_dir_expansion_quiet_out(tmp_path):
    sub = tmp_path / "site"
    sub.mkdir()
    (sub / "x.html").write_text('<iframe src="a"></iframe>', encoding="utf-8")
    (sub / "y.htm").write_text('<iframe src="b" title="Chart"></iframe>',
                               encoding="utf-8")
    (sub / "z.txt").write_text('<iframe src="c"></iframe>', encoding="utf-8")
    out = tmp_path / "rep.md"
    r = _run([str(sub), "--quiet", "--out", str(out)])
    assert r.returncode == 1
    assert r.stdout == ""
    txt = out.read_text(encoding="utf-8")
    assert "x.html" in txt and "y.htm" not in txt and "z.txt" not in txt
    assert "| I1 missing title | 1 |" in txt


def test_cli_same_origin_host_flag(tmp_path):
    d = tmp_path / "a.html"
    d.write_text('<iframe src="https://jonathonhendersonphd.com/x" title="Dive"></iframe>',
                 encoding="utf-8")
    assert _run([str(d)]).returncode == 0
    r = _run([str(d), "--format", "json",
              "--same-origin-host", "jonathonhendersonphd.com"])
    assert json.loads(r.stdout)["census"]["advisories"] == 0


def test_cli_deterministic(tmp_path):
    d = tmp_path / "a.html"
    d.write_text('<iframe src="a"></iframe><iframe src="b" title="v"></iframe>',
                 encoding="utf-8")
    a = _run([str(d), "--format", "json"]).stdout
    b = _run([str(d), "--format", "json"]).stdout
    assert a == b


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
