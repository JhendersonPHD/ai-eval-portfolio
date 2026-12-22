"""Tests for check_html_meta.py (w338) — HTML meta-tag & OpenGraph completeness auditor.

51 pins mirroring test_check_svg_a11y_w336.py conventions: importlib
unique-spec import of the tool, subprocess CLI runs, tiny tmp_path fixtures
only (no repo copies). Fixture corpus pins are derived from the committed
layout of ops/qa/meta_og_fixture/ (4 pages / 20 slot checks / 14 findings,
exact order); any first-run mismatch is re-pinned from the live run.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

QA = Path(__file__).resolve().parent
TOOL = QA / "check_html_meta.py"
FIXTURE = QA / "meta_og_fixture"

_modspec = importlib.util.spec_from_file_location("check_html_meta_w338", TOOL)
mod = importlib.util.module_from_spec(_modspec)
_modspec.loader.exec_module(mod)

CLEAN_NOTICE = ('CLEAN — every page carries a non-blank <title>, meta '
                "description, canonical link, og:title and og:description "
                "within the length limits.")
FIXTURE_STATS = "4 page(s); 20 slot check(s); 14 finding(s)."
FIXTURE_SUMMARY = (
    "Summary: canonical_blank x1, canonical_duplicate x1, canonical_missing "
    "x1, meta_description_duplicate x1, meta_description_too_long x1, "
    "og_description_duplicate x1, og_description_missing x1, "
    "og_description_too_long x1, og_title_duplicate x1, og_title_missing x1, "
    "og_title_too_long x1, title_blank x1, title_duplicate x1, "
    "title_too_long x1")
# (page, line, kind) in exact emitted order — sort law
# (priority, page, line, kind, found); pinned from the committed layout.
FIXTURE_ORDER = [
    ("bad.html", 0, "og_description_missing"),
    ("bad.html", 0, "og_title_missing"),
    ("bad.html", 5, "title_blank"),
    ("bad.html", 7, "canonical_blank"),
    ("long.html", 0, "canonical_missing"),
    ("long.html", 5, "title_too_long"),
    ("long.html", 6, "meta_description_too_long"),
    ("long.html", 7, "og_title_too_long"),
    ("long.html", 8, "og_description_too_long"),
    ("dup.html", 6, "title_duplicate"),
    ("dup.html", 8, "meta_description_duplicate"),
    ("dup.html", 10, "canonical_duplicate"),
    ("dup.html", 12, "og_title_duplicate"),
    ("dup.html", 14, "og_description_duplicate"),
]
CLEAN_HEAD = [
    "<title>A fine title</title>",
    '<meta name="description" content="A fine description.">',
    '<link rel="canonical" href="https://vexpivot.com/x">',
    '<meta property="og:title" content="A fine og title">',
    '<meta property="og:description" content="A fine og description">',
]


def _run(root, *extra):
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), *extra],
        capture_output=True, text=True)


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _doc(*head_lines):
    return ("<!doctype html>\n<html><head>\n" + "\n".join(head_lines)
            + "\n</head><body><h1>x</h1></body></html>\n")


def _table(r):
    return [ln for ln in r.stdout.splitlines()
            if ln.startswith("| P") and not ln.startswith("| Pri ")]


def _kinds(r):
    return [(ln.split("|")[2].strip(), int(ln.split("|")[3].strip()),
             ln.split("|")[4].strip()) for ln in _table(r)]


# ------------------------------------------------------------- fixture pins

def test_fixture_rc2():
    assert _run(FIXTURE).returncode == 2


def test_fixture_stats_line():
    assert FIXTURE_STATS in _run(FIXTURE).stdout


def test_fixture_summary_line():
    assert FIXTURE_SUMMARY in _run(FIXTURE).stdout


def test_fixture_header_and_separator():
    out = _run(FIXTURE).stdout
    assert "| Pri | Page | Line | Kind | Found | Fix |" in out
    assert "|-----|------|------|------|-------|-----|" in out


def test_fixture_counts_by_kind():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["counts_by_kind"] == {
        "canonical_blank": 1, "canonical_duplicate": 1, "canonical_missing": 1,
        "meta_description_duplicate": 1, "meta_description_too_long": 1,
        "og_description_duplicate": 1, "og_description_missing": 1,
        "og_description_too_long": 1, "og_title_duplicate": 1,
        "og_title_missing": 1, "og_title_too_long": 1, "title_blank": 1,
        "title_duplicate": 1, "title_too_long": 1,
    }


def test_fixture_counts_by_priority():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["counts_by_priority"] == {"P1": 5, "P2": 4, "P3": 5}


def test_fixture_order_exact():
    assert _kinds(_run(FIXTURE)) == FIXTURE_ORDER


def test_fixture_determinism():
    assert _run(FIXTURE).stdout == _run(FIXTURE).stdout


def test_fixture_out_parity(tmp_path):
    out = tmp_path / "o.md"
    r = _run(FIXTURE, "--out", str(out))
    assert out.read_text(encoding="utf-8") == r.stdout[:-1]


def test_fixture_json_schema_and_keys():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["schema"] == "l3-portfolio/check-html-meta/v1"
    assert sorted(d) == ["counts_by_kind", "counts_by_priority", "findings",
                         "pages", "root", "schema", "slots_checked"]


def test_fixture_json_findings_sorted_law():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    fs = d["findings"]
    assert fs == sorted(fs, key=lambda f: (f["priority"], f["page"],
                                           f["line"], f["kind"], f["found"]))
    assert all(set(f) == {"priority", "kind", "page", "line", "found", "fix"}
               for f in fs)


def test_good_page_alone_clean(tmp_path):
    _write(tmp_path, "good.html", (FIXTURE / "good.html").read_text(
        encoding="utf-8"))
    r = _run(tmp_path)
    assert r.returncode == 0
    assert CLEAN_NOTICE in r.stdout


def test_fixture_blank_found_cells():
    rows = _table(_run(FIXTURE))
    assert any("title=(blank)" in ln for ln in rows)
    assert any("canonical=(blank)" in ln for ln in rows)


def test_fixture_missing_found_cells():
    rows = _table(_run(FIXTURE))
    assert any("og_title=-" in ln for ln in rows)
    assert any("og_description=-" in ln for ln in rows)
    assert any("canonical=-" in ln for ln in rows)


# --------------------------------------------------------------- slot laws

def test_empty_page_all_missing(tmp_path):
    _write(tmp_path, "e.html", _doc())
    r = _run(tmp_path)
    assert r.returncode == 2
    assert _kinds(r) == [
        ("e.html", 0, "canonical_missing"),
        ("e.html", 0, "meta_description_missing"),
        ("e.html", 0, "og_description_missing"),
        ("e.html", 0, "og_title_missing"),
        ("e.html", 0, "title_missing"),
    ]


def test_three_missing_only(tmp_path):
    _write(tmp_path, "t.html", _doc(*CLEAN_HEAD[:2]))
    assert _kinds(_run(tmp_path)) == [
        ("t.html", 0, "canonical_missing"),
        ("t.html", 0, "og_description_missing"),
        ("t.html", 0, "og_title_missing"),
    ]


def test_blank_title_not_missing(tmp_path):
    _write(tmp_path, "b.html", _doc("<title>   </title>"))
    kinds = _kinds(_run(tmp_path))
    assert ("b.html", 3, "title_blank") in kinds
    assert not any(k == "title_missing" for _, _, k in kinds)


def test_meta_without_content_is_blank(tmp_path):
    _write(tmp_path, "b.html", _doc('<meta name="description">'))
    kinds = _kinds(_run(tmp_path))
    assert ("b.html", 3, "meta_description_blank") in kinds
    assert not any(k == "meta_description_missing" for _, _, k in kinds)


def test_canonical_without_href_is_blank(tmp_path):
    _write(tmp_path, "b.html", _doc('<link rel="canonical">'))
    kinds = _kinds(_run(tmp_path))
    assert ("b.html", 3, "canonical_blank") in kinds
    assert not any(k == "canonical_missing" for _, _, k in kinds)


def test_og_blank_content(tmp_path):
    _write(tmp_path, "b.html",
           _doc('<meta property="og:title" content="   ">'))
    kinds = _kinds(_run(tmp_path))
    assert ("b.html", 3, "og_title_blank") in kinds
    assert not any(k == "og_title_missing" for _, _, k in kinds)


def test_first_wins_blank_plus_duplicate(tmp_path):
    _write(tmp_path, "f.html",
           _doc("<title>  </title>", "<title>Real</title>",
                *CLEAN_HEAD[1:]))
    assert _kinds(_run(tmp_path)) == [
        ("f.html", 3, "title_blank"),
        ("f.html", 4, "title_duplicate"),
    ]


def test_too_long_and_duplicate_coexist(tmp_path):
    _write(tmp_path, "f.html",
           _doc("<title>" + "T" * 61 + "</title>", "<title>second</title>",
                *CLEAN_HEAD[1:]))
    assert _kinds(_run(tmp_path)) == [
        ("f.html", 3, "title_too_long"),
        ("f.html", 4, "title_duplicate"),
    ]


def test_rel_multivalue_canonical(tmp_path):
    head = [ln for ln in CLEAN_HEAD if "canonical" not in ln]
    _write(tmp_path, "m.html",
           _doc(*head, '<link rel="canonical next" '
                       'href="https://vexpivot.com/y">'))
    assert _run(tmp_path).returncode == 0


def test_og_property_case_insensitive(tmp_path):
    head = [ln for ln in CLEAN_HEAD if "og:title" not in ln]
    _write(tmp_path, "c.html",
           _doc(*head, '<meta property="OG:TITLE" '
                       'content="A fine og title">'))
    assert _run(tmp_path).returncode == 0


def test_meta_name_case_insensitive(tmp_path):
    head = [ln for ln in CLEAN_HEAD if 'name="description"' not in ln]
    _write(tmp_path, "c.html",
           _doc(*head, '<META NAME="DESCRIPTION" '
                       'content="A fine description.">'))
    assert _run(tmp_path).returncode == 0


def test_title_tag_case_insensitive(tmp_path):
    head = [ln for ln in CLEAN_HEAD if not ln.startswith("<title>")]
    _write(tmp_path, "c.html", _doc(*head, "<TITLE>A fine title</TITLE>"))
    assert _run(tmp_path).returncode == 0


def test_self_closing_link_counts(tmp_path):
    head = [ln for ln in CLEAN_HEAD if "canonical" not in ln]
    _write(tmp_path, "s.html",
           _doc(*head, '<link rel="canonical" '
                       'href="https://vexpivot.com/z"/>'))
    assert _run(tmp_path).returncode == 0


def test_entity_decoded_in_length(tmp_path):
    _write(tmp_path, "e.html",
           _doc("<title>" + "x" * 58 + " &amp; y</title>"))
    out = _run(tmp_path).stdout
    assert ("title=62 chars: " + "x" * 58 + " & y") in out


def test_title_boundary_60_61(tmp_path):
    _write(tmp_path, "ok.html", _doc("<title>" + "t" * 60 + "</title>",
                                     *CLEAN_HEAD[1:]))
    assert _run(tmp_path).returncode == 0
    _write(tmp_path / "over", "o.html",
           _doc("<title>" + "t" * 61 + "</title>", *CLEAN_HEAD[1:]))
    r = _run(tmp_path / "over")
    assert r.returncode == 2
    assert ("o.html", 3, "title_too_long") in _kinds(r)


def test_description_boundary_160_161(tmp_path):
    _write(tmp_path / "ok", "p.html", _doc("<title>T</title>",
                                           '<meta name="description" content="'
                                           + "d" * 160 + '">',
                                           *CLEAN_HEAD[2:]))
    assert _run(tmp_path / "ok").returncode == 0
    _write(tmp_path / "over", "p.html", _doc("<title>T</title>",
                                             '<meta name="description" content="'
                                             + "d" * 161 + '">',
                                             *CLEAN_HEAD[2:]))
    r = _run(tmp_path / "over")
    assert ("p.html", 4, "meta_description_too_long") in _kinds(r)


def test_canonical_no_length_law(tmp_path):
    head = [ln for ln in CLEAN_HEAD if "canonical" not in ln]
    _write(tmp_path, "c.html", _doc(*head,
                                    '<link rel="canonical" href="'
                                    + "h" * 200 + '">'))
    assert _run(tmp_path).returncode == 0


def test_too_long_found_cell_clips(tmp_path):
    _write(tmp_path, "c.html", _doc("<title>" + "T" * 101 + "</title>",
                                    *CLEAN_HEAD[1:]))
    out = _run(tmp_path).stdout
    assert ("title=101 chars: " + "T" * 97 + "...") in out


def test_duplicate_found_cell_format(tmp_path):
    _write(tmp_path, "d.html",
           _doc("<title>One</title>", "<title>Two</title>",
                *CLEAN_HEAD[1:]))
    rows = _table(_run(tmp_path))
    assert any("title x2 lines 3,4" in ln for ln in rows)


def test_pipe_escape_in_found(tmp_path):
    _write(tmp_path, "p.html", _doc("<title>" + "p" * 58 + " | x</title>",
                                    *CLEAN_HEAD[1:]))
    out = _run(tmp_path).stdout
    assert ("title=62 chars: " + "p" * 58 + " \\| x") in out


# ------------------------------------------------------------ corpus laws

def test_bom_tolerated(tmp_path):
    (tmp_path / "bom.html").write_text(_doc(*CLEAN_HEAD),
                                       encoding="utf-8-sig")
    assert _run(tmp_path).returncode == 0


def test_uppercase_suffix_scanned(tmp_path):
    _write(tmp_path, "PAGE.HTML", _doc(*CLEAN_HEAD))
    d = json.loads(_run(tmp_path, "--json").stdout)
    assert d["pages"] == ["PAGE.HTML"]
    assert _run(tmp_path).returncode == 0


def test_recursive_subdir_posix_names(tmp_path):
    _write(tmp_path, "sub/deep.html", _doc(*CLEAN_HEAD))
    d = json.loads(_run(tmp_path, "--json").stdout)
    assert d["pages"] == ["sub/deep.html"]


def test_pages_sorted_law(tmp_path):
    _write(tmp_path, "z.html", _doc(*CLEAN_HEAD))
    _write(tmp_path, "a.html", _doc(*CLEAN_HEAD))
    d = json.loads(_run(tmp_path, "--json").stdout)
    assert d["pages"] == ["a.html", "z.html"]


def test_page_unreadable_line0(tmp_path):
    (tmp_path / "u.html").write_bytes(b"\xff\xfe<title>x</title>\n")
    r = _run(tmp_path)
    assert r.returncode == 2
    assert ("u.html", 0, "page_unreadable") in _kinds(r)


# ------------------------------------------------------------- rc contract

def test_clean_rc0_and_slots_checked(tmp_path):
    _write(tmp_path, "c.html", _doc(*CLEAN_HEAD))
    r = _run(tmp_path)
    assert r.returncode == 0
    assert CLEAN_NOTICE in r.stdout
    assert "| Pri " not in r.stdout
    d = json.loads(_run(tmp_path, "--json").stdout)
    assert d["slots_checked"] == 5
    assert d["findings"] == []


def test_no_pages_rc2_notice(tmp_path):
    r = _run(tmp_path)
    assert r.returncode == 2
    assert "NO PAGES" in r.stdout


def test_bad_root_rc1(tmp_path):
    r = _run(tmp_path / "nope")
    assert r.returncode == 1
    assert "root not a directory" in r.stderr


def test_root_is_file_rc1(tmp_path):
    p = _write(tmp_path, "f.html", _doc(*CLEAN_HEAD))
    r = _run(p)
    assert r.returncode == 1


def test_json_payload_root_key(tmp_path):
    _write(tmp_path, "c.html", _doc(*CLEAN_HEAD))
    r = _run(tmp_path, "--json")
    d = json.loads(r.stdout)
    assert d["root"] == tmp_path.as_posix()


def test_json_determinism():
    assert (_run(FIXTURE, "--json").stdout
            == _run(FIXTURE, "--json").stdout)


def test_help_lists_flags():
    r = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0
    for flag in ("--root", "--json", "--out"):
        assert flag in r.stdout


# ------------------------------------------------------------ module laws

def test_priority_covers_every_fix():
    assert set(mod.PRIORITY) == set(mod.FIX)
    assert len(mod.PRIORITY) == 20
    assert all(v in (1, 2, 3) for v in mod.PRIORITY.values())


def test_slot_limits_constants():
    assert mod.TITLE_LIMIT == 60
    assert mod.DESCRIPTION_LIMIT == 160
    assert sorted(mod.SLOT_LIMITS) == ["canonical", "meta_description",
                                       "og_description", "og_title", "title"]
    assert mod.SLOT_LIMITS["canonical"] is None


def test_schema_constant():
    assert mod.SCHEMA == "l3-portfolio/check-html-meta/v1"


def test_header_separator_constants():
    assert mod.HEADER == "| Pri | Page | Line | Kind | Found | Fix |"
    assert mod.SEPARATOR == "|-----|------|------|------|-------|-----|"


def test_clip_law():
    assert mod._clip("x" * 100) == "x" * 100
    assert mod._clip("x" * 101) == "x" * 97 + "..."
    assert mod._clip("x" * 5) == "x" * 5
