"""Targeted unit tests for ocr_dom_mismatch_matrix.py (wave 276).

Battery: census + source-comparison laws, matrix-order law, band law with
boundary pins (0.5 -> band_b, 0.8 -> band_c, <0.5 -> band_a, zero pairs ->
n/a), consistency law, CSV error codes, quoted fields, findings order +
hint law, mirror law, MD structure, no-mismatch render law, determinism +
sha, CLI --out/--json envelope, rc + gate laws, runs/ artifact parity,
stdlib-only imports (AST).
"""

from __future__ import annotations

import ast
import csv
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ocr_dom_mismatch_matrix as odm  # noqa: E402

CLI = HERE / "ocr_dom_mismatch_matrix.py"
EXAMPLE = HERE / "ocr_dom_mismatch_example.csv"
ROOT = HERE.parents[1]
RUNS_MD = ROOT / "runs" / "ocr-dom-mismatch-matrix" / "report.md"
HEADER = "pair_id,element_id,ocr_text,dom_text,bucket,clicked_via,outcome"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _code(text):
    """Run parse() and return the odm: error code (None when it passes)."""
    err = io.StringIO()
    old = sys.stderr
    sys.stderr = err
    try:
        odm.parse(text)
        return None
    except SystemExit:
        return err.getvalue().strip().split(": ", 1)[-1].strip()
    finally:
        sys.stderr = old


def _rederive(text):
    """Independent per-cell re-derivation (no odm code involved)."""
    reader = csv.reader(io.StringIO(text))
    next(reader)
    cells: dict = {}
    srcs: dict = {}
    pairs = matched = hits = misses = 0
    for pid, _eid, _ocr, _dom, bucket, via, outcome in reader:
        pairs += 1
        c = cells.setdefault((bucket, via), {"pairs": 0, "hits": 0, "misses": 0})
        s = srcs.setdefault(via, {"pairs": 0, "hits": 0, "misses": 0})
        c["pairs"] += 1
        s["pairs"] += 1
        if outcome == "hit":
            hits += 1
            c["hits"] += 1
            s["hits"] += 1
        else:
            misses += 1
            c["misses"] += 1
            s["misses"] += 1
        if bucket == "text_match":
            matched += 1
    return {"cells": cells, "sources": srcs, "pairs": pairs,
            "matched": matched, "hits": hits, "misses": misses}


def _rate_str(rate):
    return "n/a" if rate is None else str(rate)


# ------------------------------------------------------------ census + source laws


def test_example_census_laws():
    text = load_example()
    env, _ = odm.run(text)
    r = _rederive(text)
    c = env["census"]
    assert c["pairs"] == r["pairs"] == 15
    assert c["matched"] == r["matched"] == 4
    assert c["mismatched"] == r["pairs"] - r["matched"] == 11
    assert c["hits"] == r["hits"] == 9
    assert c["misses"] == r["misses"] == 6
    assert c["buckets"] == 7
    assert (c["band_a"], c["band_b"], c["band_c"], c["band_na"]) == (4, 2, 6, 2)
    assert c["worst_cell_rate"] == 0.0
    assert env["verdict"] == "FAIL"


def test_source_comparison_laws():
    text = load_example()
    env, _ = odm.run(text)
    r = _rederive(text)
    by_src = {s["source"]: s for s in env["sources"]}
    assert [s["source"] for s in env["sources"]] == list(odm.SOURCES)
    for name in odm.SOURCES:
        assert by_src[name]["pairs"] == r["sources"][name]["pairs"]
        assert by_src[name]["hits"] == r["sources"][name]["hits"]
        assert by_src[name]["misses"] == r["sources"][name]["misses"]
        assert by_src[name]["hit_rate"] == round(
            r["sources"][name]["hits"] / r["sources"][name]["pairs"], 3)
    assert by_src["ocr_box"]["hit_rate"] == 0.286
    assert by_src["dom_selector"]["hit_rate"] == 0.875


# ------------------------------------------------------------ matrix order + band laws


def test_matrix_order_law():
    env, _ = odm.run(load_example())
    order = [m["bucket"] for m in env["matrix"]]
    assert order == [b for b in odm.BUCKETS if b in set(order)]
    r = _rederive(load_example())
    assert set(order) == {k[0] for k in r["cells"]}
    for m in env["matrix"]:
        assert [c["source"] for c in m["cells"]] == list(odm.SOURCES)


