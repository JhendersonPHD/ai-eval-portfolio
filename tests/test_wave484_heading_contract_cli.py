#!/usr/bin/env python3
"""Offline tests for scripts/heading_contract_cli.py (wave 484, w484).

Tiny tmp_path fixtures only. Pins: clean page rc0; S1/S2/S3/S4 each
isolate; the two JOINT laws existing tools miss — h2-before-h1 (adjacency
W171/W177 pass, W118 anywhere-parent passes, this fails S3) and inert
template heading that would fake a skip (W171 has no inert filtering — this
excludes it from the sequence, flags I1 landmine); AT-hidden h1 (I2,
count-passes/perceived-fails); fragment I3 not judged; rc semantics incl
--strict-advisories; determinism + json/md writers; InputLaw paths.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "heading_contract_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("hc_w484", CLI)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["hc_w484"] = mod          # dataclass annotation resolution
    spec.loader.exec_module(mod)
    return mod


def page(body: str) -> str:
    return f"<!doctype html><html><head><title>t</title></head><body>{body}</body></html>"


def audit(mod, tmp_path, body: str, name: str = "p.html"):
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    (root / name).write_text(page(body), encoding="utf-8")
    return mod.audit(["site"], tmp_path)



# ---------- joint gap: h2 before h1 (every existing tool passes it) ------

def test_headless_outline_h2_before_h1(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    "<h2>Section</h2><p>x</p><h1>Late Title</h1><h2>Sub</h2>")
        ls = [r["law"] for r in rep["findings"]]
        assert ls == ["S3"], ls    # adjacency sees no skip (2->1 up, 1->2 +1)
        assert rep["summary"]["fail"] == 1


# ------------------------------- laws -----------------------------------

def test_clean_page_passes(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td), "<h1>T</h1><h2>A</h2><h3>Aa</h3><h2>B</h2>")
        assert not rep["findings"] and not rep["advisories"]
        assert rep["summary"]["pass"] == 1 and rep["summary"]["fail"] == 0


def test_missing_h1_S1(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td), "<h2>No Root</h2><h3>Deep</h3>")
        assert [r["law"] for r in rep["findings"]] == ["S1", "S3"]
        # S1: zero h1; S3: the perceived outline still starts at h2. h2->h3
        # is +1 so pure-adjacency tools report at most one of these.


def test_multiple_h1_S2(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td), "<h1>One</h1><h2>a</h2><h1>Two</h1>")
        assert [r["law"] for r in rep["findings"]] == ["S2"]


# ---------- inert / AT-hidden semantics (the joint model) ----------------

def test_template_heading_excluded_and_flagged(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    "<h1>T</h1><template><h6>ghost</h6></template><h2>ok</h2>")
        assert not rep["findings"]                    # h6 inert: no fake S4
        assert [r["law"] for r in rep["advisories"]] == ["I1"]  # landmine flagged


def test_hidden_h1_I2(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<h1 aria-hidden="true">Ghost</h1><h2>Visible</h2>')
        # h1 declared (no S1) but invisible to AT: perceived outline rootless
        ls = [r["law"] for r in rep["findings"]] + [r["law"] for r in rep["advisories"]]
        assert "I2" in ls and "S1" not in ls
        assert "S3" in ls                              # visible seq starts h2


def test_dialog_and_noscript_hidden(mod=None):
    mod = mod or load()
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    "<h1>T</h1><dialog><h2>D</h2></dialog><noscript><h4>N</h4></noscript>")
        assert not rep["findings"]                    # dialog h2 hidden: no fake skip
        assert [r["law"] for r in rep["advisories"]] == ["I1"]  # noscript inert h4 landmine


# ------------------------- CLI surface / rc ------------------------------

def run_cli(args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def test_rc_and_strict_and_writers(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "bad.html").write_text(
        page("<h1>ok</h1><h4>skip</h4>"), encoding="utf-8")
    (tmp_path / "site" / "adv.html").write_text(
        page("<h1>ok</h1><template><h5>landmine</h5></template>"), encoding="utf-8")
    p = run_cli(["--repo", str(tmp_path), "--json"])
    assert p.returncode == 1 and tmp_path.name
    d = json.loads(p.stdout)
    assert d["schema"] == "l3-portfolio/heading-contract/v1"
    assert {r["law"] for r in d["findings"]} == {"S4"}
    q = run_cli(["--repo", str(tmp_path / "gone")])
    assert q.returncode == 2 and "InputLaw" in q.stderr
    # only advisories -> rc0, but strict flips to 1
    (tmp_path / "site" / "bad.html").unlink()
    assert run_cli(["--repo", str(tmp_path)]).returncode == 0
    assert run_cli(["--repo", str(tmp_path), "--strict-advisories"]).returncode == 1
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    run_cli(["--repo", str(tmp_path / "gone"), "--json-out", str(j)])  # rc2, no write
    assert not j.exists()
    run_cli(["--repo", str(tmp_path), "--json-out", str(j), "--md-out", str(m)])
    jd = json.loads(j.read_text(encoding="utf-8"))
    assert jd["summary"]["counts"].get("I1") == 1 and "# Heading contract audit" in m.read_text(encoding="utf-8")


def test_fragment_not_judged(tmp_path):
    (tmp_path / "frag.html").write_text(
        "<h3>partial</h3><p>no doctype/html</p>", encoding="utf-8")
    p = run_cli(["--repo", str(tmp_path), "--root", ".", "--json"])
    d = json.loads(p.stdout)
    assert p.returncode == 0 and d["summary"]["fragments"] == 1
    assert [r["law"] for r in d["advisories"]] == ["I3"]


def test_determinism(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "a.html").write_text(
        page("<h1>T</h1><h3>S</h3><template><h6>g</h6></template>"), encoding="utf-8")
    a, b = run_cli(["--repo", str(tmp_path), "--json"]), run_cli(["--repo", str(tmp_path), "--json"])
    assert a.stdout == b.stdout and a.returncode == b.returncode == 1
    assert [r["law"] for r in json.loads(a.stdout)["findings"]] == ["S4"]


# implicit-close + whitespace-only + empty-h1-alongside model pins
def test_parser_model_edges(tmp_path):
    mod = load()
    p = mod._Parser()
    p.feed(page("<h2>A<h3>B</h3><h1>implicit</h1>"))     # unclosed h2
    p.close()
    assert [(h.level, h.text.strip()) for h in p.heads] == [(2, "A"), (3, "B"), (1, "implicit")]
    rep_rows, ok = mod.judge(p.heads, True)
    assert [l for l, _, _ in rep_rows] == ["S3"]      # seq h2,h3,h1: headless
    assert ok is False
    q = mod._Parser()
    q.feed(page("<h1>  </h1><h1>Real</h1><h2>x</h2>"))     # whitespace-only h1
    q.close()
    rows, ok = mod.judge(q.heads, True)
    assert not rows and ok                                 # A4 is W121's law, not ours
