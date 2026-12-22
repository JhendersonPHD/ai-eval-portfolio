#!/usr/bin/env python3
"""test_case_study_digest.py — Wave 92 pins for tools/case_study_digest.py.

Laws under test (module docstring of the tool is the contract):
title/abstract/metrics/links extraction priority, card + digest rendering,
CLI rc law 0/1/2, --json payload, --out byte-identity, determinism.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "case_study_digest.py"
FIXTURE = ROOT / "case_study_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("case_study_digest", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


csd = _load()


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def _write(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


# ---------------------------------------------------------------- module ---
def test_tool_exists_and_loads():
    assert TOOL.is_file()
    assert callable(csd.main)


def test_default_digest_title():
    assert csd.DEFAULT_DIGEST_TITLE == "Case-Study Digest"


def test_collapse_whitespace():
    assert csd._collapse("  a\n\t b   c  ") == "a b c"


def test_md_escape_brackets_and_backslash():
    assert csd._md_escape("a[b]\\c") == "a\\[b\\]\\\\c"


# ------------------------------------------------------------- extract -----
def test_fixture_title_h1_nested_span_entity():
    card = csd.extract(FIXTURE)
    assert card["title"] == "RAE Eval Harness & Judge Calibration"


def test_fixture_abstract_meta_beats_first_p():
    card = csd.extract(FIXTURE)
    assert card["abstract"].startswith("Recruiter-ready sample case study:")
    assert "must LOSE" not in card["abstract"]


def test_fixture_dl_metrics_ordered():
    card = csd.extract(FIXTURE)
    keys = [k for k, _ in card["metrics"]]
    assert keys == ["Judge disagreement", "p95 latency",
                    "Golden-set coverage"]
    assert card["metrics"][0][1] == "-38% vs baseline rubric"


def test_fixture_orphan_dt_skipped():
    card = csd.extract(FIXTURE)
    assert all(k != "Orphan metric" for k, _ in card["metrics"])


def test_fixture_links_order_skip_dedup():
    card = csd.extract(FIXTURE)
    hrefs = [h for _, h in card["links"]]
    assert hrefs == ["runs/rae-eval/results.json",
                     "https://example.com/report[draft]"]


def test_fixture_source_is_basename():
    assert csd.extract(FIXTURE)["source"] == "case_study_example.html"


def test_title_fallback_title_tag(tmp_path):
    p = _write(tmp_path, "t1.html",
               "<title>My   Case\nStudy</title><p>x</p>")
    assert csd.extract(p)["title"] == "My Case Study"


def test_title_fallback_stem(tmp_path):
    p = _write(tmp_path, "no-title-here.html", "<body>plain</body>")
    assert csd.extract(p)["title"] == "no-title-here"


def test_abstract_fallback_first_p(tmp_path):
    p = _write(tmp_path, "t2.html", "<h1>H</h1><p>Lead one.</p><p>Lead two.</p>")
    assert csd.extract(p)["abstract"] == "Lead one."


def test_abstract_empty_when_no_meta_no_p(tmp_path):
    p = _write(tmp_path, "t3.html", "<h1>H</h1><div>div text</div>")
    assert csd.extract(p)["abstract"] == ""


def test_entity_conversion_in_meta(tmp_path):
    p = _write(tmp_path, "t4.html",
               '<meta name="description" content="a &amp; b &#8212; c">')
    assert csd.extract(p)["abstract"] == "a & b \u2014 c"


def test_metrics_table_law(tmp_path):
    p = _write(tmp_path, "t5.html", """
    <table class="metrics">
      <tr><th>Cost</th><td>$1</td><td>all-in</td></tr>
      <tr><td>Single cell row</td></tr>
      <tr><td>Rows</td><td>2</td><td>3</td></tr>
    </table>""")
    assert csd.extract(p)["metrics"] == [
        ("Cost", "$1 \u2014 all-in"), ("Rows", "2 \u2014 3")]


def test_metrics_list_law(tmp_path):
    p = _write(tmp_path, "t6.html",
               '<ul class="metrics"><li>Alpha</li><li>Beta</li></ul>')
    assert csd.extract(p)["metrics"] == [("", "Alpha"), ("", "Beta")]


def test_metrics_priority_dl_over_table_over_list(tmp_path):
    p = _write(tmp_path, "t7.html", """
    <dl><dt>K</dt><dd>V</dd></dl>
    <table class="metrics"><tr><td>K2</td><td>V2</td></tr></table>
    <ul class="metrics"><li>V3</li></ul>""")
    assert csd.extract(p)["metrics"] == [("K", "V")]


def test_non_metrics_table_ignored(tmp_path):
    p = _write(tmp_path, "t8.html",
               '<table class="cw"><tr><td>A</td><td>B</td></tr></table>')
    assert csd.extract(p)["metrics"] == []


def test_malformed_html_tolerated(tmp_path):
    p = _write(tmp_path, "t9.html",
               "<h1>Broken<div><p>unclosed<table><tr><td>x</td>")
    card = csd.extract(p)
    assert card["title"] == "Broken"  # h1 captured despite malformed tail
    assert isinstance(card["links"], list)


def test_link_brackets_escaped_in_render(tmp_path):
    p = _write(tmp_path, "t10.html",
               '<a href="u">Bracketed [x]</a>')
    md = csd.render_digest([csd.extract(p)])
    assert "- [Bracketed \\[x\\]](u)" in md


# --------------------------------------------------------------- render ----
def test_card_header_and_source():
    card = {"source": "s.html", "title": "T", "abstract": "A",
            "metrics": [("K", "V")], "links": [("txt", "h")]}
    md = csd.render_card(card)
    lines = md.splitlines()
    assert lines[0] == "## T"
    assert lines[2] == "*Source: s.html*"


def test_card_omits_empty_sections():
    md = csd.render_card({"source": "s.html", "title": "T", "abstract": "",
                          "metrics": [], "links": []})
    assert "Key metrics" not in md and "Links" not in md
    assert md == "## T\n\n*Source: s.html*"


def test_card_metric_and_link_rendering():
    md = csd.render_card({"source": "s.html", "title": "T", "abstract": "",
                          "metrics": [("K", "V"), ("", "Kv")],
                          "links": [("txt", "h")]})
    assert "- **K**: V" in md
    assert "- Kv" in md
    assert "- [txt](h)" in md


def test_digest_header_line():
    md = csd.render_digest([])
    assert md.splitlines()[0] == "# Case-Study Digest"
    assert md.splitlines()[2] == (
        "*0 studies \u2014 generated offline by tools/case_study_digest.py*")
    assert md.endswith("\n")


def test_digest_singular_study():
    md = csd.render_digest([{"source": "s.html", "title": "T",
                             "abstract": "", "metrics": [], "links": []}])
    assert "*1 study \u2014" in md


def test_cards_joined_with_hr():
    def mk(t):
        return {"source": "s.html", "title": t, "abstract": "",
                "metrics": [], "links": []}
    md = csd.render_digest([mk("A"), mk("B")])
    assert "\n\n---\n\n" in md
    assert md.index("## A") < md.index("---") < md.index("## B")


def test_title_override():
    md = csd.render_digest([], title="Recruiter Pack")
    assert md.splitlines()[0] == "# Recruiter Pack"


def test_digest_deterministic_no_clock():
    cards = [{"source": "s.html", "title": "T", "abstract": "A",
              "metrics": [("K", "V")], "links": [("x", "y")]}]
    assert csd.render_digest(cards) == csd.render_digest(cards)


# ------------------------------------------------------------------ CLI ----
def test_cli_zero_inputs_rc2(tmp_path):
    r = _run("--out", str(tmp_path / "d.md"))
    assert r.returncode == 2
    assert "*0 studies" in (tmp_path / "d.md").read_text()


def test_cli_zero_inputs_json(tmp_path):
    r = _run("--json")
    assert r.returncode == 2
    assert json.loads(r.stdout) == {"inputs": [], "n_cards": 0, "cards": []}


def test_cli_single_file_stdout_rc0():
    r = _run(str(FIXTURE))
    assert r.returncode == 0
    assert r.stdout.startswith("# Case-Study Digest")
    assert "## RAE Eval Harness & Judge Calibration" in r.stdout


def test_cli_out_byte_identical_to_stdout():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "d.md"
        r = _run(str(FIXTURE), "--out", str(out))
        assert r.returncode == 0
        assert r.stdout == ""
        assert out.read_text() == _run(str(FIXTURE)).stdout


def test_cli_json_payload_shape(tmp_path):
    r = _run(str(FIXTURE), "--json")
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    assert payload["inputs"] == [str(FIXTURE)]
    assert payload["n_cards"] == 1
    card = payload["cards"][0]
    assert card["title"] == "RAE Eval Harness & Judge Calibration"
    assert len(card["metrics"]) == 3
    assert len(card["links"]) == 2
    assert "# Case-Study Digest" not in r.stdout  # json suppresses digest


def test_cli_bad_extension_rc1(tmp_path):
    p = _write(tmp_path, "x.md", "# md")
    r = _run(str(p))
    assert r.returncode == 1
    assert "not an .html/.htm input" in r.stderr


def test_cli_missing_file_rc1(tmp_path):
    r = _run(str(tmp_path / "ghost.html"))
    assert r.returncode == 1
    assert "ghost.html" in r.stderr


def test_cli_non_utf8_rc1(tmp_path):
    p = tmp_path / "bad.html"
    p.write_bytes(b"<h1>\xff\xfe</h1>")
    r = _run(str(p))
    assert r.returncode == 1
    assert "not valid UTF-8" in r.stderr


def test_cli_htm_and_uppercase_extension(tmp_path):
    a = _write(tmp_path, "a.htm", "<h1>A</h1>")
    b = tmp_path / "b.HTML"
    b.write_text("<h1>B</h1>", encoding="utf-8")
    r = _run(str(a), str(b), "--json")
    assert r.returncode == 0
    assert json.loads(r.stdout)["n_cards"] == 2


def test_cli_bundle_fixture_end_to_end(tmp_path):
    out = tmp_path / "digest.md"
    r = _run(str(FIXTURE), "--out", str(out),
             "--title", "Wave 92 Sample Pack")
    assert r.returncode == 0
    md = out.read_text()
    assert md.splitlines()[0] == "# Wave 92 Sample Pack"
    assert "## RAE Eval Harness & Judge Calibration" in md
    assert "- **Judge disagreement**: -38% vs baseline rubric" in md
    assert "- [Results JSON](runs/rae-eval/results.json)" in md
    assert "*Source: case_study_example.html*" in md


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))