"""W377 mm2 — tests for spacing_token_grid_audit_cli.py (offline, stdlib).

The tool grades a JSON spacing TOKEN MAP (names, DTCG boxes, reference chains,
density-mode maps) against a px grid. W354's spacing_scale_audit_cli.py grades
CSS declaration TEXT; this file proves the map-level laws that tool cannot see.
No network, no wall, no browser: every case is a synthetic in-repo fixture or a
tmp file the test writes itself.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "spacing_token_grid_audit_cli.py"
FIXTURE = ROOT / "fixtures" / "spacing-token-grid" / "spacing-tokens.json"
sys.path.insert(0, str(TOOL.parent))

import spacing_token_grid_audit_cli as t  # noqa: E402


# ------------------------------------------------------------------ helpers

def run(args, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, cwd=cwd)


def payload(tmp: Path, doc: dict, name="t.json"):
    p = tmp / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def grade(tmp: Path, doc: dict, *extra, name="t.json"):
    """Run the tool on one doc, return (rc, parsed report)."""
    p = payload(tmp, doc, name)
    out = tmp / (name + ".rep.json")
    r = run(["--file", str(p), "--quiet", "--json-out", str(out), *extra])
    rep = json.loads(out.read_text()) if out.exists() else {}
    return r.returncode, rep, r


def laws(rep):
    return rep["counts"]["by_law"]


def toks(rep, law):
    return sorted(f["token"] for f in rep["findings"] if f["law"] == law)


# ------------------------------------------------------- G1 off_grid (grid)

def test_g1_off_grid_literal(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "space-15",
                                             "value": 15}]},
                       "--grid", "4")
    assert rc == 1 and laws(rep)["G1"] == 1


def test_g1_boundary_ties_on_grid(tmp_path):
    # exactly on a line => no G1
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s-16", "value": 16}]},
                       "--grid", "4")
    assert rc == 0 and laws(rep)["G1"] == 0


def test_grid_knob_changes_verdict(tmp_path):
    # 12px is a 4px multiple but not an 8px one -> G1 follows --grid
    doc = {"tokens": [{"name": "space-12", "value": 12}]}
    assert laws(grade(tmp_path, doc, "--grid", "4")[1])["G1"] == 0
    assert laws(grade(tmp_path, doc, "--grid", "8")[1])["G1"] == 1


def test_grid_file_overrides_cli(tmp_path):
    # a document's own "grid" key wins over the CLI default
    rc, rep, _ = grade(tmp_path, {"grid": 8,
                                  "tokens": [{"name": "s-8", "value": 8}]},
                       "--grid", "4")
    assert rc == 0 and laws(rep)["G1"] == 0


def test_grid_file_is_reported_in_knobs_only_cli(tmp_path):
    # knobs.grid stays the CLI value; per-file precedence is internal
    rc, rep, _ = grade(tmp_path, {"grid": 8, "tokens": [
        {"name": "s-8", "value": 8}]}, "--grid", "4")
    assert rep["knobs"]["grid"] == 4.0


def test_g1_on_nearest_line(tmp_path):
    # message must name the nearer line; 6 is 2 from 4 and 2 from 8 (tie -> 4)
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": 6}]},
                       "--grid", "4")
    assert "nearest 4" in rep["findings"][0]["message"]


def test_g1_reaches_nearest_above(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": 7}]},
                       "--grid", "4")
    assert "nearest 8" in rep["findings"][0]["message"]


def test_rem_resolves_via_root_then_grids(tmp_path):
    # 1rem * root 16 = 16 -> on grid; changing root changes the measurement
    doc = {"tokens": [{"name": "s-rem", "value": "1rem"}]}
    assert laws(grade(tmp_path, doc, "--root-px", "16")[1])["G1"] == 0
    assert laws(grade(tmp_path, doc, "--root-px", "15")[1])["G1"] == 1


def test_file_rootpx_wins_over_cli(tmp_path):
    doc = {"rootPx": 15, "tokens": [{"name": "s-rem", "value": "1rem"}]}
    rc, rep, _ = grade(tmp_path, doc, "--root-px", "16")
    assert laws(rep)["G1"] == 1  # 15px, not 16px: file root used


# ------------------------------------------------- G2/G3 reference chains

def test_g2_direct_self_cycle(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{a}"}]})
    assert laws(rep)["G2"] == 1 and toks(rep, "G2") == ["a"]


def test_g2_two_token_cycle(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{b}"}, {"name": "b", "value": "{a}"}]})
    assert laws(rep)["G2"] == 2


def test_g3_unknown_reference(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{nope}"}]})
    assert laws(rep)["G3"] == 1
    assert "'nope'" in rep["findings"][0]["message"]


def test_reference_chain_resolves(tmp_path):
    # a->b->c==16 must resolve, no error
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{b}"}, {"name": "b", "value": "{c}"},
        {"name": "c", "value": 16}]})
    assert rc == 0


def test_reference_row_marked_reference_kind(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{b}"}, {"name": "b", "value": 8}]})
    row = [r for r in rep["entries"] if r["name"] == "a"][0]
    assert row["kind"] == "reference" and row["primary"] == 8.0


def test_cycle_not_counted_as_unknown(tmp_path):
    # a cycle must NOT also raise G3
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{a}"}]})
    assert laws(rep)["G3"] == 0


def test_reference_case_insensitive_lookup(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": "{BASE}"}, {"name": "base", "value": 16}]})
    assert laws(rep)["G3"] == 0 and rc == 0


# ---------------------------------------------------- G4 order / A3 jump

def test_g4_order_reversal(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 24},
        {"name": "space-12", "value": 16}]})
    assert laws(rep)["G4"] == 1 and toks(rep, "G4") == ["space-12"]


def test_g4_disabled_by_expect_none(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 24},
        {"name": "space-12", "value": 16}]}, "--expect", "none")
    assert laws(rep)["G4"] == 0


def test_a3_scale_jump(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 4},
        {"name": "space-12", "value": 24}]}, "--max-ratio", "4")
    assert laws(rep)["A3"] == 1


def test_a3_within_ratio(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 8},
        {"name": "space-12", "value": 16}]}, "--max-ratio", "4")
    assert laws(rep)["A3"] == 0


def test_g4_equal_suffix_is_not_a_shrink(tmp_path):
    # a plateau (4 -> 4) is legal ascending
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 4},
        {"name": "space-11", "value": 4}]})
    assert laws(rep)["G4"] == 0


# ----------------------------------------------- G5 negative / nonnegative

def test_g5_negative_in_nonneg_family(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-neg", "value": -4}]}, "--nonnegative", "space")
    assert laws(rep)["G5"] == 1


def test_g5_negative_allowed_when_not_declared(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "inset-neg", "value": -4}]}, "--nonnegative", "space")
    assert laws(rep)["G5"] == 0


def test_g5_zero_is_not_negative(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-0", "value": 0}]}, "--nonnegative", "space")
    assert laws(rep)["G5"] == 0


def test_file_nonnegative_list(tmp_path):
    rc, rep, _ = grade(tmp_path, {"nonNegative": ["gap"],
                                  "tokens": [{"name": "gap-neg",
                                              "value": -8}]})
    assert laws(rep)["G5"] == 1


# -------------------------------------------------- A1 alias / A2 substep

def test_a1_alias_duplicate_value(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 16},
        {"name": "gap-10", "value": 16}]})
    assert laws(rep)["A1"] == 1


def test_a1_reference_not_aliased(tmp_path):
    # a reference that lands on a literal must not count as its own duplicate
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 16},
        {"name": "gap-10", "value": "{space-10}"}]})
    assert laws(rep)["A1"] == 0


def test_a2_sub_step_on_grid(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": 6}]},
                       "--scale", "4,8,12", "--grid", "2")
    assert laws(rep)["A2"] == 1


def test_a2_needs_a_declared_scale(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": 6}]},
                       "--grid", "2")
    assert laws(rep)["A2"] == 0


def test_scale_file_key_used(tmp_path):
    rc, rep, _ = grade(tmp_path, {"scale": [4, 8, 16], "tokens": [
        {"name": "s", "value": 12}]}, "--grid", "4")
    assert laws(rep)["A2"] == 1  # 12 on 4px grid, absent from file scale


# ------------------------------------------- A4 magic cluster / A5 family

def test_a4_magic_cluster(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": 7}, {"name": "b", "value": 7},
        {"name": "c", "value": 7}]}, "--scale", "4,8", "--magic-count", "3")
    assert laws(rep)["A4"] == 1


def test_a4_below_magic_count(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "a", "value": 7}, {"name": "b", "value": 7}]},
        "--scale", "4,8", "--magic-count", "3")
    assert laws(rep)["A4"] == 0


def test_a5_token_outside_family(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "fluid", "value": 8}]}, "--families", "space,gap")
    assert laws(rep)["A5"] == 1


def test_a5_no_family_filter_is_silent(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "fluid", "value": 8}]})
    assert laws(rep)["A5"] == 0


def test_a5_skips_ordering_for_outsider(tmp_path):
    # outside family => G4 is not applied even if suffix order is broken
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "fluid-10", "value": 24},
        {"name": "fluid-12", "value": 16}]}, "--families", "space")
    assert laws(rep)["A5"] == 2 and laws(rep)["G4"] == 0  # once per outsider


# -------------------------------------------------------- A6 sub-pixel

def test_a6_sub_pixel(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "s", "value": 8.005}]}, "--grid", "0.001")
    assert laws(rep)["A6"] == 1


def test_a6_integer_pixel_silent(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": 8}]})
    assert laws(rep)["A6"] == 0


# -------------------------------------------------- U1 unresolvable field

def test_u1_context_relative_em(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "s", "value": "1.5em"}]})
    assert laws(rep)["U1"] == 1


def test_u1_context_relative_percent(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": "50%"}]})
    assert laws(rep)["U1"] == 1


def test_u1_not_a_length(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": "auto"}]})
    assert laws(rep)["U1"] == 1


def test_u1_boolean_value(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": True}]})
    assert laws(rep)["U1"] == 1


def test_u1_unnamed_token(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"value": 8}]})
    assert laws(rep)["U1"] == 1


def test_u1_non_object_entry(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [42]})
    assert laws(rep)["U1"] == 1


# ---------------------------------------- DTCG boxes and density modes

def test_dtcg_dollar_value_box(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "s", "value": {"$value": "16px"}}]})
    assert rc == 0


def test_dtcg_plain_value_box(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "s", "value": {"value": 8}}]})
    assert rc == 0


def test_density_map_counts_three_modes(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": {
        "compact": 4, "comfortable": 8, "spacious": 16}}]})
    assert rep["counts"]["density_token"] == 1
    assert rep["counts"]["modes_seen"] == {
        "compact": 1, "comfortable": 1, "spacious": 1}


def test_density_primary_defaults_to_comfortable(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": {
        "compact": 4, "comfortable": 8, "spacious": 16}}]})
    assert rep["entries"][0]["primary"] == 8.0


def test_density_primary_switches_by_mode(tmp_path):
    doc = {"tokens": [{"name": "s", "value": {
        "compact": 4, "comfortable": 8, "spacious": 16}}]}
    _, rep, _ = grade(tmp_path, doc, "--density", "spacious")
    assert rep["entries"][0]["primary"] == 16.0


def test_density_one_bad_mode_is_u1(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": {
        "compact": 4, "comfortable": "{gone}", "spacious": 16}}]})
    assert laws(rep)["G3"] == 1  # the unknown ref in one mode


def test_density_all_modes_bad_is_u1(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": {
        "compact": "auto", "comfortable": "auto"}}]})
    assert laws(rep)["U1"] >= 1


def test_density_negative_mode_hits_g5(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "space-x", "value": {
        "compact": -4, "comfortable": 8}}]}, "--nonnegative", "space",
        "--expect", "none")
    assert laws(rep)["G5"] == 1


def test_reference_to_density_map_is_u1(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "m", "value": {"compact": 4, "comfortable": 8}},
        {"name": "r", "value": "{m}"}]})
    assert laws(rep)["U1"] == 1 and toks(rep, "U1") == ["r"]


# ------------------------------------------------- precedence of the knob

def test_family_filter_limits_g4_grouping(tmp_path):
    # only 'space' ordered; 'gap' reversal ignored
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 24}, {"name": "space-12", "value": 16},
        {"name": "gap-10", "value": 24}, {"name": "gap-12", "value": 16}]},
        "--families", "space")
    assert laws(rep)["G4"] == 1 and toks(rep, "G4") == ["space-12"]


def test_order_groups_by_file(tmp_path):
    # cross-file same-name families must not be ordered together
    p1 = payload(tmp_path, {"tokens": [{"name": "space-10", "value": 24}]},
                 "a.json")
    p2 = payload(tmp_path, {"tokens": [{"name": "space-12", "value": 16}]},
                 "b.json")
    out = tmp_path / "r.json"
    run(["--file", str(p1), "--file", str(p2), "--quiet", "--json-out",
         str(out)])
    rep = json.loads(out.read_text())
    assert laws(rep)["G4"] == 0 and rep["counts"]["files"] == 2


def test_suffix_parsed_from_trailing_int(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "space-250",
                                             "value": 8}]})
    assert rep["entries"][0]["suffix"] == 250


def test_family_is_first_segment(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [{"name": "space-250",
                                             "value": 8}]})
    assert rep["entries"][0]["family"] == "space"


# ----------------------------------------------------------- exit codes

def test_rc0_clean_map(tmp_path):
    rc, rep, _ = grade(tmp_path, {"tokens": [
        {"name": "space-10", "value": 8}, {"name": "space-12",
                                           "value": 16}]})
    assert rc == 0 and rep["ok"] is True


def test_rc1_on_error(tmp_path):
    rc, _, _ = grade(tmp_path, {"tokens": [{"name": "s", "value": 15}]})
    assert rc == 1


def test_strict_advisories_flips_rc(tmp_path):
    # advisory-only map: rc0 normally, rc1 with --strict-advisories
    doc = {"tokens": [{"name": "space-10", "value": 16},
                      {"name": "gap-10", "value": 16}]}
    assert grade(tmp_path, doc)[0] == 0
    assert grade(tmp_path, doc, "--strict-advisories")[0] == 1


def test_rc2_missing_file(tmp_path):
    r = run(["--file", str(tmp_path / "ghost.json")])
    assert r.returncode == 2 and "input law" in r.stderr


def test_rc2_bad_json(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    assert run(["--file", str(p)]).returncode == 2


def test_rc2_no_tokens_list(tmp_path):
    p = payload(tmp_path, {"foo": 1})
    assert run(["--file", str(p)]).returncode == 2


def test_rc2_empty_tokens(tmp_path):
    p = payload(tmp_path, {"tokens": []})
    assert run(["--file", str(p)]).returncode == 2


def test_rc2_no_inputs(tmp_path):
    assert run([]).returncode == 2


def test_rc2_negative_grid(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    assert run(["--file", str(p), "--grid", "-1"]).returncode == 2


def test_rc2_magic_count_below_two(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    assert run(["--file", str(p), "--magic-count", "1"]).returncode == 2


def test_rc2_density_not_in_modes(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    assert run(["--file", str(p), "--density", "ultra"]).returncode == 2


def test_rc2_bad_scale_number(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    assert run(["--file", str(p), "--scale", "4,abc"]).returncode == 2


# ------------------------------------------------------------- boundary

def test_rc3_json_out_into_zwork(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    r = run(["--file", str(p), "--json-out", "/home/jonathon/ZWork/x.json"])
    assert r.returncode == 3 and "protected" in r.stderr


def test_rc3_json_out_backup_tree(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    r = run(["--file", str(p), "--json-out", "/mnt/backup/x.json"])
    assert r.returncode == 3


def test_rc3_protected_input_file(tmp_path):
    r = run(["--file", "/home/jonathon/ZWork/tokens.json"])
    assert r.returncode == 3 and "protected" in r.stderr


def test_rc3_lan_ip_in_file(tmp_path):
    p = tmp_path / "lan.json"
    p.write_text('{"tokens":[{"name":"s","value":4}],"src":"192.168.1.20"}',
                 encoding="utf-8")
    assert run(["--file", str(p)]).returncode == 3


def test_rc3_lan_ip_never_echoed(tmp_path):
    p = tmp_path / "lan.json"
    p.write_text('{"tokens":[{"name":"s","value":4}],"src":"10.0.0.7"}',
                 encoding="utf-8")
    r = run(["--file", str(p)])
    assert r.returncode == 3 and "10.0.0.7" not in (r.stdout + r.stderr)


def test_rc3_banned_vocab_in_file(tmp_path):
    p = tmp_path / "nsfw.json"
    p.write_text('{"tokens":[{"name":"s","value":4}],'
                 '"note":"pornographic scale"}', encoding="utf-8")
    assert run(["--file", str(p)]).returncode == 3


def test_boundary_checked_before_read(tmp_path):
    # a bad --json-out must refuse even though --file exists: rc3, not rc2/1
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 15}]})
    r = run(["--file", str(p), "--json-out", "/mnt/backup/x.json"])
    assert r.returncode == 3


# ------------------------------------------------------------- output mode

def test_explain_prints_law_rc0(tmp_path):
    r = run(["--explain", "G2"])
    assert r.returncode == 0 and "reference_cycle" in r.stdout


def test_explain_bad_law_rc2(tmp_path):
    # argparse rejects an unknown choice
    assert run(["--explain", "ZZ"]).returncode == 2


def test_md_out_written(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 15}]})
    md = tmp_path / "out.md"
    run(["--file", str(p), "--quiet", "--md-out", str(md)])
    assert md.exists() and "off the 4px grid" in md.read_text()


def test_json_out_schema_and_knobs(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    out = tmp_path / "o.json"
    run(["--file", str(p), "--quiet", "--json-out", str(out), "--grid", "8"])
    rep = json.loads(out.read_text())
    assert rep["schema"] == "l3-portfolio/spacing-token-grid/v1"
    assert rep["knobs"]["grid"] == 8.0


def test_no_tmp_files_left_behind(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    out = tmp_path / "o.json"
    run(["--file", str(p), "--quiet", "--json-out", str(out)])
    assert not list(tmp_path.glob("*.tmp"))


def test_quiet_suppresses_stdout(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    assert run(["--file", str(p), "--quiet"]).stdout.strip() == ""


def test_human_output_is_markdown(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    r = run(["--file", str(p)])
    assert r.stdout.startswith("# Spacing token map")


def test_default_no_output_is_dry(tmp_path):
    # without --json-out/--md-out nothing new is written to disk
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 4}]})
    run(["--file", str(p)])
    assert sorted(x.name for x in tmp_path.iterdir()) == [p.name]


# ------------------------------------------------------------- --root walk

def test_root_walk_finds_json(tmp_path):
    sub = tmp_path / "pkg" / "tokens"
    sub.mkdir(parents=True)
    payload(sub, {"tokens": [{"name": "s", "value": 15}]}, "deep.json")
    out = tmp_path / "r.json"
    run(["--root", str(tmp_path), "--quiet", "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert rep["counts"]["files"] == 1 and laws(rep)["G1"] == 1


def test_root_walk_skips_pycache(tmp_path):
    pc = tmp_path / "a" / "__pycache__"
    pc.mkdir(parents=True)
    payload(pc, {"tokens": [{"name": "s", "value": 15}]}, "x.json")
    out = tmp_path / "r.json"
    r = run(["--root", str(tmp_path), "--quiet", "--json-out", str(out)])
    # only a pyfile dir, so no token file selected -> rc2
    assert r.returncode == 2


def test_root_dedupes_named_file(tmp_path):
    p = payload(tmp_path, {"tokens": [{"name": "s", "value": 15}]}, "one.json")
    out = tmp_path / "r.json"
    run(["--file", str(p), "--root", str(tmp_path), "--quiet", "--json-out",
         str(out)])
    assert json.loads(out.read_text())["counts"]["files"] == 1


def test_root_not_a_directory(tmp_path):
    assert run(["--root", str(tmp_path / "ghost")]).returncode == 2


# ------------------------------------------------ the shipped fixture

def test_fixture_exercises_every_law(tmp_path):
    out = tmp_path / "fixture.json"
    r = run(["--file", str(FIXTURE), "--quiet", "--json-out", str(out),
             "--scale", "4,8,12,16,20,24,32,40,48,64",
             "--families", "space,gap,inset,margin,padding,magic",
             "--nonnegative", "space,padding"])
    assert r.returncode == 1
    rep = json.loads(out.read_text())
    for law in t.ERROR_LAWS + t.ADVISORY_LAWS:
        assert laws(rep)[law] >= 1, f"{law} never fired on the fixture"
    assert laws(rep)["G1"] >= 2  # both planted off-grid literals


def test_fixture_is_deterministic(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    args = ["--file", str(FIXTURE), "--quiet", "--scale",
            "4,8,12,16,20,24,32,40,48,64", "--families",
            "space,gap,inset,margin,padding,magic", "--nonnegative",
            "space,padding"]
    run(args + ["--json-out", str(a)])
    run(args + ["--json-out", str(b)])
    assert a.read_bytes() == b.read_bytes()


def test_fixture_clean_subset_passes(tmp_path):
    # the fixture's deliberate breaks are isolated: the clean space-050..250
    # run alone must certify, proving the errors are the planted ones.
    good = {"tokens": [{"name": f"space-{n}", "value": v} for n, v in
                       [("050", 4), ("100", 8), ("150", 12), ("200", 16),
                        ("250", 24)]]}
    rc, rep, _ = grade(tmp_path, good, "--scale", "4,8,12,16,20,24,32,40,48",
                       "--families", "space", "--nonnegative", "space")
    assert rc == 0 and rep["ok"] is True and rep["counts"]["errors"] == 0


# ------------------------------------------------ pure-function invariants

def test_family_of_splits_on_first_delim():
    assert t.family_of("space-250") == "space"
    assert t.family_of("inset.top") == "inset"
    assert t.family_of("plain") == "plain"


def test_suffix_of_none_without_digits():
    assert t.suffix_of("space-250") == 250
    assert t.suffix_of("base") is None


def test_nearest_grid_reports_distance_to_line():
    lo, dist = t.nearest_grid(6, 4)
    assert lo == 4 and dist == 2.0
    assert t.nearest_grid(8, 4)[1] == 0.0


def test_is_density_map_rejects_dtcg_box():
    assert t.is_density_map({"compact": 4, "comfortable": 8}) is True
    assert t.is_density_map({"$value": 8}) is False
    assert t.is_density_map(8) is False


def test_resolve_scalar_units():
    assert t.resolve_scalar("8") == (8.0, "literal", "")
    assert t.resolve_scalar("8px") == (8.0, "literal", "")
    assert t.resolve_scalar("auto") == (None, "", "'auto' is not a length")
    assert t.resolve_scalar("1em")[1] == ""  # context-relative -> unmeasured
