#!/usr/bin/env python3
"""test_dataset_leakage_clusterer.py -- 17 standalone pins for the dlc CLI.

Run: python3 tools/test_dataset_leakage_clusterer.py   (or pytest).
Fixture GT (5 records, shuffled JSONL):
  p-1 "summarize the quarterly report"   {summarize,the,quarterly,report}
  p-2 "summarize the quarterly reports"  {summarize,the,quarterly,reports}
  p-3 "translate the quarterly report to french"
  p-4 "translate the quarterly report to german"
  p-5 "explain the theory of relativity" (isolated)
  edges @0.5: (p-1,p-2) 3/5=0.6 shared [quarterly,summarize,the] union 5;
              (p-3,p-4) 5/7 shared [quarterly,report,the,to,translate] union 7
  n_pairs C(5,2)=10; dup_pair_rate 2/10 = 0.2 == default gate -> boundary PASS
  clusters: cluster-1 {p-1,p-2}, cluster-2 {p-3,p-4}; isolated [p-5]
  max_sim 5/7; mean_edge_sim (0.6+5/7)/2 = 0.6571428571428571
"""

from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOLS = HERE
FIX = TOOLS / "dataset_leakage_clusterer_example.jsonl"

_spec = importlib.util.spec_from_file_location(
    "dlc", TOOLS / "dataset_leakage_clusterer.py")
dlc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dlc)

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"ok  {name}")
    else:
        FAIL += 1
        print(f"FAIL {name} {detail}")


@pytest.fixture
def tmp(tmp_path):
    """pytest adapter: test bodies take `tmp`; standalone passes a temp dir."""
    return tmp_path


def env_of(tmp: Path, jsonl: Path = FIX, min_j: float = 0.5,
           max_d: float = 0.2):
    recs = dlc.load_records(jsonl)
    env, md = dlc.build_report(recs, min_j, max_d)
    return env, md


def write_jsonl(tmp: Path, name: str, lines: list[str]) -> Path:
    f = tmp / name
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f


def run_main(tmp: Path, *argv) -> int:
    return dlc.main([str(a) for a in argv])


def test_01_envelope_schema(tmp: Path):
    env, md = env_of(tmp)
    check("01 schema", env["schema"] == "l3-portfolio/dataset-leakage-clusterer/v1")
    check("01 tool", env["tool"] == "dataset_leakage_clusterer")
    check("01 counts", env["n_records"] == 5 and env["n_pairs"] == 10)
    check("01 threshold", env["min_jaccard"] == 0.5)
    check("01 verdict", env["verdict"] == "PASS" and env["gate"]["passed"] is True)
    check("01 sha", env["md_sha256"]
          == hashlib.sha256(md.encode("utf-8")).hexdigest())


def test_02_edge_laws(tmp: Path):
    env, _ = env_of(tmp)
    edges = env["edges"]
    check("02 n edges", len(edges) == 2)
    e1, e2 = edges[0], edges[1]
    check("02 edge order", [(e["id_a"], e["id_b"]) for e in edges]
          == [("p-1", "p-2"), ("p-3", "p-4")])
    check("02 jaccards", e1["jaccard"] == 3 / 5 and e2["jaccard"] == 5 / 7)
    check("02 shared sorted", e1["shared"] == ["quarterly", "summarize", "the"]
          and e2["shared"] == ["quarterly", "report", "the", "to", "translate"])
    check("02 unions", e1["union_size"] == 5 and e2["union_size"] == 7)


def test_03_cluster_laws(tmp: Path):
    env, _ = env_of(tmp)
    check("03 clusters", env["clusters"]
          == [{"cluster": "cluster-1", "members": ["p-1", "p-2"], "size": 2},
              {"cluster": "cluster-2", "members": ["p-3", "p-4"], "size": 2}])
    check("03 isolated", env["isolated"] == ["p-5"])


def test_04_pooled_laws(tmp: Path):
    env, _ = env_of(tmp)
    p = env["pooled"]
    check("04 dup rate", p["dup_pair_rate"] == 0.2)
    check("04 max sim", p["max_sim"] == 5 / 7)
    check("04 mean sim", abs(p["mean_edge_sim"] - (0.6 + 5 / 7) / 2) < 1e-12)
    check("04 census", p["n_edges"] == 2 and p["n_clusters"] == 2
          and p["worst_cluster_size"] == 2 and p["n_isolated"] == 1)


def test_05_md_structure(tmp: Path):
    _, md = env_of(tmp)
    check("05 title", md.startswith("# Dataset leakage near-duplicate clusters"))
    check("05 banner", "- **verdict: PASS** -- dup_pair_rate 0.200 <= gate "
          "0.200 (2 edges, 2 clusters, worst cluster size 2, 1 isolated)" in md)
    check("05 edge rows", "| p-1 | p-2 | 0.600 | 5 | quarterly, summarize, "
          "the |" in md
          and "| p-3 | p-4 | 0.714 | 7 | quarterly, report, the, to, "
          "translate |" in md)
    check("05 cluster rows", "| cluster-1 | 2 | p-1, p-2 |" in md
          and "| cluster-2 | 2 | p-3, p-4 |" in md)
    check("05 isolated", "## Isolated prompts\n\np-5\n" in md)
    check("05 no timestamps", "2026" not in md and "T1" not in md)


