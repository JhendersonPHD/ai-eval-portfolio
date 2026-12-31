#!/usr/bin/env python3
"""test_audit_html_fixes.py — targeted pins for ops/qa/audit_html_fixes.py (w333).

Every law in the auditor's contract gets at least one pin: href classes and
skip classes, the resolution law (page-dir vs root vs query/fragment vs
percent-decode vs entity-unescape vs trailing-slash dir index), the id law
(case-sensitive, first-wins, per-page), the alt law (alt="" is present),
the priority law (P1<P2<P3, page then line order), the Markdown law (pipe
escape, CLEAN/NO-PAGES notices, header shape), rc 0/1/2, JSON payload,
--out byte parity, BOM tolerance, discovery laws (.htm in, .txt/.md out),
and determinism (no clock -> byte-identical re-runs).

Load convention: importlib with a UNIQUE module name (never sys.path binds);
CLI-level pins go through subprocess so exit codes and stdout bytes are
pinned exactly as a consumer sees them.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "ops" / "qa" / "audit_html_fixes.py"
EXAMPLE = REPO / "ops" / "qa" / "example_site"

def _load():
    spec = importlib.util.spec_from_file_location("audit_html_fixes_w333", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), *extra],
        capture_output=True,
        text=True,
    )


def _table_rows(out: str) -> list[str]:
    return [
        ln
        for ln in out.splitlines()
        if ln.startswith("| P") and not ln.startswith("| Pri ")
    ]


# ---------------------------------------------------------------- law: rc


def test_clean_corpus_rc0_and_notice(tmp_path):
    _write(tmp_path, "index.html", "<html><body>hi</body></html>")
    _write(tmp_path, "about.html", "<html><body><a href='index.html'>x</a></body></html>")
    proc = _run(tmp_path)
    assert proc.returncode == 0
    assert "**CLEAN** — 0 findings across 2 page(s)." in proc.stdout


def test_findings_rc2(tmp_path):
    _write(tmp_path, "index.html", "<html><body><a href='nope.html'>x</a></body></html>")
    proc = _run(tmp_path)
    assert proc.returncode == 2
    assert "missing_href" in proc.stdout


def test_missing_root_rc1(tmp_path):
    proc = _run(tmp_path / "ghost")
    assert proc.returncode == 1
    assert "root not a directory" in proc.stderr


def test_root_is_file_rc1(tmp_path):
    f = _write(tmp_path, "x.html", "<html></html>")
    proc = _run(f)
    assert proc.returncode == 1


def test_no_pages_rc2_and_notice(tmp_path):
    proc = _run(tmp_path)
    assert proc.returncode == 2
    assert "**NO PAGES**" in proc.stdout


# ------------------------------------------------- law: href classes / skips


def test_missing_href_p1_line_and_target(tmp_path):
    _write(
        tmp_path,
        "index.html",
        "<html><body>\n<a href='missing.html'>x</a>\n</body></html>",
    )
    pages, findings = MOD.audit_root(str(tmp_path))
    assert pages == ["index.html"]
    assert len(findings) == 1
    f = findings[0]
    assert f["kind"] == "missing_href"
    assert f["priority"] == 1
    assert f["page"] == "index.html"
    assert f["line"] == 2
    assert f["target"] == "missing.html"


def test_existing_relative_link_clean(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='about.html'>x</a></html>")
    _write(tmp_path, "about.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_uppercase_tags_and_attrs_detected(tmp_path):
    _write(tmp_path, "index.html", "<HTML><BODY><A HREF='nope.html'>x</A><IMG SRC='a.png'></BODY></HTML>")
    _, findings = MOD.audit_root(str(tmp_path))
    kinds = sorted(f["kind"] for f in findings)
    assert kinds == ["img_alt_missing", "missing_href"]


def test_single_and_unquoted_attributes(tmp_path):
    _write(tmp_path, "index.html", "<html><a href=nope.html>x</a><img src=a.png alt=''></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert [f["kind"] for f in findings] == ["missing_href"]


def test_skip_classes_produce_no_findings(tmp_path):
    page = (
        "<html><body>"
        "<a href='mailto:x@y.z'>m</a><a href='tel:+1'>t</a>"
        "<a href='http://e.com'>h</a><a href='https://e.com'>H</a>"
        "<a href='//cdn.e.com/x.js'>p</a><a href='data:image/png,x'>d</a>"
        "<a href='javascript:void(0)'>j</a><a href='#'>bare</a>"
        "<a href=''>empty</a><a href>none</a>"
        "</body></html>"
    )
    _write(tmp_path, "index.html", page)
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_query_and_fragment_split_from_target(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='nope.html?x=1#y'>q</a></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 1
    assert findings[0]["kind"] == "missing_href"
    assert findings[0]["target"] == "nope.html"


def test_percent_encoded_href_matches_real_file(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='a%20b.html'>p</a></html>")
    _write(tmp_path, "a b.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_entity_ampersand_href_matches_real_file(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='a&amp;b.html'>e</a></html>")
    _write(tmp_path, "a&b.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_query_only_href_is_self_clean(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='?x=1'>s</a></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


# ------------------------------------------------- law: resolution targets


def test_root_leading_href_resolves_against_root(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='/about.html'>ok</a><a href='/nope.html'>bad</a></html>")
    _write(tmp_path, "about.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 1
    assert findings[0]["target"] == "nope.html"
    assert findings[0]["kind"] == "missing_href"


def test_root_leading_dir_index_law(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='/deep/'>ok</a><a href='/void/'>bad</a></html>")
    _write(tmp_path, "deep/index.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert [f["kind"] for f in findings] == ["missing_dir_index"]
    assert findings[0]["target"] == "void/index.html"


def test_trailing_slash_missing_and_existing_index(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='sub/'>x</a></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 1
    assert findings[0]["kind"] == "missing_dir_index"
    _write(tmp_path, "sub/index.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_subdirectory_page_resolves_against_own_dir(tmp_path):
    _write(
        tmp_path,
        "sub/page.html",
        "<html><a href='sib.html'>ok</a><a href='../top.html'>ok2</a><a href='gone.html'>bad</a></html>",
    )
    _write(tmp_path, "sub/sib.html", "<html></html>")
    _write(tmp_path, "top.html", "<html></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 1
    assert findings[0]["page"] == "sub/page.html"
    assert findings[0]["target"] == "sub/gone.html"


# ------------------------------------------------------------- law: ids


def test_duplicate_id_line_is_second_occurrence(tmp_path):
    _write(
        tmp_path,
        "index.html",
        "<html><h1 id='t'>a</h1><p id='t'>b</p></html>",
    )
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 1
    f = findings[0]
    assert f["kind"] == "duplicate_id"
    assert f["priority"] == 2
    assert f["line"] == 1  # single line: both tags on line 1
    assert f["target"] == "#t"
    assert "already defined at line 1" in f["detail"]


def test_duplicate_id_multiline_second_finding(tmp_path):
    _write(tmp_path, "index.html", "<html>\n<h1 id='t'>a</h1>\n<p id='t'>b</p>\n</html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings[0]["line"] == 3
    assert "already defined at line 2" in findings[0]["detail"]


def test_duplicate_id_three_occurrences_two_findings(tmp_path):
    _write(tmp_path, "index.html", "<i id='x'>1</i>\n<i id='x'>2</i>\n<i id='x'>3</i>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 2
    assert [f["line"] for f in findings] == [2, 3]


def test_duplicate_id_across_pages_clean(tmp_path):
    _write(tmp_path, "a.html", "<i id='x'>1</i>")
    _write(tmp_path, "b.html", "<i id='x'>2</i>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_duplicate_id_case_sensitive(tmp_path):
    _write(tmp_path, "index.html", "<i id='x'>1</i><i id='X'>2</i>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_empty_id_ignored(tmp_path):
    _write(tmp_path, "index.html", "<i id=''>1</i><i id=''>2</i>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


# ------------------------------------------------------------- law: alt


def test_img_alt_missing_p3(tmp_path):
    _write(tmp_path, "index.html", "<html><img src='a.png'></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert len(findings) == 1
    f = findings[0]
    assert f["kind"] == "img_alt_missing"
    assert f["priority"] == 3
    assert f["line"] == 1
    assert 'alt=""' in f["fix"]


def test_empty_alt_is_present_clean(tmp_path):
    _write(tmp_path, "index.html", "<html><img src='a.png' alt=''></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert findings == []


def test_uppercase_alt_and_selfclosing_img(tmp_path):
    _write(tmp_path, "index.html", "<html><img src='a.png' ALT=''/><img src='b.png'/></html>")
    _, findings = MOD.audit_root(str(tmp_path))
    assert [f["kind"] for f in findings] == ["img_alt_missing"]
    assert findings[0]["line"] == 1  # both imgs share line 1; only the 2nd lacks alt


# ------------------------------------------------------- law: priority order


def test_priority_order_in_table(tmp_path):
    _write(
        tmp_path,
        "a.html",
        "<html>\n<a href='gone.html'>p1</a>\n<p id='d'>x</p><p id='d'>y</p>\n<img src='z.png'>\n</html>",
    )
    _write(tmp_path, "b.html", "<html>\n<a href='gone2.html'>p1</a>\n</html>")
    proc = _run(tmp_path)
    rows = _table_rows(proc.stdout)
    pris = [r.split("|")[1].strip() for r in rows]
    assert pris == ["P1", "P1", "P2", "P3"]
    # within P1: page order a.html before b.html
    assert "a.html" in rows[0] and "b.html" in rows[1]
    # within P2: the duplicate (2nd occurrence, line 3)
    assert rows[2].split("|")[4].strip() == "duplicate_id"
    assert rows[3].split("|")[4].strip() == "img_alt_missing"


def test_table_header_and_summary_counts(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='g.html'>x</a><img src='a.png'><p id='q'>1</p><p id='q'>2</p></html>")
    proc = _run(tmp_path)
    assert "| Pri | Page | Line | Kind | Target | Detail | Fix |" in proc.stdout
    assert "|---|---|---|---|---|---|---|" in proc.stdout
    assert "Scanned **1** page(s). Findings: **3**" in proc.stdout
    assert "P1 missing_href ×1" in proc.stdout
    assert "P2 duplicate_id ×1" in proc.stdout
    assert "P3 img_alt_missing ×1" in proc.stdout


def test_pipe_in_href_escaped(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='a|b.html'>p</a></html>")
    proc = _run(tmp_path)
    assert "a\\|b.html" in proc.stdout
    for row in _table_rows(proc.stdout):
        # 7 columns -> 8 structural pipes once escapes are removed
        assert row.replace("\\|", "").count("|") == 8


# ------------------------------------------------------------- law: rc/IO


def test_undecodable_page_unreadable_p1(tmp_path):
    (tmp_path / "bad.html").write_bytes(b"\xff\xfe\x00bad")
    _write(tmp_path, "ok.html", "<html></html>")
    proc = _run(tmp_path)
    assert proc.returncode == 2
    assert "page_unreadable" in proc.stdout
    payload = json.loads(_run(tmp_path, "--json").stdout)
    kinds = [f["kind"] for f in payload["findings"]]
    assert kinds == ["page_unreadable"]


def test_bom_page_tolerated(tmp_path):
    p = tmp_path / "index.html"
    p.write_text("\ufeff<html><body>hi</body></html>", encoding="utf-8")
    proc = _run(tmp_path)
    assert proc.returncode == 0


# --------------------------------------------------- law: discovery laws


def test_htm_discovered_txt_md_ignored(tmp_path):
    _write(tmp_path, "page.htm", "<html></html>")
    _write(tmp_path, "notes.txt", "x")
    _write(tmp_path, "readme.md", "# x")
    payload = json.loads(_run(tmp_path, "--json").stdout)
    assert payload["pages"] == ["page.htm"]


def test_determinism_two_runs_identical(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='g.html'>x</a><img src='a.png'><p id='q'>1</p><p id='q'>2</p></html>")
    a = _run(tmp_path).stdout
    b = _run(tmp_path).stdout
    assert a == b
    ja = _run(tmp_path, "--json").stdout
    jb = _run(tmp_path, "--json").stdout
    assert ja == jb


# ------------------------------------------------------ law: --json/--out


def test_json_payload_shape(tmp_path):
    _write(tmp_path, "index.html", "<html><a href='g.html'>x</a></html>")
    payload = json.loads(_run(tmp_path, "--json").stdout)
    assert payload["schema"] == "l3-portfolio/audit-html-fixes/v1"
    assert payload["pages"] == ["index.html"]
    assert payload["counts_by_kind"] == {"missing_href": 1}
    assert payload["counts_by_priority"] == {"P1": 1}
    assert len(payload["findings"]) == 1


def test_out_file_byte_parity(tmp_path, tmp_path_factory):
    _write(tmp_path, "index.html", "<html><a href='g.html'>x</a></html>")
    out = tmp_path_factory.mktemp("out") / "table.md"
    proc = _run(tmp_path, "--out", str(out))
    assert proc.returncode == 2
    assert out.read_text(encoding="utf-8") == proc.stdout


# ------------------------------------------------- law: committed fixture


def test_example_fixture_exact_counts():
    proc = _run(EXAMPLE)
    assert proc.returncode == 2
    payload = json.loads(_run(EXAMPLE, "--json").stdout)
    assert payload["counts_by_kind"] == {
        "missing_dir_index": 1,
        "missing_href": 1,
        "duplicate_id": 1,
        "img_alt_missing": 1,
    }
    assert payload["counts_by_priority"] == {"P1": 2, "P2": 1, "P3": 1}
    assert payload["pages"] == ["about.html", "index.html"]


def test_example_fixture_markdown_rows():
    proc = _run(EXAMPLE)
    rows = _table_rows(proc.stdout)
    assert len(rows) == 4
    joined = "\n".join(rows)
    assert "missing_href" in joined
    assert "missing_dir_index" in joined
    assert "duplicate_id" in joined
    assert "img_alt_missing" in joined


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))