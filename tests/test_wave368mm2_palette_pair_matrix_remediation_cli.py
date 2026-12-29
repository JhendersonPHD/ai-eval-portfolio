#!/usr/bin/env python3
"""W368 mm2: palette_pair_matrix_remediation_cli — the PAIR-MATRIX wave.

Every earlier contrast tool in this repo (W104 tools/theme_contrast_matrix.py,
W124 palette_contrast_repair.py, W221/W254 state_token_contrast_*) grades the
pairs someone thought to declare, and compares a token against a SOLID
backdrop. Two failure families are structurally invisible there, and this wave
owns both:

  P1 chain_composited_below_declared   ERR  alpha layers paint a different
                                             colour than the token says
  P2 non_transitive_band               ERR  a~b and b~c pass, a~c is 1:1
  P3 no_common_band                    ERR  no single surface hosts the group
  P4 band_clique_smaller_than_group    ADV  largest mutually-hostable subset
  P5 fix_collision_whipsaw             ERR  the repair sinks a passing pair
  P6 repair_unreachable                ERR  no value can reach the target
  P7 hub_single_edit                   ADV  one edit clears N pairs
  P8 unresolved_token                  ERR  fail closed, never counted as pass

Exit is driven by LAWS, not by raw failing pairs: per-pair grading belongs to
theme_token_contrast_matrix_cli (W323) and design_token_contrast_pairs_cli
(W471). Offline, stdlib, tmp_path fixtures only. Grounded 2026-12-29:
w3.org/TR/WCAG22/ (contrast minimum 4.5:1, large-scale 3:1, enhanced 7:1,
Non-text Contrast 3:1), w3.org/WAI/WCAG22/Understanding/contrast-minimum.html.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import palette_pair_matrix_remediation_cli as cli  # noqa: E402

CLI_PATH = str(ROOT / "scripts" / "palette_pair_matrix_remediation_cli.py")


# --------------------------------------------------------------------------
# harness
# --------------------------------------------------------------------------

def run(*args, expect=None):
    p = subprocess.run([sys.executable, CLI_PATH] + list(args),
                       capture_output=True, text=True)
    if expect is not None:
        assert p.returncode == expect, (
            f"rc {p.returncode} != {expect}\nSTDOUT\n{p.stdout}\n"
            f"STDERR\n{p.stderr}")
    return p


def write_palette(tmp: Path, name: str, payload) -> Path:
    f = tmp / name
    f.write_text(json.dumps(payload), encoding="utf-8")
    return f


def jsonrun(tmp: Path, *args, expect=None):
    out = tmp / "rep.json"
    p = run(*args, "--quiet", "--json-out", str(out), expect=expect)
    rep = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    return rep, p


def full(payload, **kw):
    """audit() PLUS plan_remediation: P5/P6/P7 are appended there, not in audit."""
    doc = cli.load_doc(Path("m.json"), json.dumps(payload))
    opts = cli.Opts(**kw)
    cfg = cli.Cfg(opts.aa, opts.aa_large, opts.aaa)
    fnd, cen, rows = cli.audit(doc, cfg, opts)
    plan = cli.plan_remediation(doc, cfg, opts, rows, fnd, cen)
    return fnd, cen, rows, plan


def lawset(payload, **kw):
    return {f["law"] for f in full(payload, **kw)[0]}


# one token, two declared surfaces, both failing, no whipsaw: the hub fixture
HUB = {"colors": [{"name": "mut", "hex": "#707070"},
                  {"name": "panel", "hex": "#1a1a1a"},
                  {"name": "card", "hex": "#202020"}],
       "pairs": [{"fg": "mut", "bg": "panel"}, {"fg": "mut", "bg": "card"}]}

# a group with no single surface hosting all three text tokens
BAND = {"bg": "#ffffff", "panel": "#101010", "ink": "#e8e8e8",
        "muted": "#3a3a3a", "link": "#808080"}


# --------------------------------------------------------------------------
# colour truth
# --------------------------------------------------------------------------

def test_hex_lengths_and_alpha():
    assert cli.parse_any("#fff") == (1.0, 1.0, 1.0, 1.0)
    assert cli.parse_any("#ffffff") == (1.0, 1.0, 1.0, 1.0)
    assert abs(cli.parse_any("#00000080")[3] - 0.502) < 2e-3
    assert cli.parse_any("#fffff") is None, "malformed hex must fail closed"
    assert cli.parse_any("rgb(255, 0, 0)")[:3] == (1.0, 0.0, 0.0)
    assert cli.parse_any("rgba(12, 20, 30, 0.6)")[3] == 0.6


def test_css_variables_are_never_guessed():
    for bad in ("var(--brand)", "color-mix(in oklab, red, blue)",
                "rebeccapurple", "hsl(210, 50%, 50%)", "", None, 12):
        assert cli.parse_any(bad) is None, f"{bad!r} must not be parsed"


def test_black_on_white_is_exactly_21():
    assert abs(cli.declared_ratio(cli.parse_any("#000000"),
                                 cli.parse_any("#ffffff")) - 21.0) < 1e-9
    assert abs(cli.declared_ratio(cli.parse_any("#777"),
                                 cli.parse_any("#777"))) < 2.0


def test_non_transitivity_witness_measured_this_wave():
    """#f0f0f0 vs #101010 = 16.7:1, yet each token against an identical
    sibling = 1.0:1 — a 15.7-point cliff no pairwise audit can see."""
    a = cli.rgb(cli.parse_any("#f0f0f0"))
    b = cli.rgb(cli.parse_any("#101010"))
    assert abs(cli.contrast_ratio(a, b) - 16.7) < 0.05
    assert abs(cli.contrast_ratio(a, a) - 1.0) < 1e-9
    assert abs(cli.contrast_ratio(b, a) - cli.contrast_ratio(a, b)) < 1e-12


# --------------------------------------------------------------------------
# P1 — composite truth
# --------------------------------------------------------------------------

def test_p1_alpha_ghost_oversells_declared_contrast():
    fnd, cen, rows, _ = full({"bg": "#ffffff", "ink": "#000000",
                              "ghost": {"hex": "#0000001a", "over": "bg"}})
    assert "P1" in {f["law"] for f in fnd}
    ghost = [r for r in rows if r["fg"] == "ghost"][0]
    assert ghost["declared"] > 4.5 > ghost["painted"]
    assert ghost["stack"] == "ghost > bg"
    assert cen["drift_flagged"] >= 1


def test_p1_silent_for_opaque_tokens():
    fnd, _, _, _ = full({"bg": "#ffffff", "ink": "#000000"})
    assert "P1" not in {f["law"] for f in fnd}


def test_painted_value_equals_manual_composite():
    """0x00 at alpha 0x80 over white composites to ~#7f7f7f: 4:1, not 21:1."""
    doc = cli.load_doc(Path("p.json"), json.dumps(
        {"bg": "#ffffff", "veil": {"hex": "#00000080", "over": "bg"}}))
    eff, trail = cli.paint(doc, "_default", "veil")
    assert cli.to_hex(eff) == "#7f7f7f"
    assert trail == ["veil", "bg"]
    ratio = cli.contrast_ratio(cli.rgb(eff), cli.rgb(cli.parse_any("#ffffff")))
    # 128/255 over white lands on ~#7f7f7f = 4.00:1, not the declared 21:1
    assert 3.95 < ratio < 4.05, f"translucent black paints ~4:1, got {ratio}"