def test_06_determinism(tmp: Path):
    env1, md1 = env_of(tmp)
    env2, md2 = env_of(tmp)
    check("06 md identical", md1 == md2)
    check("06 envelope identical", env1 == env2)
    recs = dlc.load_records(FIX)
    env3, md3 = dlc.build_report(list(reversed(recs)), 0.5, 0.2)
    check("06 record-order invariant", env3 == env1 and md3 == md1)


def test_07_tokenization(tmp: Path):
    f = write_jsonl(tmp, "tok.jsonl", [
        '{"id": "x-1", "prompt": "Summarize THE quarterly report"}',
        '{"id": "x-2", "prompt": "summarize the quarterly report"}',
        '{"id": "x-3", "prompt": "alpha-beta gamma"}',
    ])
    env, _ = env_of(tmp, f, min_j=1.0)
    e = [x for x in env["edges"] if {x["id_a"], x["id_b"]} == {"x-1", "x-2"}]
    check("07 case-insensitive 1.0", len(e) == 1 and e[0]["jaccard"] == 1.0)
    recs = dlc.load_records(f)
    t = {r[0]: r[2] for r in recs}
    check("07 punctuation split", t["x-3"] == {"alpha", "beta", "gamma"})


def test_08_bad_jsonl(tmp: Path):
    def code_of(lines: list[str]) -> str:
        f = write_jsonl(tmp, "j.jsonl", lines)
        try:
            dlc.load_records(f)
            return "none"
        except dlc.ToolError as exc:
            return exc.code
    check("08 parse fail", code_of(["not json"]) == "bad_jsonl")
    check("08 array line", code_of(['[1, 2]']) == "bad_jsonl")
    check("08 string line", code_of(['"str"']) == "bad_jsonl")


def test_09_field_laws(tmp: Path):
    def code_of(line: str) -> str:
        f = write_jsonl(tmp, "f.jsonl", [line])
        try:
            dlc.load_records(f)
            return "none"
        except dlc.ToolError as exc:
            return exc.code
    check("09 missing id", code_of('{"prompt": "x"}') == "bad_id")
    check("09 empty id", code_of('{"id": "", "prompt": "x"}') == "bad_id")
    check("09 id not str", code_of('{"id": 3, "prompt": "x"}') == "bad_id")
    check("09 missing prompt", code_of('{"id": "a"}') == "bad_prompt")
    check("09 empty prompt", code_of('{"id": "a", "prompt": ""}') == "bad_prompt")
    check("09 bad_tokens", code_of('{"id": "a", "prompt": "!!!"}')
          == "bad_tokens")


def test_10_container_codes(tmp: Path):
    ok = '{"id": "a", "prompt": "x y"}'
    dup = write_jsonl(tmp, "dup.jsonl", [ok, ok])
    try:
        dlc.load_records(dup)
        code = "none"
    except dlc.ToolError as exc:
        code = exc.code
    check("10 bad_duplicate", code == "bad_duplicate", code)
    empty = write_jsonl(tmp, "empty.jsonl", [])
    try:
        dlc.load_records(empty)
        code2 = "none"
    except dlc.ToolError as exc:
        code2 = exc.code
    check("10 bad_rows", code2 == "bad_rows", code2)
    try:
        dlc.load_records(tmp / "missing.jsonl")
        code3 = "none"
    except dlc.ToolError as exc:
        code3 = exc.code
    check("10 bad_name missing", code3 == "bad_name", code3)
    try:
        dlc.load_records(tmp)
        code4 = "none"
    except dlc.ToolError as exc:
        code4 = exc.code
    check("10 bad_name dir", code4 == "bad_name", code4)
    recs = dlc.load_records(FIX)
    for bad in (float("nan"), float("inf")):
        try:
            dlc.build_report(recs, bad, 0.2)
            code5 = "none"
        except dlc.ToolError as exc:
            code5 = exc.code
        check(f"10 bad_min_jaccard {bad}", code5 == "bad_min_jaccard", code5)
    try:
        dlc.build_report(recs, 0.5, float("nan"))
        code6 = "none"
    except dlc.ToolError as exc:
        code6 = exc.code
    check("10 bad_max_dup_rate", code6 == "bad_max_dup_rate", code6)


def test_11_threshold_boundary(tmp: Path):
    f = write_jsonl(tmp, "t.jsonl", [
        '{"id": "a-1", "prompt": "a b c"}',
        '{"id": "a-2", "prompt": "b c d"}',
    ])
    env, _ = env_of(tmp, f, min_j=0.5)
    check("11 inclusive at 0.5", len(env["edges"]) == 1
          and env["edges"][0]["jaccard"] == 0.5)
    env2, _ = env_of(tmp, f, min_j=0.5000000001)
    check("11 above threshold no edge", env2["edges"] == []
          and env2["pooled"]["dup_pair_rate"] == 0.0
          and env2["pooled"]["max_sim"] is None
          and env2["verdict"] == "PASS")


