"""W216 — test suite for tools/font_subset_budget.py (font-subset byte-budget
reporter, CSV -> MD, schema l3-portfolio/font-subset-budget/v1). 18 pins P1-P18.
Loader name: font_subset_budget_w216 (unique basename/module discipline).
Every manifest is synthetic and written to tmp_path: no dogfood paths, no
network, no clock."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "font_subset_budget.py"
EXAMPLE = HERE / "tools" / "font_subset_budget_example.csv"


def _load():
    spec = importlib.util.spec_from_file_location("font_subset_budget_w216", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["font_subset_budget_w216"] = mod
    spec.loader.exec_module(mod)
    return mod


FSB = _load()

HEADER = ("page,font_family,weight,style,format,bytes,"
          "unicode_ranges,variable,preload")


def _csv(*rows):
    return "\n".join((HEADER,) + rows) + "\n"


CLEAN = _csv(
    "home,Example Sans,400,normal,woff2,34000,latin,yes,yes",
)


def _run(text, tmp_path, *extra):
    p = tmp_path / "manifest.csv"
    p.write_text(text, encoding="utf-8")
    return FSB.main([str(p), *extra])


def _audit(text, **kw):
    return FSB.audit(FSB.load_rows(text), **kw)


def _laws(result):
    return sorted({f["law"] for f in result["findings"]})


# ---------------------------------------------------------------- P1 clean
def test_clean_manifest_is_silent():
    r = _audit(CLEAN)
    assert r["rc"] == 0
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["severity_counts"] == {"high": 0, "medium": 0, "low": 0}
    md = FSB.render_md(r, "clean.csv")
    assert "_None." in md
    assert "_Nothing to remediate._" in md


# ------------------------------------------------------------------ P2 F1
def test_f1_oversized_file_fires_and_budget_edge_is_silent():
    over = _audit(_csv("home,F,400,normal,woff2,100001,latin,yes,no"))
    assert _laws(over) == ["F1"]
    assert over["findings"][0]["severity"] == "high"
    assert "100001 B, 1 B over the 100000 B per-file budget" in over["findings"][0]["detail"]
    assert over["findings"][0]["bytes"] == 100001
    assert over["rc"] == 1
    # exactly at the budget is NOT over it
    at = _audit(_csv("home,F,400,normal,woff2,100000,latin,yes,no"))
    assert at["findings"] == []


# ------------------------------------------------------- P3 threshold args
def test_f1_threshold_is_overridable(tmp_path):
    text = _csv("home,F,400,normal,woff2,120000,latin,yes,no")
    assert _run(text, tmp_path, "--quiet") == 1
    assert _run(text, tmp_path, "--quiet", "--max-file-bytes", "200000") == 0
    r = _audit(text, max_file_bytes=50000)
    assert r["thresholds"]["max_file_bytes"] == 50000
    assert r["findings"][0]["budget"] == 50000


# ------------------------------------------------------------------ P4 F2
def test_f2_page_total_and_per_page_table():
    text = _csv(
        "home,F,400,normal,woff2,200000,latin,yes,no",
        "home,G,400,normal,woff2,200000,latin,no,no",
        "pricing,F,400,normal,woff2,10000,latin,yes,no",
    )
    r = _audit(text)
    f2 = [f for f in r["findings"] if f["law"] == "F2"]
    assert len(f2) == 1
    assert f2[0]["page"] == "home"
    assert f2[0]["bytes"] == 400000
    assert "100000 B over the 300000 B per-page budget" in f2[0]["detail"]
    md = FSB.render_md(r, "x.csv")
    assert "| home | 400000 | 100000 B |" in md
    assert "| pricing | 10000 | — |" in md


# ------------------------------------------------------------------ P5 F3
def test_f3_redundant_static_weights_fire_past_budget():
    four = _csv(*("home,F,%d,normal,woff2,30000,latin,no,no" % w
                  for w in (300, 400, 500, 700)))
    assert [f for f in _audit(four)["findings"] if f["law"] == "F3"] == []
    five = _csv(*("home,F,%d,normal,woff2,30000,latin,no,no" % w
                  for w in (300, 400, 500, 600, 700)))
    r = _audit(five)
    f3 = [f for f in r["findings"] if f["law"] == "F3"]
    assert len(f3) == 1
    assert f3[0]["count"] == 5 and f3[0]["budget"] == 4
    assert "300, 400, 500, 600, 700" in f3[0]["detail"]
    # a variable family is exempt: the wght axis replaces the stack
    var = _csv(*("home,F,%d,normal,woff2,30000,latin,yes,no" % w
                 for w in (300, 400, 500, 600, 700)))
    assert [f for f in _audit(var)["findings"] if f["law"] == "F3"] == []


# ------------------------------------------------------------------ P6 F4
def test_f4_legacy_format_without_woff2():
    legacy = _csv("home,F,400,normal,ttf,90000,latin,no,no")
    f4 = [f for f in _audit(legacy)["findings"] if f["law"] == "F4"]
    assert len(f4) == 1
    assert f4[0]["formats"] == ["ttf"]
    assert "served only as ttf" in f4[0]["detail"]
    # a woff2 sibling silences it
    sibling = _csv("home,F,400,normal,ttf,90000,latin,no,no",
                   "home,F,400,normal,woff2,42000,latin,no,no")
    assert [f for f in _audit(sibling)["findings"] if f["law"] == "F4"] == []
    # per group: a woff2 at 400 does not cover a ttf at 700
    mixed = _csv("home,F,400,normal,woff2,42000,latin,no,no",
                 "home,F,700,normal,ttf,90000,latin,no,no")
    f4b = [f for f in _audit(mixed)["findings"] if f["law"] == "F4"]
    assert len(f4b) == 1 and f4b[0]["weight"] == 700


# ------------------------------------------------------------------ P7 F5
def test_f5_wide_and_undeclared_unicode_ranges():
    wide = _csv("home,F,400,normal,woff2,60000,latin;latin-ext;cyrillic;yrs,no,no")
    f5 = [f for f in _audit(wide)["findings"] if f["law"] == "F5"]
    assert len(f5) == 1
    assert f5[0]["count"] == 4
    # ranges are sorted, so the finding is deterministic regardless of CSV order
    assert "cyrillic;latin;latin-ext;yrs" in f5[0]["detail"]
    # exactly at the budget is silent
    at = _csv("home,F,400,normal,woff2,60000,latin;latin-ext;cyrillic,no,no")
    assert [f for f in _audit(at)["findings"] if f["law"] == "F5"] == []
    # undeclared range on a big file is the "whole font shipped" case
    undecl = _csv("home,F,400,normal,woff2,60000,,,no,no")
    u = [f for f in _audit(undecl)["findings"] if f["law"] == "F5"]
    assert len(u) == 1 and "no unicode_ranges declared" in u[0]["detail"]
    # undeclared range on a small file is silent (already subset by size)
    small = _csv("home,F,400,normal,woff2,20000,,,no,no")
    assert [f for f in _audit(small)["findings"] if f["law"] == "F5"] == []


# ------------------------------------------------------------------ P8 F6
def test_f6_duplicate_row_counts_once_per_extra_copy():
    dup = _csv("home,F,400,normal,woff2,34000,latin,yes,no",
               "home,F,400,normal,woff2,34000,latin,yes,no",
               "home,F,400,normal,woff2,34000,latin,yes,no")
    f6 = [f for f in _audit(dup)["findings"] if f["law"] == "F6"]
    assert len(f6) == 2  # every copy past the first is reported
    # both point back at the FIRST occurrence (row 2); the second copy is row 3,
    # the third is row 4 — the tool never re-pins `seen`, so first_line stays 2
    assert [f["first_line"] for f in f6] == [2, 2]
    assert [f["line"] for f in f6] == [3, 4]
    assert "rows 2 and 3" in f6[0]["detail"] and "rows 2 and 4" in f6[1]["detail"]
    distinct = _csv("home,F,400,normal,woff2,34000,latin,yes,no",
                    "home,F,400,normal,woff2,33900,latin,yes,no")
    assert [f for f in _audit(distinct)["findings"] if f["law"] == "F6"] == []


# ------------------------------------------------------------------ P9 F7
def test_f7_variable_family_split_across_weights():
    split = _csv("home,F,400,normal,woff2,310000,latin,yes,no",
                 "home,F,700,normal,woff2,310000,latin,yes,no")
    f7 = [f for f in _audit(split)["findings"] if f["law"] == "F7"]
    assert len(f7) == 1
    assert f7[0]["count"] == 2
    assert "the wght axis already lives inside the file" in f7[0]["detail"]
    single = _csv("home,F,400,normal,woff2,310000,latin,yes,no")
    assert [f for f in _audit(single)["findings"] if f["law"] == "F7"] == []


# ----------------------------------------------------------------- P10 A1
def test_a1_normalisation_variants_are_rc_neutral():
    text = _csv("home,Example Sans,400,normal,woff2,34000,latin,yes,no",
                "home,example sans,400,normal,woff2,34000,latin,yes,no")
    r = _audit(text)
    assert r["rc"] == 0, "an advisory alone must not bump the exit code"
    assert len(r["advisories"]) == 1
    a = r["advisories"][0]
    assert a["law"] == "A1"
    assert sorted(a["names"]) == ["Example Sans", "example sans"]
    assert "splits the per-family weight census" in a["detail"]
    assert "## Advisories (rc-neutral)" in FSB.render_md(r, "x.csv")


# ---------------------------------------------------------------- P11 P12
def test_header_validation(tmp_path):
    assert _run("page,font_family,weight\nhome,F,400\n", tmp_path, "--quiet") == 2
    bad = _run("page,font_family,weight,style,format,bytes\nhome,F,400,normal,woff2,1\n",
               tmp_path, "--quiet")
    assert bad == 0  # optional columns may be absent entirely
    # order-free header
    shuffled = ("bytes,format,style,weight,font_family,page\n"
                "34000,woff2,normal,400,Example Sans,home\n")
    assert _run(shuffled, tmp_path, "--quiet") == 0
    # JSON input is rejected with a message, not a traceback
    assert _run('{"rows": []}\n', tmp_path, "--quiet") == 2


@pytest.mark.parametrize("row", [
    "home,F,400,normal,woff2,abc,latin,no,no",     # non-integer bytes
    "home,F,40x,normal,woff2,100,latin,no,no",     # non-integer weight
    "home,F,901,normal,woff2,100,latin,no,no",     # weight above range
    "home,F,99,normal,woff2,100,latin,no,no",      # weight below range
    "home,F,400,bold,woff2,100,latin,no,no",       # bad style
    "home,F,400,normal,svg,100,latin,no,no",       # bad format
    "home,F,400,normal,woff2,-5,latin,no,no",      # negative bytes
    ",F,400,normal,woff2,100,latin,no,no",         # empty page
    "home,,400,normal,woff2,100,latin,no,no",      # empty family
])
def test_bad_rows_exit_two(tmp_path, row):
    assert _run(_csv(row), tmp_path, "--quiet") == 2


def test_usage_errors_are_messages_not_tracebacks(tmp_path, capsys):
    missing = FSB.main([str(tmp_path / "nope.csv"), "--quiet"])
    assert missing == 2
    assert "font_subset_budget.py:" in capsys.readouterr().err
    empty = tmp_path / "empty.csv"
    empty.write_text(HEADER + "\n\n", encoding="utf-8")
    assert FSB.main([str(empty), "--quiet"]) == 2
    assert "no data rows" in capsys.readouterr().err


# ----------------------------------------------------------------- P13
def test_bom_and_blank_lines_are_tolerated(tmp_path):
    text = "\ufeff" + HEADER + "\n\n" + \
        "home,F,400,normal,woff2,34000,latin,yes,no\n\n" + \
        "pricing,G,400,normal,woff2,28000,latin,no,no\n"
    assert _run(text, tmp_path, "--quiet") == 0
    rows = FSB.load_rows(text)
    assert [r["page"] for r in rows] == ["home", "pricing"]
    assert rows[0]["family_key"] == "f"
    assert rows[0]["unicode_ranges"] == ("latin",)


# ----------------------------------------------------------------- P14
def test_determinism_and_sorting():
    text = _csv(
        "home,Serif,400,normal,ttf,148000,latin,no,no",
        "home,Sans,400,normal,woff2,34000,latin,yes,no",
        "pricing,Mono,400,normal,otf,90000,,,no,no",
    )
    a = json.dumps(_audit(text), sort_keys=True)
    b = json.dumps(_audit(text), sort_keys=True)
    assert a == b
    laws = [f["law"] for f in _audit(text)["findings"]]
    ranks = [FSB.SEVERITY_ORDER[f["severity"]]
             for f in _audit(text)["findings"]]
    assert ranks == sorted(ranks), "findings must sort high -> medium -> low"
    assert laws == sorted(laws, key=lambda l: (
        FSB.SEVERITY_ORDER[next(f["severity"] for f in _audit(text)["findings"]
                                if f["law"] == l)], l))


# ----------------------------------------------------------------- P15
def test_main_output_modes(tmp_path, capsys):
    text = _csv("home,F,400,normal,woff2,148000,latin,no,no")
    rc = _run(text, tmp_path)
    out = capsys.readouterr().out
    assert rc == 1
    assert out.startswith("# Font subset byte budget —")
    assert "| high | F1 | home | F | 400 |" in out
    assert "- **F1** —" in out  # remediation section
    capsys.readouterr()
    assert _run(text, tmp_path, "--quiet") == 1
    assert capsys.readouterr().out == ""
    capsys.readouterr()
    assert _run(text, tmp_path, "--json") == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/font-subset-budget/v1"
    assert payload["tool"] == "font_subset_budget.py"


def test_md_flag_writes_both_artifacts(tmp_path, monkeypatch):
    # REPORTS_DIR is redirected so this test cannot clobber the committed
    # reports/font-subset-budget-audit.{md,json} with a different source string.
    monkeypatch.setattr(FSB, "REPORTS_DIR", tmp_path / "reports")
    rc = FSB.main([str(EXAMPLE), "--md", "--quiet"])
    assert rc == 1
    md = tmp_path / "reports" / "font-subset-budget-audit.md"
    js = tmp_path / "reports" / "font-subset-budget-audit.json"
    assert md.exists() and js.exists()
    body = md.read_text(encoding="utf-8")
    assert body.startswith("# Font subset byte budget —")
    assert "| high | F1 | home | Example Serif | 300 |" in body
    assert json.loads(js.read_text(encoding="utf-8"))["schema"] == \
        "l3-portfolio/font-subset-budget/v1"


# ----------------------------------------------------------------- P16
def test_example_census_and_all_laws_fire():
    r = _audit(EXAMPLE.read_text(encoding="utf-8"))
    c = r["census"]
    assert c["rows"] == 12
    assert c["pages"] == 3
    assert c["family_names"] == ["Example Mono", "Example Sans", "Example Serif",
                                 "example sans"]
    assert c["formats"] == ["otf", "ttf", "woff", "woff2"]
    assert c["total_bytes"] == 968700
    assert c["woff2_bytes"] == 232200
    assert c["woff2_share"] == pytest.approx(0.2397, abs=1e-4)
    assert c["largest_file_bytes"] == 151000
    assert c["per_page_bytes"] == {"blog": 101900, "home": 838800,
                                   "pricing": 28000}
    assert _laws(r) == ["F1", "F2", "F3", "F4", "F5", "F6", "F7"]
    assert r["severity_counts"] == {"high": 7, "medium": 11, "low": 1}
    assert len(r["findings"]) == 19
    assert [a["law"] for a in r["advisories"]] == ["A1"]
    assert r["rc"] == 1


# ----------------------------------------------------------------- P17
def test_result_shape_pins():
    r = _audit(CLEAN)
    assert set(r) == {"schema", "tool", "rc", "thresholds", "census",
                      "severity_counts", "findings", "advisories"}
    assert r["thresholds"] == {"max_file_bytes": 100000, "max_page_bytes": 300000,
                               "max_weights": 4, "max_unicode_ranges": 3}
    assert set(r["census"]) == {"rows", "pages", "families", "family_names",
                                "formats", "total_bytes", "woff2_bytes",
                                "woff2_share", "largest_file_bytes",
                                "per_page_bytes"}
    for f in r["findings"]:
        assert {"severity", "law", "page", "font_family", "weight", "detail"} <= set(f)
    assert FSB.COLUMNS == ("page", "font_family", "weight", "style", "format",
                           "bytes", "unicode_ranges", "variable", "preload")


# ----------------------------------------------------------------- P18
def test_normalisation_of_optional_flags():
    rows = FSB.load_rows(_csv(
        "home,F,400,normal,woff2,34000,latin,YES,Y",
        "home,G,400,normal,woff2,34000,latin,true,1",
        "home,H,400,normal,woff2,34000,latin,,",
    ))
    assert [r["variable"] for r in rows] == ["yes", "yes", "no"]
    assert [r["preload"] for r in rows] == ["yes", "yes", "no"]
    # case-insensitive format/style/range normalisation
    rows2 = FSB.load_rows(_csv("home,F,400,Normal,WOFF2,34000,Latin;yrs,no,no"))
    assert rows2[0]["format"] == "woff2"
    assert rows2[0]["style"] == "normal"
    assert rows2[0]["unicode_ranges"] == ("latin", "yrs")
