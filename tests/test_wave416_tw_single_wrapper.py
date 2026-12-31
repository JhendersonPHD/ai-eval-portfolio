"""mm2 wave 416 — pins for scripts/check_tw_single_wrapper.py.

The gate enforces the d3c477ab single-wrapper law (N1, error) plus the mobile
nested-scrollport law (N2, advisory) on site/*.html. These pins prove the gate
is NOT vacuous (a real double `.tw` fixture goes red) and that its CSS scroll
class extraction is stricter than the sibling's: `main table:not(.tw table)
{overflow-x:auto}` must NOT register `.tw`, because the `.tw` inside `:not()` is
a NEGATIVE match — the element being styled is the table, not the wrapper.

tmp_path fixtures only; no site/*.html is written and nothing is copied.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts" / "check_tw_single_wrapper.py"
SITE = ROOT / "site"

# Pages whose `.tw` sits inside a second, non-`.tw` scroll container. Frozen as
# of wave 447 (see test_real_site_nested_scrollport_drift_is_recorded). Adding a
# page here is a deliberate decision, never a reflex to a red test.
N2_ACCEPTED = {
    'architecture.html',
    'benchmark-promptdiff-telemetry-lab.html',
    'benchmark-repro-oss-lab.html',
    'calibration-pareto-safety-eval-lab.html',
    'canonical-csp-keyboard-lab.html',
    'case-study-readability-lab.html',
    'casestudy-jsonld-atom-syndication-lab.html',
    'client-kit.html',
    'crawl-canonical-jsonld-lab.html',
    'cwv-csp-print-hygiene-lab.html',
    'datalist-dialog-time-output-contrast-lab.html',
    'eval-pareto-ci-tiebreak-h3-telemetry-lab.html',
    'eval-schema-transcript-lab.html',
    'exec-brief-grant-evidence-budget-lab.html',
    'jsonld-sitemap-readability-lab.html',
    'jsonld-social-schema-lab.html',
    'link-social-css-jsonld-og-inventory-lab.html',
    'media-font-budget-lab.html',
    'mobile-cls-weight-a11y-lab.html',
    'og-cue-sheet-js-budget-lab.html',
    'og-jsonld-webvitals-rel-heading-css-lab.html',
    'oss-rag-cua-h3-showcase-lab.html',
    'oss-tools-hub.html',
    'picture-svg-srcset-figcaption-a11y-lab.html',
    'print-viewport-iframe-nav-a11y-lab.html',
    'responsive-srcset-fieldset-lab.html',
    'svg-css-print-a11y-lab.html',
    'svg-picture-zindex-a11y-lab.html',
    'svg-table-lang-form-details-canonical-lab.html',
    'video-og-link-aspect-lab.html',
    'video-storyboard-pareto-glossary-lab.html',
}


def _load(name: str = "w416_gate"):
    spec = _ilu.spec_from_file_location(name, GATE)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str], name: str = "w416_gate") -> Tuple[int, str, str]:
    mod = _load(name)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _page(body: str) -> str:
    return ("<!doctype html><html><head>"
            '<link rel="stylesheet" href="style.css"></head>'
            f"<body><main><h1>Lab</h1>{body}</main></body></html>")


def _tbl(cols: int = 7) -> str:
    head = "".join(f"<th>H{i}</th>" for i in range(cols))
    row = "".join("<td>v</td>" for _ in range(cols))
    return (f"<table><thead><tr>{head}</tr></thead>"
            f"<tbody><tr>{row}</tr></tbody></table>")


def _tw(inner: str) -> str:
    return ('<div class="tw" tabindex="0" role="region" aria-label="Table">'
            f"{inner}</div>")


# ------------------------------------------------------------- the two laws

def test_single_tw_is_clean(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "ok.html").write_text(_page(_tw(_tbl())), encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 0, out
    assert rep["findings"] == []
    assert rep["census"]["tables_with_tw"] == 1
    assert rep["census"]["tables_multi_tw"] == 0


def test_nested_double_tw_is_n1_error(tmp_path: Path) -> None:
    """The exact d3c477ab regression: `.tw` inside `.tw`."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "bad.html").write_text(_page(_tw(_tw(_tbl()))), encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 1, out
    assert [f["law"] for f in rep["findings"]] == ["N1"]
    assert "nested" in rep["findings"][0]["detail"]
    assert rep["census"]["tables_multi_tw"] == 1


