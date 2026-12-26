"""W209 — pins for scripts/check_svg_title_accessibility.py
(l3-portfolio/svg-name-agreement/v1).

Five tests, each on the name-AGREEMENT axis the presence-only siblings
(W282 portfolio_inline_svg_title_cli, W175 check_inline_svg_a11y, W195
svg_role_title_conformance_cli, W336 check_svg_title_a11y) score clean:

1. N1 fires on aria-label + <title> whose texts differ, N3 co-fires naming
   the muted channel, and a single-source root stays clean census.
2. N2 fires on identical texts; a punctuation-only pair also earns A2;
   title-vs-title conflict NEVER emits N3 (no label winner).
3. Decorative roots are census-only; a nested <g><title> is NOT a root
   source; a resolvable aria-labelledby IS one, a dangling one is not.
4. nested <svg> roots are independent; an unclosed leaf tag (path) cannot
   corrupt direct-child attribution.
5. CLI end to end: rc ladder 0/1/2, --max-examples truncation, JSON/MD
   write-once determinism, and byte-identical input files (read-only law).

Pure in-memory strings plus tiny tmp_path fixtures; no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_svg_title_accessibility.py"


def load():
    spec = importlib.util.spec_from_file_location("w209", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = load()


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *argv],
                          capture_output=True, text=True)


def codes(res) -> list[str]:
    return sorted(f["code"] for f in res["findings"])


def test_n1_conflict_and_n3_cofinding():
    html = ('<svg role="img" aria-label="Alpha"><title>Beta</title>'
            '<path d="M0 0"/></svg>'
            '<svg role="img" aria-label="Solo only"><path/></svg>')
    res = mod.scan_page(html)
    assert codes(res) == ["N1", "N3"]
    n1 = next(f for f in res["findings"] if f["code"] == "N1")
    assert n1["detail"]["winner"] == "aria-label"
    assert n1["detail"]["muted"] == "title"
    # N3 NEVER stands alone: every N3 shares a detail line with an N1/N2
    assert {f["detail"]["line"] for f in res["findings"]
            if f["code"] == "N3"} <= {f["detail"]["line"] for f in
                                      res["findings"]
                                      if f["code"] in ("N1", "N2")}
    c = res["counts"]
    assert c["multi_named"] == 1 and c["single_named"] == 1
    assert c["N1"] == 1 and c["N2"] == 0
    # the single-source root is presence-only census: zero violations for it
    assert len(res["violations"]) == 2  # N1 + N3 co-finding


def test_n2_duplicate_and_a2_punctuation_only():
    html = ('<svg aria-label="Same"><title>Same</title></svg>'
            '<svg role="img"><title>Latency p95.</title>'
            '<title>Latency p95</title></svg>')
    res = mod.scan_page(html)
    c = res["counts"]
    assert c["N2"] == 2 and c["N1"] == 0
    assert c["A2"] == 1                 # punctuation-only pair
    # title-vs-title pair has no label winner -> N3 only on the labelled pair
    n3_lines = {f["detail"]["line"] for f in res["findings"]
                if f["code"] == "N3"}
    assert n3_lines == {1}
    a2 = next(f for f in res["findings"] if f["code"] == "A2")
    assert a2["detail"]["winner"] == "title"   # first direct title wins


def test_decorative_nested_and_labelledby_resolution():
    html = ('<svg aria-hidden="true" aria-label="X"><title>Y</title></svg>'
            '<svg role="presentation"><title>Zed</title></svg>'
            '<svg role="img"><g><title>deep only</title></g></svg>'
            '<p id="cap">Caption text</p>'
            '<svg aria-labelledby="cap" role="img">'
            '<title>Caption text</title></svg>'
            '<svg aria-labelledby="ghost" role="img">'
            '<title>Live alone</title></svg>')
    res = mod.scan_page(html)
    c = res["counts"]
    assert c["decorative"] == 2
    # decorative roots are census-only: neither X/Y nor Zed can appear in
    # any finding, whatever else the page contains
    assert not any(s in json.dumps(res["findings"])
                   for s in ('"X"', '"Y"', '"Zed"', "Zed", ">X<"))
    # nested <g><title> is NOT a root source -> unnamed census, dead count
    assert c["unnamed"] == 1 and c["dead_nested_titles"] == 1
    n2 = next(f for f in res["findings"] if f["code"] == "N2")
    assert n2["detail"]["winner"] == "aria-labelledby"
    # dangling labelledby collapses the source set to the title alone
    assert c["single_named"] == 1


def test_nested_roots_and_unclosed_leaf_robustness():
    html = ('<div><svg role="img"><title>outer</title>'
            '<svg><circle r="1"/></svg></svg></div>'
            '<svg role="img" aria-label="Keep"><path d="M0 0">'
            '<title>Keep</title></svg>')
    res = mod.scan_page(html)
    c = res["counts"]
    assert c["svg_roots"] == 3
    # outer named once (its <title> is a direct child of the OUTER svg, and
    # the inner root's self-closed <circle/> steals nothing); inner unnamed;
    # faithful SVG 2 nesting: the unclosed <path> in root 3 NESTS its
    # following <title> — a shape tooltip, census-only, never a root source
    assert c["single_named"] == 2 and c["unnamed"] == 1
    assert c["multi_named"] == 0 and c["N2"] == 0
    assert c["dead_nested_titles"] == 1
    assert res["roots"][2]["sources"] == [["aria-label", "Keep"]]


def test_cli_rc_ladder_truncation_and_readonly(tmp_path):
    bad = tmp_path / "bad.html"
    bad.write_text('<svg aria-label="One"><title>Two</title></svg>',
                   encoding="utf-8")
    good = tmp_path / "good.html"
    good.write_text('<svg role="img" aria-label="One"><path/></svg>',
                    encoding="utf-8")
    before = {p: p.read_bytes() for p in (bad, good)}

    r_clean = run("--files", str(good))
    assert r_clean.returncode == 0, r_clean.stdout

    r_viol = run("--files", str(bad), "--json")
    assert r_viol.returncode == 1
    doc = json.loads(r_viol.stdout)
    assert doc["schema"] == "l3-portfolio/svg-name-agreement/v1"
    assert doc["totals"]["N1"] == 1 and doc["totals"]["N3"] == 1
    assert doc["violations"][0]["page"].endswith("bad.html")

    assert run("--root", str(tmp_path / "nope")).returncode == 2
    assert run("--files", str(bad), "--max-examples", "0").returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run("--root", str(empty)).returncode == 2

    out1, out2 = tmp_path / "r1.md", tmp_path / "r2.md"
    j1, j2 = tmp_path / "r1.json", tmp_path / "r2.json"
    run("--files", str(bad), "--out", str(out1), "--json-out", str(j1))
    run("--files", str(bad), "--out", str(out2), "--json-out", str(j2))
    assert out1.read_bytes() == out2.read_bytes()      # deterministic MD
    d1, d2 = json.loads(j1.read_text()), json.loads(j2.read_text())
    d1.pop("generated_at_utc"), d2.pop("generated_at_utc")
    assert d1 == d2

    # truncation: one finding shown, remainder counted in the ellipsis row
    trunc = run("--files", str(bad), "--max-examples", "1").stdout
    assert "… 1 more" in trunc
    assert all(p.read_bytes() == b for p, b in before.items())  # read-only
