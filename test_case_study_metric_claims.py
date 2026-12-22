"""test_case_study_metric_claims.py — W335 (root ft5 wave 335) pins for
scripts/check_case_study_metric_claims.py: the case-study headline metric
vs runs/*/results.json claim verifier.

Seven pins (offline, stdlib-only, tmp_path fixtures for the negative
control, ROOT-anchored, cwd-independent):

  P1 live census + CLEAN: 6 pages, 6 chart figures, 1 verified + 5
     unverified (census math verified + unverified == figures), 2 bars
     checked, findings 0 under every law.
  P2 negative control: a tmp mini-site fires V1-V7 with EXACT per-law
     counts (1/1/1/1/1/1/1) and nothing else.
  P3 law primitives: parse_citation / parse_pointers / walk_pointer /
     canon_unit / within_tolerance half-ULP rounding boundaries.
  P4 determinism: two audit() runs byte-identical (json + md).
  P5 md shape: schema line, all 7 law rows, CLEAN headline.
  P6 CLI contract: rc 0 clean / 2 findings, both reports written.
  P7 live structure invariant: every chart figure carries exactly two
     bars (before/after), every cited value parses, and the verified
     figure's pointers resolve to numbers in its results.json.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT / "scripts" / "check_case_study_metric_claims.py"

_spec = importlib.util.spec_from_file_location("cs_metric_claims", CHECKER)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

LAWS = mod.LAW_ORDER


def _run_audit(root: Path):
    return mod.audit(root)


def test_p1_live_census_and_clean():
    rep = _run_audit(ROOT)
    assert rep["schema"] == "l3-portfolio/case-study-metric-claims/v1"
    assert rep["pages"] == 6
    assert rep["figures"] == 6
    assert rep["verified_figures"] == 1
    assert rep["unverified_figures"] == 5
    assert rep["verified_figures"] + rep["unverified_figures"] == rep["figures"]
    assert rep["bars_checked"] == 2
    assert rep["findings_total"] == 0
    assert all(rep["findings_by_law"][law] == 0 for law in LAWS)


def _fig(source_attrs: str, aria: str, before: str, after: str) -> str:
    return (
        f'<figure><svg data-cs-chart="before-after"{source_attrs}'
        f' aria-label="{aria}">'
        f'<rect data-cs-bar="before" data-cs-value="{before}"/>'
        f'<rect data-cs-bar="after" data-cs-value="{after}"/>'
        "</svg></figure>\n"
    )


def test_p2_negative_control_exact_law_counts(tmp_path):
    root = tmp_path
    (root / "site" / "case-studies").mkdir(parents=True)
    (root / "runs" / "x").mkdir(parents=True)
    # a.c = 5, a.b = 100.4: every non-violated bar cites the TRUE value 5
    # so each figure fires exactly one law.
    (root / "runs" / "x" / "results.json").write_text(
        json.dumps({"a": {"b": 100.4, "c": 5}, "n": [7, 8]}), encoding="utf-8"
    )
    src = ' data-cs-source="runs/x/results.json"'
    ptr_bc = ' data-cs-source-pointers="before=/a/b@ms;after=/a/c@ms"'
    ptr_cc = ' data-cs-source-pointers="before=/a/c@ms;after=/a/c@ms"'
    page = root / "site" / "case-studies" / "bad.html"
    page.write_text(
        # V2: bars, no source, no unverified declaration
        _fig("", "x: 1 ms before versus 2 ms after", "1 ms", "2 ms")
        # V3: source file missing on disk
        + _fig(' data-cs-source="runs/gone/results.json"' + ptr_bc,
               "x: 1 ms before versus 5 ms after", "1 ms", "5 ms")
        # V4: pointer target missing
        + _fig(src + ' data-cs-source-pointers="before=/a/nope@ms;after=/a/c@ms"',
               "x: 1 ms before versus 5 ms after", "1 ms", "5 ms")
        # V5: unit mismatch (pointer @s vs cited ms; value 5 == 5 passes)
        + _fig(src + ' data-cs-source-pointers="before=/a/c@s;after=/a/c@ms"',
               "x: 5 ms before versus 5 ms after", "5 ms", "5 ms")
        # V6: value mismatch (99.9 vs 100.4 at 1 decimal)
        + _fig(src + ptr_bc, "x: 99.9 ms before versus 5 ms after",
               "99.9 ms", "5 ms")
        # V7: aria pair disagrees with the bar (bar 5 ms, aria 3 ms)
        + _fig(src + ptr_cc, "x: 5 ms before versus 3 ms after",
               "5 ms", "5 ms"),
        encoding="utf-8",
    )
    # V1: a second page with no chart at all
    (root / "site" / "case-studies" / "nochart.html").write_text(
        "<html><body>plain</body></html>", encoding="utf-8"
    )
    rep = _run_audit(root)
    by = rep["findings_by_law"]
    assert by == {
        "page_without_chart": 1,
        "figure_source_missing": 1,
        "results_unparseable": 1,
        "pointer_missing": 1,
        "unit_mismatch": 1,
        "value_mismatch": 1,
        "aria_value_mismatch": 1,
    }, by
    assert rep["findings_total"] == 7
    assert rep["figures"] == 6
    assert rep["verified_figures"] == 5
    assert rep["unverified_figures"] == 0


def test_p3_law_primitives():
    # citations
    assert mod.parse_citation("1,327 ms") == (1327.0, "ms", 0)
    assert mod.parse_citation("123.8 ms") == (123.8, "ms", 1)
    assert mod.parse_citation("196,608 tok") == (196608.0, "tok", 0)
    assert mod.parse_citation("19.8 GiB") == (19.8, "GiB", 1)
    assert mod.parse_citation("nope") is None
    assert mod.parse_citation("12 3") is None  # no unit word
    # units normalise
    assert mod.canon_unit("milliseconds") == "ms"
    assert mod.canon_unit("MSEC") == "ms"
    assert mod.canon_unit("tokens") == "tok"
    # pointers
    assert mod.parse_pointers("before=/a/b@ms;after=/a/c@ms") == {
        "before": ("/a/b", "ms"), "after": ("/a/c", "ms"),
    }
    assert mod.parse_pointers("garbage") == {}
    # walking
    doc = {"a": {"b": 1.5}, "n": [7, 8]}
    assert mod.walk_pointer(doc, "/a/b") == (True, 1.5)
    assert mod.walk_pointer(doc, "/n/1") == (True, 8)
    assert mod.walk_pointer(doc, "/n/9") == (False, None)
    assert mod.walk_pointer(doc, "/a/zz") == (False, None)
    assert mod.walk_pointer(doc, "a/b") == (False, None)  # no leading slash
    # half-ULP rounding boundaries
    assert mod.within_tolerance(1327.0, 1327.4, 0)      # rounds to 1327
    assert not mod.within_tolerance(1327.0, 1327.6, 0)  # would round to 1328
    assert mod.within_tolerance(123.8, 123.84, 1)
    assert not mod.within_tolerance(123.8, 123.86, 1)
    assert mod.within_tolerance(2443.3, 2443.3, 1)      # exact


def test_p4_determinism():
    r1 = _run_audit(ROOT)
    r2 = _run_audit(ROOT)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    assert mod.render_md(r1) == mod.render_md(r2)


def test_p5_md_shape():
    rep = _run_audit(ROOT)
    md = mod.render_md(rep)
    assert "`l3-portfolio/case-study-metric-claims/v1`" in md
    for law in LAWS:
        assert f"- {law}: " in md
    assert "**CLEAN**" in md
    # a findings report lists each finding line
    rep2 = dict(rep)
    rep2["findings_total"] = 1
    rep2["findings"] = [{"law": "value_mismatch", "page": "p", "detail": "d"}]
    md2 = mod.render_md(rep2)
    assert "`value_mismatch` p: d" in md2
    assert "**CLEAN**" not in md2


def test_p6_cli_contract(tmp_path):
    md = tmp_path / "out.md"
    js = tmp_path / "out.json"
    rc = mod.main(["--root", str(ROOT), "--md", str(md), "--json", str(js),
                   "--quiet"])
    assert rc == 0
    assert md.exists() and js.exists()
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["findings_total"] == 0
    # findings root -> rc 2
    bad = tmp_path / "badroot"
    (bad / "site" / "case-studies").mkdir(parents=True)
    (bad / "site" / "case-studies" / "x.html").write_text(
        "<html><body>no chart</body></html>", encoding="utf-8"
    )
    rc2 = mod.main(["--root", str(bad), "--md", str(md), "--json", str(js),
                    "--quiet"])
    assert rc2 == 2


def test_p7_live_structure_invariant():
    pages = sorted((ROOT / "site" / "case-studies").glob("*.html"))
    assert len(pages) == 6
    verified_pointers_ok = 0
    for page in pages:
        html = page.read_text(encoding="utf-8")
        figs = mod.FIGURE_RE.findall(html)
        assert len(figs) == 1, f"{page.name}: expected exactly 1 chart"
        bars = mod.BAR_RE.findall(figs[0])
        assert sorted(name for name, _ in bars) == ["after", "before"]
        for _, cited in bars:
            assert mod.parse_citation(cited) is not None, cited
        tag = mod.FIGURE_TAG_RE.match(figs[0]).group(0)
        src = mod.SOURCE_RE.search(tag)
        if src:
            doc = json.loads((ROOT / src.group(1)).read_text(encoding="utf-8"))
            ptrs = mod.parse_pointers(mod.POINTERS_RE.search(tag).group(1))
            for bar_name, _ in bars:
                ok, val = mod.walk_pointer(doc, ptrs[bar_name][0])
                assert ok and isinstance(val, (int, float))
                verified_pointers_ok += 1
    assert verified_pointers_ok == 2  # the single verified figure's bars
