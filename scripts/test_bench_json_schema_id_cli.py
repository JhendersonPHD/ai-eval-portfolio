#!/usr/bin/env python3
"""Offline tests for scripts/bench_json_schema_id_cli.py (Wave 493).

Every fixture is written to ``tmp_path``; nothing in the repo is read or
written. Five tests, one per behaviour a consumer can observe:

1. every ERROR law fires exactly once per planted defect, and clean markup is
   silent;
2. the two documented false-positive classes (a doubled backslash before
   ``ud83e`` text, a correctly paired surrogate escape) stay silent while the
   real defects next to them fire;
3. advisory rc matrix: A1/A2 alone is rc 0, and ``--strict-advisories``
   promotes it to rc 1;
4. determinism: two consecutive runs over the same corpus write byte-identical
   json and markdown, and an output path inside a scanned root is rc 2;
5. subprocess rc matrix: 0 clean, 1 errors, 2 on every InputLaw.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parent / "bench_json_schema_id_cli.py"
_spec = importlib.util.spec_from_file_location("bench_json_schema_id_cli", CLI)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def laws(payload, bucket="errors"):
    return sorted(f["law"] for f in payload[bucket])


def write_run(root: Path, name: str, text: str, fname: str = "results.json") -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    p = d / fname
    p.write_text(text, encoding="utf-8")
    return p


def test_every_error_law_fires_once(tmp_path):
    runs = tmp_path / "runs"
    write_run(runs, "alpha", '{"schema": "l3-portfolio/alpha/v1", '
                           '"headline": {"accuracy": 0.91, "accuracy": 0.12}}')
    write_run(runs, "beta", '{"schema": "l3-portfolio/beta/v1", "f1": NaN}')
    write_run(runs, "gamma", '{"schema": "l3-portfolio/gamma/v1", '
                            '"note": "bad \\ud83e tail"}')
    write_run(runs, "delta", "wrote runs/delta/page.html (1234 bytes)\n")
    write_run(runs, "eps", '{"schema": "mm2.eps/1", "schema_version": 1}')
    write_run(runs, "zeta", '{"schema": "l3-portfolio/zeta/v1"}')
    write_run(runs, "eta", '{"schema": "l3-portfolio/zeta/v1"}')
    write_run(runs, "theta", '{"study": "theta", "seed": 3}')

    payload = mod.scan([], [str(runs)])
    got = laws(payload)
    by_file = {}
    for f in payload["errors"]:
        by_file.setdefault(f["file"], []).append(f["law"])
    # D1 is deliberately planted twice (beta NaN token, delta prose)
    for law in ("S1", "S2", "S4", "D2", "D3"):
        assert got.count(law) == 1, (law, got)
    assert "S3" in got, got  # zeta + eta claim one marker
    assert got.count("D1") == 2, got  # beta (NaN token) and delta (prose)
    assert laws(payload, "advisories") == ["A1"]  # only theta lacks a marker

    assert by_file["alpha/results.json"] == ["D2"]
    assert by_file["gamma/results.json"] == ["D3"]
    # eps trips S1 (schema has no v segment), S2 (both keys) and S4 (int value)
    assert by_file["eps/results.json"] == ["S1", "S2", "S4"], by_file
    assert payload["census"]["files"] == 8
    assert payload["census"]["collisions"] == 1

    # S5: a run directory holding BOTH result names is its own ambiguity
    both = tmp_path / "both"
    write_run(both, "twin", '{"schema": "l3-portfolio/twin/v1"}')
    write_run(both, "twin", '{"schema": "l3-portfolio/twin/v1"}',
              fname="result.json")
    payload = mod.scan([], [str(both)])
    assert laws(payload) == ["S5"], payload["errors"]
    assert payload["census"]["files"] == 2


def test_false_positive_classes_stay_silent(tmp_path):
    runs = tmp_path / "runs"
    # a doubled backslash followed by literal "ud83e" is NOT a surrogate escape
    write_run(runs, "escaped", '{"schema": "l3-portfolio/e/v1", '
                              '"s": "literal \\\\ud83e text"}')
    # a correctly paired escape is a valid astral character
    write_run(runs, "paired", '{"schema": "l3-portfolio/p/v1", '
                             '"s": "\\ud83d\\udcca"}')
    # a raw astral character needs no escape at all
    write_run(runs, "raw", '{"schema": "l3-portfolio/r/v1", '
                          '"s": "\U0001F4CA"}')
    # the same member name in two DIFFERENT objects is not a duplicate
    write_run(runs, "twins", '{"schema": "l3-portfolio/t/v1", '
                            '"x": {"k": 1}, "y": {"k": 1}}')

    payload = mod.scan([], [str(runs)])
    assert payload["errors"] == [], payload["errors"]
    assert payload["advisories"] == []

    # and the real defects beside them still fire
    for bad in ('{"schema": "l3-portfolio/b/v1", "n": "x \\ud83e y"}',
                '{"schema": "l3-portfolio/b/v1", "n": "x \\udcca y"}',
                '{"schema": "l3-portfolio/b/v1", "d": 1, "d": 2}',
                '{"schema": "l3-portfolio/b/v1", "d": 1, "d": 2, "d": 3}'):
        res = mod.scan_text(bad, "b")
        assert res["errors"], bad
        assert len(res["errors"]) == 1, (bad, res["errors"])


def test_advisory_rc_matrix(tmp_path):
    runs = tmp_path / "runs"
    write_run(runs, "nomarker", '{"study": "nomarker", "seed": 1}')
    src = tmp_path / "src"
    src.mkdir()
    (src / "tool.py").write_text('SCHEMA = "l3-portfolio/real/v1"\n')

    payload = mod.scan([], [str(runs)])
    assert payload["errors"] == []
    assert laws(payload, "advisories") == ["A1"]

    assert mod.main(["--runs-dir", str(runs), "--quiet"]) == 0
    assert mod.main(["--runs-dir", str(runs), "--quiet",
                     "--strict-advisories"]) == 1

    # A2: a marker no .py file under the source root backs
    write_run(runs, "ghost", '{"schema": "l3-portfolio/ghost/v1"}')
    write_run(runs, "real", '{"schema": "l3-portfolio/real/v1"}')
    payload = mod.scan([], [str(runs)], source_root=str(src))
    assert laws(payload, "advisories") == ["A1", "A2"]
    a2 = [f for f in payload["advisories"] if f["law"] == "A2"]
    assert [f["file"] for f in a2] == ["ghost/results.json"]


def test_determinism_and_output_guard(tmp_path):
    runs = tmp_path / "runs"
    write_run(runs, "alpha", '{"schema": "l3-portfolio/alpha/v1", "d": 1, "d": 2}')
    write_run(runs, "beta", '{"schema": "mm2.beta/1"}')
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    am, bm = tmp_path / "a.md", tmp_path / "b.md"
    for j, m in ((a, am), (b, bm)):
        assert mod.main(["--runs-dir", str(runs), "--quiet",
                         "--json-out", str(j), "--md-out", str(m)]) == 1
    assert a.read_bytes() == b.read_bytes()
    assert am.read_bytes() == bm.read_bytes()
    assert json.loads(a.read_text())["schema"] == mod.SCHEMA_ID

    # an output path inside a scanned root would make the next run read its own
    # previous output
    inside = runs / "alpha" / "out.json"
    r = subprocess.run([sys.executable, str(CLI), "--runs-dir", str(runs),
                        "--json-out", str(inside)],
                       capture_output=True, text=True)
    assert r.returncode == 2, r
    assert "inside scanned root" in r.stderr
    assert not inside.exists()


def test_subprocess_rc_matrix(tmp_path):
    runs = tmp_path / "runs"
    write_run(runs, "clean", '{"schema": "l3-portfolio/clean/v1", "seed": 1}')
    r = subprocess.run([sys.executable, str(CLI), "--runs-dir", str(runs)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "ERROR (0)" in r.stdout

    write_run(runs, "bad", '{"schema": "mm2.bad/1"}')
    r = subprocess.run([sys.executable, str(CLI), "--runs-dir", str(runs)],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stderr

    # InputLaw cases
    assert subprocess.run([sys.executable, str(CLI)], capture_output=True).returncode == 2
    assert subprocess.run([sys.executable, str(CLI), "--runs-dir",
                           str(tmp_path / "nope")], capture_output=True).returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert subprocess.run([sys.executable, str(CLI), "--runs-dir", str(empty)],
                          capture_output=True).returncode == 2
    assert subprocess.run([sys.executable, str(CLI), "--runs-dir", str(runs),
                           "--max-examples", "0"], capture_output=True).returncode == 2
    assert subprocess.run([sys.executable, str(CLI), "--file",
                           str(tmp_path / "absent.json")],
                          capture_output=True).returncode == 2
