"""Strict-JSON emission law, PACKAGE scope (mm2 Wave 456 / W1570, MIT, stdlib only).

W1562 pinned the law for the top-level single-file CLIs (*.py beside this
test). The eight shipped packages under */src/ were never covered: 13
json.dumps emit sites there could still write Python-only NaN/Infinity
literals into a report documented as RFC 8259 JSON, which strict parsers
(json.loads(parse_constant=raise), jq, JSON.parse) reject.

Two classes of site exist in those packages, and both matter:

  * report emitters -- render_json/report_json/matrix_json and the HTML
    detail embeds. Output goes to a file or stdout a downstream tool parses.
  * the kv-slo-bench request body -- trace.py serialises the payload POSTed
    to an OpenAI-compatible endpoint. A NaN there is not just invalid
    output, it is an invalid *request* the server rejects with a 400.

Law enforced here: every json.dumps call under any */src/ tree passes
allow_nan=False explicitly. The census is AST-based (ast.walk over Call
nodes), not a line-window heuristic: the wrapped emits in these packages
span up to 13 lines between `json.dumps(` and its keywords, so any fixed
window either misses them or silently passes a bare call.

build/ and tests/ trees are out of scope (vendored build artefacts, and
fixtures that legitimately build non-strict JSON on purpose).

Behaviour pins (not just the source census): each emitter is driven with a
non-finite float and must raise ValueError rather than return a string
containing a NaN/Infinity literal.
"""
import ast
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PKGS = sorted(p for p in HERE.iterdir()
              if p.is_dir() and (p / "src").is_dir())
STRICT_CONST = ("NaN", "Infinity", "-Infinity")


def _strict_parse(text):
    return json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(
        ValueError(f"non-strict literal: {c}")))


def _src_files():
    for pkg in PKGS:
        for f in sorted((pkg / "src").rglob("*.py")):
            yield pkg.name, f


def _dump_calls(tree):
    """Every `json.dumps(...)` Call node in the tree."""
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "dumps"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "json"):
            yield node


def _is_strict(call):
    """allow_nan=False passed literally; **kwargs cannot prove strictness."""
    for kw in call.keywords:
        if (kw.arg == "allow_nan"
                and isinstance(kw.value, ast.Constant)
                and kw.value.value is False):
            return True
    return False


# ------------------------------------------------------------------- census
def test_package_census_has_no_bare_json_dumps():
    offenders = []
    for pkg, f in _src_files():
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for call in _dump_calls(tree):
            if not _is_strict(call):
                offenders.append(f"{pkg}/{f.name}:{call.lineno}")
    assert not offenders, "non-strict json.dumps under */src: " + ", ".join(offenders)


def test_census_actually_sees_the_emit_sites():
    """Guard against a silent no-op census (wrong glob / renamed trees)."""
    sites = 0
    for _pkg, f in _src_files():
        sites += len(list(_dump_calls(ast.parse(f.read_text(encoding="utf-8")))))
    assert sites >= 13, f"census saw only {sites} json.dumps sites; expected >= 13"
    assert len(PKGS) == 8, [p.name for p in PKGS]


def test_build_and_test_trees_are_not_in_scope():
    for _pkg, f in _src_files():
        parts = set(f.parts)
        assert "build" not in parts and "tests" not in parts, f


def test_census_flags_a_bare_call(tmp_path):
    """The census must FAIL on a bare emit, or the green result is worthless."""
    src = tmp_path / "bare.py"
    src.write_text("import json\nx = json.dumps({'a': float('nan')})\n",
                   encoding="utf-8")
    calls = list(_dump_calls(ast.parse(src.read_text(encoding="utf-8"))))
    assert len(calls) == 1
    assert not _is_strict(calls[0])


# ----------------------------------------------------------- behaviour pins
def _import(pkg_dir, mod):
    src = HERE / pkg_dir / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    return __import__(mod, fromlist=["*"])


def test_kv_report_json_rejects_non_finite():
    m = _import("kv-slo-bench", "kv_slo_bench.report")
    with pytest.raises(ValueError):
        m.report_json({"p99_ttft_ms": float("nan")})
    _strict_parse(m.report_json({"p99_ttft_ms": 1.5}))


def test_kv_request_body_rejects_non_finite(monkeypatch):
    """trace.py builds the HTTP body: a NaN must fail BEFORE any socket work."""
    m = _import("kv-slo-bench", "kv_slo_bench.trace")
    sent = []

    def fake_urlopen(request, timeout=None):
        sent.append(request.data)
        raise RuntimeError("socket blocked by test")

    monkeypatch.setattr(m.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(ValueError):
        m.stream_chat("http://kv.invalid/v1", {"prompt": float("inf")})
    assert sent == [], "non-finite body reached urlopen"
    with pytest.raises(RuntimeError):
        m.stream_chat("http://kv.invalid/v1", {"model": "m"})
    assert len(sent) == 1 and b"NaN" not in sent[0]


def test_rag_matrix_json_is_strict():
    m = _import("rag-injection-fuzz", "rag_injection_fuzz.attack")
    text = m.matrix_json()
    _strict_parse(text)
    for bad in STRICT_CONST:
        assert bad not in text


def test_judge_drift_render_json_rejects_non_finite():
    m = _import("judge-drift-check", "judge_drift_check.report")
    with pytest.raises(ValueError):
        m.render_json(type("R", (), {"as_dict": staticmethod(
            lambda: {"kappa": float("nan")})})())


def test_firewall_render_json_rejects_non_finite():
    m = _import("mcp-firewall-scan", "mcp_firewall_scan.report")
    with pytest.raises(ValueError):
        m.render_json(type("R", (), {"summary": staticmethod(
            lambda: {"findings": float("inf")})})())


def test_h3_result_to_json_rejects_non_finite():
    m = _import("h3-video-eval", "h3_video_eval.cli")
    frame = type("S", (), {"index": 0, "t_seconds": 0.0,
                           "energy": float("nan"), "motion": 0.1})()
    lag = type("L", (), {"lag_frames": 0, "score": 1.0})()
    art = type("A", (), {"flicker_spikes": [], "freeze_runs": [],
                         "seam_spikes": []})()
    result = type("Res", (), {"fps": 25.0, "n_frames": 1, "lag": lag,
                              "lag_seconds": 0.0, "mouth_box": (0, 0, 1, 1),
                              "artifacts": art, "per_frame": [frame]})()
    with pytest.raises(ValueError):
        m._result_to_json(result)


def test_zombie_render_json_rejects_non_finite():
    """A NaN in a trace total must raise out of the real render_json body."""
    m = _import("agent-zombie-trace", "agent_zombie_trace.report")
    model = _import("agent-zombie-trace", "agent_zombie_trace.model")
    _strict_parse(m.render_json(model.AnalysisReport(), []))
    poisoned = model.AnalysisReport(wasted_tokens=float("nan"))
    with pytest.raises(ValueError):
        m.render_json(poisoned, [])
