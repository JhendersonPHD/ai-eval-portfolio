#!/usr/bin/env python3
"""test_critical_css_budget_cli.py — offline tmp_path tests for
critical_css_budget_cli.py (wave 473). No network, no site files, no clock.
"""
from __future__ import annotations

import json
import subprocess
import sys
import zlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "critical_css_budget_cli.py"


def run(args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, cwd=cwd)


def page(tmp: Path, name: str, html: str) -> Path:
    (tmp / name).write_text(html, encoding="utf-8")
    return tmp


HEAD = "<!doctype html><html><head><title>t</title>"
TAIL = "</head><body><h1>x</h1></body></html>"


def wrap(*blocks: str) -> str:
    return HEAD + "".join(blocks) + TAIL


# ---- clean / boundary -------------------------------------------------------
def test_clean_page_rc0(tmp_path):
    page(tmp_path, "a.html", wrap("<style>body{margin:0}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "100000",
             "--budget-gz", "100000"])
    assert r.returncode == 0, r.stdout + r.stderr


def test_equal_budget_passes_strict_gt(tmp_path):
    css = "a{content:'%s'}" % ("b" * 40)
    raw = len(css.encode())
    page(tmp_path, "a.html", wrap(f"<style>{css}</style>"))
    # generous gz budget so K3 (single-block = whole raw budget) is the only
    # advisory; K1/K2 must stay silent at exact equality (strict >)
    r = run(["--root", str(tmp_path), "--budget-raw", str(raw),
             "--budget-gz", "999999", "--json"])
    d = json.loads(r.stdout)
    assert r.returncode == 0
    assert d["findings"] == []
    assert [a["law"] for a in d["advisories"]] == ["K3"]


def test_k1_fires_raw_only(tmp_path):
    css = ".a{color:red}" + ("/*pad*/" * 30)
    raw = len(css.encode())
    page(tmp_path, "a.html", wrap(f"<style>{css}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", str(raw - 1),
             "--budget-gz", "999999", "--json"])
    d = json.loads(r.stdout)
    assert r.returncode == 1
    laws = [f["law"] for f in d["findings"]]
    assert "K1" in laws and "K2" not in laws
    k1 = next(f for f in d["findings"] if f["law"] == "K1")
    assert k1["detail"]["raw_bytes"] == raw
    assert k1["detail"]["over_by"] == 1


def test_k2_fires_gz_only(tmp_path):
    # raw under K1 budget, gz over K2 budget: big repetitive block
    css = ".x{margin:0}" * 200
    raw = len(css.encode())
    gz = len(zlib.compress(css.encode(), 9))
    assert gz < raw  # sanity: deflate never larger here
    page(tmp_path, "a.html", wrap(f"<style>{css}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", str(raw + 10),
             "--budget-gz", str(gz - 1), "--json"])
    d = json.loads(r.stdout)
    laws = [f["law"] for f in d["findings"]]
    assert "K2" in laws and "K1" not in laws


def test_gz_le_raw_invariant(tmp_path):
    css = ".p{color:#fff}" * 60
    page(tmp_path, "a.html", wrap(f"<style>{css}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "1", "--budget-gz", "1",
             "--json"])
    d = json.loads(r.stdout)
    k1 = next(f for f in d["findings"] if f["law"] == "K1")
    k2 = next(f for f in d["findings"] if f["law"] == "K2")
    assert k2["detail"]["gz_bytes"] <= k1["detail"]["raw_bytes"]
    assert k2["detail"]["ratio"] <= 1.0


# ---- what counts as critical --------------------------------------------------
def test_print_block_never_billed(tmp_path):
    css = ".z{padding:%s}" % ("9px " * 400)
    page(tmp_path, "a.html", wrap(f'<style media="print">{css}</style>'))
    r = run(["--root", str(tmp_path), "--budget-raw", "10", "--budget-gz", "10",
             "--json"])
    d = json.loads(r.stdout)
    assert [f["law"] for f in d["findings"]] == []
    assert d["census"]["critical_blocks"] == 0
    assert d["census"]["style_blocks"] == 1


