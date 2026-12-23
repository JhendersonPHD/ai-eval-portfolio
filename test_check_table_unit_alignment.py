#!/usr/bin/env python3
"""Pins for tools/check_table_unit_alignment.py.

Synthetic fixtures only: every table is inline or written into tmp_path. No
dogfood paths (no site/, no case-studies/, no live repo file is read), no
network, no clock. Run: /usr/bin/python3 -m pytest test_check_table_unit_alignment.py -q
"""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL_PATH = REPO / "tools" / "check_table_unit_alignment.py"


def _load():
    spec = importlib.util.spec_from_file_location("ctua", TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()

CLEAN = """# Clean

| Benchmark | Latency | Size | Accuracy |
|---|---:|---:|---:|
| cs01 | 120 ms | 512 MB | 84.2% |
| cs02 | 850 ms | 512 MB | 91.5% |
"""


def audit_md(tmp_path, text, name="t.md"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return MOD.audit([str(p)])


def laws(env):
    return sorted(f["law"] for f in env["findings"])


def advices(env):
    return sorted(a["law"] for a in env["advisories"])


def table(body_rows, header=("Benchmark", "Latency", "Size", "Accuracy")):
    head = "| " + " | ".join(header) + " |"
    delim = "|" + "|".join("---:" for _ in header) + "|"
    return head + "\n" + delim + "\n" + body_rows + "\n"


# ---------------------------------------------------------------- module shape

def test_module_imports_only_stdlib():
    tree = ast.parse(TOOL_PATH.read_text(encoding="utf-8"))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    assert roots <= {"__future__", "argparse", "json", "os", "re", "sys"}


def test_no_clock_hostname_or_randomness():
    src = TOOL_PATH.read_text(encoding="utf-8")
    for banned in ("datetime", "time.time", "gethostname", "import random"):
        assert banned not in src


# ---------------------------------------------------------------------- laws

def test_clean_table_yields_no_findings_no_advisories(tmp_path):
    env = audit_md(tmp_path, CLEAN)
    assert env["findings"] == []
    assert env["advisories"] == []
    assert env["counts"]["tables"] == 1
    assert env["counts"]["columns_judged"] == 3


def test_u1_ms_vs_s_fires(tmp_path):
    env = audit_md(tmp_path, table("| a | 120 ms | 1 MB | 10% |\n"
                                   "| b | 0.12 s | 1 MB | 20% |"))
    u1 = [f for f in env["findings"] if f["law"] == "U1_mixed_time_scales"]
    assert len(u1) == 1
    assert u1[0]["column_label"] == "Latency"
    assert set(u1[0]["rows"]) == {3, 4}


def test_u1_same_scale_does_not_fire(tmp_path):
    env = audit_md(tmp_path, table("| a | 120 ms | 1 MB | 10% |\n"
                                   "| b | 850 ms | 1 MB | 20% |"))
    assert "U1_mixed_time_scales" not in laws(env)


def test_u1_us_and_ms_fire(tmp_path):
    env = audit_md(tmp_path, table("| a | 850 us | 1 MB | 10% |\n"
                                   "| b | 1 ms | 1 MB | 20% |"))
    assert "U1_mixed_time_scales" in laws(env)


def test_seconds_word_variants_are_one_scale(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 s | 1 MB | 10% |\n"
                                   "| b | 2 sec | 1 MB | 20% |\n"
                                   "| c | 3 seconds | 1 MB | 30% |"))
    assert "U1_mixed_time_scales" not in laws(env)


def test_u2_kb_vs_mb_fire(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 ms | 512 KB | 10% |\n"
                                   "| b | 1 ms | 1 MB | 20% |"))
    u2 = [f for f in env["findings"] if f["law"] == "U2_mixed_storage_scales"]
    assert len(u2) == 1
    assert u2[0]["column_label"] == "Size"


def test_u2_kib_vs_kb_are_different_scales(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 ms | 1 KiB | 10% |\n"
                                   "| b | 1 ms | 1 KB | 20% |"))
    assert "U2_mixed_storage_scales" in laws(env)


def test_u3_pct_vs_decimal_fire(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 ms | 1 MB | 87% |\n"
                                   "| b | 1 ms | 1 MB | 0.87 |"))
    u3 = [f for f in env["findings"] if f["law"] == "U3_percent_decimal_mix"]
    assert len(u3) == 1
    assert u3[0]["column_label"] == "Accuracy"


def test_u3_subsumes_u4(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 ms | 1 MB | 87% |\n"
                                   "| b | 1 ms | 1 MB | 91% |\n"
                                   "| c | 1 ms | 1 MB | 0.87 |"))
    assert "U3_percent_decimal_mix" in laws(env)
    assert "U4_unit_convention_drift" not in laws(env)


def test_u4_bare_minority_fires(tmp_path):
    env = audit_md(tmp_path, table("| a | 12 ms | 1 MB | 10% |\n"
                                   "| b | 8 ms | 1 MB | 20% |\n"
                                   "| c | 5 | 1 MB | 30% |"))
    u4 = [f for f in env["findings"] if f["law"] == "U4_unit_convention_drift"]
    assert len(u4) == 1
    assert u4[0]["rows"] == [5]


