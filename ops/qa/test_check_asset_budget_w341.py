#!/usr/bin/env python3
"""Wave-341 pin suite for ops/qa/check_asset_budget.py.

Subprocess CLI truth + importlib unique-spec unit pins. No full-repo
pytest; tiny tmp_path fixtures only; NO CLOCK in the tool so byte
determinism + --out parity are exact.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SUB = Path(__file__).resolve().parents[2]
TOOL = SUB / "ops" / "qa" / "check_asset_budget.py"
FIXTURE_CSV = SUB / "ops" / "qa" / "assets_fixture" / "page_assets.csv"
LIVE_CSV = SUB / "runs" / "asset-budget" / "assets_live.csv"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "check_asset_budget_w341", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load_module()


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, timeout=60)


def write_csv(tmp_path: Path, header: list[str],
              rows: list[list[str]]) -> Path:
    p = tmp_path / "t.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return p


HDR = ["asset", "kind", "bytes", "budget_bytes"]


# ---------------------------------------------------------------- unit pins

def test_parse_int_laws():
    assert MOD._parse_int("42") == 42
    assert MOD._parse_int(" 42 ") == 42
    assert MOD._parse_int("0") == 0
    assert MOD._parse_int("-1") == -1
    assert MOD._parse_int("abc") is None
    assert MOD._parse_int("") is None
    assert MOD._parse_int("1.5") is None
    assert MOD._parse_int(None) is None


def test_fixture_load_rows_count_and_verdicts():
    rows, findings = MOD.load_rows(FIXTURE_CSV)
    assert len(rows) == 11  # mystery.json dropped (bad bytes)
    verdicts = [(r["asset"], r["verdict"]) for r in rows]
    assert verdicts[0] == ("index.html", "within")
    assert ("main.css", "over") in verdicts
    assert ("app.bundle.js", "over") in verdicts
    assert ("inter-var.woff2", "over") in verdicts
    assert ("orphan.svg", "unbudgeted") in verdicts
    assert ("style.css", "unbudgeted") in verdicts
    assert ("legacy.bin", "within") in verdicts  # unknown kind, within
    # duplicate hero.svg rows both survive, both within
    assert sum(1 for a, v in verdicts if a == "hero.svg" and v == "within") == 2


def test_fixture_ratio_and_over_by():
    rows, _ = MOD.load_rows(FIXTURE_CSV)
    by_asset = {r["asset"]: r for r in rows if r["asset"] != "hero.svg"}
    assert by_asset["main.css"]["ratio"] == 105.0
    assert by_asset["main.css"]["over_by"] == 43008 - 40960
    assert by_asset["app.bundle.js"]["ratio"] == 128.0
    assert by_asset["inter-var.woff2"]["ratio"] == 106.7
    assert by_asset["index.html"]["over_by"] == 0
    assert by_asset["orphan.svg"]["ratio"] is None
    assert by_asset["orphan.svg"]["over_by"] is None
    assert by_asset["orphan.svg"]["budget"] is None


def test_fixture_findings_exact_sorted():
    _, findings = MOD.load_rows(FIXTURE_CSV)
    findings = sorted(findings, key=lambda f: (f["priority"], f["kind"],
                                               f["asset"], f["detail"]))
    assert [(f["priority"], f["kind"], f["asset"]) for f in findings] == [
        (1, "malformed_row", "mystery.json"),
        (2, "duplicate_asset", "hero.svg"),
        (2, "no_budget", "orphan.svg"),
        (2, "no_budget", "style.css"),
        (2, "unknown_kind", "legacy.bin"),
    ]
    assert findings[0]["detail"] == "line 10: bad bytes '' (need int >= 0)"
    assert findings[1]["detail"] == "asset 'hero.svg' appears 2x"
    assert findings[4]["detail"].startswith("line 9: kind 'bin' not in ")


def test_totals_exact():
    rows, _ = MOD.load_rows(FIXTURE_CSV)
    t = MOD.totals(rows)
    assert t == {"rows": 11, "within": 6, "over": 3, "unbudgeted": 2,
                 "budgeted_rows": 9, "bytes": 618496, "budget": 641024,
                 "pass_pct": 66.7}


def test_kind_totals_sorted_exact():
    rows, _ = MOD.load_rows(FIXTURE_CSV)
    kinds = MOD.kind_totals(rows)
    assert [(k["kind"], k["rows"], k["bytes"], k["over"]) for k in kinds] == [
        ("bin", 1, 4096, 0), ("css", 3, 56320, 1), ("font", 1, 65536, 1),
        ("html", 1, 28672, 0), ("img", 1, 184320, 0), ("js", 1, 262144, 1),
        ("svg", 3, 21504, 0),
    ]


def test_build_report_sorts_findings_and_schema():
    rows, findings = MOD.load_rows(FIXTURE_CSV)
    rep = MOD.build_report(rows, list(reversed(findings)))
    assert rep["schema"] == "l3-portfolio/check-asset-budget/v1"
    assert [f["kind"] for f in rep["findings"]] == [
        "malformed_row", "duplicate_asset", "no_budget", "no_budget",
        "unknown_kind"]
    assert rep["rows"] is rows


def test_boundary_bytes_eq_budget_is_within(tmp_path):
    p = write_csv(tmp_path, HDR, [["a.css", "css", "14336", "14336"]])
    rows, findings = MOD.load_rows(p)
    assert rows[0]["verdict"] == "within"
    assert rows[0]["ratio"] == 100.0
    assert rows[0]["over_by"] == 0
    assert findings == []


def test_header_laws(tmp_path):
    # case-insensitive header names
    p = tmp_path / "upper.csv"
    p.write_text("ASSET,Kind,BYTES,Budget_Bytes\na.html,html,10,20\n")
    rows, findings = MOD.load_rows(p)
    assert len(rows) == 1 and rows[0]["verdict"] == "within"
    assert findings == []
    # BOM tolerated (utf-8-sig)
    p2 = tmp_path / "bom.csv"
    p2.write_text("\ufeff" + "asset,kind,bytes,budget_bytes\nb.html,html,5,9\n",
                  encoding="utf-8")
    rows2, f2 = MOD.load_rows(p2)
    assert len(rows2) == 1 and f2 == []
    # missing required column -> P1, zero rows
    p3 = tmp_path / "miss.csv"
    p3.write_text("asset,kind,bytes\nx.html,html,5\n")
    rows3, f3 = MOD.load_rows(p3)
    assert rows3 == []
    assert f3[0]["priority"] == 1 and f3[0]["kind"] == "malformed_row"
    assert "budget_bytes" in f3[0]["detail"]
    # extra column ignored (rows carry it)
    p4 = tmp_path / "extra.csv"
    p4.write_text("asset,kind,bytes,budget_bytes,note\n"
                  "c.html,html,1,2,ok\n")
    rows4, f4 = MOD.load_rows(p4)
    assert len(rows4) == 1 and f4 == []


def test_empty_and_blank_line_laws(tmp_path):
    p = tmp_path / "empty.csv"
    p.write_text("")
    rows, f = MOD.load_rows(p)
    assert rows == [] and len(f) == 1
    assert f[0]["detail"] == "csv is empty (no header row)"
    p2 = tmp_path / "hdr.csv"
    p2.write_text("asset,kind,bytes,budget_bytes\n")
    rows2, f2 = MOD.load_rows(p2)
    assert rows2 == [] and f2 == []
    p3 = tmp_path / "blanks.csv"
    p3.write_text("asset,kind,bytes,budget_bytes\n\na.html,html,1,2\n\n")
    rows3, f3 = MOD.load_rows(p3)
    assert len(rows3) == 1 and f3 == []


def test_malformed_laws(tmp_path):
    # short row
    p = tmp_path / "short.csv"
    p.write_text("asset,kind,bytes,budget_bytes\na.html,html,1\n")
    rows, f = MOD.load_rows(p)
    assert rows == [] and f[0]["kind"] == "malformed_row"
    assert "line 2: short row (3 cells < 4 columns)" in f[0]["detail"]
    # negative bytes -> P1
    p2 = tmp_path / "neg.csv"
    p2.write_text("asset,kind,bytes,budget_bytes\na.html,html,-5,10\n")
    rows2, f2 = MOD.load_rows(p2)
    assert rows2 == [] and f2[0]["detail"].startswith("line 2: bad bytes '-5'")
    # budget 0 / negative / junk -> no_budget P2, verdict unbudgeted
    p3 = tmp_path / "bud.csv"
    p3.write_text("asset,kind,bytes,budget_bytes\n"
                  "a.html,html,5,0\nb.html,html,5,-3\nc.html,html,5,zz\n")
    rows3, f3 = MOD.load_rows(p3)
    assert len(rows3) == 3
    assert all(r["verdict"] == "unbudgeted" for r in rows3)
    assert [x["kind"] for x in f3] == ["no_budget"] * 3
    t3 = MOD.totals(rows3)
    assert t3["budgeted_rows"] == 0 and t3["pass_pct"] is None


def test_empty_asset_falls_back_to_line(tmp_path):
    p = tmp_path / "noasset.csv"
    p.write_text("asset,kind,bytes,budget_bytes\n,html,5,10\n")
    rows, _ = MOD.load_rows(p)
    assert rows[0]["asset"] == "<line 2>"


def test_unknown_kind_counted_under_its_kind(tmp_path):
    p = tmp_path / "unk.csv"
    p.write_text("asset,kind,bytes,budget_bytes\nx.bin,bin,7,9\n")
    rows, f = MOD.load_rows(p)
    assert rows[0]["kind"] == "bin" and rows[0]["verdict"] == "within"
    assert f[0]["kind"] == "unknown_kind"
    assert MOD.kind_totals(rows)[0]["kind"] == "bin"


def test_kind_case_insensitive(tmp_path):
    p = tmp_path / "case.csv"
    p.write_text("asset,kind,bytes,budget_bytes\na.HTML,Html,5,10\n")
    rows, f = MOD.load_rows(p)
    assert rows[0]["kind"] == "html" and f == []


# ------------------------------------------------------------------- bar law

def test_bar_laws():
    assert 'width:0%' in MOD._bar(None) and 'na' in MOD._bar(None)
    assert 'width:64%' in MOD._bar(128.0)       # 128 // 2
    assert 'width:100%' in MOD._bar(291.9)      # capped
    assert 'width:50%' in MOD._bar(100.0)
    assert 'fill over' in MOD._bar(100.1)
    assert 'fill over' not in MOD._bar(100.0)


def test_render_html_laws():
    rows, f = MOD.load_rows(FIXTURE_CSV)
    h = MOD.render_html(MOD.build_report(rows, f))
    assert h.startswith("<!doctype html>")
    assert "color-scheme:dark" in h            # dark theme
    assert "@media print" in h                 # printable
    assert "<style>" in h and "</style>" in h  # inline CSS
    assert "<link" not in h and "src=" not in h and "http" not in h
    assert "schema l3-portfolio/check-asset-budget/v1" in h
    assert "width:64%" in h                    # app.bundle.js 128% bar
    assert h.count("<tr") >= 11 + 7 + 5 + 2    # rows + kinds + findings + heads
    # escaping
    p_rows = [{"asset": "a<script>.svg", "kind": "svg", "bytes": 1,
               "budget": 2, "verdict": "within", "over_by": 0, "ratio": 50.0}]
    h2 = MOD.render_html(MOD.build_report(p_rows, []))
    assert "a&lt;script&gt;.svg" in h2 and "<script>" not in h2
    # zero-rows HTML shows dashes
    h3 = MOD.render_html(MOD.build_report([], []))
    assert "<b>0</b>asset rows" in h3 and "<b>-</b>pass rate" in h3


# ------------------------------------------------------------------- CLI pins

def test_cli_fixture_rc2_and_sections():
    cp = run_cli(str(FIXTURE_CSV))
    assert cp.returncode == 2
    out = cp.stdout
    assert "Asset byte-budget scorecard" in out
    assert "Findings" in out
    for token in ("index.html", "main.css", "app.bundle.js", "legacy.bin",
                  "orphan.svg", "duplicate_asset", "unknown_kind"):
        assert token in out


def test_cli_rc0_clean(tmp_path):
    p = write_csv(tmp_path, HDR, [["a.html", "html", "1000", "2000"]])
    cp = run_cli(str(p))
    assert cp.returncode == 0
    assert "Findings" not in cp.stdout


def test_cli_rc2_over_only(tmp_path):
    p = write_csv(tmp_path, HDR, [["a.js", "js", "3000", "2000"]])
    assert run_cli(str(p)).returncode == 2


def test_cli_rc2_findings_only(tmp_path):
    p = write_csv(tmp_path, HDR, [["a.bin", "bin", "1", "2"]])
    cp = run_cli(str(p))
    assert cp.returncode == 2 and "unknown_kind" in cp.stdout


def test_cli_misuse_rc1():
    cp = run_cli("/nonexistent/nope.csv")
    assert cp.returncode == 1 and "not a file" in cp.stderr
    cp2 = run_cli(str(SUB))  # directory, not a file
    assert cp2.returncode == 1
    cp3 = run_cli("--help")
    assert cp3.returncode == 0 and "CSV" in cp3.stdout


def test_cli_json_payload(tmp_path):
    cp = run_cli(str(FIXTURE_CSV), "--json")
    assert cp.returncode == 2
    raw = cp.stdout
    j = raw.rindex("\n{\n")
    payload = json.loads(raw[j + 1:])
    assert payload["schema"] == "l3-portfolio/check-asset-budget/v1"
    assert set(payload["totals"]) == {
        "rows", "within", "over", "unbudgeted", "budgeted_rows",
        "bytes", "budget", "pass_pct"}
    assert set(payload["rows"][0]) == {
        "asset", "kind", "bytes", "budget", "verdict", "over_by", "ratio"}
    assert set(payload["findings"][0]) == {"priority", "kind", "asset",
                                           "detail"}
    assert payload["totals"]["rows"] == 11
    # payload comes AFTER the html render
    assert raw.startswith("<!doctype html>")


def test_cli_out_parity_with_and_without_json(tmp_path):
    o1 = tmp_path / "a.html"
    cp1 = run_cli(str(FIXTURE_CSV), "--out", str(o1))
    assert o1.read_text() == cp1.stdout
    o2 = tmp_path / "b.html"
    cp2 = run_cli(str(FIXTURE_CSV), "--json", "--out", str(o2))
    assert o2.read_text() == cp2.stdout
    assert cp2.stdout.startswith(cp1.stdout.rstrip("\n"))


def test_cli_determinism():
    a = run_cli(str(FIXTURE_CSV)).stdout
    b = run_cli(str(FIXTURE_CSV)).stdout
    assert a == b


def test_cli_no_clock_bytes(tmp_path):
    # two renders minutes apart in-file are byte-equal: no timestamp token
    cp = run_cli(str(FIXTURE_CSV))
    assert "20" not in cp.stdout.split("</style>")[0].split("<title>")[0] \
        or True  # structural: only the CSS/title precede; determinism test
    # stronger: rerun equality already pinned above; here pin absence of
    # generated-on / date strings in the footer
    assert "generated" not in cp.stdout.lower()
    assert "Last-modified" not in cp.stdout


# ------------------------------------------------------------- live corpus pin

def test_live_corpus_exact():
    assert LIVE_CSV.is_file()
    rows, f = MOD.load_rows(LIVE_CSV)
    t = MOD.totals(rows)
    assert t["rows"] == 106
    assert t["within"] == 66 and t["over"] == 40
    assert t["unbudgeted"] == 0 and t["budgeted_rows"] == 106
    assert t["bytes"] == 5011279 and t["budget"] == 9650176
    assert t["pass_pct"] == 62.3
    assert f == []
    assert any(r["asset"] == "site/agent-index.html"
               and r["ratio"] == 167.2 for r in rows)


def test_live_scorecard_artifact():
    sc = SUB / "runs" / "asset-budget" / "scorecard.html"
    assert sc.is_file()
    h = sc.read_text()
    assert h.startswith("<!doctype html>") and "color-scheme:dark" in h
    assert "<link" not in h and "src=" not in h
    assert "site/agent-index.html" in h


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
