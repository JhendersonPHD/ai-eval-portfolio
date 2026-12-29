#!/usr/bin/env python3
"""Offline tests for scripts/svg_viewbox_title_host_cli.py (W492).

tmp_path fixtures only: no network, no clock, no repo reads.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

CLI = Path(__file__).with_name("svg_viewbox_title_host_cli.py")
spec = importlib.util.spec_from_file_location("w492_cli", CLI)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)


def write(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def laws(payload, bucket="errors"):
    return sorted(f["law"] for f in payload[bucket])


# --- 1: every ERROR law fires on its own planted defect -------------------
def test_all_error_laws_fire(tmp_path: Path) -> None:
    write(tmp_path, "p.html", """<!doctype html><html><head><title>t</title></head><body>
<svg viewBox="0 0 10 10" viewBox="0 0 20 20"><title>dup</title>
  <g viewBox="0 0 5 5"><rect width="1" height="1"/></g>
  <defs><clipPath id="c"><title>dead name</title><rect width="1" height="1"/></clipPath></defs>
</svg>
<p>prose says <title> here</p>
</body></html>
""")
    write(tmp_path, "low.svg",
          '<svg xmlns="http://www.w3.org/2000/svg" viewbox="0 0 9 9">'
          '<title>x</title><rect width="1" height="1"/></svg>\n')

    payload = mod.audit([tmp_path])
    assert laws(payload) == ["H1", "H2", "H3", "H4", "H5"]
    # one finding per defect, not per duplicate occurrence
    assert payload["by_law"] == {"H1": 1, "H2": 1, "H3": 1, "H4": 1, "H5": 1}
    assert payload["census"]["svg_files"] == 1
    assert payload["census"]["html_files"] == 1
    # H4 is XML-only: the HTML page's own viewBox spellings are correct
    assert all(f["file"].endswith("low.svg") for f in payload["errors"]
               if f["law"] == "H4")


# --- 2: clean markup and the rejected false-positive classes --------------
def test_clean_and_false_positive_classes(tmp_path: Path) -> None:
    write(tmp_path, "ok.html", """<!doctype html><html><head><title>page</title></head><body>
<!-- <title>inside a comment</title> -->
<script>var s = '<title>inside a script</title>';</script>
<style>.x::before{content:"<title>"}</style>
<p>escaped prose: &lt;title&gt; and &lt;/title&gt; stay text</p>
<svg viewBox="0 0 10 10"><title>named</title>
  <marker id="m" viewBox="0 0 4 4" markerWidth="2" markerHeight="2">
    <path d="M0,0 L4,2 L0,4 z"/></marker>
  <pattern id="p" viewBox="0 0 2 2"><rect width="1" height="1"/></pattern>
  <symbol id="s" viewBox="0 0 3 3"><rect width="1" height="1"/></symbol>
  <line x1="0" y1="0" x2="9" y2="9" marker-end="url(#m)"/>
</svg>
<p>prose mentioning <code>&lt;title&gt;</code> only</p>
</body></html>
""")
    write(tmp_path, "ok.svg",
          '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">'
          '<title>fine</title><rect width="1" height="1"/></svg>\n')

    payload = mod.audit([tmp_path])
    assert payload["errors"] == []
    assert payload["advisories"] == []
    # census proves the parser saw the markup, not that it skipped the file
    assert payload["census"]["svg_roots"] == 2
    assert payload["census"]["viewbox_attrs"] == 5
    assert payload["census"]["svg_titles"] == 2
    assert payload["census"]["head_titles"] == 1


# --- 3: advisories never gate, and promote only under --strict ------------
def test_advisories_are_rc_neutral_unless_strict(tmp_path: Path) -> None:
    write(tmp_path, "adv.html", """<!doctype html><html><head><title>t</title></head><body>
<svg viewBox="0 0 10 10"><title>root</title>
  <defs>
    <marker id="m" viewBox="0 0 4 4" markerWidth="2" markerHeight="2">
      <title>referenced name</title><path d="M0,0 L4,2 L0,4 z"/></marker>
    <symbol id="s" viewBox="0 0 3 3"><title>symbol name</title></symbol>
  </defs>
  <foreignObject width="4" height="4"><title>ns ambiguous</title></foreignObject>
