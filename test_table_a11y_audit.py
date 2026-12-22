"""Wave 341 pins - check_table_a11y.py (table caption/scope a11y audit,
schema l3-portfolio/table-a11y/v1).

Six pins: (1) live-census determinism + internal consistency, (2) planted
T1 table_missing_label (caption vs aria-label paths), (3) planted T2
th_missing_scope, (4) planted T3 labelledby resolution + all-clean rc0,
(5) rc2 fail-closed, (6) primitives (spans, ids, scope regex, sort, md).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "scripts" / "check_table_a11y.py"


def _load():
    spec = importlib.util.spec_from_file_location("ctbl", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ctbl = _load()


def _run(site: Path, extra=()):
    p = subprocess.run([sys.executable, str(SCRIPT), "--site", str(site),
                        "--json", "--quiet", *extra],
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.stdout.strip() else None


def _write_site(tmp_path: Path, pages: dict[str, str]) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (site / name).write_text(html, encoding="utf-8")
    return site


def test_1_live_census_determinism_and_consistency():
    site = HERE / "site"
    rc1, d1 = _run(site)
    rc2, d2 = _run(site)
    assert d1 == d2, "live census not deterministic"
    assert d1["pages_scanned"] == 54
    assert d1["tables_total"] == 136
    assert d1["th_tags_total"] == 622
    # internal consistency: 136 tables - 4 captioned/labelled = 132 T1;
    # 622 th - 140 scoped = 482 T2 (grep-verified 2026-12-22)
    assert d1["counts"]["table_missing_label"] == 132
    assert d1["counts"]["th_missing_scope"] == 482
    assert d1["counts"]["labelledby_target_missing"] == 0
    assert d1["counts"]["table_missing_label"] == 136 - 4
    assert d1["counts"]["th_missing_scope"] == 622 - 140
    assert rc1 == 1
    keys = [(f["page"], f["rule"], f["detail"]) for f in d1["findings"]]
    assert keys == sorted(keys), "findings not sorted"


def test_2_planted_table_missing_label(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": (
            '<table><tr><th>x</th></tr></table>'                      # T1 bare
            '<table aria-label="metrics"><tr><th scope="col">x</th></tr></table>'
            '<table><caption>cap</caption><tr><th scope="col">x</th></tr></table>'
        ),
    })
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["table_missing_label"] == 1
    f = d["findings"][0]
    assert f["rule"] == "table_missing_label" and "table #1" in f["detail"]
    assert f["page"] == "site/a.html"


def test_3_planted_th_missing_scope(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": (
            '<table aria-label="t"><tr><th>unscoped</th>'
            '<th scope="row">scoped</th></tr></table>'
        ),
    })
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["th_missing_scope"] == 1
    assert "th #1" in d["findings"][0]["detail"]


def test_4_planted_labelledby_and_clean(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": (
            '<table aria-labelledby="ghost"><tr><th scope="col">x</th></tr></table>'
            '<span id="real">lbl</span>'
            '<table aria-labelledby="real"><tr><th scope="col">y</th></tr></table>'
        ),
        "b.html": '<table><caption>c</caption><tr><th scope="col">z</th></tr></table>',
    })
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["labelledby_target_missing"] == 1
    assert 'id="ghost"' in d["findings"][0]["detail"]
    clean = _write_site(tmp_path / "c", {"b.html": site.joinpath("b.html").read_text()})
    rc0, d0 = _run(clean)
    assert rc0 == 0 and d0["findings"] == []


def test_5_rc2_fail_closed(tmp_path):
    rc, d = _run(tmp_path / "missing-site")
    assert rc == 2 and d is None
    empty = _write_site(tmp_path, {})
    rc2, d2 = _run(empty)
    assert rc2 == 2 and d2 is None


def test_6_primitives():
    spans = ctbl.table_spans('<table a="1"><x</table><table b="2"><y</table>')
    assert len(spans) == 2
    assert spans[0][2] == ' a="1"' and spans[1][2] == ' b="2"'
    assert ctbl.extract_ids("""<p id="a">x</p><p id='b'>y</p>""") == ["a", "b"]
    assert ctbl.SCOPE_RE.search('<th scope="row">') and ctbl.SCOPE_RE.search("<th scope='row'>")
    assert not ctbl.SCOPE_RE.search("<th >")
    assert ctbl.ARIA_LABEL_RE.search('<table aria-label="x">')
    assert ctbl.ARIA_LABELLEDBY_RE.search("<table aria-labelledby='a b'>")
    md = ctbl.render_md({"schema": ctbl.SCHEMA, "pages_scanned": 1,
                         "tables_total": 1, "th_tags_total": 1,
                         "findings": [{"page": "a.html", "rule": "th_missing_scope",
                                       "detail": "d"}],
                         "counts": {"table_missing_label": 0,
                                    "th_missing_scope": 1,
                                    "labelledby_target_missing": 0}})
    assert "# Table caption/scope a11y audit" in md
    assert "th_missing_scope" in md