def test_triple_tw_still_one_n1_per_table(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "bad3.html").write_text(
        _page(_tw(_tw(_tw(_tbl())))), encoding="utf-8")
    j = tmp_path / "r.json"
    _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert [f["law"] for f in rep["findings"]] == ["N1"]
    assert "3 nested" in rep["findings"][0]["detail"]


def test_two_sibling_tables_each_reported(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "two.html").write_text(
        _page(_tw(_tw(_tbl())) + _tw(_tw(_tbl(4)))), encoding="utf-8")
    j = tmp_path / "r.json"
    _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert [f["law"] for f in rep["findings"]] == ["N1", "N1"]
    assert rep["census"]["tables_multi_tw"] == 2


def test_tw_inside_another_scroll_container_is_n2(tmp_path: Path) -> None:
    """cua-dpr-sticky-explorer shape: `.scroll` (declared scroll) around a
    single `.tw`. Advisory by default, error under --strict-advisories."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "nest.html").write_text(
        _page('<div class="scroll" tabindex="0" style="overflow-x:auto">'
              + _tw(_tbl()) + "</div>"), encoding="utf-8")
    j = tmp_path / "r.json"
    rc, _, _ = _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 0, "N2 must be rc-neutral without --strict-advisories"
    assert [f["law"] for f in rep["findings"]] == ["N2"]
    assert rep["census"]["tables_nested_scrollport"] == 1
    rc2, _, _ = _run(["--root", str(site), "--json-out", str(j),
                      "--strict-advisories"])
    assert rc2 == 1


def test_plain_block_parent_is_not_a_scroll_container(tmp_path: Path) -> None:
    """A `<div>` with no overflow declaration is NOT a second scrollport, so a
    `.tw` inside a bare wrapper stays clean."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "bare.html").write_text(
        _page("<div class=\"card\">" + _tw(_tbl()) + "</div>"),
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(["--root", str(site), "--json-out", str(j)])
    assert rc == 0, out
    assert json.loads(j.read_text(encoding="utf-8"))["findings"] == []


