"""Offline tests for scripts/bench_score_pivot_cli.py (wave 498).

Every fixture is a tmp_path CSV; no network, no clock, no repo scan.
Laws covered: P1 duplicate_cell, P2 missing_cell, P3 non_numeric_score,
P4 ragged_row, P5 blank_key, plus rc contract, parsing rules, determinism
and read-only behaviour.
"""

import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "bench_score_pivot_cli.py"
spec = importlib.util.spec_from_file_location("bench_score_pivot_cli", SCRIPT)
pup = importlib.util.module_from_spec(spec)
sys.modules["bench_score_pivot_cli"] = pup
spec.loader.exec_module(pup)


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def run(csv_path, *argv):
    return pup.main(["--csv", str(csv_path), "--quiet", *argv])


def build(csv_path, **kw):
    return pup.build(str(csv_path), **kw)


def laws(findings):
    return sorted((f["law"], f["grade"]) for f in findings)


CLEAN = (
    "model,task,score\n"
    "alpha,math,0.80\n"
    "alpha,code,0.60\n"
    "beta,math,0.70\n"
    "beta,code,0.90\n"
)


# ---------------------------------------------------------------- happy path


def test_clean_rectangle_rc0(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    d = build(p)
    assert d["rc"] == 0 and d["findings"] == []
    assert d["models"] == ["alpha", "beta"] and d["tasks"] == ["code", "math"]
    assert d["cells"]["alpha"]["math"]["value"] == 0.8
    assert d["census"]["cells_filled"] == 4 and d["census"]["cells_missing"] == 0
    assert d["row_stats"]["alpha"] == {"n": 2, "mean": 0.7, "coverage": "2/2"}


def test_md_header_and_alignment(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    md = pup.render_md(build(p))
    lines = md.splitlines()
    assert lines[4] == "| model | code | math | n | mean | coverage |"
    assert lines[6] == "| alpha | 0.6 | 0.8 | 2 | 0.7 | 2/2 |"
    assert lines[7] == "| beta | 0.9 | 0.7 | 2 | 0.8 | 2/2 |"


# ---------------------------------------------------------------- P1


def test_p1_duplicate_without_agg_is_error(tmp_path):
    p = write(tmp_path, "d.csv",
              "model,task,score\n"
              "alpha,math,0.8\n"
              "alpha,math,0.6\n"
              "beta,code,0.5\n")
    d = build(p)
    assert d["rc"] == 1
    assert laws(d["findings"]) == [("P1", "ERROR"), ("P2", "ADVISORY")]
    f = [x for x in d["findings"] if x["law"] == "P1"][0]
    assert f["line"] == 2 and "lines 2, 3" in f["detail"]
    # cell renders from the FIRST row, flagged ambiguous, n=2
    cell = d["cells"]["alpha"]["math"]
    assert cell["value"] == 0.8 and cell["n"] == 2 and cell["ambiguous"] is True
    assert d["census"]["cells_ambiguous"] == 1 and d["census"]["dup_rows_extra"] == 1


@pytest.mark.parametrize("agg,expected", [
    ("mean", 0.7), ("median", 0.7), ("min", 0.6), ("max", 0.8),
    ("first", 0.8), ("last", 0.6),
])
def test_p1_agg_resolves_duplicates(tmp_path, agg, expected):
    p = write(tmp_path, "d.csv",
              "model,task,score\nalpha,math,0.8\nalpha,math,0.6\n")
    d = build(p, agg=agg)
    assert d["rc"] == 0 and d["findings"] == []
    cell = d["cells"]["alpha"]["math"]
    assert cell["value"] == pytest.approx(expected)
    assert cell["aggregated"] is True and cell["ambiguous"] is False
    assert d["census"]["dup_cells"] == 1


def test_median_of_even_count_averages_middle(tmp_path):
    p = write(tmp_path, "d.csv",
              "model,task,score\nm,t,1\nm,t,2\nm,t,10\nm,t,20\n")
    assert build(p, agg="median")["cells"]["m"]["t"]["value"] == 6.0


# ---------------------------------------------------------------- P2


def test_p2_missing_cell_is_advisory_not_zero(tmp_path):
    p = write(tmp_path, "m.csv",
              "model,task,score\n"
              "alpha,math,1.0\n"
              "beta,math,0.5\n"
              "beta,code,0.5\n")
    d = build(p)
    assert d["rc"] == 0  # advisory never moves rc
    assert laws(d["findings"]) == [("P2", "ADVISORY")]
    assert "alpha/code" in d["findings"][0]["detail"]
    assert d["cells"]["alpha"].get("code") is None
    # mean over PRESENT cells only -- alpha's 1.0 is not diluted by a fake 0
    assert d["row_stats"]["alpha"] == {"n": 1, "mean": 1.0, "coverage": "1/2"}
    assert d["row_stats"]["beta"]["coverage"] == "2/2"
    assert d["census"]["cells_missing"] == 1


def test_p2_strict_promotes_to_rc1(tmp_path):
    p = write(tmp_path, "m.csv",
              "model,task,score\nalpha,math,1.0\nbeta,code,0.5\n")
    assert build(p)["rc"] == 0
    assert build(p, strict_advisories=True)["rc"] == 1


def test_p2_renders_em_dash(tmp_path):
    p = write(tmp_path, "m.csv",
              "model,task,score\nalpha,math,1.0\nbeta,code,0.5\n")
    md = pup.render_md(build(p))
    assert "| alpha | — | 1 | 1 | 1 | 1/2 |" in md


# ---------------------------------------------------------------- P3


@pytest.mark.parametrize("bad", ["", "  ", "n/a", '"1,234"', "nan", "inf",
                                 "-inf", "0x10", "1.2.3"])
def test_p3_rejects_bad_scores(tmp_path, bad):
    p = write(tmp_path, "b.csv",
              "model,task,score\nalpha,math,%s\nbeta,math,0.5\n" % bad)
    d = build(p)
    assert d["rc"] == 1
    assert ("P3", "ERROR") in laws(d["findings"])
    assert d["census"]["non_numeric_scores"] == 1
    # the bad row drops out -> alpha has NO cells -> not in the rectangle
    assert "alpha" not in d["models"]


def test_unquoted_thousands_separator_is_ragged_not_p3(tmp_path):
    """csv splits on the comma: 1,234 is 4 fields -> P4, never guessed."""
    p = write(tmp_path, "t.csv", "model,task,score\nalpha,math,1,234\n")
    d = build(p)
    assert laws(d["findings"]) == [("P4", "ERROR")]
    assert d["census"]["non_numeric_scores"] == 0


def test_p3_reason_is_specific(tmp_path):
    p = write(tmp_path, "b.csv", "model,task,score\na,t,nan\n")
    d = build(p)
    assert "non_finite" in d["findings"][0]["detail"]
    p2 = write(tmp_path, "b2.csv", "model,task,score\na,t,\n")
    assert "blank" in build(p2)["findings"][0]["detail"]


def test_p3_nan_never_reaches_a_cell(tmp_path):
    p = write(tmp_path, "b.csv", "model,task,score\na,t,nan\na,u,1.0\n")
    d = build(p)
    for row in d["cells"].values():
        for cell in row.values():
            assert cell["value"] == cell["value"]  # not NaN


@pytest.mark.parametrize("raw,expected", [("71", 71.0), (" 71.0 ", 71.0),
                                          ("71%", 71.0), ("-0.5", -0.5),
                                          ("1e2", 100.0)])
def test_score_parsing_accepts(tmp_path, raw, expected):
    p = write(tmp_path, "s.csv", "model,task,score\nm,t,%s\n" % raw)
    assert build(p)["cells"]["m"]["t"]["value"] == pytest.approx(expected)


# ---------------------------------------------------------------- P4 / P5


def test_p4_ragged_row(tmp_path):
    p = write(tmp_path, "r.csv",
              "model,task,score\nalpha,math,0.8\nbeta,math\nalpha,code,0.5\n")
    d = build(p)
    assert d["rc"] == 1 and ("P4", "ERROR") in laws(d["findings"])
    assert d["census"]["ragged_rows"] == 1
    assert d["census"]["rows_used"] == 2
    # the ragged row is dropped, not half-parsed
    assert "beta" not in d["models"]


def test_p4_too_many_fields(tmp_path):
    p = write(tmp_path, "r.csv",
              "model,task,score\nalpha,math,0.8,extra\n")
    d = build(p)
    assert ("P4", "ERROR") in laws(d["findings"])
    assert d["census"]["rows_used"] == 0


def test_blank_lines_ignored(tmp_path):
    p = write(tmp_path, "r.csv",
              "model,task,score\nalpha,math,0.8\n\n\nbeta,math,0.5\n\n")
    d = build(p)
    assert d["rc"] == 0 and d["findings"] == []
    assert d["census"]["rows_total"] == 2


def test_p5_blank_key(tmp_path):
    p = write(tmp_path, "k.csv",
              "model,task,score\n,math,0.8\nalpha,,0.5\nbeta,math,0.4\n")
    d = build(p)
    assert d["rc"] == 1
    assert laws(d["findings"]).count(("P5", "ERROR")) == 2
    assert d["census"]["blank_keys"] == 2
    assert d["models"] == ["beta"]


def test_p5_whitespace_only_key(tmp_path):
    p = write(tmp_path, "k.csv", "model,task,score\n   ,math,0.8\n")
    assert ("P5", "ERROR") in laws(build(p)["findings"])


# ---------------------------------------------------------------- columns


def test_auto_detect_alias_columns(tmp_path):
    p = write(tmp_path, "a.csv",
              "candidate,benchmark,accuracy_pct\n"
              "alpha,math,71\nbeta,math,66\n")
    d = build(p)
    assert d["columns"] == {"model": "candidate", "task": "benchmark",
                            "score": "accuracy_pct"}
    assert d["rc"] == 0


def test_explicit_columns_override(tmp_path):
    p = write(tmp_path, "a.csv",
              "model,task,score,junk\nalpha,math,0.8,x\n")
    d = build(p, model_col="model", task_col="task", score_col="junk")
    # "junk" is not numeric -> P3, proving the override took effect
    assert ("P3", "ERROR") in laws(d["findings"])


def test_explicit_column_case_insensitive(tmp_path):
    p = write(tmp_path, "a.csv", "Model,Task,Score\nalpha,math,0.8\n")
    assert build(p, model_col="model", task_col="task",
                 score_col="score")["rc"] == 0


def test_unknown_column_is_input_law(tmp_path):
    p = write(tmp_path, "a.csv", "model,task,score\nalpha,math,0.8\n")
    with pytest.raises(pup.InputLaw):
        build(p, model_col="nope")


def test_undetectable_columns_is_input_law(tmp_path):
    p = write(tmp_path, "a.csv", "foo,bar,baz\n1,2,3\n")
    with pytest.raises(pup.InputLaw):
        build(p)


def test_same_column_twice_is_input_law(tmp_path):
    p = write(tmp_path, "a.csv", "model,task,score\nalpha,math,0.8\n")
    with pytest.raises(pup.InputLaw):
        build(p, model_col="model", task_col="model", score_col="score")


def test_quoted_fields_with_commas(tmp_path):
    p = write(tmp_path, "q.csv",
              'model,task,score\n"alpha, v2","math, hard",0.8\n')
    d = build(p)
    assert d["models"] == ["alpha, v2"] and d["tasks"] == ["math, hard"]
    assert d["rc"] == 0


def test_bom_header_is_stripped(tmp_path):
    p = tmp_path / "b.csv"
    p.write_bytes(b"\xef\xbb\xbfmodel,task,score\nalpha,math,0.8\n")
    assert build(p)["rc"] == 0


# ---------------------------------------------------------------- rc contract


def test_rc2_missing_file(tmp_path):
    assert run(tmp_path / "ghost.csv") == 2


def test_rc2_header_only(tmp_path):
    p = write(tmp_path, "h.csv", "model,task,score\n")
    assert run(p) == 2


def test_rc2_empty_file(tmp_path):
    p = write(tmp_path, "e.csv", "")
    assert run(p) == 2


def test_all_rows_malformed_reports_laws_not_rc2(tmp_path):
    """Laws must not hide behind an input law: the file parsed, it is bad."""
    p = write(tmp_path, "x.csv", "model,task,score\n,,x\n")
    assert run(p) == 1


def test_rc2_blank_only_rows(tmp_path):
    p = write(tmp_path, "x.csv", "model,task,score\n\n\n")
    assert run(p) == 2


def test_rc2_output_equals_input(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    assert run(p, "--json-out", str(p)) == 2
    assert run(p, "--md-out", str(p)) == 2


def test_rc2_bad_precision(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    assert run(p, "--precision", "99") == 2


def test_rc1_on_error(tmp_path):
    p = write(tmp_path, "d.csv",
              "model,task,score\nalpha,math,0.8\nalpha,math,0.6\n")
    assert run(p) == 1


# ---------------------------------------------------------------- outputs


def test_sort_by_mean_descending(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    d = build(p, sort="mean")
    assert d["models"] == ["beta", "alpha"]  # beta mean .8 > alpha .7


def test_sort_name_default(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    assert build(p)["models"] == ["alpha", "beta"]


def test_precision_rounding(tmp_path):
    p = write(tmp_path, "p.csv",
              "model,task,score\na,t,0.123456789\na,u,0.1\n")
    assert build(p, precision=2)["cells"]["a"]["t"]["value"] == 0.12
    assert build(p, precision=0)["row_stats"]["a"]["mean"] == 0.0


def test_json_out_roundtrip(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    out = tmp_path / "o.json"
    assert run(p, "--json-out", str(out)) == 0
    d = json.loads(out.read_text())
    assert d["schema"] == "l3-portfolio/bench-score-pivot/v1"
    assert d["cells"]["beta"]["code"]["value"] == 0.9
    assert d["laws"]["P1"].startswith("duplicate_cell")


def test_md_out_written(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    out = tmp_path / "o.md"
    assert run(p, "--md-out", str(out)) == 0
    assert out.read_text().startswith("# Benchmark score pivot")


def test_quiet_writes_nothing_to_stdout(tmp_path, capsys):
    p = write(tmp_path, "c.csv", CLEAN)
    run(p)
    assert capsys.readouterr().out == ""


def test_non_quiet_prints_md(tmp_path, capsys):
    p = write(tmp_path, "c.csv", CLEAN)
    run(p, "--quiet")  # placeholder to keep argv shape stable
    pup.main(["--csv", str(p)])
    assert "Benchmark score pivot" in capsys.readouterr().out


def test_byte_deterministic_rerun(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    run(p, "--json-out", str(a))
    run(p, "--json-out", str(b))
    assert hashlib.sha256(a.read_bytes()).hexdigest() == \
        hashlib.sha256(b.read_bytes()).hexdigest()


def test_read_only_no_writes_to_input(tmp_path):
    p = write(tmp_path, "c.csv", CLEAN)
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    run(p, "--json-out", str(tmp_path / "o.json"),
        "--md-out", str(tmp_path / "o.md"))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == before
    assert sorted(x.name for x in tmp_path.iterdir()) == \
        ["c.csv", "o.json", "o.md"]


def test_findings_sorted_by_line(tmp_path):
    p = write(tmp_path, "f.csv",
              "model,task,score\n"
              "alpha,math,0.8\n"
              "alpha,math,0.7\n"
              ",code,0.5\n"
              "beta,math,bad\n")
    d = build(p)
    lines = [f["line"] for f in d["findings"] if f["line"]]
    assert lines == sorted(lines)


def test_stdin_dash(tmp_path):
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--csv", "-", "--quiet"],
        input=CLEAN, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


def test_subprocess_rc1(tmp_path):
    p = write(tmp_path, "d.csv",
              "model,task,score\nalpha,math,0.8\nalpha,math,0.6\n")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--csv", str(p), "--quiet"],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1


def test_csv_module_roundtrip_fixture(tmp_path):
    """A CSV written by csv.writer (quoted fields) parses identically."""
    p = tmp_path / "w.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "task", "score"])
        w.writerow(["alpha", "math, hard", "0.8"])
        w.writerow(["beta", "math, hard", "0.5"])
    d = build(p)
    assert d["tasks"] == ["math, hard"] and d["rc"] == 0