def test_multi_layer_chain_composites_in_order():
    doc = cli.load_doc(Path("p.json"), json.dumps({
        "canvas": "#ffffff",
        "scrim": {"hex": "#00000080", "over": "canvas"},
        "ink": {"hex": "#ffffff80", "over": "scrim"}}))
    eff, trail = cli.paint(doc, "_default", "ink")
    assert trail == ["ink", "scrim", "canvas"]
    assert cli.to_hex(eff) != "#ffffff", "translucent ink must not stay pure"


def test_unknown_token_paints_to_nothing():
    doc = cli.load_doc(Path("p.json"), json.dumps({"bg": "#ffffff"}))
    assert cli.paint(doc, "_default", "nope")[0] is None


# --------------------------------------------------------------------------
# P2 — non-transitivity
# --------------------------------------------------------------------------

def test_p2_fires_on_duplicate_value_trio():
    fnd, cen, _, _ = full({"fg": "#f0f0f0", "fg2": "#f0f0f0",
                           "bg": "#101010", "bg2": "#101010"})
    hits = [f for f in fnd if f["law"] == "P2"]
    assert hits, "two identical values must expose the 1:1 cliff"
    assert len(hits[0]["trio"]) == 3
    assert abs(hits[0]["ac"] - 1.0) < 1e-6
    assert cen["triples_checked"] > 0


