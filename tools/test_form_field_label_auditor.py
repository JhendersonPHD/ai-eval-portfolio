#!/usr/bin/env python3
"""Pins for tools/form_field_label_auditor.py (wave 237).

Pinned laws (test_form_field_label_auditor.py):
  1. CONTROLS = input/select/textarea elements.
  2. LABEL SOURCES (any => labeled): wrapped in <label>; explicit
     <label for=id>; non-empty aria-label; aria-labelledby referencing
     an existing id; non-empty title.
  3. EXEMPT TYPES (hidden/submit/reset/button) labeled iff value
     non-empty; type=image labeled iff alt non-empty.
  4. DUPLICATE-ID: any element id repeated -> {id, count, lines};
     first occurrence canonical; document order preserved.
  5. VERDICT = PASS iff unlabeled == 0 AND duplicate_ids == 0.
  6. census = {controls, labeled, unlabeled, elements_with_ids,
     duplicate_ids, duplicate_occurrences}; rows doc order with
     getpos() line numbers; deterministic (no timestamps).
  7. rc 0/3/4 (--fail-on-verdict)/2; envelope markdown_sha256 over
     the full MD; MD sections "Unlabeled inputs" / "Duplicate IDs".
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from form_field_label_auditor import SCHEMA, run  # noqa: E402


def _write(text: str) -> str:
    fd, path = tempfile.mkstemp(prefix="ffla_pins_", suffix=".html")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _cli(*args: str) -> subprocess.CompletedProcess:
    here = os.path.dirname(os.path.abspath(__file__))
    return subprocess.run(
        [sys.executable, os.path.join(here, "form_field_label_auditor.py"), *args],
        capture_output=True, text=True,
    )


def _env(html: str, title: str | None = None) -> tuple[dict, str]:
    return run(html, title=title)


def test_happy_pass_labeled_form():
    html = (
        '<form><label for="n">N</label><input id="n" type="text">'
        "<label>S<select id='s'><option>a</option></select></label>"
        "</form>"
    )
    env, md = _env(html)
    assert env["verdict"] == "PASS"
    assert env["census"]["controls"] == 2
    assert env["census"]["labeled"] == 2
    assert env["census"]["unlabeled"] == 0
    assert "_none_" in md  # both finding sections empty
    path = _write(html)
    r = _cli(path)
    assert r.returncode == 0, r.stderr
    os.unlink(path)


def test_unlabeled_finding_row_fields():
    env, md = _env('<form>\n  <input type="tel" name="p">\n</form>')
    assert env["verdict"] == "FAIL"
    u = env["unlabeled"]
    assert len(u) == 1
    assert u[0]["tag"] == "input" and u[0]["type"] == "tel" and u[0]["id"] == ""
    assert u[0]["line"] == 2
    assert "| 2 | input | tel | _none_ |" in md


def test_explicit_label_for_labeled():
    env, _ = _env('<form><label for="a">A</label><input id="a"></form>')
    assert env["census"]["unlabeled"] == 0
    env2, _ = _env('<form><label for="b">B</label><input id="a"></form>')
    assert env2["census"]["unlabeled"] == 1  # for points elsewhere


def test_wrapped_label_labeled():
    env, _ = _env("<form><label>Text <input type='text'></label></form>")
    assert env["census"]["unlabeled"] == 0
    env2, _ = _env("<form><label>Text</label><input type='text'></form>")
    assert env2["census"]["unlabeled"] == 1  # closed before control


def test_aria_label_labeled_and_empty_not():
    env, _ = _env('<form><input aria-label="Q"></form>')
    assert env["census"]["unlabeled"] == 0
    env2, _ = _env('<form><input aria-label=""></form>')
    assert env2["census"]["unlabeled"] == 1


def test_aria_labelledby_resolves_or_dangles():
    env, _ = _env('<form><span id="L">Q</span><input aria-labelledby="L"></form>')
    assert env["census"]["unlabeled"] == 0
    env2, _ = _env('<form><input aria-labelledby="MISSING"></form>')
    assert env2["census"]["unlabeled"] == 1


def test_title_fallback_labeled():
    env, _ = _env('<form><input title="Help"></form>')
    assert env["census"]["unlabeled"] == 0
    env2, _ = _env('<form><input title="   "></form>')
    assert env2["census"]["unlabeled"] == 1


def test_exempt_types_value_law():
    html = (
        '<form>'
        '<input type="submit" value="S">'
        '<input type="submit">'
        '<input type="hidden" value="t">'
        '<button type="button">B</button>'
        '<input type="reset" value="R">'
        "</form>"
    )
    env, _ = _env(html)
    # submit-with-value, hidden, reset labeled; empty submit unlabeled.
    # <button> is NOT a control tag (input/select/textarea only).
    assert env["census"]["controls"] == 4
    assert env["census"]["unlabeled"] == 1
    assert env["unlabeled"][0]["type"] == "submit"


def test_image_alt_law():
    env, _ = _env('<form><input type="image" alt="Go"></form>')
    assert env["census"]["unlabeled"] == 0
    env2, _ = _env('<form><input type="image" src="x.png"></form>')
    assert env2["census"]["unlabeled"] == 1


def test_duplicate_id_finding():
    html = '<form><input id="a"><div id="dup">1</div><span id="dup">2</span></form>'
    env, md = _env(html)
    assert env["verdict"] == "FAIL"
    d = env["duplicate_ids"]
    assert len(d) == 1 and d[0]["id"] == "dup"
    assert d[0]["count"] == 2 and d[0]["lines"] == [1, 1]  # single-line document
    assert env["census"]["duplicate_ids"] == 1
    assert env["census"]["duplicate_occurrences"] == 2
    assert "| dup | 2 | 1, 1 |" in md


def test_duplicate_id_non_control_elements():
    html = "<div><p id='x'>a</p><section id='x'>b</section></div>"
    env, _ = _env(html)
    assert env["census"]["controls"] == 0
    assert env["census"]["elements_with_ids"] == 1
    assert env["census"]["duplicate_ids"] == 1
    assert env["duplicate_ids"][0]["lines"] == [1, 1]
    assert env["verdict"] == "FAIL"  # dup alone fails the verdict


def test_select_textarea_findings():
    env, _ = _env("<form><select></select><textarea></textarea></form>")
    assert env["census"]["controls"] == 2
    tags = [u["tag"] for u in env["unlabeled"]]
    assert tags == ["select", "textarea"]  # document order
    assert env["unlabeled"][1]["type"] == "text"  # default type in envelope


def test_envelope_sha_and_rc_gates():
    html = '<form><input type="tel"></form>'
    path = _write(html)
    out = path + ".md"
    r = _cli(path, "--out", out, "--json")
    assert r.returncode == 3
    env = json.loads(r.stdout)
    disk = open(out, "rb").read()
    assert env["markdown_sha256"] == hashlib.sha256(disk).hexdigest()
    assert env["schema"] == SCHEMA
    r4 = _cli(path, "--out", out, "--json", "--fail-on-verdict")
    assert r4.returncode == 4
    good = _write('<form><input title="t"></form>')
    assert _cli(good).returncode == 0
    os.unlink(path)
    os.unlink(out)
    os.unlink(good)


def test_determinism_and_row_order():
    html = (
        "<form>"
        '<input type="tel" name="a">'
        '<input type="url" name="b">'
        '<div id="d">1</div><div id="d">2</div><div id="d">3</div>'
        "</form>"
    )
    env1, md1 = _env(html)
    env2, md2 = _env(html)
    assert env1 == env2 and md1 == md2
    lines = [u["line"] for u in env1["unlabeled"]]
    assert lines == sorted(lines) and len(lines) == 2
    assert env1["duplicate_ids"][0]["lines"] == [1, 1, 1]


def test_example_fixture_matches_records():
    here = os.path.dirname(os.path.abspath(__file__))
    text = open(
        os.path.join(here, "form_field_label_auditor_example.html"), encoding="utf-8"
    ).read()
    env, _ = _env(text)
    c = env["census"]
    assert c == {
        "controls": 9, "labeled": 6, "unlabeled": 3,
        "elements_with_ids": 4, "duplicate_ids": 1, "duplicate_occurrences": 2,
    }
    assert [(u["line"], u["tag"], u["type"], u["id"]) for u in env["unlabeled"]] == [
        (9, "input", "tel", ""),
        (15, "textarea", "text", ""),
        (16, "input", "image", ""),
    ]
    assert env["duplicate_ids"] == [
        {"id": "dup-panel", "count": 2, "lines": [19, 20]}
    ]
    assert env["verdict"] == "FAIL"
    path = _write(text)
    assert _cli(path).returncode == 3
    os.unlink(path)


def test_census_fields_exact():
    env, _ = _env(
        '<form><input id="a"><label for="b">B</label><input id="b">'
        '<p id="z">1</p><p id="z">2</p></form>'
    )
    c = env["census"]
    assert set(c) == {
        "controls", "labeled", "unlabeled", "elements_with_ids",
        "duplicate_ids", "duplicate_occurrences",
    }
    assert c["controls"] == 2 and c["labeled"] == 1 and c["unlabeled"] == 1
    assert c["elements_with_ids"] == 3  # a, b, z (unique ids)
    assert c["duplicate_occurrences"] == 2
    assert c["labeled"] == c["controls"] - c["unlabeled"]


def test_md_sections_and_escaping():
    env, md = _env('<form><input id="a|b"><p id="a|b">x</p></form>', title='<b>T</b>')
    assert md.startswith("# &lt;b&gt;T&lt;/b&gt;")
    assert "## Unlabeled inputs" in md and "## Duplicate IDs" in md
    assert "a&#124;b" in md  # pipe escaped in table cell
    assert env["title"] == "<b>T</b>"
    clean_env, clean_md = _env("<form><input title='t'></form>")
    assert clean_md.count("_none_") == 2  # both sections empty
    assert clean_env["markdown_sha256"] == hashlib.sha256(
        clean_md.encode("utf-8")
    ).hexdigest()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print("%d passed" % len(tests))