def test_band_law_and_boundaries():
    env, _ = odm.run(load_example())
    for m in env["matrix"]:
        for cell in m["cells"]:
            if cell["pairs"] == 0:
                assert cell["band"] == "na" and cell["hit_rate"] is None
                continue
            rate = round(cell["hits"] / cell["pairs"], 3)
            assert cell["hit_rate"] == rate
            expect = "band_a" if rate < 0.5 else ("band_b" if rate < 0.8 else "band_c")
            assert cell["band"] == expect
    # boundary pins: 1/2 = 0.5 -> band_b ; 4/5 = 0.8 -> band_c ; 1/3 -> band_a
    b = _csv(
        "g1,e1,X,Y,ocr_garbled,ocr_box,hit",
        "g2,e2,X,Y,ocr_garbled,ocr_box,miss",
        "d1,e1,X,Y,dom_hidden,ocr_box,hit",
        "d2,e2,X,Y,dom_hidden,ocr_box,hit",
        "d3,e3,X,Y,dom_hidden,ocr_box,hit",
        "d4,e4,X,Y,dom_hidden,ocr_box,hit",
        "d5,e5,X,Y,dom_hidden,ocr_box,miss",
        "t1,e1,X,Y,ocr_truncation,ocr_box,hit",
        "t2,e2,X,Y,ocr_truncation,ocr_box,miss",
        "t3,e3,X,Y,ocr_truncation,ocr_box,miss",
    )
    env2, _ = odm.run(b)
    cells = {(m["bucket"], c["source"]): c
             for m in env2["matrix"] for c in m["cells"]}
    assert cells[("ocr_garbled", "ocr_box")]["hit_rate"] == 0.5
    assert cells[("ocr_garbled", "ocr_box")]["band"] == "band_b"
    assert cells[("dom_hidden", "ocr_box")]["hit_rate"] == 0.8
    assert cells[("dom_hidden", "ocr_box")]["band"] == "band_c"
    assert cells[("ocr_truncation", "ocr_box")]["hit_rate"] == 0.333
    assert cells[("ocr_truncation", "ocr_box")]["band"] == "band_a"


def test_consistency_law():
    # text_match with differing texts -> bad_match_line_2
    assert _code(_csv("m1,e1,Submit,Send,text_match,ocr_box,hit")) == "bad_match_line_2"
    # whitespace-normalized equality passes
    env, _ = odm.run(_csv("m1,e1,Submit  order, Submit order,text_match,ocr_box,hit"))
    assert env["census"]["matched"] == 1
    # non-text_match with equal texts is legal (duplicate_text)
    env2, _ = odm.run(_csv("m1,e1,More,More,duplicate_text,ocr_box,miss"))
    assert env2["findings"][0]["bucket"] == "duplicate_text"


# ------------------------------------------------------------ csv laws


def test_csv_error_codes():
    assert _code("foo\nm1,e1,X,X,text_match,ocr_box,hit\n") == "bad_header"
    assert _code("") == "bad_header"
    assert _code(HEADER + "\n") == "empty"
    assert _code(HEADER + "\n\nm1,e1,X,X,text_match,ocr_box,hit\n") == "empty"
    assert _code(HEADER + "\nm1,e1,X,X,text_match,ocr_box\n") == "bad_field_count_line_2"
    assert _code(HEADER + "\nm1,e1,X,X,text_match,ocr_box,hit\nm1,e2,X,X,text_match,ocr_box,hit\n") == "dup_pair_line_3"
    assert _code(HEADER + "\nm1,e1,X,X,bogus_bucket,ocr_box,hit\n") == "bad_bucket_line_2"
    assert _code(HEADER + "\nm1,e1,X,X,text_match,pixel_click,hit\n") == "bad_source_line_2"
    assert _code(HEADER + "\nm1,e1,X,X,text_match,ocr_box,bounced\n") == "bad_outcome_line_2"
    assert _code(HEADER + "\n,e1,X,X,text_match,ocr_box,hit\n") == "bad_row_line_2"


def test_quoted_field_law():
    text = _csv('q1,btn,Download report,"Download quarterly report, PDF",'
                "ocr_truncation,ocr_box,miss")
    env, _ = odm.run(text)
    assert env["findings"][0]["dom_text"] == "Download quarterly report, PDF"
    assert env["verdict"] == "FAIL"


# ------------------------------------------------------------ findings laws


def test_findings_order_and_hint_laws():
    text = load_example()
    env, _ = odm.run(text)
    ids = [f["pair_id"] for f in env["findings"]]
    assert ids == sorted(ids)
    reader = csv.reader(io.StringIO(text))
    next(reader)
    expected = sorted(row[0] for row in reader if row[4] != "text_match")
    assert ids == expected
    assert len(ids) == env["census"]["mismatched"] == 11
    assert set(odm.BUCKET_HINTS) == set(odm.BUCKETS)
    for f in env["findings"]:
        assert f["fix_hint"] == odm.BUCKET_HINTS[f["bucket"]]


# ------------------------------------------------------------ md structure + mirror


def _row_source(s):
    return (f"| {s['source']} | {s['pairs']} | {s['hits']} | {s['misses']} | "
            f"{_rate_str(s['hit_rate'])} |")