def test_p2_quiet_when_values_are_distinct():
    # a~b = 21, b~c = 5.4 both pass, a~c = 3.9 — no 1:1 cliff
    assert "P2" not in lawset({"a": "#000000", "b": "#ffffff",
                               "c": "#6a6a6a"})


def test_p2_skipped_above_token_cap():
    payload = {f"c{i}": f"#{i:02x}{i:02x}{i:02x}" for i in range(12)}
    assert full(payload, max_tokens=8)[1]["triples_checked"] == 0
    assert full(payload, max_tokens=24)[1]["triples_checked"] > 0


# --------------------------------------------------------------------------
# P3 / P4 — common band structure
# --------------------------------------------------------------------------

def test_p3_no_single_surface_hosts_the_text_group():
    fnd, cen, _, _ = full(BAND)
    hits = [f for f in fnd if f["law"] == "P3"]
    assert hits
    assert hits[0]["members"] == 3
    assert hits[0]["target"] == 4.5
    assert cen["groups_checked"] >= 1 and cen["cliques_computed"] >= 1


def test_p4_reports_the_largest_mutual_subset():
    adv = [f for f in full(BAND)[0] if f["law"] == "P4"]
    assert adv and "/" in adv[0]["coverage"]


def test_uniform_group_emits_no_band_findings():
    assert not ({"P3", "P4"} & lawset({"bg": "#ffffff", "a": "#111111",
                                       "b": "#222222", "c": "#333333"}))


def test_max_clique_is_exact_small():
    k4 = {n: {m for m in "abcd" if m != n} for n in "abcd"}
    assert len(cli.max_clique(k4, list("abcd"))) == 4
    cycle = {"a": {"b", "d"}, "b": {"a", "c"}, "c": {"b", "d"}, "d": {"a", "c"}}
    assert len(cli.max_clique(cycle, list("abcd"))) == 2
    assert len(cli.max_clique({}, [])) == 0


# --------------------------------------------------------------------------
# P5 / P6 / P7 — remediation safety
# --------------------------------------------------------------------------

def test_p5_whipsaw_when_a_fix_sinks_a_passing_pair():
    fnd, cen, _, _ = full({"bg": "#1b1b1b", "panel": "#f2f2f2",
                           "muted": "#6b6b6b"})
    assert "P5" in {f["law"] for f in fnd}
    assert cen["whipsaw_pairs"] >= 1


def test_p6_refuses_to_invent_an_unreachable_value():
    fnd, cen, _, plan = full({"bg": "#808080", "fg": "#8a8a8a"}, role="aaa")
    assert "P6" in {f["law"] for f in fnd}
    assert cen["fixes_blocked"] >= 1
    blocked = [p for p in plan if p.get("method") == "backdrop_ceiling"]
    assert blocked and all("to" not in p for p in blocked)
    assert 1.0 <= blocked[0]["ceiling"] <= 21.0


