#!/usr/bin/env python3
"""W485 offline tests for scripts/svg_name_quality_cli.py (no network)."""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "svg_name_quality_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("snq_w485", CLI)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["snq_w485"] = mod
    spec.loader.exec_module(mod)
    return mod


def page(body: str) -> str:
    return f"<!doctype html><html><head><title>t</title></head><body>{body}</body></html>"


def audit(mod, tmp_path, body: str, name: str = "p.html", **kw):
    (tmp_path / "site").mkdir(exist_ok=True)
    (tmp_path / "site" / name).write_text(page(body), encoding="utf-8")
    return mod.audit(["site"], tmp_path, **kw)


def laws(rep):
    return sorted(r["law"] for r in rep["findings"])


# ---------------------------------------------------------------- E1

def test_E1_generic_placeholder(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="img" aria-label="chart"><title>ignored</title></svg>')
        assert laws(rep) == ["E1"]
        r = rep["findings"][0]
        assert r["source"] == "aria-label" and r["name"] == "chart"


def test_E1_numbered_and_title_source(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="img"><title>Diagram 3</title></svg>')
        assert laws(rep) == ["E1"]
        assert rep["findings"][0]["source"] == "title"


# ---------------------------------------------------------------- E2

def test_E2_redundant_prefix(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="img" aria-label="image of a latency cliff chart"></svg>')
        assert laws(rep) == ["E2"]


# ---------------------------------------------------------------- E3

def test_E3_duplicate_names_same_page(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="img" aria-label="Throughput"></svg>'
                    '<svg role="img" aria-label="  throughput "></svg>')
        assert laws(rep) == ["E3"]                     # case+space-insensitive
        assert rep["summary"]["fail"] == 1


def test_E3_not_across_pages(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        (td := Path(td))
        (td / "site").mkdir()
        for n in ("a.html", "b.html"):
            (td / "site" / n).write_text(
                page('<svg role="img" aria-label="Shared"></svg>'), encoding="utf-8")
        rep = mod.audit(["site"], td)
        assert not rep["findings"]                     # per-page scope only


# ---------------------------------------------------------------- E4

def test_E4_decorative_with_text(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg aria-hidden="true"><text x="1">42% latency</text></svg>')
        assert laws(rep) == ["E4"]


def test_decorative_empty_is_fine(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="presentation"><path d="M0 0"/></svg>')
        assert not rep["findings"] and not rep["advisories"]
        assert rep["summary"]["decorative"] == 1


# ------------------------------------------------- name-source precedence

def test_labelledby_concatenation(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<span id="t1">KV cache</span><span id="t2">cliff</span>'
                    '<svg role="img" aria-labelledby="t1 t2"><title>chart</title></svg>')
        # resolved name = "KV cache cliff" -> clean; the ignored <title>
        # "chart" would have fired E1 if precedence were wrong
        assert not rep["findings"]
        assert rep["advisories"] == []


def test_empty_label_falls_through_to_title(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="img" aria-label="   "><title>Real name here</title></svg>')
        assert not rep["findings"]                     # whitespace label skipped


# ----------------------------------------------------------- A1 + rc

def test_A1_long_name_advisory_only(mod=None):
    mod = mod or load()
    long = "w " * 130                                   # 260 chars
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    f'<svg role="img" aria-label="{long.strip()}"></svg>')
        assert not rep["findings"]
        assert [r["law"] for r in rep["advisories"]] == ["A1"]
        assert rep["summary"]["fail"] == 0


def test_unnamed_svg_not_double_judged(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td), '<svg role="img"><rect/></svg>')
        assert not rep["findings"] and not rep["advisories"]
        assert rep["summary"]["unnamed"] == 1          # incumbents' law


# ------------------------------------------------------------- CLI

def run_cli(args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def test_rc_strict_writers(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "bad.html").write_text(
        page('<svg role="img" aria-label="icon 2"></svg>'), encoding="utf-8")
    p = run_cli(["--repo", str(tmp_path), "--json"])
    assert p.returncode == 1
    d = json.loads(p.stdout)
    assert d["schema"] == "l3-portfolio/svg-name-quality/v1"
    assert [r["law"] for r in d["findings"]] == ["E1"]
    q = run_cli(["--repo", str(tmp_path / "gone")])
    assert q.returncode == 2 and "InputLaw" in q.stderr
    (tmp_path / "site" / "bad.html").write_text(
        page('<svg aria-hidden="true"><text>hi</text></svg>'
             '<svg role="img"><title>' + "w " * 130 + '</title></svg>'),
        encoding="utf-8")
    assert run_cli(["--repo", str(tmp_path)]).returncode == 1   # E4 error
    (tmp_path / "site" / "bad.html").write_text(
        page('<svg role="img"><title>' + "w " * 130 + '</title></svg>'),
        encoding="utf-8")
    assert run_cli(["--repo", str(tmp_path)]).returncode == 0   # A1 only
    assert run_cli(["--repo", str(tmp_path), "--strict-advisories"]).returncode == 1
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    run_cli(["--repo", str(tmp_path), "--json-out", str(j), "--md-out", str(m)])
    assert json.loads(j.read_text())["summary"]["counts"]["A1"] == 1
    assert "# Inline-SVG name-quality audit" in m.read_text(encoding="utf-8")


def test_determinism_and_maxlen_flag(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "a.html").write_text(
        page('<svg role="img" aria-label="fifteen chars ok"></svg>'), encoding="utf-8")
    a = run_cli(["--repo", str(tmp_path), "--json"])
    b = run_cli(["--repo", str(tmp_path), "--json"])
    assert a.stdout == b.stdout and a.returncode == b.returncode == 0
    c = run_cli(["--repo", str(tmp_path), "--max-name-len", "10", "--json"])
    assert c.returncode == 0 and json.loads(c.stdout)["summary"]["counts"]["A1"] == 1


# ------------------------------------------------- parser-model edges

def test_nested_svg_folds_into_outer(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, Path(td),
                    '<svg role="img" aria-label="outer real name">'
                    '<svg aria-hidden="true"><text>x</text></svg></svg>')
        # inner nested svg is not a separate record (one outermost record,
        # named, clean) — matches svg_aria_label_audit semantics
        assert rep["summary"]["svgs"] == 1
        assert not rep["findings"]
