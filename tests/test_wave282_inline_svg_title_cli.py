"""Wave 282 — portfolio_inline_svg_title_cli.py (inline-SVG root-name audit).

Laws: V1 unnamed root / V2 title nested-only (names the group, not the root)
/ V4 name source yields no text; advisories V3 late direct title / A1
hidden-by-ancestor. Five tests, each pinned to a consumer-visible behaviour:
violation classification + census, the three passing name sources,
advisory-vs-strict exit semantics and effective-hidden exclusion, the
InputLaw guard set, and the report surface (verdict line, --max-examples,
boundary-clean relative paths, JSON schema).

Run from repo root: /usr/bin/python3 -m pytest -p no:cacheprovider \
    tests/test_wave282_inline_svg_title_cli.py -q
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
MODULE = REPO / "scripts" / "portfolio_inline_svg_title_cli.py"

DOC = "<!doctype html><html><head><title>Page</title></head><body>%s</body></html>"


def load():
    spec = importlib.util.spec_from_file_location("w282_svg_title", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tree(root: Path, name: str, body: str) -> Path:
    page = root / name
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(DOC % body, encoding="utf-8")
    return page


def run(mod, argv):
    return mod.main(argv)


# --------------------------------------------------------------------------
def test_violation_laws_and_census(tmp_path, capsys):
    """V1/V2/V4 classify one finding per svg; descendant-in-g is NOT a root
    name (V2) while an empty title is V4; census tallies each shape."""
    mod = load()
    site = tmp_path / "site"
    tree(site, "a.html",
         '<svg viewBox="0 0 8 8"><path d="M0 0"/></svg>'
         '<svg><g><title>Slice</title><path/></g></svg>'
         '<svg><title>   </title><path/></svg>'
         '<svg aria-labelledby="ghost"><path/></svg>')
    rc = run(mod, ["--root", str(site), "--quiet"])
    assert rc == 1
    run(mod, ["--root", str(site), "--quiet",
               "--json-out", str(tmp_path / "rep.json")])
    rep = json.loads((tmp_path / "rep.json").read_text())
    assert rep["schema"] == "l3-portfolio/inline-svg-title/v1"
    assert rep["by_law"] == {"V1": 1, "V2": 1, "V4": 2}
    assert rep["counts"]["total"] == 4
    assert rep["counts"]["nested_only"] == 1 and rep["counts"]["empty"] == 2
    assert [f["law"] for f in rep["findings"]] == ["V1", "V2", "V4", "V4"]
    assert all(f["page"] == "a.html" for f in rep["findings"])  # relative path


def test_name_sources_pass_and_nested_svg_steal(tmp_path):
    """Direct first-child <title>, non-empty aria-label, and aria-labelledby
    resolving to text defined BELOW the svg all pass; a title inside a nested
    <svg> names the icon, never the outer chart (outer -> V2)."""
    mod = load()
    site = tmp_path / "site"
    tree(site, "b.html",
         '<svg><title>Revenue curve</title><path/></svg>'
         '<svg aria-label="Deploy icon"><path/></svg>'
         '<svg aria-labelledby="cap"><path/></svg>'
         '<p id="cap">Latency by region</p>'
         '<svg><g><svg><title>Inner</title><path/></svg></g></svg>')
    rc = run(mod, ["--root", str(site), "--quiet",
                   "--json-out", str(tmp_path / "rep.json")])
    rep = json.loads((tmp_path / "rep.json").read_text())
    assert rc == 1  # only the robbed outer chart fails
    assert rep["by_law"] == {"V2": 1}
    assert rep["counts"]["named"] == 4 and rep["counts"]["total"] == 5


def test_advisories_and_inherited_hidden(tmp_path):
    """A late direct title is advisory V3 and ancestor-hidden is A1: neither
    moves rc alone (rc 1 only under --strict-advisories), and hiddenness must
    NOT leak to siblings after the wrapper closes."""
    mod = load()
    site = tmp_path / "site"
    tree(site, "c.html",
         '<svg><path d="M1 1"/><title>Late label</title></svg>'
         '<svg aria-hidden="true"><path/></svg>'
         '<span aria-hidden="true"><svg><path/></svg></span>'
         '<svg aria-label="after"><path/></svg>')
    assert run(mod, ["--root", str(site), "--quiet"]) == 0
    assert run(mod, ["--root", str(site), "--quiet",
                     "--strict-advisories"]) == 1
    run(mod, ["--root", str(site), "--quiet",
              "--json-out", str(tmp_path / "rep.json")])
    rep = json.loads((tmp_path / "rep.json").read_text())
    assert rep["by_law"] == {"V3": 1, "A1": 1}
    assert rep["counts"]["hidden_inherited"] == 1
    assert rep["counts"]["hidden_own"] == 1
    leak = tmp_path / "leak"
    tree(leak, "d.html",
         '<span aria-hidden="true"><svg><path/></svg></span>'
         '<svg><path/></svg>')
    run(mod, ["--root", str(leak), "--quiet",
              "--json-out", str(tmp_path / "leak.json")])
    lp = json.loads((tmp_path / "leak.json").read_text())
    assert lp["by_law"] == {"A1": 1, "V1": 1}


def test_input_laws(tmp_path):
    """Missing root, zero matched pages, --max-examples < 1 and a report path
    inside a scanned root all exit 2 before any side effect."""
    mod = load()
    site = tmp_path / "site"
    tree(site, "d.html", "<p>no svg</p>")
    with pytest.raises(SystemExit) as e1:
        run(mod, ["--root", str(tmp_path / "nope"), "--quiet"])
    assert e1.value.code == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SystemExit) as e2:
        run(mod, ["--root", str(empty), "--quiet"])
    assert e2.value.code == 2
    with pytest.raises(SystemExit) as e3:
        run(mod, ["--root", str(site), "--quiet", "--max-examples", "0"])
    assert e3.value.code == 2
    with pytest.raises(SystemExit) as e4:
        run(mod, ["--root", str(site), "--quiet",
                  "--out", str(site / "inner.md")])
    assert e4.value.code == 2


def test_report_surface(tmp_path, capsys):
    """Markdown verdict line reflects the tally; --max-examples truncates the
    findings list with a suppressed-count line; emitted paths stay relative
    (no absolute/home leak); a clean corpus prints the clean verdict."""
    mod = load()
    site = tmp_path / "site"
    for n, body in (("x.html", '<svg><path/></svg>'),
                    ("y.html", '<svg><g><title>t</title></g></svg>'),
                    ("z.html", '<svg aria-label="   "><path/></svg>')):
        tree(site, n, body)
    run(mod, ["--root", str(site), "--max-examples", "2"])
    md = capsys.readouterr().out
    assert "**Verdict: 3 violation(s)" in md
    assert md.count("`x.html`") == 1 and "more suppressed" in md
    findings_block = md.split("## Findings")[1]
    assert str(tmp_path) not in findings_block  # relative page paths only
    ok = tmp_path / "ok"
    tree(ok, "p.html", '<svg><title>Fine</title><path/></svg>')
    run(mod, ["--root", str(ok)])
    md2 = capsys.readouterr().out
    assert "Verdict: clean — 0 violations" in md2