def test_media_none_excluded_screen_not(tmp_path):
    big = ".q{x:%s}" % ("1 " * 200)
    page(tmp_path, "a.html", wrap(
        f'<style media="none">{big}</style>',
        f'<style media="screen">{big}</style>'))
    r = run(["--root", str(tmp_path), "--budget-raw", "10", "--budget-gz", "10",
             "--json"])
    d = json.loads(r.stdout)
    assert d["census"]["critical_blocks"] == 1
    k1 = next(f for f in d["findings"] if f["law"] == "K1")
    assert k1["detail"]["blocks"] == 1


def test_disabled_excluded(tmp_path):
    css = ".d{y:%s}" % ("2 " * 200)
    page(tmp_path, "a.html", wrap(f'<style disabled="">{css}</style>'))
    r = run(["--root", str(tmp_path), "--budget-raw", "10", "--budget-gz", "10",
             "--json"])
    assert json.loads(r.stdout)["census"]["critical_blocks"] == 0


def test_body_block_excluded_and_k4(tmp_path):
    css = ".b{z:%s}" % ("3 " * 100)
    html = (HEAD + "</head><body>" + f"<style>{css}</style>" +
            "<p>hi</p></body></html>")
    page(tmp_path, "a.html", html)
    r = run(["--root", str(tmp_path), "--budget-raw", "10", "--budget-gz", "10",
             "--json"])
    d = json.loads(r.stdout)
    assert d["findings"] == []
    k4 = next(a for a in d["advisories"] if a["law"] == "K4")
    assert k4["detail"]["raw_bytes"] == len(css.encode())


def test_body_print_block_not_k4(tmp_path):
    html = (HEAD + "</head><body>" +
            '<style media="print">.bp{a:1}</style></body></html>')
    page(tmp_path, "a.html", html)
    r = run(["--root", str(tmp_path), "--budget-raw", "100000",
             "--budget-gz", "100000", "--json"])
    d = json.loads(r.stdout)
    assert [a["law"] for a in d["advisories"]] == []


def test_no_head_end_blocks_critical(tmp_path):
    # fragment without </head>: conservative — blocks bill the budget
    css = ".n{p:%s}" % ("4 " * 100)
    (tmp_path / "frag.html").write_text(f"<style>{css}</style>",
                                        encoding="utf-8")
    r = run(["--root", str(tmp_path), "--budget-raw", "10", "--budget-gz", "10",
             "--json"])
    d = json.loads(r.stdout)
    assert any(f["law"] == "K1" for f in d["findings"])