def test_u4_unit_minority_fires(tmp_path):
    env = audit_md(tmp_path, table("| a | 12 ms | 1 MB | 10% |\n"
                                   "| b | 5 | 1 MB | 20% |\n"
                                   "| c | 7 | 1 MB | 30% |"))
    assert "U4_unit_convention_drift" in laws(env)


def test_u4_two_vs_two_fires(tmp_path):
    env = audit_md(tmp_path, table("| a | 12 ms | 1 MB | 10% |\n"
                                   "| b | 8 ms | 1 MB | 20% |\n"
                                   "| c | 5 | 1 MB | 30% |\n"
                                   "| d | 6 | 1 MB | 40% |"))
    assert "U4_unit_convention_drift" in laws(env)


def test_single_cell_column_is_unjudged(tmp_path):
    env = audit_md(tmp_path, table("| a | 12 ms |\n| b | 12 ms |\n"
                                   "| c | 12 ms |", header=("Benchmark", "X")))
    # column X has 3 judged cells but is uniform; judge via a mixed 1-cell col:
    env2 = audit_md(tmp_path,
                    "| Benchmark | Latency | Extra |\n|---|---|---|\n"
                    "| a | 12 ms | 5 s |\n| b | 8 ms | |\n| c | 9 ms | |\n",
                    name="t2.md")
    # Extra column: 1 cell only -> unjudged, no U1 even though `5 s` alone
    assert not any(f["column_label"] == "Extra" for f in env2["findings"])
    assert env["findings"] == []


def test_text_columns_are_ignored(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 ms | 1 MB | pass |\n"
                                   "| b | 1 ms | 1 MB | fail |\n"
                                   "| c | 1 ms | 1 MB | n/a |"))
    assert env["findings"] == []
    assert env["advisories"] == []


def test_bold_and_backtick_decorations_are_stripped(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Latency | Size | Accuracy |\n"
                   "|---|---|---|---|\n"
                   "| a | **120 ms** | `512 MB` | **84.2%** |\n"
                   "| b | 850 ms | 512 MB | 91.5% |\n")
    assert env["findings"] == []
    assert env["advisories"] == []


def test_escaped_pipe_keeps_column_count(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Notes | Latency |\n|---|---|---|\n"
                   "| a | x \\| y | 120 ms |\n"
                   "| b | z | 850 ms |\n")
    assert "W1_row_width_drift" not in laws(env)
    assert env["tables"][0]["columns"] == 3


def test_w1_short_row_fires(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Latency | Size | Accuracy |\n"
                   "|---|---|---|---|\n"
                   "| a | 120 ms | 512 MB | 84.2% |\n"
                   "| b | 850 ms | 512 MB |\n")
    w1 = [f for f in env["findings"] if f["law"] == "W1_row_width_drift"]
    assert len(w1) == 1
    assert w1[0]["line"] == 4
    assert "3 cell(s)" in w1[0]["detail"]


def test_w1_long_row_fires(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Latency |\n|---|---|\n"
                   "| a | 120 ms |\n"
                   "| b | 850 ms | extra |\n")
    w1 = [f for f in env["findings"] if f["law"] == "W1_row_width_drift"]
    assert len(w1) == 1
    assert "3 cell(s)" in w1[0]["detail"]


def test_a1_width_drift_advisory_without_findings(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Tokens |\n|---|---:|\n"
                   "| a | 5 |\n| b | 850 |\n| c | 12345 |\n")
    assert env["findings"] == []
    a1 = [a for a in env["advisories"] if a["law"] == "A1_column_width_drift"]
    assert len(a1) == 1
    assert a1[0]["column_label"] == "Tokens"
    assert "spread 4" in a1[0]["detail"]


def test_a1_does_not_fire_on_uniform_widths(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Tokens |\n|---|---:|\n"
                   "| a | 120 |\n| b | 121 |\n| c | 122 |\n")
    assert env["advisories"] == []


def test_a2_table_without_delimiter(tmp_path):
    env = audit_md(tmp_path,
                   "| Benchmark | Latency |\n| cs06 | 300 ms |\n")
    a2 = [a for a in env["advisories"]
          if a["law"] == "A2_table_without_delimiter"]
    assert len(a2) == 1
    assert a2[0]["line"] == 1
    assert env["tables"] == []


def test_single_pipe_line_is_prose_not_a_table(tmp_path):
    env = audit_md(tmp_path, "use | grep, not awk\n\n| a | 1 ms |\n")
    assert env["tables"] == []
    assert env["advisories"] == []


def test_header_only_table_is_recorded_empty(tmp_path):
    env = audit_md(tmp_path, "| Benchmark | Latency |\n|---|---|\n")
    assert env["tables"][0]["data_rows"] == 0
    assert env["findings"] == []


