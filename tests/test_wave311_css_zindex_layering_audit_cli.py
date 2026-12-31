"""Wave 311 — css_zindex_layering_audit_cli tests (layer topology joins).

Pins: N1 same-file ancestor stacking-context trap (descendant AND child
combinators trap; sibling +/~ do not; context rule in another file does not;
unpositioned negative is W317's axis not ours), N2 positioned negative behind
the html+body root paint pair (transparent/background:none excluded, single
body paint excluded), E1 extremes both signs incl. var-resolved, D1 duplicate
layer constants cross-file + one-token registry divergence + non-layer tokens
ignored, ranked tier_ladder + A1 ratchet, A2/A3 census + <style> blocks,
rc 0/1/2/3 with protected path never echoed + byte determinism.
tmp_path fixtures only, offline.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

TOOL = REPO / "scripts" / "css_zindex_layering_audit_cli.py"


def run(args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def judge(tmp_path: Path, name: str, files: dict[str, str], *flags: str):
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    for fname, text in files.items():
        p = root / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    cp = run(["--root", str(root), "--json", *flags])
    assert cp.returncode in (0, 1), cp.stderr
    return json.loads(cp.stdout)


def find(rep, law):
    return [f for f in rep["findings"] if f["law"] == law]


def test_n1_trapped_negative_lines_and_combinators(tmp_path):
    rep = judge(tmp_path, "n1", {
        "a.css": """
.hero { transform: translateZ(0); }
.hero .deco { position: absolute; z-index: -1; }
.hero > .direct { position: absolute; z-index: -2; }
.sib + .after { position: relative; z-index: -3; }
.other .free { position: relative; z-index: -4; }
""",
        "b.css": """
.hero { isolation: isolate; }
.hero .cross { position: absolute; z-index: -5; }
""",
    })
    n1 = find(rep, "N1")
    got = {f["selector"] for f in n1}
    # descendant AND child combinators trap; a's .hero and b's .hero both fire
    assert {".hero .deco", ".hero > .direct", ".hero .cross"} == got
    # sibling combinator breaks the containment chain -> no N1
    assert ".sib + .after" not in got
    # .other creates no context at all -> no N1
    assert ".other .free" not in got
    assert all(f["severity"] == "error" for f in n1)
    assert rep["summary"]["by_law"]["N1"] == 3


def test_n2_negative_behind_root_paint_pair(tmp_path):
    rep = judge(tmp_path, "n2", {
        "pair.css": """
