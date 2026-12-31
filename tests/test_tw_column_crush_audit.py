"""Wave 446 (mm2) — the cell-level column-crush audit and the floor it guards.

The W446/W447 stylesheet floor (`.tw table:has(thead th:nth-child(4))` cell
`min-width` inside `@media screen and (max-width:640px)`) exists because the
table-level clamp `min(480px,100%)` collapses to the container on a phone: the
wrapper stops scrolling and every column crushes instead. The failure is
invisible to the incumbent audits — `mobile_viewport_overflow_audit.py` sees no
page overflow (the wrapper contains the table) and `check_all_tables_scroll.py`
sees a scroll wrapper that is present but never scrolls.

These tests drive `tools/tw_column_crush_audit.py` against synthetic pages that
isolate each law in both directions, then against the real corpus to prove the
floor is load-bearing: with it, zero gated crushed cells; with `--baseline`
cancelling it, thousands.

The `:not(.tw .tw table)` scope was part of the wave-446 contract: a doubled
`.tw` wrapper already clipped the wide table at the outer scrollport, and
flooring through it turned that pair into an absorbed wrapper. Wave 447 then
flattened every doubled wrapper on the site (62 N1 violations -> 0), so the
guard lost its live subject and the shipped floor is unscoped. `FLOOR_SCOPED`
keeps the legacy shape measured, not asserted in prose.
"""
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "tw_column_crush_audit", ROOT / "tools" / "tw_column_crush_audit.py")
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

FLOOR = ("@media screen and (max-width:640px){"
         ".tw table:has(thead th:nth-child(4)) tbody td{min-width:11em}"
         ".tw table:has(thead th:nth-child(4)) tbody th{min-width:8em}}")
# The wave-446 shape: the SAME floor WITH the old `:not(.tw .tw table)` scope
# guard. Kept so the difference is measured, not asserted in prose — since
# wave 447 flattened every doubled `.tw` wrapper on the site, the guard has no
# live subject left, and the unscoped form is what style.css ships.
FLOOR_SCOPED = ("@media screen and (max-width:640px){"
                ".tw table:has(thead th:nth-child(4)):not(.tw .tw table) tbody td{min-width:11em}"
                ".tw table:has(thead th:nth-child(4)):not(.tw .tw table) tbody th{min-width:8em}}")
HEAD = ('<!doctype html><meta name="viewport" '
        'content="width=device-width,initial-scale=1">'
        '<style>body{margin:0;font-size:14px}'
        '.tw{overflow-x:auto;max-width:100%}'
        'table{border-collapse:collapse;width:100%}'
        'td,th{padding:9px 10px;overflow-wrap:anywhere}</style>')


def _page(tables_html: str, extra_css: str = "") -> str:
    return HEAD + f"<style>{extra_css}</style>" + tables_html


# Long enough that a crushed column cannot hold a single token: at 375px a
# 4-column table with no cell floor measures 4 crushed cells, 12 mid-token
# breaks, 9 of them numeric.
LONG = "sustained 1,234,567.890123 tok/s over 1,000 samples"


