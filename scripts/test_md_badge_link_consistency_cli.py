#!/usr/bin/env python3
"""Offline pytest pins for md_badge_link_consistency_cli.py (Wave 476).

Fixtures are tiny tmp_path trees only — no repo data, no network, no clock.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import md_badge_link_consistency_cli as M  # noqa: E402

S = "https://img.shields.io/badge/"


def kinds(findings):
    return sorted(f["kind"] for f in findings)


# ---------- strip_fences ----------

def test_strip_fences_blanks_body_keeps_lines():
    text = "before\n```\n![x](" + S + "a-b-blue.svg)](t)\n```\nafter\n"
    out = M.strip_fences(text)
    assert out.split("\n")[0] == "before"
    assert out.split("\n")[3] == ""          # fence body blanked
    assert out.split("\n")[4] == "after"
    assert len(out.split("\n")) == len(text.split("\n"))
    assert M.audit_doc("d.md", out) == []     # suppressed badge finds nothing


# ---------- validate_static / check_color ----------

def test_validate_static_clean_split():
    assert M.validate_static("license-MIT-10b981.svg") == ("license", "MIT", "10b981")


def test_validate_static_escapes_decoded():
    assert M.validate_static("CI--Status-100__25-blue") == ("CI-Status", "100_25", "blue")
    assert M.validate_static("label-space~-ok-blue") == ("label", "space_ok", "blue")


def test_validate_static_unescaped_dash_is_b3():
    kind, detail, third = M.validate_static("CI-Status-passing-blue.svg")
    assert kind == "B3" and third is None
    assert "4 segments" in detail


def test_check_color_forms():
    assert M.check_color("blue") and M.check_color("blueviolet")
    assert M.check_color("0ea5e9") and M.check_color("#fff") and M.check_color("%2310b981")
    assert not M.check_color("notacolor") and not M.check_color("gggggg") and not M.check_color("")


# ---------- audit_doc per law ----------

def test_clean_canonical_row_no_findings():
    line = "[![Version](" + S + "version-v0.1.0-0ea5e9.svg)](pyproject.toml)"
    assert M.audit_doc("ok.md", line + "\n") == []


def test_b1_empty_wrapper_target():
    doc = "[![v](" + S + "a-b-blue.svg)]()"
    fs = M.audit_doc("d.md", doc)
    assert kinds(fs) == ["B1"]
    assert fs[0]["severity"] == "SEVERE" and fs[0]["line"] == 1


def test_b2_unclosed_opener_and_stray_closer():
    assert kinds(M.audit_doc("d.md", "[![v](" + S + "a-b-blue.svg)")) == ["B2"]
    assert kinds(M.audit_doc("d.md", "![v](" + S + "a-b-blue.svg)](docs)")) == ["B2"]


def test_b3_unescaped_dash_in_label():
    doc = "[![v](" + S + "CI-Status-passing-blue.svg)](docs)"
    fs = M.audit_doc("d.md", doc)
    assert kinds(fs) == ["B3"]


def test_b4_invalid_color():
    doc = "[![v](" + S + "python-3.9-nothex.svg)](docs)"
    assert kinds(M.audit_doc("d.md", doc)) == ["B4"]


def test_b5_bare_badge_alongside_wrapped():
    doc = ("[![a](" + S + "x-y-blue.svg)](t)\n"
           "![b](" + S + "p-q-green.svg)\n")
    fs = M.audit_doc("d.md", doc)
    assert kinds(fs) == ["B5"] and fs[0]["line"] == 2
    # alone, a bare badge is NOT a finding (page has no wrapped convention)
    assert kinds(M.audit_doc("d.md", "![b](" + S + "p-q-green.svg)\n")) == []


def test_b6_extension_style_scheme_drift():
    doc = ("[![a](" + S + "x-y-blue.svg)](t)\n"
           "[![b](" + S + "p-q-green)](u)\n")
    assert kinds(M.audit_doc("d.md", doc)) == ["B6"]
    doc2 = ("[![a](" + S + "x-y-blue?style=flat-square.svg)](t)\n"
            "[![b](" + S + "p-q-green.svg)](u)\n")
    assert kinds(M.audit_doc("d.md", doc2)) == ["B6"]
    doc3 = ("[![a](//img.shields.io/badge/x-y-blue)](t)\n"
            "[![b](" + S + "p-q-green)](u)\n")
    assert kinds(M.audit_doc("d.md", doc3)) == ["B6"]


def test_b7_duplicate_label_message_drift():
    doc = ("[![v](" + S + "version-v0.1.0-0ea5e9.svg)](a)\n"
           "[![v](" + S + "version-v0.4.0-0ea5e9.svg)](b)\n")
    fs = M.audit_doc("d.md", doc)
    assert kinds(fs) == ["B7"] and "version" in fs[0]["detail"]


def test_b8_empty_alt():
    doc = "[![](" + S + "a-b-blue.svg)](t)"
    fs = M.audit_doc("d.md", doc)
    assert kinds(fs) == ["B8"] and fs[0]["severity"] == "ADVISORY"


def test_non_shields_images_ignored():
    doc = "![chart](../runs/x/chart.svg)\n[![a](https://example.com/b.svg)](t)\n"
    assert M.audit_doc("d.md", doc) == []


def test_fenced_badge_suppressed_end_to_end():
    doc = "reference:\n```\n[![v](" + S + "CI-Status-bad-blue.svg)]()\n```\n"
    assert M.audit_doc("d.md", M.strip_fences(doc)) == []


# ---------- collect_findings / main ----------

def _tree(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "good.md").write_text(
        "[![v](" + S + "version-v1.0.0-blue.svg)](t)\n", encoding="utf-8")
    (tmp_path / "bad.md").write_text(
        "[![v](" + S + "CI-Status-x-blue.svg)]()\n", encoding="utf-8")


def test_collect_findings_counts_and_determinism(tmp_path):
    _tree(tmp_path)
    f1, s1 = M.collect_findings(tmp_path)
    f2, s2 = M.collect_findings(tmp_path)
    assert s1["files_scanned"] == 2
    assert s1["counts"]["B1"] == 1 and s1["counts"]["B3"] == 1
    assert s1["severe"] == 2 and s1["findings"] == 2
    # sorted by (file, line, col, kind): bad.md precedes docs/good.md
    assert [f["file"] for f in f1] == ["bad.md", "bad.md"]
    assert json.dumps(f1, sort_keys=True) == json.dumps(f2, sort_keys=True)
    assert json.dumps(s1, sort_keys=True) == json.dumps(s2, sort_keys=True)


def test_main_exit_codes(tmp_path, capsys):
    _tree(tmp_path)
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert M.main(["--root", str(tmp_path), "--md", str(md), "--json", str(js)]) == 1
    assert "2 SEVERE / 0 ADVISORY" in capsys.readouterr().out
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "c.md").write_text("[![v](" + S + "a-b-blue.svg)](t)\n", encoding="utf-8")
    assert M.main(["--root", str(clean), "--md", str(md), "--json", str(js), "--quiet"]) == 0
    assert M.main(["--root", str(tmp_path / "nope"), "--md", str(md), "--json", str(js)]) == 2
    adv = tmp_path / "adv"
    adv.mkdir()
    (adv / "a.md").write_text("[![v](" + S + "a-b-blue.svg)](t)\n![w](" + S + "c-d-green.svg)\n", encoding="utf-8")
    base = ["--root", str(adv), "--md", str(md), "--json", str(js), "--quiet"]
    assert M.main(base) == 0
    assert M.main(base + ["--advisory-as-error"]) == 1
    assert json.loads(js.read_text())["stats"]["schema"] == M.SCHEMA_ID
