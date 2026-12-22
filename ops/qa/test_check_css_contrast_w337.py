"""test_check_css_contrast_w337.py — pinned laws for check_css_contrast.py.

Wave-337 suite: unit pins for the WCAG 2.1 luminance/contrast math, exact
fixture-corpus order + counts, rc laws, page/token unreadable laws, the
large-flag threshold switch, the exempt laws, BOM/suffix/recursive/posix
corpus laws, determinism, --out parity, and the --json payload shape.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

QA = Path(__file__).resolve().parent
TOOL = QA / "check_css_contrast.py"
FIXTURE = QA / "css_contrast_fixture"

_spec = importlib.util.spec_from_file_location("check_css_contrast_w337", TOOL)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

# Exact pinned order for the fixture corpus (priority, page, line, kind, token).
EXPECTED_ROWS = [
    (1, "bad.json", 1, "contrast_aa_fail", "body-text"),
    (1, "bad.json", 1, "contrast_aaa_fail", "body-text"),
    (1, "bad.json", 2, "contrast_aa_fail", "muted"),
    (1, "bad.json", 2, "contrast_aaa_fail", "muted"),
    (1, "bad.json", 5, "token_unreadable", "faded"),
    (1, "bad.json", 7, "token_unreadable", "no-bg"),
    (1, "bad.json", 8, "contrast_aa_large_fail", "big-label"),
    (1, "bad.json", 8, "contrast_aaa_large_fail", "big-label"),
    (2, "bad.json", 1, "contrast_large_text_only", "body-text"),
    (3, "bad.json", 6, "exempt_still_passing", "ghost"),
]


def run_cli(root, *extra):
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), *extra],
        capture_output=True, text=True)


def rows_of(stdout):
    return [ln for ln in stdout.splitlines()
            if ln.startswith("| ") and not ln.startswith("| Pri ")
            and not ln.startswith("|--")]


def cells_of(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def row_tuples(rows):
    return [(int(cells_of(r)[0]), cells_of(r)[1], int(cells_of(r)[2]),
             cells_of(r)[3], cells_of(r)[4]) for r in rows]


def write_json(d: Path, name: str, tokens, raw: str | None = None) -> Path:
    p = d / name
    p.write_text(raw if raw is not None else json.dumps({"tokens": tokens}),
                 encoding="utf-8")
    return p


# ---------------------------------------------------------------- unit laws

def test_parse_hex_canonical():
    assert mod.parse_hex("#777777") == "777777"


def test_parse_hex_3digit_expansion():
    assert mod.parse_hex("#f00") == "ff0000"
    assert mod.parse_hex("#000") == "000000"


def test_parse_hex_bare_no_hash():
    assert mod.parse_hex("777777") == "777777"


def test_parse_hex_case_insensitive():
    assert mod.parse_hex("#77A3B0") == "77a3b0"


def test_parse_hex_rejects_8digit_alpha():
    assert mod.parse_hex("#ffffff80") is None
    assert mod.parse_hex("#ffff") is None


def test_parse_hex_rejects_bad_charset():
    assert mod.parse_hex("#zzzzzz") is None
    assert mod.parse_hex("#12345") is None


def test_parse_hex_rejects_nonstring_and_empty():
    assert mod.parse_hex(None) is None
    assert mod.parse_hex("") is None
    assert mod.parse_hex(5) is None


def test_luminance_endpoints():
    assert mod.luminance("000000") == 0.0
    assert mod.luminance("ffffff") == 1.0


def test_luminance_linear_segment():
    assert mod._lin(0.04) == pytest.approx(0.04 / 12.92)
    assert mod._lin(0.05) == pytest.approx((0.105 / 1.055) ** 2.4)


def test_contrast_black_white_is_21():
    assert mod.contrast("000000", "ffffff") == pytest.approx(21.0, abs=1e-9)


def test_contrast_same_color_is_1():
    assert mod.contrast("767676", "767676") == pytest.approx(1.0)


def test_contrast_known_display_values():
    assert f"{mod.contrast('777777', 'ffffff'):.2f}" == "4.48"
    assert f"{mod.contrast('999999', 'ffffff'):.2f}" == "2.85"
    assert f"{mod.contrast('767676', 'ffffff'):.2f}" == "4.54"
    assert f"{mod.contrast('aaaaaa', 'ffffff'):.2f}" == "2.32"
    assert f"{mod.contrast('0000ff', 'ffffff'):.2f}" == "8.59"


def test_contrast_symmetric():
    assert mod.contrast("777777", "ffffff") == pytest.approx(
        mod.contrast("ffffff", "777777"))


def test_threshold_constants():
    assert (mod.AA_NORMAL, mod.AAA_NORMAL) == (4.5, 7.0)
    assert (mod.AA_LARGE, mod.AAA_LARGE) == (3.0, 4.5)


def test_priority_registry_covers_kinds():
    assert set(mod.PRIORITY) == set(mod.FIX)
    assert len(mod.PRIORITY) == 7


def test_found_clip_100():
    f = mod._f(1, "p", 1, "k", "t", "x" * 150, "fix")
    assert len(f["found"]) == 100
    assert f["found"].endswith("...")


# ------------------------------------------------------- fixture corpus laws

def test_fixture_rc2():
    assert run_cli(FIXTURE).returncode == 2


def test_fixture_row_count():
    assert len(rows_of(run_cli(FIXTURE).stdout)) == 10


def test_fixture_exact_order():
    assert row_tuples(rows_of(run_cli(FIXTURE).stdout)) == EXPECTED_ROWS


def test_fixture_rows_have_8_pipes():
    for r in rows_of(run_cli(FIXTURE).stdout):
        assert r.count("|") == 8


def test_fixture_stats_line():
    out = run_cli(FIXTURE).stdout
    assert "2 page(s), 12 token(s), 10 finding(s)" in out


def test_fixture_summary_line():
    out = run_cli(FIXTURE).stdout
    assert "Summary by kind: contrast_aa_fail=2, contrast_aa_large_fail=1, " \
           "contrast_aaa_fail=2, contrast_aaa_large_fail=1, " \
           "contrast_large_text_only=1, exempt_still_passing=1, " \
           "token_unreadable=2" in out


def test_fixture_json_counts():
    payload = json.loads(run_cli(FIXTURE, "--json").stdout)
    assert payload["counts_by_kind"] == {
        "contrast_aa_fail": 2, "contrast_aaa_fail": 2,
        "contrast_large_text_only": 1, "token_unreadable": 2,
        "exempt_still_passing": 1, "contrast_aa_large_fail": 1,
        "contrast_aaa_large_fail": 1}
    assert payload["counts_by_priority"] == {"1": 8, "2": 1, "3": 1}
    assert (payload["pages"], payload["tokens"]) == (2, 12)


def test_fixture_determinism():
    a = run_cli(FIXTURE).stdout
    b = run_cli(FIXTURE).stdout
    assert a == b


def test_fixture_out_parity(tmp_path):
    out = tmp_path / "t.md"
    proc = run_cli(FIXTURE, "--out", str(out))
    assert proc.returncode == 2
    assert out.read_text(encoding="utf-8") == proc.stdout[:-1]


def test_fixture_header_separator_verbatim():
    out = run_cli(FIXTURE).stdout
    assert mod.HEADER in out
    assert mod.SEPARATOR in out


def test_fixture_found_cell_ratio():
    rows = rows_of(run_cli(FIXTURE).stdout)
    assert "ratio=4.48:1 large=no exempt=no" in cells_of(rows[0])[5]


def test_fixture_fix_tail_aa():
    rows = rows_of(run_cli(FIXTURE).stdout)
    assert cells_of(rows[0])[6] == \
        "darken/lighten fg or bg until AA passes [needs >= 4.50:1, delta 0.02]"


def test_fixture_fix_tail_aaa():
    rows = rows_of(run_cli(FIXTURE).stdout)
    assert cells_of(rows[1])[6] == \
        "darken/lighten fg or bg until AAA passes [needs >= 7.00:1, delta 2.52]"


def test_fixture_unreadable_found_repr():
    rows = rows_of(run_cli(FIXTURE).stdout)
    faded = [r for r in rows if cells_of(r)[4] == "faded"][0]
    assert cells_of(faded)[5] == "fg='#zzzzzz' bg='#ffffff'"
    nobg = [r for r in rows if cells_of(r)[4] == "no-bg"][0]
    assert cells_of(nobg)[5] == "fg='#123456' bg=None"


# ------------------------------------------------------------ rc + notices

def test_rc0_clean(tmp_path):
    write_json(tmp_path, "good.json", json.loads(
        (FIXTURE / "good.json").read_text())["tokens"])
    proc = run_cli(tmp_path)
    assert proc.returncode == 0
    assert "CLEAN" in proc.stdout


def test_rc2_no_pages(tmp_path):
    proc = run_cli(tmp_path)
    assert proc.returncode == 2
    assert "NO PAGES" in proc.stdout


def test_rc2_no_tokens(tmp_path):
    write_json(tmp_path, "empty.json", [])
    proc = run_cli(tmp_path)
    assert proc.returncode == 2
    assert "NO TOKENS" in proc.stdout


def test_rc1_missing_root(tmp_path):
    proc = run_cli(tmp_path / "nope")
    assert proc.returncode == 1
    assert "root missing or not a directory" in proc.stderr


def test_rc1_root_is_file(tmp_path):
    f = tmp_path / "x.json"
    f.write_text("{}", encoding="utf-8")
    assert run_cli(f).returncode == 1


# ---------------------------------------------------- page/token unreadable

def test_page_unreadable_bad_json(tmp_path):
    write_json(tmp_path, "bad.json", None, raw="{oops")
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(1, "bad.json", 0, "token_unreadable", "-")]
    assert "bad json" in cells_of(rows[0])[5]


def test_page_unreadable_non_dict(tmp_path):
    write_json(tmp_path, "bad.json", None, raw="[1, 2]")
    rows = rows_of(run_cli(tmp_path).stdout)
    assert cells_of(rows[0])[5] == "page is not an object"


def test_page_unreadable_missing_tokens(tmp_path):
    write_json(tmp_path, "bad.json", None, raw="{}")
    rows = rows_of(run_cli(tmp_path).stdout)
    assert cells_of(rows[0])[5] == "missing or non-list 'tokens'"


def test_tokens_not_list(tmp_path):
    write_json(tmp_path, "bad.json", None, raw='{"tokens": 5}')
    rows = rows_of(run_cli(tmp_path).stdout)
    assert cells_of(rows[0])[5] == "missing or non-list 'tokens'"


def test_non_dict_token(tmp_path):
    write_json(tmp_path, "p.json", ["x"])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(1, "p.json", 1, "token_unreadable", "-")]
    assert cells_of(rows[0])[5] == "not a token object"


def test_missing_name(tmp_path):
    write_json(tmp_path, "p.json", [{"fg": "#000", "bg": "#fff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(1, "p.json", 1, "token_unreadable", "-")]
    assert "name missing or blank" in cells_of(rows[0])[6]


def test_blank_name(tmp_path):
    write_json(tmp_path, "p.json",
                [{"name": "   ", "fg": "#000", "bg": "#fff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    raw_cells = rows[0].strip().strip("|").split("|")
    assert raw_cells[4] == "     "  # space + the blank name + space
    assert "name missing or blank" in cells_of(rows[0])[6]


def test_non_string_name(tmp_path):
    write_json(tmp_path, "p.json",
                [{"name": 5, "fg": "#000", "bg": "#fff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(1, "p.json", 1, "token_unreadable", "-")]


def test_missing_bg(tmp_path):
    write_json(tmp_path, "p.json", [{"name": "t", "fg": "#123456"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(1, "p.json", 1, "token_unreadable", "t")]
    assert cells_of(rows[0])[5] == "fg='#123456' bg=None"


def test_alpha_hex_unreadable(tmp_path):
    write_json(tmp_path, "p.json",
                [{"name": "t", "fg": "#ffffff80", "bg": "#fff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert "bad hex" in cells_of(rows[0])[6]


# ------------------------------------------------------- threshold + exempt

def test_hash_f00_triple(tmp_path):
    write_json(tmp_path, "p.json", [{"name": "t", "fg": "#f00", "bg": "#fff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    kinds = sorted(cells_of(r)[3] for r in rows)
    assert kinds == ["contrast_aa_fail", "contrast_aaa_fail",
                     "contrast_large_text_only"]
    assert "ratio=4.00:1" in cells_of(rows[0])[5]


def test_large_flag_switches_thresholds(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "t", "fg": "#777777", "bg": "#ffffff",
                 "large": True}])
    rows = rows_of(run_cli(tmp_path).stdout)
    # 4.48 >= 3.0 AA-large passes; 4.48 < 4.5 AAA-large fails -> 1 finding.
    assert row_tuples(rows) == \
        [(1, "p.json", 1, "contrast_aaa_large_fail", "t")]


def test_767_normal_fails_only_aaa(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "t", "fg": "#767676", "bg": "#ffffff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    # 4.54 >= 4.5 AA-normal passes (>= law); < 7.0 -> aaa only.
    assert row_tuples(rows) == [(1, "p.json", 1, "contrast_aaa_fail", "t")]


def test_exempt_failing_is_clean(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "t", "fg": "#999999", "bg": "#ffffff",
                 "exempt": True}])
    proc = run_cli(tmp_path)
    assert proc.returncode == 0
    assert rows_of(proc.stdout) == []


def test_exempt_passing_p3(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "t", "fg": "#000", "bg": "#fff", "exempt": True}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(3, "p.json", 1, "exempt_still_passing", "t")]
    assert "[passes 21.00:1]" in cells_of(rows[0])[6]


def test_exempt_large_still_uses_normal_law(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "t", "fg": "#000", "bg": "#fff", "exempt": True,
                 "large": True}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert row_tuples(rows) == [(3, "p.json", 1, "exempt_still_passing", "t")]


# ---------------------------------------------------- corpus mechanics laws

def test_bom_tolerated(tmp_path):
    raw = "\ufeff" + (FIXTURE / "bad.json").read_text(encoding="utf-8")
    write_json(tmp_path, "bad.json", None, raw=raw)
    assert row_tuples(rows_of(run_cli(tmp_path).stdout)) == EXPECTED_ROWS


def test_uppercase_suffix_scanned(tmp_path):
    write_json(tmp_path, "X.JSON",
               [{"name": "t", "fg": "#999999", "bg": "#ffffff"}])
    payload = json.loads(run_cli(tmp_path, "--json").stdout)
    assert payload["pages"] == 1


def test_recursive_subdir_posix(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    write_json(sub, "deep.json",
               [{"name": "t", "fg": "#999999", "bg": "#ffffff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert cells_of(rows[0])[1] == "sub/deep.json"


def test_pages_sorted(tmp_path):
    tok = [{"name": "t", "fg": "#999999", "bg": "#ffffff"}]
    write_json(tmp_path, "b.json", tok)
    write_json(tmp_path, "a.json", tok)
    rows = rows_of(run_cli(tmp_path).stdout)
    assert [cells_of(r)[1] for r in rows] == ["a.json", "a.json",
                                              "b.json", "b.json"]


def test_pipe_escaping(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "a|b", "fg": "#999999", "bg": "#ffffff"}])
    rows = rows_of(run_cli(tmp_path).stdout)
    assert "a\\|b" in rows[0]
    assert rows[0].count("|") == 9


# ------------------------------------------------------------ JSON payload

def test_json_payload_shape(tmp_path):
    write_json(tmp_path, "p.json",
               [{"name": "t", "fg": "#999999", "bg": "#ffffff"}])
    payload = json.loads(run_cli(tmp_path, "--json").stdout)
    assert set(payload) == {"schema", "root", "pages", "tokens", "findings",
                            "counts_by_kind", "counts_by_priority"}
    assert payload["schema"] == "l3-portfolio/check-css-contrast/v1"
    assert set(payload["findings"][0]) == {"priority", "page", "line",
                                           "kind", "token", "found", "fix"}
    assert payload["counts_by_kind"]["contrast_aa_fail"] == 1


def test_json_output_is_valid(tmp_path):
    proc = run_cli(FIXTURE, "--json")
    payload = json.loads(proc.stdout)
    assert len(payload["findings"]) == 10
    assert proc.returncode == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))