def _table(cols: int, rows: int, cell: str, first: str = "row") -> str:
    head = "".join(f"<th scope='col'>c{i}</th>" for i in range(cols))
    body = ""
    for r in range(rows):
        cells = f"<th scope='row'>{first} {r}</th>" + "".join(
            f"<td>{cell}</td>" for _ in range(cols - 1))
        body += f"<tr>{cells}</tr>"
    return (f"<div class='tw'><table><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def _run(site: pathlib.Path, rel: str, **kw):
    return mod.audit(site, files=[rel], viewports={"w375": (375, 800)}, **kw)


def _only(rep, viewport="w375"):
    tables = [t for p in rep["results"][viewport].values() for t in p["tables"]]
    assert len(tables) == 1, tables
    return tables[0], rep["per_viewport"][viewport]


def _site(tmp_path: pathlib.Path, html: str) -> pathlib.Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    (site / "p.html").write_text(html, encoding="utf-8")
    return site


def test_crushed_columns_are_counted_and_the_floor_clears_them(tmp_path):
    """A 4-column table with no cell floor crushes; the floor clears it."""
    html = _page(_table(4, 3, LONG))
    t, v = _only(_run(_site(tmp_path, html), "p.html"))
    assert t["cols"] == 4
    assert t["crushed"] == 4, t
    assert t["scrollable"] is False, t
    assert v["gated_crushed_cells"] == t["crushed"]
    assert v["worst_row"] == t["worst_row"] > 0, v

    fixed = _site(tmp_path / "b", _page(_table(4, 3, LONG), FLOOR))
    t2, v2 = _only(_run(fixed, "p.html"))
    assert t2["crushed"] == 0, t2
    assert t2["mid_token"] == 0, t2
    assert t2["scrollable"] is True and t2["artificial"] is False, t2
    assert v2["gated_crushed_cells"] == 0
    assert v2["worst_row"] < v["worst_row"], (v2, v)


def test_numeric_tokens_stop_splitting_under_the_floor(tmp_path):
    """A number wider than its cell is a mid-token break; the floor removes it."""
    html = _page(_table(4, 3, LONG))
    t, v = _only(_run(_site(tmp_path, html), "p.html"))
    assert t["numeric"] == 9, t
    assert t["mid_token"] == 12, t
    assert v["numeric_breaks"] == t["numeric"]

    fixed = _site(tmp_path / "b", _page(_table(4, 3, LONG), FLOOR))
    t2, v2 = _only(_run(fixed, "p.html"))
    assert t2["numeric"] == 0 and t2["mid_token"] == 0, t2
    assert v2["numeric_breaks"] == 0


def test_floor_that_manufactures_a_swipe_is_an_artificial_scroll(tmp_path):
    """Content that fits must not be forced to scroll by a min-width floor."""
    fits = _page(_table(2, 2, "ok"), "td,th{min-width:14em}")
    t, v = _only(_run(_site(tmp_path, fits), "p.html"))
    assert t["scrollable"] is True and t["artificial"] is True, t
    assert t["natural"] < t["cw"], t
    assert v["artificial_scroll"] == 1

    plain = _site(tmp_path / "b", _page(_table(2, 2, "ok")))
    t2, v2 = _only(_run(plain, "p.html"))
    assert t2["scrollable"] is False and t2["artificial"] is False, t2
    assert v2["artificial_scroll"] == 0


def test_gate_ignores_narrow_tables_and_gates_on_request(tmp_path):
    """A crushed 3-column table is reported but only gated at --min-cols 3."""
    site = _site(tmp_path, _page(_table(3, 3, LONG)))
    t, v = _only(_run(site, "p.html", min_cols=4))
    assert t["crushed"] == 4 and v["crushed_cells"] == t["crushed"]
    assert v["gated_tables"] == 0 and v["gated_crushed_cells"] == 0

    t3, v3 = _only(_run(site, "p.html", min_cols=3))
    assert v3["gated_tables"] == 1
    assert v3["gated_crushed_cells"] == t3["crushed"] > 0


def test_page_overflow_is_reported_but_never_gates(tmp_path):
    """A wide non-table element overflows the page; the audit still exits 0."""
    html = _page(_table(2, 2, "ok")) + "<div style='width:900px'>x</div>"
    rep = _run(_site(tmp_path, html), "p.html")
    assert rep["per_viewport"]["w375"]["page_overflow_pages"] == ["p.html"]
    assert rep["summary"]["clean"] is True


def test_live_floor_covers_nested_wrapper_fixtures(tmp_path):
    """Wave 447: the shipped floor is unscoped, so a synthetic doubled `.tw`
    pair — the shape the site no longer carries — is floored and honestly
    reported as absorbed (the table fits its own cell floor, so the outer port
    stops scrolling). The legacy scoped floor still leaves the pair alone."""
    nested = f"<div class='tw oc-wrap'>{_table(4, 3, LONG)}</div>"

    t, v = _only(_run(_site(tmp_path, _page(nested)), "p.html"))
    assert t["nested"] is True and t["crushed"] == 4, t
    assert v["absorbed_wrappers"] == 0, v

    scoped = _site(tmp_path / "b", _page(nested, FLOOR_SCOPED))
    t2, v2 = _only(_run(scoped, "p.html"))
    assert t2["crushed"] == 4, t2                        # legacy guard: untouched
    assert v2["nested_tables"] == 1 and v2["gated_tables"] == 0, v2
    assert v2["nested_crushed_cells"] == t2["crushed"], v2
    assert v2["gated_crushed_cells"] == 0, v2
    assert v2["absorbed_wrappers"] == 0, v2

    blanket = _site(tmp_path / "c", _page(nested, FLOOR))
    t3, v3 = _only(_run(blanket, "p.html"))
    assert t3["crushed"] == 0, t3                        # live floor reaches it
    assert v3["absorbed_wrappers"] == 1, v3              # outer port can no longer scroll


def test_cli_exit_codes_and_deterministic_output(tmp_path):
    """0 clean, 1 defects, 2 usage; results.json is stable across runs."""
    clean = _site(tmp_path / "clean", _page(_table(2, 2, "ok")))
    out = tmp_path / "out"
    assert mod.main(["--site", str(clean), "--files", "p.html",
                     "--viewports", "375", "--out", str(out)]) == 0
    first = (out / "results.json").read_text(encoding="utf-8")
    assert (out / "report.md").is_file()
    assert mod.main(["--site", str(clean), "--files", "p.html",
                     "--viewports", "375", "--out", str(out)]) == 0
    assert (out / "results.json").read_text(encoding="utf-8") == first
    assert json.loads(first)["schema"] == mod.SCHEMA

    dirty = _site(tmp_path / "dirty", _page(_table(4, 3, "2,626.0 tok/s")))
    assert mod.main(["--site", str(dirty), "--files", "p.html",
                     "--viewports", "375", "--out", str(tmp_path / "o2")]) == 1

    assert mod.main(["--site", str(clean), "--viewports", "nope"]) == 2
    assert mod.main(["--site", str(tmp_path / "missing")]) == 2
    assert mod.main(["--site", str(clean), "--min-cols", "1"]) == 2
    assert mod.main(["--site", str(clean), "--files", "nope.html"]) == 2


@pytest.mark.parametrize("baseline", [False, True])
def test_live_corpus_floor_is_load_bearing(baseline):
    """Real corpus: the floor is what removes the crush, and it adds no swipes.

    Wave 447 numbers: every doubled `.tw` wrapper is gone, so the audit sees
    nested_tables == 0 and the whole 4+-column population is gated
    (gated_tables == wide_tables == 100). Baseline = floor cancelled."""
    rep = mod.audit(viewports={"w375": (375, 800)}, baseline=baseline)
    v = rep["per_viewport"]["w375"]
    assert v["pages"] >= 60, v
    assert v["wide_tables"] >= 100 and v["gated_tables"] >= 90, v
    assert v["gated_tables"] == v["wide_tables"], v      # nothing escapes the gate
    assert v["nested_tables"] == 0, v                    # W447 flattening holds
    assert v["artificial_scroll"] == 0, v
    assert v["absorbed_wrappers"] == 0, v
    if baseline:
        assert v["gated_crushed_cells"] > 1000, v
        assert v["numeric_breaks"] > 300, v
        assert rep["summary"]["clean"] is False
    else:
        assert v["gated_crushed_cells"] == 0, v
        assert rep["summary"]["clean"] is True