def _row_matrix(m, cell):
    return (f"| {m['bucket']} | {cell['source']} | {cell['pairs']} | "
            f"{cell['hits']} | {cell['misses']} | {_rate_str(cell['hit_rate'])} | "
            f"{cell['band']} | {cell['fix_hint']} |")


def _row_finding(f):
    return (f"| {f['pair_id']} | {f['element_id']} | {f['bucket']} | "
            f"{f['ocr_text']} | {f['dom_text']} | {f['clicked_via']} | "
            f"{f['outcome']} | {f['fix_hint']} |")


def test_mirror_law():
    env, md = odm.run(load_example())
    for s in env["sources"]:
        assert _row_source(s) in md
    for m in env["matrix"]:
        for cell in m["cells"]:
            assert _row_matrix(m, cell) in md
    for f in env["findings"]:
        assert _row_finding(f) in md


def test_md_structure_laws():
    env, md = odm.run(load_example(), title="Custom title")
    assert md.startswith("# OCR-vs-DOM grounding mismatch matrix — Custom title\n")
    for heading in ("## Source comparison",
                    "## Mismatch matrix (bucket × source)",
                    "## Remediation bands",
                    "## Mismatch findings",
                    "## Laws",
                    "## Provenance"):
        assert heading in md
    assert f"verdict: {env['verdict']}" in md
    assert md.endswith("\n")
    table_rows = [ln for ln in md.splitlines() if ln.startswith("| odm")]
    assert table_rows and all(ln.endswith("|") for ln in table_rows)


def test_no_mismatch_render_law():
    env, md = odm.run(_csv("a1,btn,Submit,Submit,text_match,dom_selector,hit"))
    assert env["verdict"] == "PASS" and env["findings"] == []
    assert "_No mismatched pairs" in md
    assert "## Laws" in md  # laws render even with zero findings


# ------------------------------------------------------------ determinism + envelope


def test_determinism_subprocess_and_sha():
    outs = []
    for _ in range(2):
        p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                           capture_output=True, text=True, cwd=HERE)
        assert p.returncode == 3  # FAIL verdict on the example
        outs.append(p.stdout)
    assert outs[0] == outs[1]
    env = json.loads(outs[0])
    plain = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                           capture_output=True, text=True, cwd=HERE)
    assert hashlib.sha256(plain.stdout.encode("utf-8")).hexdigest() == env["markdown_sha256"]


def test_cli_out_and_envelope_laws(tmp_path):
    out = tmp_path / "matrix.md"
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE),
                        "--out", str(out), "--fail-on-worst-rate=0.1"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 4
    md = out.read_text(encoding="utf-8")
    p2 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                        capture_output=True, text=True, cwd=HERE)
    env = json.loads(p2.stdout)
    assert hashlib.sha256(md.encode("utf-8")).hexdigest() == env["markdown_sha256"]
    assert env["schema"] == "l3-portfolio/ocr-dom-mismatch-matrix/v1"
    assert p.stderr.startswith("odm: wrote")


def test_rc_and_gate_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--quiet"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 3  # FAIL verdict, no gate flag
    ok = tmp_path / "ok.csv"
    ok.write_text(_csv(
        "a1,btn,Submit,Submit,text_match,dom_selector,hit",
        "a2,nav,More,More,duplicate_text,ocr_box,hit"), encoding="utf-8")
    p = subprocess.run([sys.executable, str(CLI), str(ok), "--quiet"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 0  # PASS verdict
    gate = [sys.executable, str(CLI), str(EXAMPLE), "--quiet"]
    p = subprocess.run(gate + ["--fail-on-worst-rate=0.1"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 4  # worst 0.0 < 0.1
    p = subprocess.run(gate + ["--fail-on-worst-rate=0.0"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 3  # 0.0 < 0.0 false -> verdict rc
    p = subprocess.run(gate + ["--fail-on-worst-rate=-0.1"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 3 and p.stderr.startswith("odm: bad_fail_on_worst_rate")
    p = subprocess.run(gate + ["--fail-on-worst-rate=1.5"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 3 and p.stderr.startswith("odm: bad_fail_on_worst_rate")
    p = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.csv"), "--quiet"],
                       capture_output=True, text=True, cwd=HERE)
    assert p.returncode == 3 and p.stderr.startswith("odm: bad_input")


def test_runs_artifact_parity():
    md_disk = RUNS_MD.read_text(encoding="utf-8")
    p = subprocess.run([sys.executable, str(CLI),
                        "ops/evals/ocr_dom_mismatch_example.csv",
                        "--out", "runs/ocr-dom-mismatch-matrix/report.md", "--quiet"],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 3
    assert RUNS_MD.read_text(encoding="utf-8") == md_disk


# ------------------------------------------------------------ stdlib law


def test_stdlib_only_law():
    src = CLI.read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "csv", "hashlib", "io",
                    "json", "os", "sys"}