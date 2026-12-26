#!/usr/bin/env python3
"""Tests for tools/portfolio_rel_noopener_cli.py (Wave 388).

Pure tmp_path fixtures, offline, no clock, no network, no site/ writes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
CLI = TOOLS / "portfolio_rel_noopener_cli.py"
EXAMPLES = TOOLS / "portfolio_rel_noopener_examples"
sys.path.insert(0, str(TOOLS))
import portfolio_rel_noopener_cli as cli  # noqa: E402

HEAD = "<!doctype html><html><head><title>t</title></head><body>"
TAIL = "</body></html>"


def page(tmp_path: Path, body: str, name: str = "p.html") -> Path:
    p = tmp_path / name
    p.write_text(HEAD + "\n" + body + "\n" + TAIL, encoding="utf-8")
    return p


def laws(findings):
    return Counter(f["law"] for f in findings)


# ---------------------------------------------------------------- R1 rel dup


def test_r1_rel_dup_fail_open(tmp_path):
    """Browser keeps rel='opener' (first); dict-last sees a guard."""
    p = page(tmp_path, '<a href="https://x.example" target="_blank" '
                       'rel="opener" rel="noopener">Docs</a>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R1"] == 1
    d = res["findings"][0]["detail"]
    assert "FAIL-OPEN" in d and "live window.opener" in d
    assert res["census"]["dup_attrs"] == 1


def test_r1_rel_dup_false_positive(tmp_path):
    """Browser severs (rel='noopener' first); dict-last sees no guard."""
    p = page(tmp_path, '<a href="https://x.example" target="_blank" '
                       'rel="noopener noreferrer" rel="nofollow">P</a>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R1"] == 1
    assert "FALSE POSITIVE" in res["findings"][0]["detail"]


def test_r1_rel_dup_on_inert_target_silent(tmp_path):
    """No context -> no verdict to flip: W107 N-laws keep the values."""
    p = page(tmp_path, '<a href="notes.html" target="_self" '
                       'rel="opener" rel="noopener">n</a>')
    res = cli.run([str(p)], [])
    assert res["findings"] == []
    assert res["census"]["dup_attrs"] == 1  # counted, never fired


def test_r1_identical_rel_dup_silent(tmp_path):
    """Same value twice changes nothing."""
    p = page(tmp_path, '<a href="https://x.example" target="_blank" '
                       'rel="noopener" rel="noopener">n</a>')
    res = cli.run([str(p)], [])
    assert res["findings"] == []


def test_r1_target_dup_fail_open(tmp_path):
    """Browser opens _blank (first); dict-last reads _self as inert."""
    p = page(tmp_path, '<a href="https://x.example" target="_blank" '
                       'target="_self">n</a>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R1"] == 1
    assert "inert (W107 FAIL-OPEN)" in res["findings"][0]["detail"]


def test_r1_target_dup_false_positive(tmp_path):
    p = page(tmp_path, '<a href="https://x.example" target="_self" '
                       'target="_blank" rel="noopener">n</a>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R1"] == 1
    assert "FALSE POSITIVE" in res["findings"][0]["detail"]


def test_r1_identical_target_dup_silent(tmp_path):
    p = page(tmp_path, '<a href="https://x.example" target="_blank" '
                       'target="_blank" rel="noopener">n</a>')
    res = cli.run([str(p)], [])
    assert res["findings"] == []


def test_r1_case_insensitive_keyword_and_attr(tmp_path):
    """Upper-case REL=/target=_BLANK still normalises like the browser."""
    p = page(tmp_path, '<a href="https://x.example" target="_BLANK" '
                       'REL="noopener" rel="opener">n</a>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R1"] == 1
    assert "FALSE POSITIVE" in res["findings"][0]["detail"]


def test_r1_dups_counted_on_all_context_tags(tmp_path):
    p = page(tmp_path,
             '<form action="/a" method="post" target="_blank" target="_self">'
             '</form><base href="/" target="_blank" rel="opener" rel="noopener">')
    res = cli.run([str(p)], [])
    assert res["census"]["dup_attrs"] == 2
    assert res["census"]["context_tags"] == 2


# ---------------------------------------------------------------- R2 formtarget


def test_r2_button_formtarget_blank(tmp_path):
    p = page(tmp_path, '<button type="submit" formaction="https://ext.example"'
                       ' formtarget="_blank">Go</button>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R2"] == 1
    assert "rel is invalid on this element" in res["findings"][0]["detail"]


def test_r2_input_named_formtarget(tmp_path):
    """Named target REUSES an auxiliary context: no opener reset on reuse."""
    p = page(tmp_path, '<form action="/x"><input type="submit" '
                       'formtarget="sharedpay"></form>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R2"] == 1
    assert res["findings"][0]["law"] == "R2"


def test_r2_inert_formtarget_silent_but_counted(tmp_path):
    p = page(tmp_path,
             '<button formtarget="_self">a</button>'
             '<input type="submit" formtarget="_top">b</input>'
             '<input type="submit" formtarget="   ">c</input>')
    res = cli.run([str(p)], [])
    assert res["findings"] == []
    assert res["census"]["formtarget_attrs"] == 3


# ---------------------------------------------------------------- R3 handlers


def test_r3_window_open_unguarded(tmp_path):
    p = page(tmp_path, '<a href="#" onclick="window.open('
                       "'https://popup.example')\">P</a>")
    res = cli.run([str(p)], [])
    assert res["by_law"]["R3"] == 1
    assert "anchor target=_blank only" in res["findings"][0]["detail"]


def test_r3_window_open_with_feature_string_silent(tmp_path):
    p = page(tmp_path, '<a href="#" onclick="window.open('
                       "'https://x.example', '_blank', 'noopener')\">P</a>")
    res = cli.run([str(p)], [])
    assert res["findings"] == []
    assert res["census"]["on_attrs"] == 1


def test_r3_entity_encoded_handler_is_visible(tmp_path):
    """The gap raw-line scanners miss: &#x77;indow.open decodes to window.open."""
    p = page(tmp_path, '<button type="button" onclick="&#x77;indow.open('
                       "'https://enc.example')\">E</button>")
    res = cli.run([str(p)], [])
    assert res["by_law"]["R3"] == 1
    assert "entity-encoded" in res["findings"][0]["detail"]


