#!/usr/bin/env python3
"""test_selector_stability_decay.py -- 17 standalone pins for the ssd CLI.

Run: python3 tools/test_selector_stability_decay.py   (or pytest).
Fixture GT (5 locators x 4 revisions, shuffled CSV, balanced panel):
  css-1  alive x4 (stable)          css-2  A B B B (first_break 1)
  aria-1 alive x4 (stable)          aria-2 A B B B (first_break 1)
  role-1 B B A A (first_break 0)
  cells 20; alive 12; survival_rate 12/20 = 0.60 == default floor
  -> EXACT gate-boundary PASS.
  per_kind: aria {2 locators, 5 alive, 8 cells, 0.625}, css same,
            role {1, 2, 4, 0.500}.
  census: rev0 {4 alive, 1 broken, 0.8}; rev1 {2, 3, 0.4}; rev2/3 {3, 2, 0.6}.
  mean_first_break = (1+1+0)/3 = 2/3 ~ 0.667; n_stable 2; n_broken 3.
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
FIX = TOOLS / "selector_stability_decay_example.csv"

_spec = importlib.util.spec_from_file_location(
    "ssd", TOOLS / "selector_stability_decay.py")
ssd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ssd)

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


def env_of(tmp: Path, csv: Path = FIX, floor: float = 0.60):
    rows = ssd.load_rows(csv)
    env, md = ssd.build_report(rows, floor)
    return env, md


def write_csv(tmp: Path, name: str, lines: list[str]) -> Path:
    f = tmp / name
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f


HDR = "locator_id,kind,revision,status"


def run_main(tmp: Path, *argv) -> int:
    return ssd.main([str(a) for a in argv])


def test_01_envelope_schema(tmp: Path):
    env, md = env_of(tmp)
    check("01 schema", env["schema"] == "l3-portfolio/selector-stability-decay/v1")
    check("01 tool", env["tool"] == "selector_stability_decay")
    check("01 counts", env["n_locators"] == 5 and env["n_revisions"] == 4
          and env["n_cells"] == 20)
    check("01 revisions", env["revisions"] == [0, 1, 2, 3])
    check("01 verdict", env["verdict"] == "PASS"
          and env["gate"]["passed"] is True)
    check("01 sha", env["md_sha256"]
          == hashlib.sha256(md.encode("utf-8")).hexdigest())


def test_02_per_kind_laws(tmp: Path):
    env, _ = env_of(tmp)
    kinds = {k["kind"]: k for k in env["per_kind"]}
    check("02 kinds sorted", [k["kind"] for k in env["per_kind"]]
          == ["aria", "css", "role"])
    check("02 aria", kinds["aria"] == {"kind": "aria", "n_locators": 2,
                                       "alive": 5, "cells": 8,
                                       "survival_rate": 0.625})
    check("02 css", kinds["css"] == {"kind": "css", "n_locators": 2,
                                     "alive": 5, "cells": 8,
                                     "survival_rate": 0.625})
    check("02 role", kinds["role"] == {"kind": "role", "n_locators": 1,
                                       "alive": 2, "cells": 4,
                                       "survival_rate": 0.5})


def test_03_census_laws(tmp: Path):
    env, _ = env_of(tmp)
    cen = {c["revision"]: c for c in env["per_revision"]}
    check("03 rev0", cen[0] == {"revision": 0, "alive": 4, "broken": 1,
                                "survival_rate": 0.8})
    check("03 rev1", cen[1] == {"revision": 1, "alive": 2, "broken": 3,
                                "survival_rate": 0.4})
    check("03 rev2-3", all(cen[r] == {"revision": r, "alive": 3,
                                      "broken": 2, "survival_rate": 0.6}
                           for r in (2, 3)))


def test_04_locator_laws(tmp: Path):
    env, _ = env_of(tmp)
    locs = {loc["locator_id"]: loc for loc in env["locators"]}
    check("04 sorted ids", [loc["locator_id"] for loc in env["locators"]]
          == ["aria-1", "aria-2", "css-1", "css-2", "role-1"])
    check("04 first_breaks", locs["css-1"]["first_break"] is None
          and locs["css-2"]["first_break"] == 1
          and locs["aria-1"]["first_break"] is None
          and locs["aria-2"]["first_break"] == 1
          and locs["role-1"]["first_break"] == 0)
    check("04 survived flags", locs["css-1"]["survived"] is True
          and locs["aria-1"]["survived"] is True
          and locs["css-2"]["survived"] is False
          and locs["aria-2"]["survived"] is False
          and locs["role-1"]["survived"] is False)
    check("04 kinds", locs["role-1"]["kind"] == "role"
          and locs["css-2"]["kind"] == "css")


def test_05_pooled_laws(tmp: Path):
    env, _ = env_of(tmp)
    p = env["pooled"]
    check("05 survival", p["survival_rate"] == 0.6)
    check("05 mean break", abs(p["mean_first_break"] - 2 / 3) < 1e-12)
    check("05 census", p["n_stable"] == 2 and p["n_broken"] == 3)


def test_06_md_structure(tmp: Path):
    _, md = env_of(tmp)
    check("06 title", md.startswith("# Selector stability decay across DOM revisions"))
    check("06 banner", "- **verdict: PASS** -- survival_rate 0.600 >= "
          "floor 0.600 (2 stable, 3 broken; mean first break 0.667)" in md)
    check("06 kind rows", "| aria | 2 | 5 | 8 | 0.625 |" in md
          and "| role | 1 | 2 | 4 | 0.500 |" in md)
    check("06 census rows", "| 0 | 4 | 1 | 0.800 |" in md
          and "| 1 | 2 | 3 | 0.400 |" in md)
    check("06 detail rows", "| role-1 | role | 0 | no |" in md
          and "| css-1 | css | null | yes |" in md)
    check("06 no timestamps", "2026" not in md)


def test_07_determinism(tmp: Path):
    env1, md1 = env_of(tmp)
    env2, md2 = env_of(tmp)
    check("07 md identical", md1 == md2)
    check("07 envelope identical", env1 == env2)
    rows = ssd.load_rows(FIX)
    env3, md3 = ssd.build_report(list(reversed(rows)), 0.60)
    check("07 record-order invariant", env3 == env1 and md3 == md1)


def test_08_header_row_laws(tmp: Path):
    def code_of(lines: list[str]) -> str:
        f = write_csv(tmp, "h.csv", lines)
        try:
            ssd.load_rows(f)
            return "none"
        except ssd.ToolError as exc:
            return exc.code
    check("08 short header", code_of(["locator_id,kind,revision"]) == "bad_header")
    check("08 wrong header", code_of(["id,kind,revision,status"]) == "bad_header")
    check("08 swapped header", code_of(["kind,locator_id,revision,status"])
          == "bad_header")
    ok = 'css-1,css,0,alive'
    check("08 three fields", code_of([HDR, "css-1,css,0"]) == "bad_row")
    check("08 five fields", code_of([HDR, "css-1,css,0,alive,x"]) == "bad_row")
    check("08 blank lines skipped",
          code_of([HDR, "", ok, "  ", "css-1,css,1,alive"]) == "none")
    check("08 stripped fields",
          code_of([HDR, " css-1 , css , 0 , alive "]) == "none")


def test_09_field_laws(tmp: Path):
    def code_of(line: str) -> str:
        f = write_csv(tmp, "f.csv", [HDR, line])
        try:
            ssd.load_rows(f)
            return "none"
        except ssd.ToolError as exc:
            return exc.code
    check("09 empty id", code_of(",css,0,alive") == "bad_locator_id")
    check("09 bad kind", code_of("a-1,xpath,0,alive") == "bad_kind")
    check("09 kind case", code_of("a-1,CSS,0,alive") == "bad_kind")
    check("09 negative revision", code_of("a-1,css,-1,alive") == "bad_revision")
    check("09 float revision", code_of("a-1,css,1.5,alive") == "bad_revision")
    check("09 alpha revision", code_of("a-1,css,x,alive") == "bad_revision")
    check("09 status case", code_of("a-1,css,0,Alive") == "bad_status")
    check("09 status upper", code_of("a-1,css,0,BROKEN") == "bad_status")
    check("09 status other", code_of("a-1,css,0,ok") == "bad_status")
    check("09 valid zero rev", code_of("a-1,css,0,alive") == "none")


def test_10_container_codes(tmp: Path):
    dup = write_csv(tmp, "dup.csv", [HDR, "a-1,css,0,alive", "a-1,css,0,broken"])
    try:
        ssd.load_rows(dup)
        code = "none"
    except ssd.ToolError as exc:
        code = exc.code
    check("10 bad_duplicate", code == "bad_duplicate", code)
    empty = write_csv(tmp, "empty.csv", [HDR])
    try:
        ssd.load_rows(empty)
        code2 = "none"
    except ssd.ToolError as exc:
        code2 = exc.code
    check("10 bad_rows", code2 == "bad_rows", code2)
    try:
        ssd.load_rows(tmp / "missing.csv")
        code3 = "none"
    except ssd.ToolError as exc:
        code3 = exc.code
    check("10 bad_name missing", code3 == "bad_name", code3)
    try:
        ssd.load_rows(tmp)
        code4 = "none"
    except ssd.ToolError as exc:
        code4 = exc.code
    check("10 bad_name dir", code4 == "bad_name", code4)
    rows = ssd.load_rows(FIX)
    for bad in (float("nan"), float("inf")):
        try:
            ssd.build_report(rows, bad)
            code5 = "none"
        except ssd.ToolError as exc:
            code5 = exc.code
        check(f"10 bad_min_survival {bad}", code5 == "bad_min_survival", code5)


def test_11_balanced_panel(tmp: Path):
    missing = write_csv(tmp, "m.csv", [
        HDR, "a-1,css,0,alive", "a-1,css,1,alive", "b-1,css,0,alive",
    ])
    try:
        ssd.load_rows(missing)
        code = "none"
    except ssd.ToolError as exc:
        code = exc.code
    check("11 missing revision", code == "bad_revisions", code)
    extra = write_csv(tmp, "e.csv", [
        HDR, "a-1,css,0,alive", "a-1,css,1,alive", "b-1,css,0,alive",
        "b-1,css,1,alive", "b-1,css,2,alive",
    ])
    try:
        ssd.load_rows(extra)
        code2 = "none"
    except ssd.ToolError as exc:
        code2 = exc.code
    check("11 extra revision", code2 == "bad_revisions", code2)


def test_12_gate_inclusive(tmp: Path):
    out = tmp / "g.report.md"
    js = tmp / "g.report.json"
    rc = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet")
    check("12 default boundary PASS", rc == 0)
    rc2 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--min-survival", "0.5999")
    check("12 floor under PASS", rc2 == 0)
    rc3 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--min-survival", "0.6001")
    check("12 floor just-over FAIL rc3", rc3 == 3)
    rc4 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--min-survival", "0.65")
    check("12 high floor FAIL", rc4 == 3)


def test_13_rc_law(tmp: Path):
    out = tmp / "r.report.md"
    js = tmp / "r.report.json"
    check("13 rc0", run_main(tmp, FIX, "--out", out, "--json", js,
                             "--quiet") == 0)
    check("13 rc3", run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                             "--min-survival", "0.65") == 3)
    check("13 rc4", run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                             "--fail-on-verdict", "--min-survival",
                             "0.65") == 4)
    check("13 rc4 on PASS stays 0",
          run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--fail-on-verdict") == 0)
    check("13 rc2 missing", run_main(tmp, tmp / "nope.csv", "--out", out,
                                     "--json", js, "--quiet") == 2)


def test_14_cli_flags(tmp: Path):
    import shutil
    work = tmp / "d"
    work.mkdir()
    shutil.copy(FIX, work / "fixture.csv")
    rc = ssd.main([str(work / "fixture.csv"), "--quiet"])
    check("14 default report path",
          (work / "fixture.report.md").is_file()
          and (work / "fixture.report.json").is_file() and rc == 0)
    rc2 = ssd.main([str(FIX), "--out", str(tmp / "o.md"),
                    "--json", str(tmp / "o.json"), "--quiet"])
    check("14 explicit paths", rc2 == 0 and (tmp / "o.md").is_file()
          and (tmp / "o.json").is_file())
    rc3 = ssd.main([str(FIX), "--out", str(tmp / "s.report.md"), "--quiet"])
    check("14 default sidecar json", (tmp / "s.report.json").is_file()
          and rc3 == 0)
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ssd.main([str(FIX), "--out", str(tmp / "v.md"),
                  "--json", str(tmp / "v.json")])
    check("14 stdout verdict", "PASS" in buf.getvalue()
          and "survival_rate=0.600" in buf.getvalue())


def test_15_single_revision_all_alive(tmp: Path):
    f = write_csv(tmp, "one.csv", [
        HDR, "a-1,css,0,alive", "b-1,role,0,alive",
    ])
    env, md = env_of(tmp, f)
    p = env["pooled"]
    check("15 single rev census", len(env["per_revision"]) == 1
          and env["per_revision"][0] == {"revision": 0, "alive": 2,
                                         "broken": 0, "survival_rate": 1.0})
    check("15 null mean break", p["mean_first_break"] is None
          and p["n_stable"] == 2 and p["n_broken"] == 0)
    check("15 md null cell", "| a-1 | css | null | yes |" in md)
    allb = write_csv(tmp, "allb.csv", [
        HDR, "a-1,css,0,broken", "b-1,role,0,broken",
    ])
    env2, md2 = env_of(tmp, allb)
    check("15 all broken", env2["pooled"]["survival_rate"] == 0.0
          and env2["pooled"]["mean_first_break"] == 0.0
          and env2["verdict"] == "FAIL")
    check("15 md none-free", "| a-1 | css | 0 | no |" in md2)


def test_16_sort_tie_laws(tmp: Path):
    f = write_csv(tmp, "s.csv", [
        HDR, "z-1,css,0,alive", "z-1,css,1,alive",
        "a-1,css,0,alive", "a-1,css,1,alive",
        "p-10,css,0,alive", "p-10,css,1,alive",
    ])
    env, md = env_of(tmp, f)
    check("16 string sort law",
          [loc["locator_id"] for loc in env["locators"]]
          == ["a-1", "p-10", "z-1"])
    check("16 detail order in md",
          md.index("| a-1 |") < md.index("| p-10 |") < md.index("| z-1 |"))
    check("16 all stable pass", env["verdict"] == "PASS"
          and env["pooled"]["survival_rate"] == 1.0)


def test_17_runner_child(tmp: Path):
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "selector_stability_decay.py"), str(FIX),
         "--out", str(tmp / "run.report.md"),
         "--json", str(tmp / "run.report.json")],
        cwd="/", capture_output=True, text=True, timeout=60)
    check("17 runner rc0", proc.returncode == 0, proc.stderr[-200:])
    check("17 runner stdout", "PASS" in proc.stdout
          and "survival_rate=0.600" in proc.stdout)
    check("17 runner files", (tmp / "run.report.md").is_file()
          and (tmp / "run.report.json").is_file())


TESTS = [test_01_envelope_schema, test_02_per_kind_laws, test_03_census_laws,
         test_04_locator_laws, test_05_pooled_laws, test_06_md_structure,
         test_07_determinism, test_08_header_row_laws, test_09_field_laws,
         test_10_container_codes, test_11_balanced_panel,
         test_12_gate_inclusive, test_13_rc_law, test_14_cli_flags,
         test_15_single_revision_all_alive, test_16_sort_tie_laws,
         test_17_runner_child]


def main() -> int:
    import tempfile
    for fn in TESTS:
        with tempfile.TemporaryDirectory() as td:
            fn(Path(td))
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())