html { background: #eee; }
body { background: #fff; }
.under { position: fixed; z-index: -4; }
.rel-neg { position: relative; z-index: -6; }
.clear { position: absolute; z-index: -7; }
""",
        "solo.css": """
body { background: #fff; }
.only-body { position: absolute; z-index: -1; }
""",
        "none.css": """
html { background: none; }
body { background: transparent; }
.safe { position: absolute; z-index: -2; }
""",
    })
    n2 = find(rep, "N2")
    got = {(f["file"], f["selector"]) for f in n2}
    # BOTH html/:root and body paint -> body's own box covers negatives
    assert got == {("pair.css", ".under"), ("pair.css", ".rel-neg"),
                   ("pair.css", ".clear")}
    # body-only: body background propagates to the canvas -> visible, not N2
    assert all(f["file"] != "solo.css" for f in n2)
    # none/transparent never count as paint
    assert all(f["file"] != "none.css" for f in n2)
    # no negative ever double-files N1+N2
    seq = [(f["file"], f["selector"])
           for f in rep["findings"] if f["law"] in ("N1", "N2")]
    assert len(seq) == len(set(seq))


def test_e1_extremes_and_ranked_ladder(tmp_path):
    rep = judge(tmp_path, "e1", {
        "a.css": """
.top { position: fixed; z-index: 99999; }
.abyss { position: absolute; z-index: -10000; }
.mid { position: relative; z-index: 50; }
""",
        "b.css": """
:root { --z-pop: 10000; }
.b { position: relative; z-index: var(--z-pop, 999); }
""",
    })
    e1 = find(rep, "E1")
    assert {f["value"] for f in e1} == {99999, -10000, 10000}  # both signs, via var
    assert all(f["severity"] == "error" for f in e1)
    ladder = rep["tier_ladder"]
    vals = [r["value"] for r in ladder]
    assert vals == sorted(vals, reverse=True) and ladder[0]["rank"] == 1
    assert ladder[0]["value"] == 99999 and 10000 in vals  # var joins ladder
    assert rep["summary"]["spread_ratio"] == 1999.98  # 99999 / 50, positives only
    ratios = {r["value"]: r["ratio_to_next_lower"] for r in ladder}
    assert ratios[99999] == 9.9999  # just under the 10x ratchet: no A1 here
    a1 = find(rep, "A1")
    assert a1 and all(f["severity"] == "advisory" for f in a1)
    # threshold moves
    rep2 = judge(tmp_path, "e1b", {
        "a.css": ".x { position: relative; z-index: 1500; }"},
        "--extreme", "1000")
    assert ratios[10000] == 200.0 and {f["value"] for f in find(rep, "A1")} == {10000}
    assert {f["value"] for f in find(rep2, "E1")} == {1500}


def test_d1_duplicate_layer_constants(tmp_path):
    rep = judge(tmp_path, "d1", {
        "a.css": ":root { --z-modal: 1000; --z-header: 1000; }",
        "b.css": ":root { --z-modal: 1001; --z-toast: 1000; }",
        "c.css": ":root { --brand-blue: 5; --brand-blue-2: 5; }",
    })
    d1 = find(rep, "D1")
    details = " || ".join(f["detail"] for f in d1)
    same = [f for f in d1 if "same integer" in f["detail"]]
    div = [f for f in d1 if "registry divergence" in f["detail"]]
    assert len(same) == 1 and same[0]["selector"] == "--z-header+--z-modal+--z-toast"
    assert len(div) == 1 and div[0]["selector"] == "--z-modal"
    assert "--brand-blue" not in details  # non-layer tokens ignored
    assert all(f["severity"] == "error" for f in d1)
    assert rep["summary"]["by_law"]["D1"] == 2


def test_census_advisories_and_html_style_blocks(tmp_path):
    rep = judge(tmp_path, "adv", {
        "p.html": """
<html><head><style>
  .ghost { z-index: auto; }
  .bad { z-index: var(--nope); }
  .inh { z-index: INHERIT; }
  .ok { position: relative; z-index: 3; }
</style></head><body><div class="ok"></div></body></html>
""",
    })
    a2, a3 = find(rep, "A2"), find(rep, "A3")
    assert len(a2) == 1 and a2[0]["line"] == 4  # absolute line in the html file
    assert {f["selector"] for f in a3} == {".ghost", ".inh"}  # ci global
    s = rep["summary"]
    assert s["html_files"] == 1 and s["z_index_declarations"] == 4
    assert s["resolved"] == 1  # only z-index:3
    assert s["distinct_tiers"] == 1 and s["max_tier"] == 3
    assert s["errors"] == 0 and s["advisories"] == 3
    assert s["spread_ratio"] is None


def test_cli_rc_determinism_protected(tmp_path):
    good = tmp_path / "good"
    good.mkdir()
    (good / "a.css").write_text(".x { position: relative; z-index: 2; }")
    cp = run(["--root", str(good), "--quiet"])
    assert cp.returncode == 0 and cp.stdout == ""

    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "a.css").write_text(".x { position: fixed; z-index: 99999; }")
    assert run(["--root", str(bad), "--quiet"]).returncode == 1

    adv = tmp_path / "adv"
    adv.mkdir()
    (adv / "a.css").write_text(".x { z-index: auto; }")
    assert run(["--root", str(adv), "--quiet"]).returncode == 0
    assert run(["--root", str(adv), "--quiet",
                "--strict-advisories"]).returncode == 1

    assert run(["--root", str(tmp_path / "missing")]).returncode == 2
    cp = run(["--root", "/home/jonathon/ZWork", "--quiet"])
    assert cp.returncode == 3 and "ZWork" not in cp.stdout + cp.stderr \
        and "protected" in cp.stderr.lower()

    out = tmp_path / "rep.json"
    run(["--root", str(bad), "--json-out", str(out)])
    first = out.read_bytes()
    run(["--root", str(bad), "--json-out", str(out)])
    assert out.read_bytes() == first  # byte-deterministic, no temp left
    assert not list(out.parent.glob("*.w311.tmp"))
