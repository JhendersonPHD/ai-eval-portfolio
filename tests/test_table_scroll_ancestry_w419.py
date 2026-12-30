"""mm2 wave 419 — pins for scripts/check_table_scroll_ancestry.py.

The gate reads real element ancestry (html.parser open-stack snapshots), so it
sees the one thing check_all_tables_scroll.py (W894/W413) cannot: a scroll
wrapper nested inside ANOTHER scroll wrapper. W416's N2 advisory counted five
such tables on the live site; W419 removed the redundant outer wrapper on all
five, so the site must now audit at 0 issues.

Every fixture here is a tmp_path site — no site/*.html is written, nothing is
copied, no repo tree leaves the checkout.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts" / "check_table_scroll_ancestry.py"
SITE = ROOT / "site"

# minimal stand-in for the two style.css rules the gate leans on
STYLE = (".tw{overflow-x:auto;max-width:100%}"
         'main table:not(.tw table){display:block;overflow-x:auto}'
         ".bench-card pre{overflow-x:auto}"
         '[class$="-table-scroll"]{overflow-x:auto}')


def _load(name: str = "w419_gate"):
    spec = _ilu.spec_from_file_location(name, GATE)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str], name: str = "w419_gate") -> Tuple[int, str, str]:
    mod = _load(name)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _site(tmp_path: Path, page: str, body: str) -> Path:
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    (site / "style.css").write_text(STYLE, encoding="utf-8")
    (site / page).write_text(
        "<!doctype html><html><head><title>t</title></head>"
        f"<body>{body}</body></html>", encoding="utf-8")
    return site


def _json(site: Path, tmp_path: Path) -> dict:
    rc, out, err = _run(["--site", str(site), "--json"])
    assert rc in (0, 1), err
    return json.loads(out)


TABLE = "<table><thead><tr><th>H</th></tr></thead><tbody><tr><td>v</td></tr></tbody></table>"
TW = '<div class="tw" tabindex="0" role="region" aria-label="Table">{}</div>'


# ------------------------------------------------------------------- A1

def test_single_wrapper_is_clean(tmp_path: Path) -> None:
    site = _site(tmp_path, "ok.html", "<main>" + TW.format(TABLE) + "</main>")
    rep = _json(site, tmp_path)
    assert rep["issues"] == []
    assert rep["stats"]["tables"] == 1


def test_redundant_outer_wrapper_is_a1(tmp_path: Path) -> None:
    """The W416 shape: `.scroll` (declared overflow) around a single `.tw`."""
    body = ('<main><div class="scroll" tabindex="0" role="region" '
            'aria-label="scroll" style="overflow-x:auto">'
            + TW.format(TABLE) + "</div></main>")
    rep = _json(_site(tmp_path, "nest.html", body), tmp_path)
    assert len(rep["issues"]) == 1, rep["issues"]
    assert "2 scroll ancestors" in rep["issues"][0]
    assert "nest.html" in rep["issues"][0]


def test_island_scroller_is_inventory_not_law(tmp_path: Path) -> None:
    """An outer scroller that also holds a heading and controls is a real
    island (oss-tools-hub .jdt-wrap) — it must NOT be reported."""
    body = ('<main><div class="jdt-wrap" style="overflow-x:auto">'
            "<h2>Judge drift</h2><button>run</button>"
            + TW.format(TABLE) + "</div></main>")
    rep = _json(_site(tmp_path, "island.html", body), tmp_path)
    assert rep["issues"] == []
    assert rep["stats"]["inventory"]["island_scroller"] == 1


def test_zero_ancestors_outside_main_is_drift(tmp_path: Path) -> None:
    rep = _json(_site(tmp_path, "bare.html", "<div>" + TABLE + "</div>"),
                tmp_path)
    assert len(rep["issues"]) == 1
    assert "no scroll ancestor" in rep["issues"][0]


def test_zero_ancestors_inside_main_is_legal(tmp_path: Path) -> None:
    rep = _json(_site(tmp_path, "main.html", "<main>" + TABLE + "</main>"),
                tmp_path)
    assert rep["issues"] == []


def test_suffix_class_ancestor_counts(tmp_path: Path) -> None:
    """style.css `[class$="-table-scroll"]` makes the ancestor scroll even
    though the page never declares the class — so nesting it is A1."""
    body = ('<main><div class="x-table-scroll" tabindex="0" role="region" '
            'aria-label="outer">' + TW.format(TABLE) + "</div></main>")
    rep = _json(_site(tmp_path, "suffix.html", body), tmp_path)
    assert len(rep["issues"]) == 1
    assert "x-table-scroll" in rep["issues"][0]


def test_descendant_compound_is_not_an_ancestor(tmp_path: Path) -> None:
    """`.bench-card pre{overflow-x:auto}` scrolls the PRE, not .bench-card.
    Reading classes off every compound marked main.bench-card a scroller."""
    body = ('<main class="bench-card">' + TW.format(TABLE) + "</main>")
    rep = _json(_site(tmp_path, "compound.html", body), tmp_path)
    assert rep["issues"] == []


# ------------------------------------------------------------------- A2

def test_unlabelled_scroll_ancestor_is_a2(tmp_path: Path) -> None:
    body = '<main><div class="tw">' + TABLE + "</div></main>"
    rep = _json(_site(tmp_path, "nolabel.html", body), tmp_path)
    assert len(rep["issues"]) == 1
    assert "not focusable+labelled" in rep["issues"][0]


def test_focusable_content_inside_region_satisfies_a2(tmp_path: Path) -> None:
    """axe scrollable-region-focusable: a scroll region that CONTAINS a
    focusable element is already keyboard-reachable, so tabindex on the
    region itself is not required."""
    body = ('<main><div class="tw" aria-label="Table"><button>go</button>'
            + TABLE + "</div></main>")
    rep = _json(_site(tmp_path, "focusable.html", body), tmp_path)
    assert rep["issues"] == []


def test_focusable_content_outside_the_region_does_not_satisfy_a2(
        tmp_path: Path) -> None:
    body = ('<main><button>go</button><div class="tw">' + TABLE
            + "</div></main>")
    rep = _json(_site(tmp_path, "outside.html", body), tmp_path)
    assert len(rep["issues"]) == 1
    assert "not focusable+labelled" in rep["issues"][0]


def test_tabindex_minus_one_content_does_not_satisfy_a2(tmp_path: Path) -> None:
    """axe's own fail example: a region whose only focusable content carries
    tabindex="-1" is still unreachable, so the allowance must not apply."""
    body = ('<main><div class="tw" aria-label="Table">'
            '<input type="text" tabindex="-1"><select tabindex="-1"></select>'
            + TABLE + "</div></main>")
    rep = _json(_site(tmp_path, "minus1.html", body), tmp_path)
    assert len(rep["issues"]) == 1
    assert "not focusable+labelled" in rep["issues"][0]


# ------------------------------------------------------------------- A3/A4

def test_exec_after_first_table_is_a3(tmp_path: Path) -> None:
    body = ("<main>" + TW.format(TABLE)
            + '<section class="exec-summary"><p>answer</p></section></main>')
    rep = _json(_site(tmp_path, "late.html", body), tmp_path)
    assert any("BLUF" in i for i in rep["issues"]), rep["issues"]


def test_exec_before_first_table_is_legal(tmp_path: Path) -> None:
    body = ('<main><section class="exec-summary"><p>answer</p></section>'
            + TW.format(TABLE) + "</main>")
    rep = _json(_site(tmp_path, "early.html", body), tmp_path)
    assert rep["issues"] == []


def test_rfc1918_in_exec_summary_is_a4(tmp_path: Path) -> None:
    body = ('<main><section class="exec-summary"><p>host 192.168.1.20</p>'
            "</section>" + TW.format(TABLE) + "</main>")
    rep = _json(_site(tmp_path, "leak.html", body), tmp_path)
    assert any("RFC1918" in i for i in rep["issues"]), rep["issues"]


def test_banned_lane_token_in_exec_summary_is_a4(tmp_path: Path) -> None:
    body = ('<main><section class="exec-summary"><p>see GlassThorn</p>'
            "</section>" + TW.format(TABLE) + "</main>")
    rep = _json(_site(tmp_path, "lane.html", body), tmp_path)
    assert any("banned token" in i for i in rep["issues"]), rep["issues"]


# ------------------------------------------------------- tokenizer guards

def test_line_numbers_survive_form_feed_and_vertical_tab(tmp_path: Path) -> None:
    """Offsets must come from split("\\n"): splitlines() also breaks on \\x0b,
    \\x0c and \\u2028 and shifted every later offset into a false A3."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "style.css").write_text(STYLE, encoding="utf-8")
    (site / "ff.html").write_text(
        "<!doctype html><html><body><main>\x0c\x0b\u2028"
        + TW.format(TABLE) + "</main></body></html>", encoding="utf-8")
    rc, out, err = _run(["--site", str(site)])
    assert rc == 0, out + err
    assert "SCROLL_ANCESTRY_OK" in out


def test_unclosed_cell_does_not_corrupt_ancestry(tmp_path: Path) -> None:
    body = ("<main>" + TW.format(
        "<table><tr><td>a<td>b<tr><td>c</table>") + "</main>")
    rep = _json(_site(tmp_path, "unclosed.html", body), tmp_path)
    assert rep["issues"] == []


# ------------------------------------------------------------- live site

def test_live_site_has_zero_scroll_ancestry_drift() -> None:
    """The W419 end state: all five W416 nested scrollports are gone."""
    rc, out, err = _run(["--site", str(SITE)])
    assert rc == 0, out + err
    assert "SCROLL_ANCESTRY_OK 0 issue(s)" in out
