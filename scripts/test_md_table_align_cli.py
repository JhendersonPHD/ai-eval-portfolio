"""Offline tests for md_table_align_cli (W494).

No network, no clock, no repo reads: every case writes a throwaway Markdown file
into ``tmp_path`` and runs the CLI as a subprocess over that directory only.
"""
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).with_name("md_table_align_cli.py")


def run(root, *extra):
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json", *extra],
        capture_output=True, text=True)


def scan(tmp_path, text, *extra):
    (tmp_path / "doc.md").write_text(text, encoding="utf-8")
    r = run(tmp_path, *extra)
    assert r.returncode in (0, 1), (r.returncode, r.stderr)
    return r, json.loads(r.stdout)


def laws(payload):
    return sorted((f["law"], f["line"], f["column_index"])
                  for f in payload["errors"] + payload["advisories"])


# --- the three GFM outcomes for a cell-count disagreement -------------------

def test_column_count_defects_split_into_three_severities(tmp_path):
    """W295 reports all of these as one undifferentiated ``column_mismatch``.
    GFM gives a different outcome to each, and only C1/C2 lose data."""
    _, d = scan(tmp_path, (
        "| a | b | c |\n"      # 1 header, 2 delimiter -> NOT a table at all
        "|---|---:|\n"
        "| 1 | 2 |\n"
        "\n"
        "| a | b |\n"          # body wider than header -> excess DROPPED
        "|---|---|\n"
        "| 1 | 2 | 3 |\n"
        "\n"
        "| a | b |\n"          # body narrower -> legal, PADDED
        "|---|---|\n"
        "| 1 |\n"))
    assert [x[0] for x in laws(d)] == [
        "A1_row_underflow_padded", "C1_delimiter_count_mismatch",
        "C2_row_overflow_dropped"]
    got = {x[0]: x[1:] for x in laws(d)}
    assert got["C1_delimiter_count_mismatch"] == (2, -1)   # delimiter row
    assert got["C2_row_overflow_dropped"] == (7, -1)       # the wide row
    assert got["A1_row_underflow_padded"] == (11, -1)      # the short row


def test_unrecognized_table_is_not_judged_by_column_laws(tmp_path):
    """No delimiter match means no columns, so a C1 block must not also report
    N/L laws for cells the renderer never places in a column."""
    _, d = scan(tmp_path, (
        "| a | b | c |\n"
        "|---|---|\n"
        "| 1.5 | 2.5 | 3.5 |\n"
        "| 1.50 | 2.50 | 3.50 |\n"))
    assert [x[0] for x in laws(d)] == ["C1_delimiter_count_mismatch"]
    assert d["census"]["bare_numeric_columns"] == 0


def test_next_table_after_a_broken_one_is_still_scanned(tmp_path):
    _, d = scan(tmp_path, (
        "| a | b | c |\n|---|---|\n| 1 | 2 | 3 |\n"
        "\n"
        "| a | b |\n|---|:---:|\n| 1 | 2 |\n| 3 | 4 |\n"))
    assert ("C1_delimiter_count_mismatch", 2, -1) in laws(d)
    assert ("L1_numeric_center_aligned", 5, 1) in laws(d)


def test_decimal_grouping_and_malformed_grouping(tmp_path):
    """Column-level laws report on the table's HEADER line, which is where the
    column is declared; row-level laws report on the offending row."""
    r, d = scan(tmp_path, (
        "| Model | Score |\n"      # 1
        "|---|---:|\n"             # 2
        "| a | 0.1500 |\n"         # 3
        "| b | 0.5 |\n"            # 4
        "\n"                       # 5
        "| n |\n"                  # 6
        "|---:|\n"                 # 7
        "| 1,055 |\n"              # 8
        "| 1296 |\n"               # 9
        "\n"                       # 10
        "| n |\n"                  # 11
        "|---:|\n"                 # 12
        "| 1,05 |\n"               # 13
        "| 2,06 |\n"))             # 14
    got = [(x[0], x[1], x[2]) for x in laws(d)]
    assert ("N1_decimal_drift", 1, 1) in got      # 4 dp beside 1 dp
    assert ("N2_grouping_drift", 6, 0) in got     # 1,055 beside 1296
    assert got.count(("N3_malformed_grouping", 11, 0)) == 2  # both bad groups
    assert not any(x[0] == "N1_decimal_drift" and x[1] == 11 for x in got)



def test_grouping_is_magnitude_dependent_so_small_beside_large_is_clean(tmp_path):
    """A separator is correct once a value reaches 4 digits, so 6 beside
    983,047 is typography, not drift — the over-fire this law must avoid."""
    _, d = scan(tmp_path,
                "| n |\n|---:|\n| 6 |\n| 983,047 |\n| 12,345,678 |\n")
    assert d["errors"] == [] and d["advisories"] == []


def test_uniformly_ungrouped_column_is_house_style_not_drift(tmp_path):
    _, d = scan(tmp_path, "| bytes |\n|---|\n| 10309 |\n| 18203 |\n| 441 |\n")
    assert not any(x[0].startswith("N") for x in laws(d))


def test_multi_comma_tuples_are_text_never_grouped_numbers(tmp_path):
    """bbox-style coordinates carry commas but are not thousands groups."""
    _, d = scan(tmp_path,
                "| bbox | id |\n|---|---|\n"
                "| 0,90,320,630 | 1 |\n| 12,617,999,1000 | 2 |\n")
    assert d["census"]["bare_numeric_columns"] == 1   # only the id column
    assert not any(x[0].startswith("N") for x in laws(d))


