"""Wave 312 — wcag_palette_contrast_cli tests (design-token pair matrix).

Pins: the post-May-2021 normative 0.04045 linearisation cut (with
--legacy-cut reproducing the pre-2021 0.03928 boundary) plus hsl/hex8/rgb
parsing and premultiplied compositing; on-X derivation that NEVER self-pairs
with prefix carry-through and unmatched-token census; P2 pair-array labels
and the rc-2 unknown --pair path; all four laws from one fixture with the
ranking ascending and margins to the next threshold; rc 0 vs --strict-
advisories 1, --json-out report shape, byte determinism, protected tree
refused without echoing the path. tmp_path fixtures only, offline.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

TOOL = REPO / "scripts" / "wcag_palette_contrast_cli.py"


def run(args, stdin=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          input=stdin, capture_output=True, text=True)


def write_fixture(tmp_path: Path, name: str, obj) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return p


# ------------------------------------------------------------------ maths

def test_normative_linearisation_cut_and_parsers():
    import wcag_palette_contrast_cli as m

    assert m.LINEAR_CUT == 0.04045  # May-2021 WCAG errata value
    # 0.04 <= 0.04045 so the normative cut linearises it; the pre-2021
    # 0.03928 cut would exponentiate it. 8-bit channels never land in the
    # gap (10/255 = 0.039216 <= 0.03928 < 11/255), which is why W3C calls
    # the difference of "no practical effect".
    assert m.linearize(0.04) == 0.04 / 12.92
    assert m.linearize(0.05) == ((0.05 + 0.055) / 1.055) ** 2.4
    assert m.linearize(0.03928) == 0.03928 / 12.92
    assert m.contrast_ratio((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) == 21.0
    # 0.5 black over white == #808080-ish luminance, not #000's 21:1
    comp = m.composite((0.0, 0.0, 0.0, 0.5), (1.0, 1.0, 1.0, 1.0))
    assert comp[3] == 1.0 and abs(comp[0] - 0.5) < 1e-12
    assert m.parse_color("hsl(0, 100%, 50%)") == m.parse_color("#ff0000")
    assert m.parse_color("rgb(255 255 255 / 50%)")[3] == 0.5
    assert m.parse_color("#1352")[3] == 0x22 / 255
    assert m.parse_color("rebeccapurple") is None  # not in the named subset
    assert m.parse_color("#0a0a0a") == (10 / 255, 10 / 255, 10 / 255, 1.0)


# ------------------------------------------------------------------ P3

def test_on_x_pairs_never_self_pair_and_unmatched_becomes_census(tmp_path):
    fix = write_fixture(tmp_path, "pal.json", {
        "color": {
            "surface": {"$value": "#FFFBFE"},
            "on-surface": {"$value": "#49454F"},
            "inverse-surface": {"$value": "#1D1B20"},
            "inverse-on-surface": {"$value": "#E6E0E9"},
            "on-ghost": {"$value": "#FFFFFF"},  # no 'ghost' token exists
        }})
    r = run([str(fix), "--json-out", str(tmp_path / "out.json")])
    assert r.returncode == 0, r.stderr
    rep = json.loads((tmp_path / "out.json").read_text())
    pairs = {(p["fg"], p["bg"]): p["rule"] for p in rep["ranked_pairs"]}
    assert pairs[("color.on-surface", "color.surface")] == "P3-on-X"
    assert pairs[("color.inverse-on-surface",
                   "color.inverse-surface")] == "P3-on-X"
    # the live W306 defect: an on-X token measured against ITSELF at 1.00:1
    assert all(fg != bg for fg, bg in pairs)
    assert rep["census"] == ["color.on-ghost"]
    assert rep["counts"]["unpaired_onx"] == 1
    assert not any("on-ghost" in f["pair"] for f in rep["findings"])


# ------------------------------------------------------- P2 array / rc 2

def test_pair_array_entries_are_labelled_and_unknown_pair_path_is_rc2(tmp_path):
    fix = write_fixture(tmp_path, "tokens.json", {"tokens": [
        {"name": "body", "fg": "#e9edf4", "bg": "#0b0d12"},   # 16.55 pass_aaa
        {"name": "muted", "fg": "#44515f", "bg": "#0b0d12"},  # 2.40 fail_aa
        {"name": "nope", "fg": "#ffffff"},  # missing bg -> skipped, not C4
    ]})
    r = run([str(fix)])
    assert r.returncode == 1, r.stdout  # muted fails even 3:1 large
    rows = [ln for ln in r.stdout.splitlines() if "P2-array" in ln]
    assert len(rows) == 2
    assert "| muted | 2.40 | fail_aa |" in rows[0]
    assert "| body | 16.55 | pass_aaa |" in rows[1]
    assert "nope" not in r.stdout
    bad = run([str(fix), "--pair", "tokens.does-not-exist,tokens.body"])
    assert bad.returncode == 2
    assert "unknown --pair token path" in bad.stderr
    dup = run([str(fix), "--pair", "#e9edf4,#0b0d12"])
    assert dup.returncode == r.returncode  # already derived, deduped


# ------------------------------------------------------------------ laws

def test_four_laws_ranked_with_margins(tmp_path):
    fix = write_fixture(tmp_path, "laws.json", {
        "ink-strong": {"$value": "#999999"},   # 2.85 -> C2 (even large fails)
        "shadow": {"$value": "rgba(0, 0, 0, 0.5)"},  # 3.95 -> C1, composited
        "ink-ok": {"$value": "#767676"},       # 4.54 -> C3 AA but not AAA
        "glass": {"$value": "rgba(255,255,255,0.5)"},  # translucent bg -> C4
        "paper": {"$value": "#ffffff"},
    })
    r = run([str(fix), "--pair", "ink-strong,paper", "--pair",
             "shadow,paper", "--pair", "ink-ok,paper", "--pair",
             "ink-ok,glass", "--json-out", str(tmp_path / "o.json")])
    assert r.returncode == 1
    rep = json.loads((tmp_path / "o.json").read_text())
    by = {f["law"]: f for f in rep["findings"]}
    assert set(by) == {"C1", "C2", "C3", "C4"}
    assert rep["counts"] == {**rep["counts"]}
    assert rep["counts"]["errors"] == 2 and rep["counts"]["advisories"] == 2
    assert rep["counts"]["unjudgeable"] == 1
    laws = [p.get("laws", [None])[0] for p in rep["ranked_pairs"]]
    ratios = [p["ratio"] for p in rep["ranked_pairs"]]
    measured = [x for x in ratios if x is not None]
    assert measured == sorted(measured)                      # worst first
    assert laws[0] == "C2" and laws[1] == "C1" and laws[2] == "C3"
    assert ratios.index(None) == len(ratios) - 1             # n/j last
    ok = rep["ranked_pairs"][2]
    assert ok["verdict"] == "pass_aa" and ok["margin_to_next_threshold"] \
        == round(7.0 - ok["ratio"], 3)
    assert rep["ranked_pairs"][0]["verdict"] == "fail_aa"
    assert rep["ranked_pairs"][1]["verdict"] == "fail_normal"
    c4 = [p for p in rep["ranked_pairs"] if p["ratio"] is None][0]
    assert c4["verdict"] == "unjudgeable"
    # half-black on white composites to 3.977:1, never #000's 21:1
    comp = rep["ranked_pairs"][1]
    assert comp["composited"] is True and abs(comp["ratio"] - 3.977) < 0.01
    assert rep["counts"]["composited"] == 1


# ------------------------------------------------------------- rc / bytes

def test_rc_strict_jsonout_determinism_and_protected_tree(tmp_path):
    clean = write_fixture(tmp_path, "clean.json", {
        "surface": {"$value": "#ffffff"}, "on-surface": {"$value": "#000000"}})
    adv = write_fixture(tmp_path, "adv.json", {  # 4.54:1 -> C3 only
        "surface": {"$value": "#ffffff"}, "on-surface": {"$value": "#767676"}})
    ok = run([str(clean)])
    assert ok.returncode == 0, ok.stdout
    assert run([str(adv)]).returncode == 0  # advisory alone never fails
    strict = run([str(adv), "--strict-advisories"])
    assert strict.returncode == 1, strict.stdout
    assert "strict-advisories: ON" in strict.stdout
    again = run([str(clean)])
    assert again.stdout == ok.stdout  # byte-deterministic
    assert sorted(ok.stdout) == sorted(again.stdout)
    out = tmp_path / "deep" / "nested" / "rep.json"
    run([str(clean), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert rep["schema"] == "l3-portfolio/wcag-palette-contrast/v1"
    assert rep["thresholds"]["linear_cut"] == 0.04045  # May-2021 normative
    assert rep["inputs"] == [str(clean)]
    legacy = tmp_path / "legacy.json"
    run([str(clean), "--legacy-cut", "--json-out", str(legacy)])
    assert json.loads(legacy.read_text())["thresholds"]["linear_cut"] \
        == 0.03928  # opt-in reproduces the pre-2021 boundary
    prot = run(["/home/jonathon/ZWork/whatever.json"])
    assert prot.returncode == 3
    assert "ZWork" not in prot.stderr and "ZWork" not in prot.stdout
    noargs = run([])
    assert noargs.returncode == 2
    bad = run([str(tmp_path / "nope.json")])
    assert bad.returncode == 2 and "no such file" in bad.stderr
    floors = run([str(clean), "--aa", "9", "--aaa", "7"])
    assert floors.returncode == 2 and "bad floors" in floors.stderr