def test_nearest_fix_holds_hue_and_meets_target():
    fx, val, meth = cli.nearest_fix(cli.parse_any("#777777"),
                                    cli.parse_any("#111111"), 4.5)
    assert meth == "lightness" and val >= 4.5 - 1e-6
    a = cli.srgb_to_oklab(cli.parse_any(fx))
    b = cli.srgb_to_oklab(cli.parse_any("#777777"))
    assert abs(a[1] - b[1]) < 0.06 and abs(a[2] - b[2]) < 0.06


def test_nearest_fix_returns_none_when_backdrop_is_the_ceiling():
    fx, ceil, meth = cli.nearest_fix(cli.parse_any("#808080"),
                                     cli.parse_any("#808080"), 7.0)
    assert fx is None and meth == "backdrop_ceiling"
    assert 1.0 <= ceil <= 21.0


def test_p7_names_the_highest_yield_single_edit():
    fnd, _, _, _ = full(HUB, no_cartesian=True)
    hubs = [f for f in fnd if f["law"] == "P7"]
    assert hubs and hubs[0]["clears"] >= 2
    assert hubs[0]["token"] == "mut"


# --------------------------------------------------------------------------
# P8 — fail closed
# --------------------------------------------------------------------------

def test_p8_unparseable_token_is_never_counted_as_passing():
    fnd, cen, _, _ = full({"colors": [
        {"name": "fg", "hex": "color-mix(in oklab, red, blue)"},
        {"name": "bg", "hex": "#ffffff"}]})
    assert any(f["law"] == "P8" and f["why"] == "unparseable_color" for f in fnd)
    assert cen["ungradeable_tokens"] == 1


def test_p8_pair_naming_an_absent_token_is_a_finding_not_a_row():
    fnd, _, rows, _ = full({"colors": [{"name": "fg", "hex": "#111111"},
                                       {"name": "bg", "hex": "#eeeeee"}],
                            "pairs": [{"fg": "fg", "bg": "nope"}]})
    assert any(f["law"] == "P8" and f["token"] == "nope" for f in fnd)
    assert all(r["bg"] != "nope" for r in rows)


def test_p8_dangling_dtcg_reference():
    assert any(f["law"] == "P8" and f["why"] == "unresolved_reference"
               for f in full({"color": {"gone": {"$value": "{color.missing}"}}}
                             )[0])


def test_declared_pass_pair_that_paints_fail_is_reported_not_hidden():
    _, _, rows, _ = full({"bg": "#ffffff", "ink": "#000000",
                          "ghost": {"hex": "#0000001a", "over": "bg"}})
    ghost = [r for r in rows if r["fg"] == "ghost"][0]
    assert ghost["verdict"] == "fail", "painted truth governs, not declared"


# --------------------------------------------------------------------------
# schema shapes accepted
# --------------------------------------------------------------------------

def test_flat_shape_key_is_the_token_name():
    assert cli.load_doc(Path("a.json"), '{"#111": "#eee"}').n_tokens() == 1
    d = cli.load_doc(Path("a.json"), '{"fg": "#111111", "bg": "#eeeeee"}')
    assert d.shape == "flat" and d.n_tokens() == 2


def test_named_theme_blocks_are_graded_separately():
    fnd, cen, rows, _ = full({"light": {"bg": "#ffffff", "fg": "#111111"},
                              "dark": {"bg": "#111111", "fg": "#111111"}})
    assert cen["themes"] == 2
    assert len({r["theme"] for r in rows}) == 2
    assert any(r["theme"] == "dark" and r["verdict"] == "fail" for r in rows)
    assert any(r["theme"] == "light" and r["verdict"] == "pass" for r in rows)


