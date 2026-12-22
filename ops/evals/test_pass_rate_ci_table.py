"""Targeted unit tests for pass_rate_ci_table.py (wave 221).

Laws pinned: WILSON (independent re-derivation), ZERO-N (n/a guard), POOLED
(sum-counts never mean-of-rates), BOUNDARY (p=0 -> lo 0.0, p=1 -> hi 100.0),
WIDTH monotonicity, ORDER, ROUNDING (1 dp), MD structure, CSV error codes,
DETERMINISM (subprocess byte-compare), CLI rc. Determinism is LIVE-proven
via two subprocess runs compared byte-for-byte.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pass_rate_ci_table as pci  # noqa: E402

CLI = HERE / "pass_rate_ci_table.py"
EXAMPLE = HERE / "pass_rate_ci_example.csv"
HEADER = "suite,passes,trials"
Z = 1.96


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _wilson_ref(passes, trials):
    """Independent Wilson 95% re-derivation (z = 1.96)."""
    if trials == 0:
        return None
    n = float(trials)
    p = passes / n
    denom = 1.0 + Z * Z / n
    center = (p + Z * Z / (2.0 * n)) / denom
    half = Z / denom * math.sqrt(p * (1.0 - p) / n + Z * Z / (4.0 * n * n))
    return center - half, center + half


def _code(text):
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            pci.parse(text)
        return None
    except SystemExit as exc:
        assert exc.code == 3
        return err.getvalue().strip().removeprefix("pci: ")


# ------------------------------------------------------------ wilson laws


def test_example_rows_rederived():
    env, _ = pci.run(load_example())
    expected = {
        "checkout_agent": (72, 100),
        "search_agent": (45, 50),
        "form_fill": (18, 40),
        "zero_shot_nav": (0, 25),
        "multilingual": (95, 96),
    }
    by_suite = {r["suite"]: r for r in env["rows"]}
    for suite, (p, n) in expected.items():
        lo, hi = _wilson_ref(p, n)
        r = by_suite[suite]
        assert r["pass_rate_pct"] == round(p / n * 100, 1)
        assert r["ci_low_pct"] == round(lo * 100, 1)
        assert r["ci_high_pct"] == round(hi * 100, 1)
        assert r["width_pp"] == round((hi - lo) * 100, 1)
    assert env["census"] == {"suites": 6, "zero_trials": 1}


def test_boundary_law():
    # p = 0 -> lo == 0.0 exactly; p = 1 -> hi == 100.0 exactly.
    env, _ = pci.run(_csv("allfail,0,25", "allpass,25,25"))
    lo_row = env["rows"][0]
    hi_row = env["rows"][1]
    assert lo_row["ci_low_pct"] == 0.0
    assert hi_row["ci_high_pct"] == 100.0
    assert lo_row["pass_rate_pct"] == 0.0
    assert hi_row["pass_rate_pct"] == 100.0


def test_width_monotone_law():
    # equal p-hat (0.1), larger n -> strictly narrower interval
    env, _ = pci.run(_csv("small,10,100", "big,100,1000"))
    w_small = env["rows"][0]["width_pp"]
    w_big = env["rows"][1]["width_pp"]
    assert w_small > w_big
    assert w_big < 10.0


# ------------------------------------------------------------ pooled laws


def test_pooled_law():
    env, _ = pci.run(load_example())
    pl = env["pooled"]
    assert (pl["passes"], pl["trials"]) == (230, 311)
    assert pl["pass_rate_pct"] == round(230 / 311 * 100, 1)
    lo, hi = _wilson_ref(230, 311)
    assert pl["ci_low_pct"] == round(lo * 100, 1)
    assert pl["ci_high_pct"] == round(hi * 100, 1)
    # counterexample: pooled != mean of per-suite rates
    rates = [r["pass_rate_pct"] for r in env["rows"]
             if r["pass_rate_pct"] is not None]
    mean_rate = round(sum(rates) / len(rates), 1)
    assert pl["pass_rate_pct"] != mean_rate
    # MD: bold pooled row is LAST
    _, md = pci.run(load_example())
    data_rows = [ln for ln in md.splitlines() if ln.startswith("| ")][1:]
    assert data_rows[-1].startswith("| **pooled** | 230/311 |")


def test_zero_trials_law():
    env, md = pci.run(load_example())
    row = next(r for r in env["rows"] if r["suite"] == "empty_suite")
    assert row["pass_rate_pct"] is None
    assert row["ci_low_pct"] is None and row["ci_high_pct"] is None
    assert row["width_pp"] is None
    assert env["census"]["zero_trials"] == 1
    assert "| empty_suite | 0/0 | n/a | n/a | n/a | n/a |" in md
    # zero-trials row contributes nothing to pooled counts
    assert env["pooled"]["trials"] == 311


# ------------------------------------------------------------ order laws


def test_order_law():
    env, _ = pci.run(load_example())
    assert [r["suite"] for r in env["rows"]] == [
        "checkout_agent", "search_agent", "form_fill", "zero_shot_nav",
        "empty_suite", "multilingual",
    ]


# ------------------------------------------------------------ rounding laws


def test_rounding_law():
    env, md = pci.run(load_example())
    for r in env["rows"] + [env["pooled"]]:
        for key in ("pass_rate_pct", "ci_low_pct", "ci_high_pct", "width_pp"):
            v = r.get(key) if isinstance(r, dict) else None
            if v is not None:
                assert v == round(v, 1)
    # rendered percentages always carry exactly one decimal
    import re
    for m in re.finditer(r"(\d+\.\d+)%", md):
        assert len(m.group(1).split(".")[1]) == 1


# ------------------------------------------------------------ md structure


def test_md_structure_laws():
    _, md = pci.run(load_example())
    assert md.startswith("# Pass-rate confidence intervals — ")
    assert "- suites: 6 (zero-trials: 1) · pooled: 230/311" in md
    assert ("| suite | passes/trials | pass rate | CI low | CI high | "
            "width pp |") in md
    data_rows = [ln for ln in md.splitlines() if ln.startswith("| ")][1:]
    assert len(data_rows) == 7  # 6 suites + pooled
    assert md.endswith("|\n")


# ------------------------------------------------------------ csv error codes


def test_csv_error_codes():
    assert _code("foo\na,1,2\n") == "bad_header"
    assert _code(HEADER + "\n") == "empty"
    assert _code("suite,passes,trials\ncheckout,72\n") == \
        "bad_field_count_line_2"
    assert _code("suite,passes,trials\n,72,100\n") == "bad_row_line_2"
    assert _code(_csv("a,1,2", "a,1,2")) == "dup_suite_line_3"
    assert _code("suite,passes,trials\na,x,2\n") == "bad_number_line_2"
    assert _code("suite,passes,trials\na,5,2\n") == "bad_passes_line_2"
    assert _code("suite,passes,trials\na,-1,2\n") == "bad_number_line_2"


# ------------------------------------------------------------ determinism


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for i in (1, 2):
        p = tmp_path / f"ci{i}.md"
        rc = subprocess.run(
            [sys.executable, str(CLI), str(EXAMPLE), "--out", str(p),
             "--json", "--quiet"],
            capture_output=True, text=True,
        )
        assert rc.returncode == 0, rc.stderr
        outs.append(p.read_bytes())
        env = json.loads(rc.stdout)
        assert env["markdown_sha256"] == \
            hashlib.sha256(outs[-1]).hexdigest()
    assert outs[0] == outs[1]


def test_envelope_law():
    env, md = pci.run(load_example())
    assert env["schema"] == "l3-portfolio/pass-rate-ci-table/v1"
    assert env["markdown_sha256"] == \
        hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert json.loads(json.dumps(env, sort_keys=True)) == env


# ------------------------------------------------------------ CLI rc laws


def test_cli_rc_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("# Pass-rate")
    missing = subprocess.run(
        [sys.executable, str(CLI), str(tmp_path / "no.csv")],
        capture_output=True, text=True)
    assert missing.returncode == 3 and missing.stderr.startswith("pci: bad_input")
    bad = tmp_path / "bad.csv"
    bad.write_text("suite,passes,trials\nx,9,2\n", encoding="utf-8")
    badrun = subprocess.run([sys.executable, str(CLI), str(bad)],
                            capture_output=True, text=True)
    assert badrun.returncode == 3 and "pci: bad_passes_line_2" in badrun.stderr
    titled = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--title", "T", "--json",
         "--quiet"],
        capture_output=True, text=True)
    assert json.loads(titled.stdout)["title"] == "T"