def test_decoration_and_units_do_not_become_bare_numerics(tmp_path):
    """`**``1.5 ms``**` is numeric-SHAPED (so the alignment laws see it) but not
    bare (so it is W206's unit territory, not the N laws)."""
    _, d = scan(tmp_path,
                "| a | b |\n|---|---:|\n"
                "| **`1.5 ms`** | **`2.5 ms`** |\n| *`3.5 ms`* | `4.5 ms` |\n")
    assert d["census"]["numeric_columns"] == 2
    assert d["census"]["bare_numeric_columns"] == 0
    assert [x[0] for x in laws(d)] == ["L2_numeric_alignment_split"]


# --- alignment semantics ----------------------------------------------------

def test_default_left_numeric_is_not_a_finding_on_its_own(tmp_path):
    """796 of the live corpus's numeric columns are default-left. Pinning this
    keeps the tool from becoming a 796-finding style war."""
    _, d = scan(tmp_path,
                "| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n")
    assert d["errors"] == [] and d["advisories"] == []
    assert d["census"]["numeric_columns"] == 2


def test_center_on_numeric_and_intra_table_split(tmp_path):
    _, d = scan(tmp_path,
                "| a | b |\n|:---:|---:|\n| 1 | 2 |\n| 3 | 4 |\n")
    got = sorted((x[0], x[1], x[2]) for x in laws(d))
    assert ("L1_numeric_center_aligned", 1, 0) in got
    assert ("L2_numeric_alignment_split", 1, 0) in got


def test_alignment_laws_ignore_a_single_numeric_cell(tmp_path):
    """A column needs >= 2 participating cells to state anything."""
    _, d = scan(tmp_path, "| a | b |\n|---|---:|\n| 1 | x |\n")
    assert d["errors"] == []


def test_right_alignment_on_digitless_column_is_advisory_only(tmp_path):
    r, d = scan(tmp_path, "| a | b |\n|---|---:|\n| x | y |\n| p | q |\n")
    assert r.returncode == 0
    assert [x[0] for x in laws(d)] == ["A2_right_on_nondigit"]
    r2, _ = scan(tmp_path, "| a | b |\n|---|---:|\n| x | y |\n| p | q |\n",
                 "--strict-advisories")
    assert r2.returncode == 1


def test_sign_convention_drift_is_advisory(tmp_path):
    r, d = scan(tmp_path,
                "| delta |\n|---:|\n| +0.02 |\n| 0.00 |\n| -0.04 |\n")
    assert r.returncode == 0
    assert [x[0] for x in laws(d)] == ["A3_sign_convention_drift"]


# --- contract ---------------------------------------------------------------

def test_exit_codes_and_input_laws(tmp_path):
    (tmp_path / "ok.md").write_text("| a |\n|---|\n| 1 |\n| 2 |\n",
                                    encoding="utf-8")
    assert run(tmp_path).returncode == 0
    (tmp_path / "bad.md").write_text("| a |\n|---|\n| 1 | 2 |\n",
                                     encoding="utf-8")
    assert run(tmp_path).returncode == 1
    assert run(tmp_path / "nope").returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run(empty).returncode == 2
    assert run(tmp_path, "--max-examples", "0").returncode == 2
    assert run(tmp_path, "--md-out", str(tmp_path / "out.md")).returncode == 2


def test_include_and_exclude_globs(tmp_path):
    bad = "| a | b |\n|---|---|\n| 1 | 2 | 3 |\n"
    good = "| a | b |\n|---|---|\n| 1 | 2 |\n"
    (tmp_path / "a.md").write_text(bad, encoding="utf-8")
    (tmp_path / "b.md").write_text(good, encoding="utf-8")
    assert run(tmp_path, "--include", "a.md").returncode == 1
    assert run(tmp_path, "--include", "b.md").returncode == 0
    assert run(tmp_path, "--exclude", "a.md").returncode == 0
    assert run(tmp_path, "--exclude", "b.md").returncode == 1


def test_output_reports_and_determinism(tmp_path):
    (tmp_path / "doc.md").write_text(
        "| a | b |\n|---|---|\n| 1 | 2 | 3 |\n"
        "| 1.50 | 2 |\n| 2.5 | 3 |\n| 3.5 | 4 |\n", encoding="utf-8")
    out = tmp_path.parent / "reports"
    out.mkdir(exist_ok=True)
    for _ in range(2):
        r = run(tmp_path, "--json-out", str(out / "x.json"),
                "--md-out", str(out / "x.md"))
        assert r.returncode == 1
    raw = (out / "x.json").read_text()
    assert raw.encode() == json.dumps(json.loads(raw), indent=2).encode() + b"\n"
    md = (out / "x.md").read_text()
    assert "l3-portfolio/md-table-align/v1" in md
    assert "C2_row_overflow_dropped" in md and "N1_decimal_drift" in md
    first = (out / "x.md").read_bytes()
    run(tmp_path, "--json-out", str(out / "z.json"), "--md-out", str(out / "z.md"))
    assert (out / "z.md").read_bytes() == first
    assert (out / "z.json").read_text() == raw