def test_colors_array_series_and_layers():
    d = cli.load_doc(Path("a.json"), json.dumps(
        {"colors": [{"name": "fg", "hex": "#111111"}, "#eeeeee"]}))
    assert d.n_tokens() == 2 and d.shape == "palette_array"
    e = cli.load_doc(Path("b.json"), json.dumps({"series": ["#111111", "#222222"]}))
    assert e.n_tokens() == 2
    f = cli.load_doc(Path("c.json"), json.dumps({
        "canvas": "#ffffff", "label": {"hex": "#111111"},
        "layers": [{"name": "chip", "color": "#00000040", "over": "canvas"}]}))
    assert f.n_tokens() == 3


def test_declared_stacks_produce_pairs_and_are_counted():
    _, cen, rows, _ = full({"canvas": "#ffffff", "label": {"hex": "#111111"},
                            "layers": [{"name": "chip", "color": "#00000040",
                                        "over": "canvas"}],
                            "stacks": [{"name": "btn", "fg": "label",
                                        "layers": ["chip", "canvas"]}]})
    assert cen["stacks_declared"] >= 1
    assert any(r["fg"] == "label" and r["bg"] == "canvas" for r in rows)


def test_explicit_pairs_are_graded_with_their_own_role():
    payload = {"colors": [{"name": "fg", "hex": "#111111"},
                          {"name": "bg", "hex": "#eeeeee"}],
               "pairs": [{"fg": "fg", "bg": "bg", "role": "large"}]}
    _, _, rows, _ = full(payload)
    ex = [r for r in rows if r["source"] == "explicit"]
    assert ex and ex[0]["target"] == 3.0 and ex[0]["role"] == "large"


def test_cartesian_expansion_can_be_disabled():
    payload = {"a": "#111111", "b": "#222222", "c": "#cccccc"}
    assert len(full(payload)[2]) == 6          # 3 tokens, all ordered pairs
    assert len(full(payload, no_cartesian=True)[2]) == 0


def test_max_pairs_caps_the_matrix():
    payload = {"bg": "#000000", "ink": "#111111", "muted": "#222222",
               "link": "#333333"}
    assert len(full(payload)[2]) == 3
    assert len(full(payload, max_pairs=2)[2]) == 2


# --------------------------------------------------------------------------
# thresholds, roles, exit ladder
# --------------------------------------------------------------------------

def test_role_targets():
    cfg = cli.Cfg(4.5, 3.0, 7.0)
    assert cfg.target("") == (4.5, "normal")
    assert cfg.target("large") == (3.0, "large")
    assert cfg.target("icon") == (3.0, "ui")
    assert cfg.target("aaa") == (7.0, "aaa")


def test_threshold_moves_a_law_not_just_a_row(tmp_path):
    f = write_palette(tmp_path, "band.json", BAND)
    rep, _ = jsonrun(tmp_path, "--file", str(f), expect=1)
    assert rep["counts"]["P3"] >= 1
    assert rep["summary"]["exit"] == 1
    rep2, _ = jsonrun(tmp_path, "--file", str(f), "--aa", "1.0", expect=0)
    assert rep2["counts"]["P3"] == 0
    assert rep2["summary"]["verdict"] == "clean"


def test_advisory_only_is_rc0_until_strict(tmp_path):
    f = write_palette(tmp_path, "hub.json", HUB)
    rep, _ = jsonrun(tmp_path, "--file", str(f), "--no-cartesian", expect=0)
    assert rep["counts"]["P7"] >= 1 and rep["summary"]["verdict"] == "clean"
    run("--file", str(f), "--no-cartesian", "--strict-advisories", expect=1)


def test_no_input_is_rc2():
    run(expect=2)


