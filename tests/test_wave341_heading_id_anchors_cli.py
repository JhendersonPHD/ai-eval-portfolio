#!/usr/bin/env python3
"""Wave 341 pins — check_heading_id_anchors.py heading anchor-space laws.

Five tmp_path fixtures, subprocess runs, byte-determinism asserted.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "scripts" / "check_heading_id_anchors.py"


def _run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json", *extra],
        capture_output=True, text=True, timeout=60)


def _site(root: Path, pages: dict) -> Path:
    for name, body in pages.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(body, encoding="utf-8")
    return root


def test_e1_explicit_vs_derived_collision_errors(tmp_path):
    """H2 id="results" + id-less "Results" share one effective anchor -> E1;
    the W329 blind spot: only explicit ids are authored, so this is invisible
    to the whole-doc duplicate-id law."""
    root = _site(tmp_path, {
        "bad.html": "<h2 id='results'>Results</h2><h2>Results</h2>",
        "ok.html": "<h2 id='a'>One</h2><h2 id='b'>Two</h2>",
    })
    r = _run(root)
    assert r.returncode == 1, r.stderr
    d = json.loads(r.stdout)
    e1 = [f for f in d["errors"] if f["rule"] == "E1"]
    assert len(e1) == 1 and e1[0]["page"] == "bad.html"
    assert e1[0]["anchor"] == "results"
    origins = sorted(m["origin"] for m in e1[0]["members"])
    assert origins == ["derived", "explicit"]


def test_e2_malformed_ids_error_uppercase_does_not(tmp_path):
    """Whitespace/leading-digit/blank ids are E2 errors (URL/CSS-breaking);
    an uppercase id is CSS-valid -> A3 advisory only."""
    root = _site(tmp_path, {
        "p.html": ("<h3 id='bad id'>W</h3><h3 id='9lives'>D</h3>"
                   "<h3 id=''>B</h3><h2 id='DeepDive'>U</h2>"),
    })
    r = _run(root)
    assert r.returncode == 1
    d = json.loads(r.stdout)
    # blank-id heading reports under its derived slug ("b")
    e2 = sorted(f["anchor"] for f in d["errors"] if f["rule"] == "E2")
    assert e2 == ["9lives", "b", "bad id"], e2
    a3 = [f["anchor"] for f in d["advisories"] if f["rule"] == "A3"]
    assert "DeepDive" in a3


def test_a2_pure_derived_collision_advisory_and_strict(tmp_path):
    """Two id-less headings slugifying alike: rc-neutral without --strict
    (raw HTML resolves both), error under --strict (regeneration ships
    duplicate anchors)."""
    root = _site(tmp_path, {"p.html": "<h2>See Also</h2><h2>See Also</h2>"})
    r = _run(root)
    assert r.returncode == 0, r.stdout
    d = json.loads(r.stdout)
    assert [f["rule"] for f in d["advisories"] if f["rule"] == "A2"] == ["A2"]
    assert not d["errors"]
    rs = _run(root, "--strict")
    assert rs.returncode == 1


def test_a3_case_fold_pair_and_ghost_and_pagehtml_lock(tmp_path):
    """#DeepDive vs #deepdive collide only after slugification -> A3 pair.
    script rawtext never counts as a heading; page.html is never scanned."""
    root = _site(tmp_path, {
        "p.html": ("<h2 id='DeepDive'>A</h2><h2 id='deepdive'>B</h2>"
                   "<script>var x='<h9 id=ghosted>z</h9>';</script>"),
        "page.html": "<h2 id='dup'>D</h2><h2 id='dup'>D</h2>",
    })
    r = _run(root)
    d = json.loads(r.stdout)
    assert d["pages"] == 1, "page.html must be excluded (mission lock)"
    pairs = [f for f in d["advisories"]
             if f["rule"] == "A3" and "differ only by case" in f["detail"]]
    assert len(pairs) == 1
    joined = json.dumps(d)
    assert "ghosted" not in joined
    assert r.returncode == 0


def test_determinism_and_usage_rcs(tmp_path):
    """Byte-identical rerun; missing root rc=2; banned tree rc=3."""
    root = _site(tmp_path, {"p.html": "<h2>H</h2>"})
    a, b = _run(root), _run(root)
    assert a.stdout == b.stdout and a.returncode == b.returncode == 0
    assert _run(tmp_path / "nope").returncode == 2
    r = _run(Path("/home/jonathon/ZWork"))
    assert r.returncode == 3, r.stdout + r.stderr
