#!/usr/bin/env python3
"""Offline tests for port_svg_viewbox_clip_cli.py (tmp_path only, no network)."""
import importlib.util
import json
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "clipcli", HERE / "port_svg_viewbox_clip_cli.py")
clip = importlib.util.module_from_spec(SPEC)
sys.modules["clipcli"] = clip
SPEC.loader.exec_module(clip)


def run(root, *extra):
    return clip.main(["--root", str(root), "--json", *extra])


def laws(rep):
    return [f["law"] for f in rep["findings"]]


def page(body, viewbox='viewBox="0 0 100 100"'):
    vb = f' {viewbox}' if viewbox else ""
    return f'<!doctype html><html><body><svg{vb}>{body}</svg></body></html>'


def scan(tmp_path, body, viewbox='viewBox="0 0 100 100"', **kw):
    (tmp_path / "p.html").write_text(page(body, viewbox), encoding="utf-8")
    return tmp_path


# --- 1. geometry laws + clip-path / hidden / defs non-duplication ----------
def test_laws_and_non_duplication(tmp_path, capsys):
    root = scan(tmp_path, """
      <rect x="10" y="10" width="20" height="20"/>
      <rect x="90" y="10" width="40" height="20"/>
      <text x="200" y="50">gone</text>
      <rect x="500" y="500" width="10" height="10"/>
      <rect x="90" y="90" width="40" height="40" clip-path="url(#c)"/>
      <g clip-path="url(#c)"><rect x="0" y="300" width="10" height="10"/></g>
      <rect x="90" y="10" width="40" height="20" display="none"/>
      <defs><rect x="900" y="900" width="5" height="5"/></defs>
      <use href="#x"/>
    """)
    assert run(root) == 1
    rep = json.loads(capsys.readouterr().out)
    assert laws(rep).count("C1") == 1        # right-edge rect only
    assert laws(rep).count("C2") == 1        # text anchor outside
    assert laws(rep).count("C3") == 1        # wholly outside rect
    assert rep["census"]["clip_path_intentional"] == 2
    assert rep["census"]["hidden_skipped"] == 1
    assert rep["census"]["subtree_skipped"] == 1
    assert rep["census"]["use_skipped"] == 1


# --- 2. census-not-gated axes (E1/E2 and relative units belong elsewhere) ---
def test_unowned_axes_are_census_only(tmp_path, capsys):
    root = scan(tmp_path, '<rect x="10" y="10" width="10" height="10"/>',
                viewbox=None)
    assert run(root) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["census"]["viewbox_missing"] == 1
    assert rep["findings"] == []

    (tmp_path / "p.html").write_text(page('<rect x="1" y="1" width="1"'
                                          ' height="1"/>',
                                          viewbox='viewBox="0 0 bad"'),
                                     encoding="utf-8")
    assert run(root) == 0
    assert json.loads(capsys.readouterr().out)["census"][
        "viewbox_unparseable"] == 1

    (tmp_path / "p.html").write_text(page('<rect x="10" y="10" width="50%"'
                                          ' height="20"/>'), encoding="utf-8")
    assert run(root) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["census"]["relative_or_unparseable"] == 1
    assert rep["findings"] == []


# --- 3. transform chain folding -------------------------------------------
def test_transform_chain(tmp_path, capsys):
    root = scan(tmp_path, """
      <g transform="translate(80 0)"><rect x="0" y="0" width="40" height="10"/></g>
      <g transform="translate(10 10)"><g transform="scale(2)">
        <rect x="0" y="0" width="60" height="10"/></g></g>
      <g transform="matrix(1 0 0 1 200 0)"><rect x="0" y="0" width="5" height="5"/></g>
    """)
    assert run(root) == 1
    rep = json.loads(capsys.readouterr().out)
    # 80+40=120 > 100 crosses the edge; scale(2) inside translate(10) -> 10+120
    assert laws(rep).count("C1") == 2
    assert laws(rep).count("C3") == 1   # matrix-translated rect is outside


# --- 4. path parsing: endpoints vs control hull ---------------------------
def test_path_endpoints_and_control_hull(tmp_path, capsys):
    root = scan(tmp_path, """
      <path d="M 10 10 L 90 90 H 50 V 20 Z"/>
      <path d="M 10 10 l 10 10 h 5 v 5"/>
      <path d="M 10 50 Q 50 200 90 50"/>
      <path d="M 10 50 A 20 20 0 0 1 90 50"/>
      <path d="M 10 10 C 20 20 30 30 40 40 S 60 60 70 70"/>
      <path d="M 10 10 L"/>
    """)
    assert run(root) == 0                 # only an advisory, rc-neutral
    rep = json.loads(capsys.readouterr().out)
    # endpoints stay inside; the Q control point at y=200 does not
    assert laws(rep).count("A1") == 1
    assert rep["census"]["unparseable_path"] == 1   # truncated "L" path
    assert "C1" not in laws(rep) and "C3" not in laws(rep)


# --- 5. rc laws, determinism, strict, tol, input law ----------------------
def test_rc_laws_and_determinism(tmp_path, capsys):
    root = scan(tmp_path, '<path d="M 10 50 Q 50 200 90 50"/>')
    assert run(root) == 0
    first = capsys.readouterr().out
    assert run(root) == 0
    assert capsys.readouterr().out == first        # byte-deterministic
    assert run(root, "--strict") == 1              # advisory promoted

    assert clip.main(["--root", str(tmp_path / "nope")]) == 2
    assert clip.main(["--root", str(tmp_path), "--tol", "-1"]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert clip.main(["--root", str(empty)]) == 2

    # --tol absorbs a sub-tolerance crossing; a real crossing still fires
    (tmp_path / "p.html").write_text(page('<rect x="95" y="10" width="5.2"'
                                          ' height="5"/>'), encoding="utf-8")
    assert run(root, "--tol", "0.5") == 0
    capsys.readouterr()
    assert run(root, "--tol", "0") == 1

    # --json-out / --md-out round-trip
    out = tmp_path / "r.json"
    md = tmp_path / "r.md"
    run(root, "--json-out", str(out), "--md-out", str(md))
    capsys.readouterr()
    assert json.loads(out.read_text())["schema"] == clip.SCHEMA
    assert "svg-viewbox-clip" in md.read_text().lower() or \
           "viewBox clip" in md.read_text()
    with pytest.raises(json.JSONDecodeError):
        json.loads("not json")