def test_malformed_json_is_input_law_not_a_crash(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text("{ this is not json", encoding="utf-8")
    rep, p = jsonrun(tmp_path, "--file", str(f), expect=2)
    assert rep is not None and rep["files"] == []
    assert any(n["code"] == "input" for n in rep["scan_notes"])
    assert "INPUT" in p.stderr


def test_boundary_violation_is_rc3():
    p = run("--file", "/home/jonathon/ZWork/nope.json")
    assert p.returncode == 3, p.stdout + p.stderr


def test_version_explain_and_self_test():
    assert "1.0.0" in run("--version", expect=0).stdout
    ex = run("--explain", "P2", expect=0).stdout
    assert "non_transitive_band" in ex and "not transitive" in ex
    assert run("--explain", "nonsense", expect=2).returncode == 2
    assert "P8" in run("--explain", "ALL", expect=0).stdout
    assert run("--self-test", expect=0).stdout.strip().endswith("passed")


# --------------------------------------------------------------------------
# output contract
# --------------------------------------------------------------------------

def test_top_caps_findings_and_says_so(tmp_path):
    f = write_palette(tmp_path, "p.json",
                      {"colors": [{"name": f"x{i}", "hex": "var(--a)"}
                                  for i in range(6)],
                       "pairs": [{"fg": "x0", "bg": f"x{i}"}
                                 for i in range(1, 6)]})
    rep, _ = jsonrun(tmp_path, "--file", str(f), "--top", "2", expect=1)
    assert len(rep["findings"]) <= 2
    assert rep["census"]["hidden"] >= 1


def test_markdown_report_sections(tmp_path):
    f = write_palette(tmp_path, "p.json", {"bg": "#ffffff", "fg": "#777777"})
    run("--quiet", "--md-out", str(tmp_path / "r.md"), "--file", str(f))
    md = (tmp_path / "r.md").read_text(encoding="utf-8")
    for sec in ("## Verdict", "## Laws", "## Remediation plan", "## Pair matrix",
                "## Next actions", "## Not this tool"):
        assert sec in md, sec
    for law in cli.LAW_ORDER:
        assert f"`{cli.LAW_CODE[law]}`" in md, law
    assert "read-only" in md.lower()


def test_reports_label_files_cwd_relatively_never_absolutely(tmp_path):
    f = write_palette(tmp_path, "p.json", {"bg": "#ffffff", "fg": "#777777"})
    rep, _ = jsonrun(tmp_path, "--file", str(f), "--json", expect=0)
    blob = json.dumps(rep, sort_keys=True)
    assert "jonathon" not in blob, "home directory must not leak"
    assert str(f) not in blob
    assert rep["files"][0]["file"] == f"{tmp_path.name}/p.json"


def test_lan_literals_are_refused_and_never_echoed(tmp_path):
    leaky = tmp_path / "l.json"
    leaky.write_text('{"bg":"#ffffff","note":"host 192.168.1.20"}',
                     encoding="utf-8")
    p = run("--quiet", "--file", str(leaky))
    assert p.returncode == 3
    assert "192.168.1.20" not in p.stdout + p.stderr
    assert "ip-" in p.stderr, "the redaction tag must be present"


def test_banned_vocabulary_is_refused(tmp_path):
    bad = tmp_path / "porn-theme.json"
    bad.write_text('{"bg":"#ffffff","fg":"#111111"}', encoding="utf-8")
    p = run("--quiet", "--file", str(bad))
    assert p.returncode == 3


def test_two_runs_are_byte_identical(tmp_path):
    f = write_palette(tmp_path, "p.json",
                      {"bg": "#ffffff", "fg": "#777777",
                       "ghost": {"hex": "#00000040", "over": "bg"}})
    outs = []
    for i in range(2):
        j = tmp_path / f"a{i}.json"
        m = tmp_path / f"a{i}.md"
        p = run("--quiet", "--file", str(f), "--json-out", str(j),
                "--md-out", str(m))
        assert p.returncode == 1, p.stderr
        d = json.loads(j.read_text(encoding="utf-8"))
        d.pop("generated_at_utc", None)
        d.pop("runtime_s", None)
        d["summary"].pop("generated_at_utc", None)
        d["summary"].pop("runtime_s", None)
        mtxt = re.sub(r"\d+\.\d+s", "0.000s", m.read_text(encoding="utf-8"))
        outs.append((json.dumps(d, sort_keys=True, indent=2), mtxt))
    assert outs[0] == outs[1], "output must be deterministic"


def test_skip_dirs_are_respected(tmp_path):
    (tmp_path / "node_modules").mkdir()
    write_palette(tmp_path / "node_modules", "x.json",
                  {"bg": "#ffffff", "fg": "#111111"})
    write_palette(tmp_path, "ok.json", {"bg": "#ffffff", "fg": "#111111"})
    rep, _ = jsonrun(tmp_path.parent, "--root", str(tmp_path), expect=0)
    assert rep["census"]["files"] == 1
    assert rep["files"][0]["file"].endswith("/ok.json")


def test_include_and_exclude_globs(tmp_path):
    write_palette(tmp_path, "a_theme.json", {"bg": "#ffffff", "fg": "#111111"})
    write_palette(tmp_path, "b_data.json", {"bg": "#ffffff", "fg": "#111111"})
    rep, _ = jsonrun(tmp_path, "--root", str(tmp_path), "--include", "*theme*",
                     expect=0)
    assert [x["file"] for x in rep["files"]] == [f"{tmp_path.name}/a_theme.json"]
    rep2, _ = jsonrun(tmp_path, "--root", str(tmp_path), "--exclude", "*data*",
                      expect=0)
    assert [x["file"] for x in rep2["files"]] == [f"{tmp_path.name}/a_theme.json"]


def test_own_report_target_is_never_reingested(tmp_path):
    """Run twice over the same tree: run one's report must not become run
    two's palette (self-ingestion invented phantom P8 findings)."""
    write_palette(tmp_path, "p.json", {"bg": "#ffffff", "fg": "#111111"})
    out = tmp_path / "report.json"
    run("--root", str(tmp_path), "--quiet", "--json-out", str(out), expect=0)
    run("--root", str(tmp_path), "--quiet", "--json-out", str(out), expect=0)
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert [x["file"] for x in rep["files"]] == [f"{tmp_path.name}/p.json"]
    assert any(n["code"] == "self_output" for n in rep["scan_notes"])
    assert rep["summary"]["verdict"] == "clean"


def test_dogfood_inputs_in_tools(tmp_path):
    """The real example files must produce law findings, not a crash."""
    src = ROOT / "tools" / "chart_palette_examples" / "defective.json"
    rep, _ = jsonrun(tmp_path, "--file", str(src), expect=1)
    assert rep["counts"]["P8"] >= 1
    repair = ROOT / "tools" / "palette_contrast_repair_example.json"
    rep2, _ = jsonrun(tmp_path, "--file", str(repair), expect=1)
    assert rep2["counts"]["P3"] >= 1
    every = ROOT / "tools" / "palette_pair_matrix_example.json"
    rep3, _ = jsonrun(tmp_path, "--file", str(every), expect=1)
    fired = {k for k, v in rep3["counts"].items() if v}
    assert fired == set(cli.LAW_ORDER), sorted(fired)


def test_no_repo_file_prints_secrets(tmp_path):
    f = write_palette(tmp_path, "p.json", {"bg": "#ffffff", "fg": "#777777"})
    low = run("--file", str(f)).stdout.lower()
    for tok in ("secret", "apikey", "api_key", "password"):
        assert tok not in low, tok


def test_cli_is_stdlib_only_and_delegates_ratio_math():
    src = Path(CLI_PATH).read_text(encoding="utf-8")
    for mod in ("import requests", "import numpy", "import playwright",
                "import PIL", "import subprocess"):
        assert mod not in src, f"{mod} breaks the offline stdlib contract"
    assert "dark_contrast_remediation_cli" in src, \
        "ratio math stays delegated to the W104 oracle"