def test_k3_half_budget(tmp_path):
    css = ".h{a:%s}" % ("5 " * 300)
    raw = len(css.encode())
    page(tmp_path, "a.html", wrap(f"<style>{css}</style>"))
    # total budget above raw so only K3 fires
    r = run(["--root", str(tmp_path), "--budget-raw", str(raw + 10),
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    k3 = next(a for a in d["advisories"] if a["law"] == "K3")
    assert k3["detail"]["half_budget"] == (raw + 10) // 2
    assert k3["detail"]["raw_bytes"] == raw


def test_k5_import_in_critical(tmp_path):
    page(tmp_path, "a.html", wrap('<style>@import "late.css"; .i{a:1}</style>'))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    k5 = next(a for a in d["advisories"] if a["law"] == "K5")
    assert k5["page"] == "a.html"


# ---- D1 inline-vs-inline ------------------------------------------------------
def test_d1_across_blocks(tmp_path):
    page(tmp_path, "a.html", wrap(
        "<style>.dup{color:red}</style>",
        "<style>.dup{color:blue; margin:0}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    d1 = next(f for f in d["findings"] if f["law"] == "D1")
    assert d1["detail"]["selector"] == ".dup"
    assert d1["detail"]["declares"] == 2
    assert d1["detail"]["identical_bodies"] is False
    # D3 must NOT fire when bodies differ
    assert not any(a["law"] == "D3" for a in d["advisories"])


def test_d1_same_block_not_duplicated(tmp_path):
    # two different selectors in one list of one block: W458 axis, not ours
    page(tmp_path, "a.html", wrap("<style>.s1{a:1}\n.s1{b:2}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    assert not any(f["law"] == "D1" for f in d["findings"])


def test_d1_scope_separates_keys(tmp_path):
    page(tmp_path, "a.html", wrap(
        "<style>.sc{a:1}</style>",
        "<style>@media (min-width:600px){.sc{b:2}}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    assert not any(f["law"] == "D1" for f in d["findings"])


def test_d3_identical_bodies(tmp_path):
    page(tmp_path, "a.html", wrap(
        "<style>.ee{color:red}</style>", "<style>.ee{color:red}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    d1 = next(f for f in d["findings"] if f["law"] == "D1")
    assert d1["detail"]["identical_bodies"] is True
    d3 = next(a for a in d["advisories"] if a["law"] == "D3")
    assert d3["detail"]["where"] == "inline-vs-inline"


# ---- D2 inline-vs-linked ------------------------------------------------------
def test_d2_cross_surface(tmp_path):
    (tmp_path / "style.css").write_text(".cs{color:red}\n.other{a:1}",
                                        encoding="utf-8")
    page(tmp_path, "a.html", wrap(
        '<link rel="stylesheet" href="style.css">',
        "<style>.cs{color:pink}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    d2 = next(f for f in d["findings"] if f["law"] == "D2")
    assert d2["detail"]["sheet"] == "style.css"
    assert d2["detail"]["selector"] == ".cs"
    assert d2["detail"]["identical_bodies"] is False
    assert d2["detail"]["sheet_line"] >= 1


def test_d2_identical_pair_gets_d3(tmp_path):
    (tmp_path / "s.css").write_text(".id{i:1}", encoding="utf-8")
    page(tmp_path, "a.html", wrap(
        '<link rel="stylesheet" href="s.css">', "<style>.id{i:1}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    assert any(f["law"] == "D2" for f in d["findings"])
    d3 = next(a for a in d["advisories"] if a["law"] == "D3")
    assert "s.css" in d3["detail"]["where"]


def test_d2_body_block_does_not_participate(tmp_path):
    (tmp_path / "s.css").write_text(".bb{a:1}", encoding="utf-8")
    html = (HEAD + '</head><body><link rel="stylesheet" href="s.css">' +
            "<style>.bb{a:2}</style></body></html>")
    page(tmp_path, "a.html", html)
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    assert not any(f["law"] == "D2" for f in d["findings"])


def test_d2_missing_sheet_skipped(tmp_path):
    page(tmp_path, "a.html", wrap(
        '<link rel="stylesheet" href="gone.css">', "<style>.g{a:1}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    assert d["census"]["linked_sheets_missing"] == 1
    assert not any(f["law"] == "D2" for f in d["findings"])


def test_external_and_icon_links_ignored(tmp_path):
    page(tmp_path, "a.html", wrap(
        '<link rel="stylesheet" href="https://cdn.example/x.css">',
        '<link rel="icon" href="fav.png">'))
    r = run(["--root", str(tmp_path), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    assert json.loads(r.stdout)["census"]["linked_sheets"] == 0


# ---- selector model pins ------------------------------------------------------
def _members_of(html_css: str) -> list[str]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("ccb", str(SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return [[m for m in r["members"]]
            for r in mod.walk_rules(html_css, 1, "x") if r["kind"] == "rule"]


def test_selector_whitespace_canon():
    assert _members_of("a   >\n b{q:1}") == [["a > b"]]
    assert _members_of(".foo,.bar{q:1}") == [[".foo", ".bar"]]


def test_selector_case_fold_type_only():
    assert _members_of("DIV.Foo{q:1}") == [["div.Foo"]]
    assert _members_of("a{q:1}") == [["a"]]


def test_is_keeps_inner_commas():
    assert _members_of(":is(.a, .b){q:1}") == [[":is(.a, .b)"]]


def test_attribute_quotes_with_braces():
    assert _members_of('[data-x="a{b"]{q:1}') == [['[data-x="a{b"]']]
    assert _members_of(".c{content:'}'}") == [[".c"]]


def test_comments_stripped_in_body_and_selector():
    assert _members_of("/* hi */ .k /* x */{ color: red; /* } */ }") == [[".k"]]


def test_keyframes_children_not_members():
    out = _members_of("@keyframes spin{from{a:1}to{a:2}} .kf{b:2}")
    assert out == [[".kf"]]


def test_font_face_not_member():
    out = _members_of('@font-face{font-family:"X";src:url(x.woff2)} .ff{a:1}')
    assert out == [[".ff"]]


# ---- rc2 guards ---------------------------------------------------------------
def test_rc2_missing_root(tmp_path):
    r = run(["--root", str(tmp_path / "nope")])
    assert r.returncode == 2


def test_rc2_nonpositive_budget(tmp_path):
    page(tmp_path, "a.html", wrap("<style>a{b:1}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "0"])
    assert r.returncode == 2
    r = run(["--root", str(tmp_path), "--budget-gz", "-5"])
    assert r.returncode == 2


def test_rc2_bad_fraction(tmp_path):
    page(tmp_path, "a.html", wrap("<style>a{b:1}</style>"))
    assert run(["--root", str(tmp_path), "--max-block-fraction", "0"]).returncode == 2
    assert run(["--root", str(tmp_path), "--max-block-fraction", "1.5"]).returncode == 2


def test_rc2_unwritable_out(tmp_path):
    page(tmp_path, "a.html", wrap("<style>a{b:1}</style>"))
    r = run(["--root", str(tmp_path), "--out", str(tmp_path / "no" / "x.json")])
    assert r.returncode == 2


def test_rc2_page_matches_nothing(tmp_path):
    page(tmp_path, "a.html", wrap("<style>a{b:1}</style>"))
    r = run(["--root", str(tmp_path), "--page", "zzz"])
    assert r.returncode == 2


def test_missing_root_default_none():
    r = run([])
    assert r.returncode == 2


# ---- behaviors ------------------------------------------------------------------
def test_page_filter_scans_one(tmp_path):
    page(tmp_path, "a.html", wrap("<style>.x{a:1}</style>"))
    page(tmp_path, "b.html", wrap("<style>.x{a:1}</style>"))
    r = run(["--root", str(tmp_path), "--page", "b.html",
             "--budget-raw", "99999", "--budget-gz", "99999", "--json"])
    assert json.loads(r.stdout)["census"]["pages_scanned"] == 1


def test_single_file_root(tmp_path):
    page(tmp_path, "solo.html", wrap("<style>.so{a:1}</style>"))
    r = run(["--root", str(tmp_path / "solo.html"), "--budget-raw", "99999",
             "--budget-gz", "99999", "--json"])
    d = json.loads(r.stdout)
    assert d["census"]["pages_scanned"] == 1


def test_strict_promotes_advisories(tmp_path):
    page(tmp_path, "a.html", wrap('<style>@import "c.css"; .i{a:1}</style>'))
    base = ["--root", str(tmp_path), "--budget-raw", "99999",
            "--budget-gz", "99999"]
    assert run(base).returncode == 0
    assert run(base + ["--strict"]).returncode == 1


def test_advisories_never_flip_rc_without_strict(tmp_path):
    page(tmp_path, "a.html", wrap(
        "<style>.x{a:1}</style>", "<style>.x{a:2}</style>"))  # D1 flips anyway
    page(tmp_path, "b.html", wrap('<style media="print">.p{a:1}</style>'))
    r = run(["--root", str(tmp_path), "--budget-raw", "999999",
             "--budget-gz", "999999"])
    assert r.returncode == 1  # from a.html D1


def test_json_schema_fields(tmp_path):
    page(tmp_path, "a.html", wrap("<style>a{b:1}</style>"))
    d = json.loads(run(["--root", str(tmp_path), "--json"]).stdout)
    assert d["schema"] == "l3-portfolio/critical-css-budget/v1"
    assert set(d) >= {"version", "budgets", "grounding", "census",
                      "findings", "advisories", "exit_code"}
    assert "RFC 6928" in d["grounding"]["rfc"]
    for f in d["findings"] + d["advisories"]:
        assert f["law"] in {"K1", "K2", "K3", "K4", "K5", "D1", "D2", "D3"}


def test_deterministic_bytes(tmp_path):
    big = ".y{m:%s}" % ("7 " * 900)
    page(tmp_path, "a.html", wrap(f"<style>{big}</style>",
                                  f'<style media="print">{big}</style>'))
    (tmp_path / "s.css").write_text(".y{m:8}", encoding="utf-8")
    args = ["--root", str(tmp_path), "--budget-raw", "100",
            "--budget-gz", "100", "--json"]
    assert run(args).stdout == run(args).stdout


def test_out_written_and_matches(tmp_path):
    page(tmp_path, "a.html", wrap("<style>q{w:1}</style>"))
    out = tmp_path / "r.json"
    r = run(["--root", str(tmp_path), "--json", "--out", str(out)])
    assert r.returncode == 0
    assert out.read_text(encoding="utf-8") == r.stdout


def test_findings_sort_order(tmp_path):
    big = ".k{z:%s}" % ("1 " * 400)
    page(tmp_path, "z.html", wrap(f"<style>{big}</style>",
                                  f"<style>{big}</style>"))
    page(tmp_path, "a.html", wrap(f"<style>{big}</style>",
                                  f"<style>{big}</style>"))
    d = json.loads(run(["--root", str(tmp_path), "--budget-raw", "10",
                        "--budget-gz", "10", "--json"]).stdout)
    laws = [f["law"] for f in d["findings"]]
    assert laws == sorted(laws, key=lambda x: {"K1": 0, "K2": 1, "D1": 2,
                                               "D2": 3}.get(x, 9))
    pages = [f["page"] for f in d["findings"] if f["law"] == "K1"]
    assert pages == ["a.html", "z.html"]


def test_multiple_crit_blocks_sum(tmp_path):
    css = ".m{n:%s}" % ("9 " * 200)
    raw = len(css.encode())
    page(tmp_path, "a.html", wrap(f"<style>{css}</style>",
                                  f"<style>{css}</style>"))
    d = json.loads(run(["--root", str(tmp_path), "--budget-raw",
                        str(2 * raw), "--budget-gz", "999999",
                        "--json"]).stdout)
    # exactly at 2*raw: equal passes
    assert not any(f["law"] == "K1" for f in d["findings"])
    d = json.loads(run(["--root", str(tmp_path), "--budget-raw",
                        str(2 * raw - 1), "--budget-gz", "999999",
                        "--json"]).stdout)
    k1 = next(f for f in d["findings"] if f["law"] == "K1")
    assert k1["detail"]["raw_bytes"] == 2 * raw
    assert k1["detail"]["blocks"] == 2


def test_budgets_override_persist_in_payload(tmp_path):
    page(tmp_path, "a.html", wrap("<style>a{b:1}</style>"))
    d = json.loads(run(["--root", str(tmp_path), "--budget-raw", "7",
                        "--budget-gz", "3", "--json"]).stdout)
    assert d["budgets"]["budget_raw"] == 7 and d["budgets"]["budget_gz"] == 3


def test_md_output_shape(tmp_path):
    page(tmp_path, "a.html", wrap("<style>.mm{a:1}</style>"))
    r = run(["--root", str(tmp_path), "--budget-raw", "1", "--budget-gz", "1"])
    assert r.returncode == 1
    assert "Critical CSS budget + duplicate-selector audit" in r.stdout
    assert "|K1|" in r.stdout and "|K2|" in r.stdout
    assert "RFC 6928" in r.stdout