def test_r3_blank_assignment_without_token(tmp_path):
    p = page(tmp_path, '<a href="#" onclick="document.querySelector('
                       "'.ext').target = '_blank'\">D</a>")
    res = cli.run([str(p)], [])
    assert res["by_law"]["R3"] == 1
    assert "_blank" in res["findings"][0]["detail"]


def test_r3_blank_assignment_with_safe_token_silent(tmp_path):
    p = page(tmp_path, '<a href="#" onclick="el.target = '
                       "'_blank'; /* noreferrer */\">D</a>")
    res = cli.run([str(p)], [])
    assert res["findings"] == []


def test_r3_script_body_stays_raw_text(tmp_path):
    """html.parser hands script content to handle_data: injected shapes inside
    JS strings are NOT tags (W223 owns that axis) — zero double-counting, and
    only the real tag outside the script is seen."""
    p = page(tmp_path, '<script>var s = \'onclick="window.open('
                       "https://y.example)'; var b = '<button "
                       'formtarget="_blank">fake</button>\';</script>'
                       '<button type="button">real</button>')
    res = cli.run([str(p)], [])
    assert res["findings"] == []
    assert res["census"]["on_attrs"] == 0
    assert res["census"]["formtarget_attrs"] == 0  # the fake one is text


# ---------------------------------------------------------------- R4 inert rel