def test_presentation_table_is_exempt(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    tbl = _tbl().replace("<table>", '<table role="presentation">')
    (site / "pres.html").write_text(_page(_tw(_tw(tbl))), encoding="utf-8")
    j = tmp_path / "r.json"
    rc, _, _ = _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 0
    assert rep["findings"] == []
    assert rep["census"]["tables_exempt_presentation"] == 1


# ------------------------------------------------------- the accurate extractor

def test_not_selector_never_registers_the_wrapper() -> None:
    """`main table:not(.tw table){overflow-x:auto}` styles the TABLE, not the
    wrapper. Registering `.tw` here would make every wrapped table look
    double-wrapped (this is the sibling gate's known over-collection)."""
    gate = _load()
    css = ("main table:not(.tw table):not(.oc-wrap table)"
           "{display:block;overflow-x:auto}\n"
           ".tw{overflow-x:auto}\n")
    got = gate.scroll_classes_from_css(css)
    assert "tw" in got, "the positive .tw rule must register"
    assert "oc-wrap" not in got, ":not() bodies must be blanked"


def test_media_and_at_rules_are_parsed_not_eaten() -> None:
    """A naive `}` split swallows the first rule inside every @media block."""
    gate = _load()
    css = ("@media (max-width:640px){\n"
           "  .phone-scroll{overflow-x:auto}\n"
           "  .plain{color:red}\n"
           "}\n")
    got = gate.scroll_classes_from_css(css)
    assert got == {"phone-scroll"}, got


def test_only_last_compound_contributes_tokens() -> None:
    gate = _load()
    css = (".card .table-scroll{overflow-x:auto}\n"
           ".grid > tbody{overflow-x:auto}\n")
    got = gate.scroll_classes_from_css(css)
    assert got == {"table-scroll"}, got


def test_inline_overflow_counts_without_stylesheet(tmp_path: Path) -> None:
    """`.tw` alone is enough for N1 even when no CSS resolves (offline page)."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "nocss.html").write_text(
        "<!doctype html><html><body>" + _tw(_tw(_tbl())) + "</body></html>",
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, _, _ = _run(["--root", str(site), "--json-out", str(j)])
    assert rc == 1
    assert json.loads(j.read_text(encoding="utf-8"))["findings"][0]["law"] \
        == "N1"


# ------------------------------------------------------------- input contract

def test_missing_root_is_input_law(tmp_path: Path) -> None:
    rc, _, err = _run(["--root", str(tmp_path / "nope")])
    assert rc == 2
    assert "InputLaw" in err


def test_empty_root_is_input_law(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    rc, _, err = _run(["--root", str(site)])
    assert rc == 2
    assert "no *.html" in err


def test_page_html_is_never_read(tmp_path: Path) -> None:
    """HARD LOCK: site/page.html is quarantined; the gate shares the sibling's
    walk_html, so a double `.tw` in page.html must not reach the report."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "page.html").write_text(_page(_tw(_tw(_tbl()))), encoding="utf-8")
    (site / "real.html").write_text(_page(_tw(_tbl())), encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 0, out
    assert rep["census"]["files_scanned"] == 1
    assert "page.html" not in out


def test_output_is_deterministic(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    for name in ("b.html", "a.html", "c.html"):
        (site / name).write_text(_page(_tw(_tw(_tbl()))), encoding="utf-8")
    j1, j2 = tmp_path / "1.json", tmp_path / "2.json"
    _run(["--root", str(site), "--json-out", str(j1)], "g1")
    _run(["--root", str(site), "--json-out", str(j2)], "g2")
    assert j1.read_text() == j2.read_text()
    pages = [f["page"] for f in json.loads(j1.read_text())["findings"]]
    assert pages == sorted(pages), pages


def test_json_schema_shape(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "x.html").write_text(_page(_tw(_tbl())), encoding="utf-8")
    j = tmp_path / "r.json"
    _run(["--root", str(site), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["schema"] == "l3-portfolio/tw-single-wrapper/v1"
    assert set(rep["census"]) == {
        "files_scanned", "tables_total", "tables_exempt_presentation",
        "tables_with_tw", "tables_multi_tw", "tables_nested_scrollport",
        "by_law"}
    for f in rep["findings"]:
        assert set(f) == {"law", "page", "line", "detail"}


# --------------------------------------------------------------- real site

def test_real_site_has_zero_nested_tw_wrappers() -> None:
    """d3c477ab holds today: no table on the site is double-`.tw`-wrapped, and
    the site must never regress into it. N1 at 0 is a PASS condition here, so
    the fixture tests above are what prove the law can fire."""
    j = tmp_path_json = Path("/tmp") / "w416_site_tw.json"
    rc, out, _ = _run(["--root", str(SITE), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 0, out
    assert rep["census"]["tables_multi_tw"] == 0
    assert not [f for f in rep["findings"] if f["law"] == "N1"]
    assert rep["census"]["tables_with_tw"] >= 200
    assert tmp_path_json.exists()


def test_real_site_nested_scrollport_drift_is_recorded() -> None:
    """W416 measured 5 tables that put a single `.tw` inside a second scroll
    container. W419 removed the redundant outer wrapper on all 5 — the `.tw`
    is now the only scroll owner — and pinned N2 at 0.

    W447 flattened the doubled `.tw` scrollport WRAPPERS (law N1, 62 -> 0
    violations). Those outer wrappers had themselves been the "second scroll
    container" that N2 counts, so 13 pages moved from an N1 finding to an N2
    finding and 2 lab pages (architecture, exec-brief-grant-evidence-budget-lab)
    that carried N2 all along entered the tally: 37 pages, 180 tables whose
    `.tw` sits inside a NON-`.tw` scroll container (`.oc-wrap`, `.pin`, a
    sticky-grid cell, …). W458 clipped six lab/tool wrappers (bsd, ipb,
    kv-slo-simulator, lfp, print-checklist, twg) so their `.tw` is the only
    scroll container again: those 6 pages / 27 tables LEFT the tally — the
    drop is the fix, each outer wrapper could never overflow (inner capped at
    max-width:100%). The remaining nesting is physical markup (`.oc-wrap`,
    `.pin`, sticky-grid cells); W447 made the census honest, it did not
    create it.

    This pin freezes the accepted N2 set: any NEW page joining it is red.
    N2 is advisory (rc 0), so the gate does not block on it — this test does."""
    j = Path("/tmp") / "w416_site_tw_drift.json"
    _run(["--root", str(SITE), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    drift = {f["page"] for f in rep["findings"] if f["law"] == "N2"}
    assert drift == N2_ACCEPTED, (
        "new N2 page(s): %s" % sorted(drift - N2_ACCEPTED))
    assert rep["census"]["tables_nested_scrollport"] == 153
    assert rep["census"]["tables_multi_tw"] == 0
