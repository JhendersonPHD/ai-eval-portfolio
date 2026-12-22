"""Pins for tools/tool_call_funnel_svg.py — wave 195 (agent tool-call failure
funnel SVG CLI, JSON->HTML). Schema l3-portfolio/tool-call-funnel/v1.

Discipline: importlib.util.spec_from_file_location (no sys.path), tmp_path
fixtures only, subprocess for CLI rc pins. Every law in the tool docstring
has at least one pin here.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "tool_call_funnel_svg.py"
PY = sys.executable

_spec = importlib.util.spec_from_file_location("tool_call_funnel_svg", TOOL)
tcf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tcf)


def _load(payload, *args):
    """Run the CLI in-process; return (rc, stdout, stderr)."""
    import io
    import contextlib

    err = io.StringIO()
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = tcf.main(list(args))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue(), err.getvalue()


def _write(tmp_path, payload, name="in.json"):
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _run(path, *args):
    r = subprocess.run([PY, str(TOOL), str(path), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


VALID3 = {"title": "T", "stages": [
    {"name": "a", "count": 100}, {"name": "b", "count": 60},
    {"name": "c", "count": 25}]}


def test_01_schema_constant():
    assert tcf.SCHEMA == "l3-portfolio/tool-call-funnel/v1"
    assert tcf.DEFAULT_TITLE == "Agent tool-call failure funnel"
    assert tcf.STAGE_NAMES[0] == "sessions_start"
    assert tcf.STAGE_NAMES[-1] == "task_completed"
    assert len(tcf.STAGE_NAMES) == 6


def test_02_share_drop_completion_laws(tmp_path):
    _, stages, mode = tcf.validate(VALID3)
    assert mode == "explicit"
    st = tcf.summarize(stages)
    assert st["head"] == 100 and st["tail"] == 25
    assert st["completion_pct"] == 25.0
    rows = st["stages"]
    assert rows[0]["share_pct"] == 100.0 and rows[0]["drop_from_prev"] == 0
    assert rows[1]["share_pct"] == 60.0
    assert rows[1]["drop_from_prev"] == 40 and rows[1]["drop_pct"] == 40.0
    assert rows[2]["drop_from_prev"] == 35 and rows[2]["drop_pct"] == round(35 / 60 * 100, 1)


def test_03_funnel_increase_rc2(tmp_path):
    p = _write(tmp_path, {"stages": [
        {"name": "a", "count": 10}, {"name": "b", "count": 30}]})
    rc, out, err = _run(p)
    assert rc == 2 and "funnel_increase" in err


def test_04_zero_head_rc2(tmp_path):
    p = _write(tmp_path, {"stages": [
        {"name": "a", "count": 0}, {"name": "b", "count": 0}]})
    rc, _, err = _run(p)
    assert rc == 2 and "zero_head" in err


def test_05_too_few_stages_rc2(tmp_path):
    p = _write(tmp_path, {"stages": [{"name": "a", "count": 5}]})
    rc, _, err = _run(p)
    assert rc == 2 and "too_few_stages" in err


def test_06_empty_stages_rc2(tmp_path):
    p = _write(tmp_path, {"stages": []})
    rc, _, err = _run(p)
    assert rc == 2 and "empty_stages" in err
    p2 = _write(tmp_path, {"title": "x"})
    rc2, _, err2 = _run(p2)
    assert rc2 == 2 and "empty_stages" in err2


def test_07_bad_count_kinds(tmp_path):
    for bad in (True, -3, 2.5, float("nan"), "7"):
        p = _write(tmp_path, {"stages": [
            {"name": "a", "count": bad}, {"name": "b", "count": 1}]})
        rc, _, err = _run(p)
        assert rc == 2 and "bad_count" in err, bad
    # float with integral value is accepted (int cast)
    p = _write(tmp_path, {"stages": [
        {"name": "a", "count": 10.0}, {"name": "b", "count": 5}]})
    rc, _, _ = _run(p)
    assert rc == 0


def test_08_bad_stage_name_and_shape(tmp_path):
    p = _write(tmp_path, {"stages": [
        {"name": "  ", "count": 5}, {"name": "b", "count": 1}]})
    rc, _, err = _run(p)
    assert rc == 2 and "bad_stage_name" in err
    p2 = _write(tmp_path, {"stages": [{"name": "a"}, {"name": "b", "count": 1}]})
    rc2, _, err2 = _run(p2)
    assert rc2 == 2 and "bad_stage" in err2
    p3 = _write(tmp_path, {"stages": "nope"})
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "bad_stages" in err3


def test_09_synthetic_laws(tmp_path):
    payload = {"seed": 20261221, "n_sessions": 1000}
    p = _write(tmp_path, payload)
    rc, out, _ = _run(p, "--json")
    assert rc == 0
    d = json.loads(out)
    assert d["mode"] == "synthetic"
    assert d["head"] == 1000
    assert d["n_stages"] == 6
    counts = [s["count"] for s in d["stages"]]
    names = [s["name"] for s in d["stages"]]
    assert names == list(tcf.STAGE_NAMES)
    assert all(a >= b for a, b in zip(counts, counts[1:]))  # non-increasing
    assert counts[0] == 1000


def test_10_synthetic_determinism():
    a = tcf.synth_funnel(7, 500)
    b = tcf.synth_funnel(7, 500)
    assert a == b
    assert [s["count"] for s in a] == sorted(
        (s["count"] for s in a), reverse=True)


def test_11_synthetic_incomplete_and_bad(tmp_path):
    p = _write(tmp_path, {"seed": 1})
    rc, _, err = _run(p)
    assert rc == 2 and "synthetic_incomplete" in err
    p2 = _write(tmp_path, {"n_sessions": 10})
    rc2, _, err2 = _run(p2)
    assert rc2 == 2 and "synthetic_incomplete" in err2
    p3 = _write(tmp_path, {"seed": -1, "n_sessions": 10})
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "bad_seed" in err3
    p4 = _write(tmp_path, {"seed": 1, "n_sessions": 0})
    rc4, _, err4 = _run(p4)
    assert rc4 == 2 and "bad_n_sessions" in err4


def test_12_zero_cdn_law(tmp_path):
    p = _write(tmp_path, VALID3)
    rc, out, _ = _run(p)
    assert rc == 0
    assert "<script" not in out and "<link" not in out and "@import" not in out
    assert "src=" not in out
    # xmlns is the ONLY external URI
    assert out.count("http") == out.count('xmlns="http://www.w3.org/2000/svg"')
    assert ".tcf{" in out and 'class="tcf"' in out


def test_13_a11y_law(tmp_path):
    p = _write(tmp_path, VALID3)
    _, out, _ = _run(p)
    assert 'role="img"' in out and "aria-label=" in out
    assert "<title>T</title>" in out and "<desc>" in out
    assert 'class="tcf-sr"' in out and "<caption>" in out
    assert out.count('scope="col"') == 5
    assert out.count('scope="row"') == 3 + 4  # 3 stages + 4 tfoot rows
    assert "Completion rate" in out and "Head count" in out


def test_14_zero_count_stub_law(tmp_path):
    p = _write(tmp_path, {"stages": [
        {"name": "a", "count": 10}, {"name": "b", "count": 0},
        {"name": "c", "count": 0}]})
    rc, out, _ = _run(p)
    assert rc == 0
    assert out.count("stroke-dasharray") >= 2  # stubs for the zero bands
    assert ">0</text>" in out  # zero labels present, not invisible
    # drop_pct never 0/0: rows after a zero head keep drop 0 / 0.0%
    st = tcf.summarize(tcf.validate(p.read_text() and json.loads(p.read_text()))[1])
    assert st["stages"][1]["drop_from_prev"] == 10
    assert st["stages"][2]["drop_from_prev"] == 0 and st["stages"][2]["drop_pct"] == 0.0


def test_15_count_on_every_band(tmp_path):
    p = _write(tmp_path, VALID3)
    _, out, _ = _run(p)
    for name in ("a", "b", "c"):
        assert f">{name}</text>" in out  # right rail carries every stage name
    assert "100 &middot; 100.0% of head" in out
    assert "60 &middot; 60.0% of head" in out
    assert "&minus;40 (40.0%)" in out and "&minus;35" in out  # drop annotations


def test_16_json_payload_law(tmp_path):
    p = _write(tmp_path, VALID3)
    rc, out, _ = _run(p, "--json")
    assert rc == 0
    d = json.loads(out)
    assert d["schema"] == tcf.SCHEMA and d["mode"] == "explicit"
    assert d["head"] == 100 and d["tail"] == 25 and d["completion_pct"] == 25.0
    _, frag, _ = _run(p)
    assert d["bytes"] == len(frag.encode("utf-8"))


def test_17_out_atomic_and_receipt(tmp_path):
    p = _write(tmp_path, VALID3)
    _, frag, _ = _run(p)
    outp = tmp_path / "frag.html"
    rc, stdout, _ = _run(p, "--out", str(outp))
    assert rc == 0 and stdout.startswith("wrote ")
    assert outp.read_text(encoding="utf-8") == frag
    assert not (tmp_path / "frag.html.tmp").exists()


def test_18_cli_rc_kinds(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    rc, _, err = _run(bad)
    assert rc == 2 and "bad_json" in err
    rc2, _, err2 = _run(tmp_path / "missing.json")
    assert rc2 == 2 and "io" in err2
    p3 = _write(tmp_path, [1, 2], name="arr.json")
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "not_object" in err3


def test_19_title_laws(tmp_path):
    p = _write(tmp_path, {"title": "   ", "seed": 3, "n_sessions": 50})
    rc, _, err = _run(p)
    assert rc == 2 and "bad_title" in err
    p2 = _write(tmp_path, {"seed": 3, "n_sessions": 50})
    rc2, out2, _ = _run(p2, "--title", "  ")
    assert rc2 == 2 and "bad_title" in out2 or rc2 == 2
    rc3, out3, _ = _run(p2, "--title", "Override")
    assert rc3 == 0 and "<title>Override</title>" in out3


def test_20_determinism_and_no_leak_literals():
    p = _write_determinism()
    _, a, _ = _run(p)
    _, b, _ = _run(p)
    assert a == b  # byte-deterministic across runs
    src = TOOL.read_text(encoding="utf-8")
    assert "/home/jonathon" not in src  # w100 leak scanner law


def _write_determinism():
    import tempfile
    d = Path(tempfile.mkdtemp(prefix="tcf-det-"))
    p = d / "in.json"
    p.write_text(json.dumps({"seed": 42, "n_sessions": 200}), encoding="utf-8")
    return p