def test_12_gate_inclusive(tmp: Path):
    out = tmp / "g.report.md"
    js = tmp / "g.report.json"
    rc = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet")
    check("12 default boundary PASS", rc == 0)
    rc2 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--max-dup-rate", "0.200000000001")
    check("12 gate +eps PASS", rc2 == 0)
    rc3 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--max-dup-rate", "0.1999")
    check("12 just-under FAIL rc3", rc3 == 3)
    rc4 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--min-jaccard", "0.6", "--max-dup-rate", "0.1")
    check("12 threshold change FAIL", rc4 == 3)


def test_13_rc_law(tmp: Path):
    out = tmp / "r.report.md"
    js = tmp / "r.report.json"
    check("13 rc0", run_main(tmp, FIX, "--out", out, "--json", js,
                             "--quiet") == 0)
    check("13 rc3", run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                             "--max-dup-rate", "0.1") == 3)
    check("13 rc4", run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                             "--fail-on-verdict", "--max-dup-rate",
                             "0.1") == 4)
    check("13 rc4 on PASS stays 0",
          run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--fail-on-verdict") == 0)
    check("13 rc2 missing", run_main(tmp, tmp / "nope.jsonl", "--out", out,
                                     "--json", js, "--quiet") == 2)


def test_14_cli_flags(tmp: Path):
    import shutil
    work = tmp / "d"
    work.mkdir()
    shutil.copy(FIX, work / "fixture.jsonl")
    rc = dlc.main([str(work / "fixture.jsonl"), "--quiet"])
    check("14 default report path",
          (work / "fixture.report.md").is_file()
          and (work / "fixture.report.json").is_file() and rc == 0)
    rc2 = dlc.main([str(FIX), "--out", str(tmp / "o.md"),
                    "--json", str(tmp / "o.json"), "--quiet"])
    check("14 explicit paths", rc2 == 0 and (tmp / "o.md").is_file()
          and (tmp / "o.json").is_file())
    rc3 = dlc.main([str(FIX), "--out", str(tmp / "s.report.md"), "--quiet"])
    check("14 default sidecar json", (tmp / "s.report.json").is_file()
          and rc3 == 0)
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        dlc.main([str(FIX), "--out", str(tmp / "v.md"),
                  "--json", str(tmp / "v.json")])
    check("14 stdout verdict", "PASS" in buf.getvalue()
          and "dup_pair_rate=0.200" in buf.getvalue())


def test_15_single_record(tmp: Path):
    f = write_jsonl(tmp, "one.jsonl", ['{"id": "solo", "prompt": "x y z"}'])
    env, md = env_of(tmp, f)
    p = env["pooled"]
    check("15 n_pairs zero", env["n_pairs"] == 0 and p["dup_pair_rate"] == 0.0)
    check("15 nulls", p["max_sim"] is None and p["mean_edge_sim"] is None
          and p["n_clusters"] == 0 and p["worst_cluster_size"] == 0)
    check("15 isolated", env["isolated"] == ["solo"])
    check("15 md none rows", "| _none_ | | | | |" in md
          and "| _none_ | | |" in md)


def test_16_sort_tie_laws(tmp: Path):
    f = write_jsonl(tmp, "s.jsonl", [
        '{"id": "z-1", "prompt": "same text here"}',
        '{"id": "p-10", "prompt": "same text here"}',
        '{"id": "p-2", "prompt": "same text here"}',
    ])
    env, _ = env_of(tmp, f, min_j=1.0)
    check("16 string sort law", sorted(env["clusters"][0]["members"])
          == ["p-10", "p-2", "z-1"])
    check("16 edge ids sorted pairs",
          [(e["id_a"], e["id_b"]) for e in env["edges"]]
          == [("p-10", "p-2"), ("p-10", "z-1"), ("p-2", "z-1")])
    check("16 cluster named by first", env["clusters"][0]["cluster"]
          == "cluster-1")


def test_17_runner_child(tmp: Path):
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "dataset_leakage_clusterer.py"), str(FIX),
         "--out", str(tmp / "run.report.md"),
         "--json", str(tmp / "run.report.json")],
        cwd="/", capture_output=True, text=True, timeout=60)
    check("17 runner rc0", proc.returncode == 0, proc.stderr[-200:])
    check("17 runner stdout", "PASS" in proc.stdout
          and "dup_pair_rate=0.200" in proc.stdout)
    check("17 runner files", (tmp / "run.report.md").is_file()
          and (tmp / "run.report.json").is_file())


TESTS = [test_01_envelope_schema, test_02_edge_laws, test_03_cluster_laws,
         test_04_pooled_laws, test_05_md_structure, test_06_determinism,
         test_07_tokenization, test_08_bad_jsonl, test_09_field_laws,
         test_10_container_codes, test_11_threshold_boundary,
         test_12_gate_inclusive, test_13_rc_law, test_14_cli_flags,
         test_15_single_record, test_16_sort_tie_laws, test_17_runner_child]


def main() -> int:
    import tempfile
    for fn in TESTS:
        with tempfile.TemporaryDirectory() as td:
            fn(Path(td))
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())