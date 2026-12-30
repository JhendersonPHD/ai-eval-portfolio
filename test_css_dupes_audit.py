#!/usr/bin/env python3
"""test_css_dupes_audit.py — W344 pin suite for scripts/check_css_dupes.py.

Pins the D1 (unused custom property), D2 (duplicate selector block) and A1
(cross-file duplicate block advisory) laws, the comment/case/whitespace
precedence rules, the @media-inclusive grouping semantics (stylelint
no-duplicate-selectors), read-error tolerance, determinism, ordering, the
JSON schema surface, the MD report emission, and the rc laws (0/1/2).
Fixtures are tiny tmp_path trees only — no dogfood paths.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_css_dupes", ROOT / "scripts" / "check_css_dupes.py")
cli = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cli)


def _site(tmp_path, files: dict) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")
    return site


def _kinds(report):
    return sorted(report["by_kind"].items())


# ---------------------------------------------------------------- P1 clean
def test_p1_clean_corpus_rc0(tmp_path):
    site = _site(tmp_path, {"a.css": ":root{--a: 1px;}\n.a{color: var(--a);}\n"})
    rep = cli.scan(site)
    assert rep["findings"] == [] and rep["advisories"] == []
    assert rep["clean"] is True
    assert cli.rc_of(rep) == 0
    assert cli.main(["--site", str(site), "--json", "--quiet"]) == 0


# ------------------------------------------------- P2 D1 unused flagged
def test_p2_d1_unused_flagged(tmp_path):
    site = _site(tmp_path, {"a.css": ":root{--dead: 1px;}\n.a{color: red;}\n"})
    rep = cli.scan(site)
    assert len(rep["findings"]) == 1
    f = rep["findings"][0]
    assert (f["law"], f["kind"], f["page"]) == ("D1", "custom_prop_unused", "a.css")
    assert f["line"] == 1 and "--dead" in f["detail"]
    assert cli.rc_of(rep) == 2


# --------------------------------------- P3 cross-file reference credits
def test_p3_d1_cross_file_reference_credits(tmp_path):
    site = _site(tmp_path, {
        "a.css": ":root{--live: 1px;}\n",
        "b.html": "<style>.x{color: var(--live);}</style>",
    })
    rep = cli.scan(site)
    assert rep["findings"] == [] and rep["clean"] is True


# ------------------------------------------------ P4 case sensitivity
def test_p4_d1_case_sensitive(tmp_path):
    site = _site(tmp_path, {"a.css": ":root{--FOO: 1px;}\n.a{color: var(--foo);}\n"})
    rep = cli.scan(site)
    kinds = dict(rep["by_kind"])
    assert kinds.get("custom_prop_unused") == 1
    assert "--FOO" in rep["findings"][0]["detail"]


# --------------------------------------------- P5 comments stripped both sides
def test_p5_d1_comments_stripped(tmp_path):
    css = ("/* --ghost: 1px; */\n"      # comment decl: NOT a declaration
           ":root{--live: 1px;}\n"      # real declaration
           ".a{color: var(--ghost);}\n" # comment-only ref? no: real ref to --ghost
           "/* var(--live) */\n")       # comment ref: NOT a reference
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    names = {f["detail"].split()[0] for f in rep["findings"]
             if f["kind"] == "custom_prop_unused"}
    # --ghost: referenced (real var() on line 3) but never declared -> not D1.
    # --live: declared; referenced only inside a comment -> D1 fires.
    assert names == {"--live"}


# --------------------------------------- P6 var() whitespace + fallback counts
def test_p6_d1_var_whitespace_fallback(tmp_path):
    site = _site(tmp_path, {
        "a.css": ":root{--x: 1px;}\n.a{margin: var( --x , 3px );}\n"})
    rep = cli.scan(site)
    assert rep["findings"] == []


# ------------------------------------ P7 transitive value: var in a value credits
def test_p7_d1_transitive_value_credit(tmp_path):
    css = ":root{--a: var(--b); --b: 2px;}\n.x{border: var(--b);}\n"
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    unused = [f["detail"].split()[0] for f in rep["findings"]
              if f["kind"] == "custom_prop_unused"]
    assert unused == ["--a"]  # --b credited by its own var() reference


# --------------------------------------------- P8 D2 same-file duplicate
def test_p8_d2_same_file_duplicate(tmp_path):
    css = ".a{color: red;}\n.b{color: blue;}\n.a{color: red;}\n"
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    assert len(rep["findings"]) == 1
    f = rep["findings"][0]
    assert (f["law"], f["kind"]) == ("D2", "duplicate_selector_block")
    assert f["line"] == 3 and "first at line 1" in f["detail"]
    assert cli.rc_of(rep) == 2


# --------------------------------------- P9 different body = legal cascade
def test_p9_d2_different_body_legal_cascade(tmp_path):
    css = ".a{color: red;}\n@media print{.a{color: black;}}\n"
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    assert rep["findings"] == []


# -------------------------------------- P10 whitespace-normalized duplicates
def test_p10_d2_whitespace_normalization(tmp_path):
    css = ".a{color: red;}\n.a {\n  color:   red ;\n}\n"
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    assert rep["by_kind"].get("duplicate_selector_block") == 1
    assert rep["findings"][0]["line"] == 2  # brace of the second block


# ------------------------------ P11 @media context counts (stylelint semantics)
def test_p11_d2_media_context_counts(tmp_path):
    css = ("@media (max-width: 600px){\n"
           "  .a{color: red;}\n"
           "}\n"
           ".a{color: red;}\n")
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    assert rep["by_kind"].get("duplicate_selector_block") == 1
    f = rep["findings"][0]
    assert f["line"] == 4 and "first at line 2" in f["detail"]


# ------------------------------------------------- P12 keyframes skipped
def test_p12_d2_keyframes_skipped(tmp_path):
    css = ("@keyframes k{\n  0%{opacity: 0;}\n  100%{opacity: 0;}\n}\n"
           "@font-face{--unused-face: 1px; font-family: x;}\n")
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    assert rep["by_kind"].get("duplicate_selector_block") is None
    # font-face is a leaf at-rule: its declarations still count for D1
    assert rep["by_kind"].get("custom_prop_unused") == 1


# ------------------------------------------- P13 A1 cross-file advisory only
def test_p13_a1_cross_file_advisory_only(tmp_path):
    site = _site(tmp_path, {
        "a.css": ".a{color: red;}\n",
        "b.css": ".a{color: red;}\n",
    })
    rep = cli.scan(site)
    assert rep["findings"] == [] and rep["clean"] is True
    assert cli.rc_of(rep) == 0
    kinds = [a["kind"] for a in rep["advisories"]]
    assert kinds == ["cross_file_duplicate_selector_block"] * 2
    assert {a["page"] for a in rep["advisories"]} == {"a.css", "b.css"}


# ------------------------------------ P14 three occurrences -> two findings
def test_p14_d2_three_occurrences_two_findings(tmp_path):
    css = ".a{color: red;}\n.a{color: red;}\n.a{color: red;}\n"
    site = _site(tmp_path, {"a.css": css})
    rep = cli.scan(site)
    assert [f["line"] for f in rep["findings"]] == [2, 3]
    assert all("first at line 1" in f["detail"] for f in rep["findings"])


# ------------------------------- P15 HTML <style> decls + style-attr references
def test_p15_html_style_and_inline_refs(tmp_path):
    site = _site(tmp_path, {
        "a.css": ":root{--from-css: 1px;}\n",
        "b.html": ("<style>.x{color: var(--from-css); "
                   "border: var(--in-style);}</style>\n"
                   "<p style='color: var(--in-attr)'>hi</p>"),
    })
    rep = cli.scan(site)
    unused = [f["detail"].split()[0] for f in rep["findings"]
              if f["kind"] == "custom_prop_unused"]
    # --in-style and --in-attr: referenced but never declared -> not D1.
    # --from-css: declared in CSS, referenced from the html <style> -> D1 clear.
    assert unused == []
    assert rep["css_files"] == 1 and rep["html_files"] == 1


# --------------------------------------------- P16 read error skipped (R0)
def test_p16_read_error_skipped(tmp_path):
    site = _site(tmp_path, {
        "a.css": ":root{--live: 1px;}\n.a{color: var(--live);}\n",
        "bad.css": b"\xff\xfe not utf-8",
    })
    rep = cli.scan(site)
    assert rep["read_errors"] == 1
    assert rep["clean"] is True  # the good file still audited


# --------------------------------------------------- P17 bad --site rc 1
def test_p17_bad_site_rc1(tmp_path):
    rc = cli.main(["--site", str(tmp_path / "nope"), "--json", "--quiet"])
    assert rc == 1


# ---------------------------------------------------- P18 determinism
def test_p18_determinism(tmp_path):
    site = _site(tmp_path, {
        "a.css": ".a{color: red;}\n.a{color: red;}\n:root{--z: 1px;}\n",
        "b.css": ".a{color: red;}\n",
    })
    assert cli.scan(site) == cli.scan(site)


# ------------------------------------------------- P19 findings ordering
def test_p19_findings_sorted(tmp_path):
    site = _site(tmp_path, {
        "z.css": ".a{color: red;}\n.a{color: red;}\n",
        "a.css": ":root{--dead: 1px;}\n:root{--dead2: 2px;}\n",
    })
    rep = cli.scan(site)
    keys = [(f["page"], f["law"], f["kind"], f["line"], f["detail"])
            for f in rep["findings"]]
    assert keys == sorted(keys)
    assert [f["page"] for f in rep["findings"]] == ["a.css", "a.css", "z.css"]


# -------------------------------------------------- P20 JSON schema surface
def test_p20_json_schema_surface(tmp_path):
    site = _site(tmp_path, {"a.css": ":root{--d: 1px;}\n"})
    rep = cli.scan(site)
    assert rep["schema"] == "l3-portfolio/css-dupes/v1"
    for key in ("site", "css_files", "html_files", "read_errors",
                "custom_props_declared", "var_refs_distinct", "findings",
                "advisories", "by_kind", "clean"):
        assert key in rep, key
    assert _kinds(rep) == [("custom_prop_unused", 1)]
    json.loads(json.dumps(rep))  # JSON-round-trippable


# ------------------------------------------------ P21 --md emits both reports
def test_p21_md_emits_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "REPORTS_DIR", tmp_path / "reports")
    site = _site(tmp_path, {"a.css": ":root{--d: 1px;}\n"})
    rc = cli.main(["--site", str(site), "--md", "--quiet"])
    assert rc == 2
    md = cli.REPORTS_DIR / f"{cli.REPORT_STEM}.md"
    js = cli.REPORTS_DIR / f"{cli.REPORT_STEM}.json"
    assert md.exists() and js.exists()
    text = md.read_text(encoding="utf-8")
    assert text.startswith("# CSS unused-vars & duplicate-selector audit")
    assert "l3-portfolio/css-dupes/v1" in text
    assert "## Findings" in text and "custom_prop_unused" in text
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == cli.SCHEMA


# ------------------------------------------------ P22 empty corpus rc 0
def test_p22_empty_corpus_rc0(tmp_path):
    site = _site(tmp_path, {})
    rep = cli.scan(site)
    assert rep["clean"] is True and rep["css_files"] == 0 and rep["html_files"] == 0
    assert cli.rc_of(rep) == 0