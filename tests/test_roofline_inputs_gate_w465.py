"""Wave 465: roofline CLI input gate — no silent clamps, exit 2 on garbage.

Before this wave, `--concurrency 0` or `--context -1000` exited 0 with
plausible-looking output for a clamped operating point. The gate at the
build_report/main boundary now refuses out-of-range workload inputs loudly.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "llm_serving_roofline.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("roofline_gate_mod_w465", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_mod()

VALID = dict(
    context_tokens=32768,
    concurrency=4,
    prefix_cache_hit_pct=85.0,
    avg_output_tokens=512,
    decode_share=0.70,
)


def _call(**over):
    kw = {**VALID, **over}
    MOD.validate_inputs(**kw)


# ---------- accept side ----------

@pytest.mark.parametrize("kw", [
    {},
    dict(concurrency=1),
    dict(concurrency=32),
    dict(context_tokens=512),
    dict(prefix_cache_hit_pct=0.0),
    dict(prefix_cache_hit_pct=98.0),
    dict(avg_output_tokens=16),
    dict(decode_share=0.15),
    dict(decode_share=1.0),
])
def test_valid_and_boundary_inputs_accepted(kw):
    _call(**kw)


def test_report_defaults_still_build():
    rep = MOD.build_report()
    assert rep["schema"] == MOD.SCHEMA_VERSION
    assert rep["active_result"]["inputs"]["concurrency"] == 4
    assert rep["active_result"]["inputs"]["context_tokens"] == 32768
    assert len(rep["profile_comparison"]) == 4
    # every sweep point stays inside the documented 1..32 band
    assert [p["concurrency"] for p in rep["concurrency_sweep"]] == [1, 2, 4, 6, 8, 12, 16, 24, 32]


# ---------- reject side ----------

@pytest.mark.parametrize("kw", [
    dict(concurrency=0),
    dict(concurrency=33),
    dict(concurrency=64),
    dict(concurrency=-5),
    dict(concurrency=None),
    dict(concurrency="x"),
    dict(concurrency=float("nan")),
    dict(concurrency=float("inf")),
    dict(context_tokens=511),
    dict(context_tokens=-1000),
    dict(context_tokens=None),
    dict(context_tokens=float("inf")),
    dict(prefix_cache_hit_pct=-1.0),
    dict(prefix_cache_hit_pct=98.5),
    dict(prefix_cache_hit_pct=100.0),
    dict(prefix_cache_hit_pct=float("nan")),
    dict(avg_output_tokens=15),
    dict(avg_output_tokens=0),
    dict(avg_output_tokens=None),
    dict(decode_share=0.1),
    dict(decode_share=0.0),
    dict(decode_share=1.01),
    dict(decode_share=float("inf")),
])
def test_garbage_inputs_rejected(kw):
    with pytest.raises(ValueError):
        _call(**kw)


def test_multiple_errors_reported_together():
    with pytest.raises(ValueError) as ei:
        _call(concurrency=0, prefix_cache_hit_pct=150.0)
    msg = str(ei.value)
    assert "concurrency" in msg and "prefix cache" in msg


def test_build_report_propagates_gate():
    with pytest.raises(ValueError, match="concurrency"):
        MOD.build_report(concurrency=64)


def test_unknown_preset_still_rejected():
    with pytest.raises(ValueError, match="Unknown preset"):
        MOD.build_report(preset="toad-9000")


# ---------- CLI contract ----------

def _run(*args):
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True,
    )


@pytest.mark.parametrize("args", [
    ("--concurrency", "0"),
    ("--concurrency", "64"),
    ("--context", "-1000"),
    ("--prefix-hit", "99"),
    ("--decode-share", "0.05"),
    ("--output-tokens", "1"),
])
def test_cli_exits_2_with_message_on_stderr(args):
    proc = _run(*args)
    assert proc.returncode == 2, proc.stdout[:200]
    assert proc.stdout == ""
    assert proc.stderr.startswith("error:")
    assert args[-1] in proc.stderr or "must be" in proc.stderr


def test_cli_boundary_values_still_exit_0():
    proc = _run("--concurrency", "32", "--decode-share", "0.15", "--prefix-hit", "98")
    assert proc.returncode == 0, proc.stderr[:200]
    rep = json.loads(proc.stdout)
    assert rep["active_result"]["inputs"]["concurrency"] == 32


def test_evaluate_point_library_clamp_still_safe():
    # Programmatic callers keep the clamp net (documented as safety net),
    # and the clamp band now matches the docs: concurrency hard-caps at 32.
    prof = MOD.HARDWARE_PROFILES["r9700_dflash2"]
    res = MOD.evaluate_point(prof, context_tokens=32768, concurrency=99,
                             prefix_cache_hit_pct=85.0, avg_output_tokens=512,
                             decode_share=0.70)
    assert res["inputs"]["concurrency"] == MOD.MAX_CONCURRENCY == 32
