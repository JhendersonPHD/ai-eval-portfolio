"""Wave 436: Fisher exact gate — synthetic fixtures, LICENSE, zero-leak."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fisher_exact_gate as f  # noqa: E402


def _write(tmp_path, data):
    p = tmp_path / "table.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_demo_significant_and_deterministic():
    assert f.score_fisher(f.demo_data()) == f.score_fisher(f.demo_data())
    r = f.score_fisher(f.demo_data())
    assert r["p"] == 0.0011 and r["significant"] is True
    assert r["odds_ratio"] == 81.0


def test_known_table_3_1_1_3():
    odds, p = f.compute_fisher(3, 1, 1, 3)
    assert odds == 9.0
    assert p == pytest.approx(0.4857142857142857, abs=1e-12)


def test_null_table_not_significant():
    r = f.score_fisher({"a": 5, "b": 5, "c": 5, "d": 5})
    assert r["p"] == 1.0 and r["significant"] is False


def test_empty_table():
    assert f.compute_fisher(0, 0, 0, 0) == (1.0, 1.0)


def test_list_form_and_alpha():
    assert f.score_fisher([9, 1, 1, 9], alpha=0.001)["significant"] is False
    assert f.score_fisher([9, 1, 1, 9], alpha=0.01)["significant"] is True


def test_rejects_bad_input():
    for bad in ({"a": -1, "b": 1, "c": 1, "d": 1}, {"a": 1.5, "b": 1, "c": 1, "d": 1},
                {"a": True, "b": 1, "c": 1, "d": 1}, {"a": 1, "b": 1, "c": 1},
                [1, 2, 3], "nope", {"a": 2 ** 54, "b": 1, "c": 1, "d": 1}):
        with pytest.raises(ValueError):
            f.score_fisher(bad)
    for alpha in (0.0, 1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            f.score_fisher({"a": 1, "b": 1, "c": 1, "d": 1}, alpha=alpha)


def test_zero_leak_output_keys_and_errors(tmp_path):
    r = f.score_fisher({"a": 9, "b": 1, "c": 1, "d": 9, "secret_label": "LEAKME"})
    assert set(r) == {"a", "b", "c", "d", "odds_ratio", "p", "alpha", "significant"}
    assert "LEAKME" not in json.dumps(r)
    with pytest.raises(ValueError) as exc:
        f.score_fisher({"a": "LEAKME", "b": 1, "c": 1, "d": 1})
    assert "LEAKME" not in str(exc.value) and "str" in str(exc.value)


def test_cli_input_and_exit_codes(tmp_path):
    p = _write(tmp_path, {"a": 9, "b": 1, "c": 1, "d": 9})
    out = subprocess.run([sys.executable, str(HERE / "fisher_exact_gate.py"),
                          "--input", str(p), "--json"],
                         capture_output=True, text=True)
    assert out.returncode == 0
    assert json.loads(out.stdout)["p"] == 0.0011
    p2 = _write(tmp_path, {"a": 5, "b": 5, "c": 5, "d": 5})
    out2 = subprocess.run([sys.executable, str(HERE / "fisher_exact_gate.py"),
                           "--input", str(p2)],
                          capture_output=True, text=True)
    assert out2.returncode == 1 and "NOT SIGNIFICANT" in out2.stdout
    out3 = subprocess.run([sys.executable, str(HERE / "fisher_exact_gate.py"),
                           "--input", str(p), "--alpha", "2"],
                          capture_output=True, text=True)
    assert out3.returncode == 2


def test_license_and_header_mit():
    lic = (HERE / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lic and "Jonathon Henderson" in lic
    head = (HERE / "fisher_exact_gate.py").read_text(encoding="utf-8")[:400]
    assert "MIT-licensed" in head and "stdlib-only" in head
    assert "import numpy" not in head and "import scipy" not in head


def test_stdlib_only_imports():
    src = (HERE / "fisher_exact_gate.py").read_text(encoding="utf-8")
    imports = {ln.split()[1].split(".")[0] for ln in src.splitlines()
               if ln.startswith(("import ", "from "))}
    assert imports <= {"argparse", "json", "math", "sys", "pathlib", "__future__"}