</svg>
</body></html>
""")
    write(tmp_path, "stray.html",
          "<!doctype html><html><head><title>t</title></head><body>"
          "<p>caption <title> oops</p></body></html>\n")

    payload = mod.audit([tmp_path])
    assert laws(payload, "advisories") == ["A1", "A1", "A2", "A3"]
    assert laws(payload) == ["H5"]

    assert mod.main(["--root", str(tmp_path), "--quiet"]) == 1
    # A3 belongs to a page whose only defect is H5, so both stay coupled here;
    # strict is exercised on an advisory-only page instead.
    adv_only = tmp_path / "adv_only"
    write(adv_only, "a.html", """<!doctype html><html><head><title>t</title></head><body>
<svg viewBox="0 0 10 10"><title>root</title>
  <defs><symbol id="s" viewBox="0 0 3 3"><title>symbol name</title></symbol></defs>
</svg></body></html>
""")
    assert mod.main(["--root", str(adv_only), "--quiet"]) == 0
    assert mod.main(["--root", str(adv_only), "--quiet",
                     "--strict-advisories"]) == 1


# --- 4: determinism, output ordering and the output-path guard ------------
def test_determinism_and_output_guard(tmp_path: Path) -> None:
    root = tmp_path / "site"
    write(root, "b.html", """<!doctype html><html><head><title>t</title></head><body>
<svg viewBox="0 0 9 9" viewBox="0 0 8 8"><title>x</title>
<g viewBox="0 0 2 2"><rect width="1" height="1"/></g></svg></body></html>
""")
    write(root, "a.html", """<!doctype html><html><head><title>t</title></head><body>
<svg viewBox="0 0 9 9"><title>x</title>
<g viewBox="0 0 2 2"><rect width="1" height="1"/></g></svg></body></html>
""")

    first = mod.audit([root])
    second = mod.audit([root])
    assert json.dumps(first, sort_keys=True) == json.dumps(second,
                                                           sort_keys=True)
    keys = [(f["file"], f["line"], f["law"], f["detail"])
            for f in first["errors"]]
    assert keys == sorted(keys)

    out = tmp_path / "out"
    out.mkdir()
    assert mod.main(["--root", str(root), "--quiet",
                     "--json-out", str(out / "r.json"),
                     "--md-out", str(out / "r.md")]) == 1
    assert json.loads((out / "r.json").read_text())["schema"] == mod.SCHEMA
    assert "H2" in (out / "r.md").read_text()

    # an output path inside a scanned root is an input law, never a write
    inside = root / "leak.json"
    assert mod.main(["--root", str(root), "--quiet",
                     "--json-out", str(inside)]) == 2
    assert not inside.exists()


# --- 5: input laws (rc 2) and the subprocess rc matrix --------------------
def test_input_laws_and_rc_matrix(tmp_path: Path) -> None:
    assert mod.main(["--root", str(tmp_path / "missing"), "--quiet"]) == 2
    notdir = tmp_path / "file.html"
    notdir.write_text("<html></html>", encoding="utf-8")
    assert mod.main(["--root", str(notdir), "--quiet"]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert mod.main(["--root", str(empty), "--quiet"]) == 2
    assert mod.main(["--root", str(empty), "--quiet",
                     "--max-examples", "0"]) == 2

    clean = tmp_path / "clean"
    write(clean, "p.html", "<!doctype html><html><head><title>t</title></head>"
                           "<body><svg viewBox='0 0 1 1'><title>x</title>"
                           "</svg></body></html>\n")
    dirty = tmp_path / "dirty"
    write(dirty, "p.html", "<!doctype html><html><head><title>t</title></head>"
                           "<body><svg viewBox='0 0 1 1'><title>x</title>"
                           "<g viewBox='0 0 1 1'/></svg></body></html>\n")

    def run(root: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(CLI), "--root", str(root), "--quiet"],
            capture_output=True, text=True)

    assert run(clean).returncode == 0
    assert run(dirty).returncode == 1
    assert run(tmp_path / "nope").returncode == 2
    # --quiet suppresses stdout entirely
    assert run(clean).stdout == ""
    # JSON mode emits one parseable payload
    payload = subprocess.run(
        [sys.executable, str(CLI), "--root", str(dirty), "--json"],
        capture_output=True, text=True)
    assert json.loads(payload.stdout)["by_law"]["H1"] == 1
    with pytest.raises(mod.InputLaw):
        mod.audit([])
