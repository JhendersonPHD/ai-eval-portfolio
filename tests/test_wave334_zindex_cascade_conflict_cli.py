"""W334 offline tests: css_zindex_cascade_conflict_cli.

tmp_path fixtures only. No network, no GPU, no browser.
Laws: I1 important freezes tier, I2 important+runaway, I3 ratchet pair,
V1 specificity loses to number, V2 equal-specificity coin flip,
N1 inline origin overrides the map, G1 magic-number census.
rc: 0 clean | 1 errors (or advisories under --strict-advisories)
    | 2 bad invocation / zero decls | 3 protected path / LAN IP in argv.
"""
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "css_zindex_cascade_conflict_cli.py"


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        capture_output=True, text=True, timeout=120,
    )


def kinds(p):
    return [f["kind"] for f in p["findings"]]


# ---------------------------------------------------------------- importance
def test_i1_author_important_freezes_tier(tmp_path):
    (tmp_path / "a.css").write_text(".tip { z-index: 500 !important; }")
    r = run(tmp_path, "--json")
    assert r.returncode == 1
    p = json.loads(r.stdout)
    assert kinds(p) == ["I1 important_zindex"]
    assert p["findings"][0]["value"] == 500
    assert p["important_count"] == 1


def test_i2_important_over_ceiling_is_lock_plus_runaway(tmp_path):
    # 9999 !important: BOTH a runaway magnitude and a cascade lock -> I2, not I1.
    (tmp_path / "b.css").write_text(".modal { z-index: 9999 !important; }")
    p = json.loads(run(tmp_path, "--json").stdout)
    assert kinds(p) == ["I2 important_ceiling_lock"]
    assert p["errors"] == 1


def test_i3_ratchet_pair_census(tmp_path):
    (tmp_path / "c.css").write_text(
        ".a { z-index: 10 !important; }\n.b { z-index: 20 !important; }")
    p = json.loads(run(tmp_path, "--json").stdout)
    assert "I3 important_ratchet_pair" in kinds(p)
    i3 = [f for f in p["findings"] if f["kind"].startswith("I3")][0]
    assert i3["count"] == 2
    # two locks below ceiling: I1 x2 + I3; none escalate to I2
    assert kinds(p).count("I1 important_zindex") == 2


# ------------------------------------------------------- specificity / order
def test_v1_specificity_promotion_loses_to_number(tmp_path):
    # Higher specificity (.card .modal) carries the LOWER number: the promoted
    # rule silently paints under the looser one. Error.
    (tmp_path / "d.css").write_text(
        ".modal { z-index: 100; }\n.card .modal { z-index: 50; }")
    p = json.loads(run(tmp_path, "--json").stdout)
    assert "V1 specificity_number_flip" in kinds(p)
    f = [x for x in p["findings"] if x["kind"].startswith("V1")][0]
    assert f["hi_spec_val"] == 50 and f["lo_spec_val"] == 100


def test_v1_not_fired_when_number_agrees_with_specificity(tmp_path):
    (tmp_path / "e.css").write_text(
        ".modal { z-index: 50; }\n.card .modal { z-index: 100; }")
    p = json.loads(run(tmp_path, "--json").stdout)
    assert "V1 specificity_number_flip" not in kinds(p)


def test_v2_equal_specificity_source_order_coinflip(tmp_path):
    (tmp_path / "f.css").write_text(
        ".banner { position: relative; z-index: 10; }\n"
        ".banner { z-index: 20; }")
    p = json.loads(run(tmp_path, "--json").stdout)
    assert "V2 source_order_flip" in kinds(p)
    assert p["errors"] == 0  # V2 is advisory only


# ------------------------------------------------------------------- inline
def test_n1_inline_origin_overrides_the_stylesheet_map(tmp_path):
    (tmp_path / "g.html").write_text(
        "<html><head><style>.hero{z-index:20}</style></head>"
        '<body><div class="hero" style="z-index:5">x</div></body></html>')
    p = json.loads(run(tmp_path, "--json").stdout)
    assert "N1 inline_origin_override" in kinds(p)
    f = [x for x in p["findings"] if x["kind"].startswith("N1")][0]
    assert f["inline_val"] == 5 and f["css_val"] == 20
    assert p["inline_zindex"] == 1


# ------------------------------------------------------------------- magic
def test_g1_magic_number_census(tmp_path):
    (tmp_path / "h.css").write_text(
        ".a{z-index:999}\n.b{z-index:100}\n.c{z-index:37}")
    p = json.loads(run(tmp_path, "--json").stdout)
    g1 = [x for x in p["findings"] if x["kind"].startswith("G1")][0]
    assert g1["count"] == 2          # 999 + 100; 37 is not a round magic
    assert g1["magic_values"] == [100, 999]


# ---------------------------------------------------------------- resolve
def test_auto_and_unresolved_never_count_as_numbers(tmp_path):
    (tmp_path / "j.css").write_text(".a{z-index:auto}\n.b{z-index:var(--nope)}")
    r = run(tmp_path, "--json")
    assert r.returncode == 0            # decls seen, but nothing resolves
    p = json.loads(r.stdout)
    assert p["errors"] == 0 and p["advisories"] == 0
    assert p["zindex_declarations"] == 2
    # a directory with NO z-index at all is refused as a no-op run
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "x.css").write_text(".a{color:red}")
    assert run(empty, "--json").returncode == 2

# ------------------------------------------------------------------- rc
def test_rc_semantics_and_locks(tmp_path):
    (tmp_path / "k.css").write_text(".a{z-index:9999!important}")
    assert run(tmp_path, "--json").returncode == 1
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "z.css").write_text(".q{z-index:5}")
    assert run(clean, "--json").returncode == 0          # 5: no magic, no law
    assert run(tmp_path / "missing").returncode == 2
    assert run().returncode == 2                          # no roots
    assert run(clean, "--ceiling", "0").returncode == 2
    # advisory-only dir under --strict-advisories -> 1
    adv = tmp_path / "adv"
    adv.mkdir()
    (adv / "m.css").write_text(".a{z-index:999}.b{z-index:999}")
    assert run(adv, "--json").returncode == 0             # G1 advisory only
    assert run(adv, "--json", "--strict-advisories").returncode == 1
    # protected prefix / LAN IP in argv -> 3 (never read)
    assert run("/home/jonathon/ZWork", "--json").returncode == 3
    assert run(tmp_path, "--json", "--", "192.168.1.20").returncode == 3


def test_determinism_byte_identical(tmp_path):
    (tmp_path / "l.css").write_text(
        ".a{z-index:999!important}\n.b .c{z-index:10}\n.b{z-index:20}")
    r1 = run(tmp_path, "--json")
    r2 = run(tmp_path, "--json")
    assert r1.stdout == r2.stdout
    p = json.loads(r1.stdout)
    assert [f["file"] for f in p["findings"]] == sorted(f["file"] for f in p["findings"])
    assert p["schema"] == "l3-portfolio/css-zindex-cascade-conflict/v1"


def test_version_flag():
    r = run("--version")
    assert r.returncode == 0 and r.stdout.strip() == "1.0.0"
