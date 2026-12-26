"""W342 pins for tools/check_benchmark_seed_fields.py.

Five tests: complete manifest clean; the three presence errors; malformed
values vs policy-disclosed null seed (severity split, --strict flip);
E0 unparseable + non-manifest skip + A2 list shape; CLI exit codes and the
--write-json boundary + banned-root refusal.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "tools" / "check_benchmark_seed_fields.py"


def run(root: Path, *flags: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json", *flags],
        capture_output=True, text=True, timeout=60,
    )


def write(root: Path, name: str, doc) -> None:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc) if not isinstance(doc, str) else doc, encoding="utf-8")


def test_complete_manifest_is_clean(tmp_path: Path) -> None:
    write(tmp_path, "good/results.json", {
        "study": "demo", "score": 0.5, "seed": 42,
        "model_under_test": "qwen3-vl-7b", "n_samples": 8,
    })
    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stdout
    rep = json.loads(proc.stdout)
    assert rep["manifests"] == 1 and rep["findings"] == []


def test_presence_errors_named_per_field(tmp_path: Path) -> None:
    write(tmp_path, "a/results.json", {"benchmark": "a", "headline": {}})          # all three absent
    write(tmp_path, "b/results.json", {"study": "b", "score": 1, "seed": 7, "n_samples": 3})  # model absent
    proc = run(tmp_path)
    assert proc.returncode == 1
    byfile: dict[str, list[str]] = {}
    for f in json.loads(proc.stdout)["findings"]:
        byfile.setdefault(f["file"], []).append(f["code"])
    assert sorted(byfile["a/results.json"]) == ["E1", "E2", "E3"]
    assert byfile["b/results.json"] == ["E2"]


def test_malformed_values_are_errors_not_null_seed_with_policy(tmp_path: Path) -> None:
    write(tmp_path, "m/results.json", {
        "study": "m", "score": 1, "seed": 4.5, "model": "", "sample_n": 0,
    })
    write(tmp_path, "p/results.json", {
        "study": "p", "score": 1, "seed": None, "seed_policy": "deterministic replay, no RNG",
        "model": ["judge-a"], "n_samples": 12,
    })
    proc = run(tmp_path)
    rep = json.loads(proc.stdout)
    m = [f for f in rep["findings"] if f["file"] == "m/results.json"]
    p = [f for f in rep["findings"] if f["file"] == "p/results.json"]
    assert {f["code"] for f in m} == {"E4"} and len(m) == 3          # float seed, empty model, zero n
    assert {f["code"] for f in p} == {"A1"}                           # disclosed null seed = advisory only
    assert proc.returncode == 1                                       # m's E4 drives the fail
    # the strict flip itself: a p-only tree is clean by default, fails under --strict
    assert run(tmp_path / "p").returncode == 0
    assert run(tmp_path / "p", "--strict").returncode == 1


def test_unparseable_json_is_finding_and_non_manifests_are_skipped(tmp_path: Path) -> None:
    write(tmp_path, "bad/results.json", "<!doctype html><title>500</title>")
    write(tmp_path, "cfg/settings.json", {"theme": "dark", "retries": 3})          # no markers
    write(tmp_path, "lst/results.json", [{"seed": 1, "model": "m", "sample_n": 4}])  # A2 list
    proc = run(tmp_path)
    rep = json.loads(proc.stdout)
    assert rep["unparseable"] == 1 and rep["manifests"] == 1  # E0 file never classified
    byfile = {f["file"]: f["code"] for f in rep["findings"]}
    assert byfile.get("bad/results.json") == "E0"
    assert not any(f.startswith("cfg/") for f in byfile)
    assert byfile.get("lst/results.json") == "A2"
    assert proc.returncode == 1


def test_cli_exit_codes_and_write_boundary(tmp_path: Path) -> None:
    missing = run(tmp_path / "nope")
    assert missing.returncode == 2 and "not a directory" in missing.stderr
    banned = run(Path("/home/jonathon/ZWork"))
    assert banned.returncode == 3 and "banned" in banned.stderr
    write(tmp_path, "g/results.json", {"study": "g", "score": 0, "seed": 1, "model": "m", "n_samples": 2})
    out = tmp_path.parent / "report.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path), "--write-json", str(out)],
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/benchmark-seed-fields/v1"
    inside = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path), "--write-json", str(tmp_path / "in.json")],
        capture_output=True, text=True, timeout=60,
    )
    assert inside.returncode == 2 and "outside the scan root" in inside.stderr
