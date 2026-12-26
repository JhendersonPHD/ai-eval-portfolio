"""Wave 344 (mm4_ci_portfolio): list_jsonld_types_md.py contracts.

Five pins: nested + @graph + list-@type enumeration with summary counts,
N1 unparseable block -> rc 1, N2 unenumerable @type -> rc 1, determinism
(two runs byte-identical) + pipe escaping in cells, usage rc 2 (missing
path, zero-node --types filter) + --strict advisory rc 1 + banned-root
rc 3. Subprocess-level like the wave343 CLI tests; fixtures are tiny HTML
files in tmp_path — never the real site/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "tools" / "list_jsonld_types_md.py"


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=60)


def page(tmp_path: Path, name: str, blocks: list[str],
         tail: str = "") -> Path:
    scripts = "\n".join(
        f'<script type="application/ld+json">{b}</script>' for b in blocks)
    p = tmp_path / name
    p.write_text(f"<html><head><title>t</title>{scripts}</head>"
                 f"<body>{tail}</body></html>", encoding="utf-8")
    return p


def test_nested_graph_and_list_types_enumerated(tmp_path: Path) -> None:
    """@graph children, list @type, deep nested entities, 1-based lines;
    A2 (document node without @type) stays rc-neutral without --strict."""
    graph = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": "https://e.x/p"},
        {"@type": ["Person", "Organization"], "name": "Jonathon",
         "address": {"@type": "PostalAddress", "addressLocality": "Brisbane"}},
        {"headline": "anonymous node"},
    ]})
    crumbs = json.dumps({"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home"},
        {"@type": "ListItem", "position": 2, "name": "Projects"},
    ]})
    f = page(tmp_path, "both.html", [graph, crumbs])
    before = f.read_bytes()
    res = run([str(f), "--root", str(tmp_path)])
    assert res.returncode == 0, res.stderr
    out = res.stdout
    assert "| ListItem | 1 | 2 |" in out           # nested array entities
    assert "| Person | 1 | 1 |" in out and "| Organization | 1 | 1 |" in out
    assert "| PostalAddress | 1 | 1 |" in out      # deep descendant
    assert "ListItem" in out and "`both.html`" in out
    assert "without @type" not in out              # A2 hidden without --strict
    assert f.read_bytes() == before                # read-only law


def test_unparseable_block_is_n1_finding(tmp_path: Path) -> None:
    """N1: block fails json.loads -> census hole, named, rc 1."""
    good = json.dumps({"@type": "Product", "name": "Widget"})
    f = page(tmp_path, "broken.html", ['{"@type": "Article", "headline":', good])
    res = run([str(f), "--root", str(tmp_path)])
    assert res.returncode == 1, res.stderr
    assert "**N1**" in res.stdout
    assert "Product" in res.stdout                 # other blocks still counted


def test_unenumerable_type_is_n2_finding(tmp_path: Path) -> None:
    """N2: @type dict / empty list -> named path, never counted."""
    doc = json.dumps({"@type": "Dataset", "name": "d", "x":
                      {"@type": {"weird": 1}}, "y": {"@type": []}})
    f = page(tmp_path, "weird.html", [doc])
    res = run([str(f), "--root", str(tmp_path)])
    assert res.returncode == 1, res.stderr
    assert "**N2**" in res.stdout
    assert "x" in res.stdout and "y" in res.stdout


def test_determinism_and_pipe_escaping(tmp_path: Path) -> None:
    """Two runs byte-identical; pipe chars in types/keys escape as \\|."""
    doc = json.dumps({"@type": "Weird|Type", "odd|key": {"@type": "Thing"}})
    f = page(tmp_path, "pipe.html", [doc])
    a = run([str(f), "--root", str(tmp_path)])
    b = run([str(f), "--root", str(tmp_path)])
    assert a.returncode == 0 and b.returncode == 0, a.stderr
    assert a.stdout == b.stdout
    assert r"Weird\|Type" in a.stdout
    assert r"`odd\|key`" in a.stdout               # path cell escaped


def test_usage_rc2_strict_rc1_and_banned_rc3(tmp_path: Path) -> None:
    """rc 2 missing path + zero-node --types filter; --strict surfaces A1/A2
    and flips rc; banned trees refused with rc 3 before any read."""
    assert run([str(tmp_path / "nope.html")]).returncode == 2
    f = page(tmp_path, "one.html",
             [json.dumps({"@type": "HowTo", "name": "h"})])
    assert run([str(f), "--types", "DoesNotExist", "--root",
                str(tmp_path)]).returncode == 2
    empty = tmp_path / "bare.html"
    empty.write_text("<html><body>hi</body></html>", encoding="utf-8")
    loose = run([str(empty), "--root", str(tmp_path)])
    # zero nodes enumerated overall -> rc 2 even before advisories matter
    assert loose.returncode == 2
    both = page(tmp_path, "mix.html",
                [json.dumps({"@graph": [{"headline": "no type"}]}),
                 json.dumps({"@type": "Recipe", "name": "r"})])
    strict = run([str(both), str(empty), "--strict", "--root", str(tmp_path)])
    assert strict.returncode == 1, strict.stderr
    assert "A2" in strict.stdout and "A1" in strict.stdout
    for banned in ("/home/jonathon/ZWork/PLAN.md",
                   "/home/jonathon/Probate/x.html"):
        assert run([banned]).returncode == 3, banned