def test_r4_span_noreferrer(tmp_path):
    p = page(tmp_path, '<span rel="noreferrer">badge</span>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R4"] == 1
    assert "does nothing" in res["findings"][0]["detail"]


def test_r4_valid_element_silent(tmp_path):
    p = page(tmp_path, '<a href="https://x.example" target="_blank" '
                       'rel="noopener">ok</a>'
                       '<link rel="stylesheet" href="s.css">')
    res = cli.run([str(p)], [])
    assert res["findings"] == []


def test_r4_non_security_rel_silent(tmp_path):
    p = page(tmp_path, '<span rel="prefetch">x</span><div rel="author">y</div>')
    res = cli.run([str(p)], [])
    assert res["findings"] == []


def test_r4_inert_target_called_out(tmp_path):
    p = page(tmp_path, '<iframe src="https://e.example" rel="noopener" '
                       'target="_blank"></iframe>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R4"] == 1
    assert "target='_blank' is inert on this element too" in res["findings"][0]["detail"]


def test_r4_uses_browser_first_read(tmp_path):
    """dict-LAST 'stylesheet' must not mask browser-FIRST 'opener'."""
    p = page(tmp_path, '<span rel="opener" rel="stylesheet">x</span>')
    res = cli.run([str(p)], [])
    assert res["by_law"]["R4"] == 1


# ---------------------------------------------------------------- aggregate


def test_dirty_example_fires_every_law(tmp_path):
    res = cli.run([str(EXAMPLES / "dirty.html")], [])
    assert res["by_law"] == {"R1": 2, "R2": 2, "R3": 3, "R4": 2}
    assert len(res["findings"]) == 9


def test_clean_example_zero_findings(tmp_path):
    res = cli.run([str(EXAMPLES / "clean.html")], [])
    assert res["findings"] == []
    assert res["by_law"] == {"R1": 0, "R2": 0, "R3": 0, "R4": 0}
    c = res["census"]
    assert c["pages_scanned"] == 1 and c["dup_attrs"] == 0
    assert c["ctx_guarded"] == 2 and c["ctx_creating"] == 2


def test_findings_sorted_and_deterministic(tmp_path):
    ps = [str(page(tmp_path, '<a href="#" onclick="window.open('
                             "'https://a.example')\">1</a>", "a.html")),
          str(page(tmp_path, '<span rel="noopener">2</span>', "b.html"))]
    first = None
    for _ in range(3):
        res = cli.run(ps, [])
        blob = json.dumps(res, sort_keys=True)
        if first is None:
            first = blob
        assert blob == first
    keys = [(f["page"], f["law"]) for f in res["findings"]]
    assert keys == sorted(keys)


def test_duplicate_input_paths_deduped(tmp_path):
    p = str(page(tmp_path, '<span rel="noopener">x</span>'))
    res = cli.run([p, p], [])
    assert res["census"]["pages_scanned"] == 1
    assert len(res["findings"]) == 1


def test_root_walks_and_reports_relative_pages(tmp_path):
    sub = tmp_path / "site" / "deep"
    sub.mkdir(parents=True)
    page(sub, '<a href="#" onclick="window.open('
              "'https://x.example')\">1</a>", "d.html")
    (sub / "notes.txt").write_text("not html", encoding="utf-8")
    res = cli.run([], [str(tmp_path / "site")])
    assert res["census"]["pages_scanned"] == 1
    assert res["findings"][0]["page"] == "deep/d.html"


def test_schema_metadata_present(tmp_path):
    res = cli.run([str(EXAMPLES / "clean.html")], [])
    assert res["schema_version"] == "l3-portfolio/rel-noopener-effect/v1"
    assert res["tool"] == "portfolio_rel_noopener_cli"
    assert set(res["by_law"]) == {"R1", "R2", "R3", "R4"}


# ---------------------------------------------------------------- CLI contract


def test_cli_clean_exit_zero():
    r = subprocess.run([sys.executable, str(CLI),
                        "--fixture", str(EXAMPLES / "clean.html")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "findings=0" in r.stdout


def test_cli_dirty_exit_one():
    r = subprocess.run([sys.executable, str(CLI),
                        "--fixture", str(EXAMPLES / "dirty.html")],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stderr
    assert "R1" in r.stdout and "R4" in r.stdout


def test_cli_json_format_and_json_out(tmp_path):
    out = tmp_path / "res.json"
    r = subprocess.run([sys.executable, str(CLI),
                        "--fixture", str(EXAMPLES / "dirty.html"),
                        "--format", "json", "--json-out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stderr
    via_stdout = json.loads(r.stdout)
    via_file = json.loads(out.read_text(encoding="utf-8"))
    assert via_stdout == via_file
    assert via_stdout["by_law"]["R2"] == 2


def test_cli_no_inputs_exit_two():
    r = subprocess.run([sys.executable, str(CLI)], capture_output=True, text=True)
    assert r.returncode == 2
    assert "at least one --fixture" in r.stderr


def test_cli_bad_extension_exit_two(tmp_path):
    p = tmp_path / "x.txt"
    p.write_text("<a target='_blank'>x</a>", encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI), "--fixture", str(p)],
                       capture_output=True, text=True)
    assert r.returncode == 2
    assert "extension" in r.stderr


def test_cli_missing_fixture_exit_two(tmp_path):
    r = subprocess.run([sys.executable, str(CLI),
                        "--fixture", str(tmp_path / "gone.html")],
                       capture_output=True, text=True)
    assert r.returncode == 2
    assert "not a file" in r.stderr


def test_cli_missing_root_exit_two(tmp_path):
    r = subprocess.run([sys.executable, str(CLI),
                        "--root", str(tmp_path / "nodir")],
                       capture_output=True, text=True)
    assert r.returncode == 2
    assert "not a directory" in r.stderr


def test_main_returns_same_codes_as_run(tmp_path):
    assert cli.main(["--fixture", str(EXAMPLES / "clean.html")]) == 0
    assert cli.main(["--fixture", str(EXAMPLES / "dirty.html")]) == 1