def test_multiple_files_and_tables_carry_correct_file(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    a.write_text(table("| x | 1 s | 1 MB | 10% |\n| y | 200 ms | 1 MB | 20% |"),
                 encoding="utf-8")
    b.write_text(table("| x | 1 s | 1 KB | 10% |\n| y | 200 ms | 1 MB | 20% |"),
                 encoding="utf-8")
    env = MOD.audit([str(a), str(b)])
    assert env["counts"]["tables"] == 2
    u1_files = {f["file"] for f in env["findings"]
                if f["law"] == "U1_mixed_time_scales"}
    assert u1_files == {str(a), str(b)}
    u2_files = {f["file"] for f in env["findings"]
                if f["law"] == "U2_mixed_storage_scales"}
    assert u2_files == {str(b)}


def test_findings_sorted_by_file_line_column_law(tmp_path):
    env = audit_md(tmp_path,
                  "| Benchmark | Latency | Size | Accuracy | Tokens |\n"
                  "|---|---|---|---|---|\n"
                  "| a | 1 s | 1 KB | 0.5 | 5 |\n"
                  "| b | 200 ms | 1 MB | 50% | 850 |\n"
                  "| c | 150 ms | 2 GB | 60% | 12345 |\n")
    key = [(f["file"], f["line"], f["column_index"], f["law"])
           for f in env["findings"]]
    assert key == sorted(key)


def test_line_numbers_are_one_based(tmp_path):
    env = audit_md(tmp_path, "# Title\n\nintro\n\n| Benchmark | Latency |\n"
                             "|---|---|\n| a | 120 ms |\n")
    assert env["tables"][0]["header_line"] == 5


# ------------------------------------------------------------------- envelope

def test_json_envelope_schema_and_round_trip(tmp_path):
    env = audit_md(tmp_path, CLEAN)
    blob = json.dumps(env)
    back = json.loads(blob)
    assert back["schema"] == "l3-portfolio/table-unit-alignment/v1"
    assert set(back["counts"]) == {"files", "tables", "columns_judged",
                                   "findings", "advisories"}


def test_determinism_two_audits_are_identical(tmp_path):
    env1 = audit_md(tmp_path, CLEAN)
    env2 = audit_md(tmp_path, CLEAN)
    assert json.dumps(env1) == json.dumps(env2)


# ------------------------------------------------------------------------ CLI

def test_cli_exit_codes_clean_findings_error(tmp_path, capsys):
    clean = tmp_path / "clean.md"
    clean.write_text(CLEAN, encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_text(table("| a | 1 s | 1 MB | 10% |\n| b | 200 ms | 1 MB | 20% |"),
                  encoding="utf-8")
    assert MOD.main([str(clean), "--quiet"]) == 0
    assert MOD.main([str(bad), "--quiet"]) == 2
    assert MOD.main([str(tmp_path / "nope.md"), "--quiet"]) == 1
    assert MOD.main(["--quiet"]) == 1


def test_cli_out_writes_md_and_json(tmp_path):
    src = tmp_path / "src.md"
    src.write_text(table("| a | 1 s | 1 MB | 10% |\n| b | 200 ms | 1 MB | 20% |"),
                   encoding="utf-8")
    out = tmp_path / "report.md"
    rc = MOD.main([str(src), "--out", str(out), "--json", "--quiet"])
    assert rc == 2
    assert out.exists()
    assert "Table Unit Alignment Audit" in out.read_text(encoding="utf-8")
    j = tmp_path / "report.json"
    assert j.exists()
    env = json.loads(j.read_text(encoding="utf-8"))
    assert env["counts"]["findings"] == 1


def test_cli_quiet_suppresses_markdown_and_json_prints(tmp_path, capsys):
    src = tmp_path / "src.md"
    src.write_text(CLEAN, encoding="utf-8")
    assert MOD.main([str(src), "--json", "--quiet"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["counts"]["files"] == 1
    assert "# Table Unit Alignment Audit" not in captured.out
    assert MOD.main([str(src), "--quiet"]) == 0
    assert capsys.readouterr().out == ""
    assert MOD.main([str(src), "--json", "--quiet", "--md"]) == 0
    out = capsys.readouterr().out
    assert "# Table Unit Alignment Audit" in out
    assert '"schema"' in out


def test_root_scans_directory_sorted(tmp_path):
    d = tmp_path / "root"
    d.mkdir()
    (d / "b.md").write_text(CLEAN, encoding="utf-8")
    (d / "a.md").write_text(CLEAN, encoding="utf-8")
    (d / "skip.txt").write_text(CLEAN, encoding="utf-8")
    env = MOD.audit(sorted(str(d / n) for n in ("a.md", "b.md")))
    assert env["files"] == [str(d / "a.md"), str(d / "b.md")]
    rc = MOD.main(["--root", str(d), "--quiet"])
    assert rc == 0
    assert MOD.main(["--root", str(tmp_path / "ghost"), "--quiet"]) == 1


def test_column_label_is_the_header_text(tmp_path):
    env = audit_md(tmp_path, table("| a | 1 s | 1 MB | 10% |\n"
                                   "| b | 200 ms | 1 MB | 20% |"))
    f = [x for x in env["findings"] if x["law"] == "U1_mixed_time_scales"][0]
    assert f["column_label"] == "Latency"
    assert f["column_index"] == 1
