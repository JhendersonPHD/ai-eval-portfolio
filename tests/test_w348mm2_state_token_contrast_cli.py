"""W348 offline tests: tools/state_token_contrast_cli.py.

State-aware design-token WCAG contrast auditor. tmp_path JSON fixtures only —
no network, no browser, no clock, no shared state.

Laws: S1 text_below_sc143 (error), S2 nontext_below_sc1411 (error),
S3 state_contrast_regression (error), A1 aaa_miss (advisory),
A2 hover_supplemental (advisory); E1 inactive_exempt (never a finding).
rc: 0 clean | 1 unreadable/absent input | 2 findings / vacuous scope / strict.
"""
import atexit
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "state_token_contrast_cli.py"

# One tiny per-process scratch dir for the single-file fixtures; the
# directory-scan and output-file tests use pytest's own tmp_path.
_TMP = Path(tempfile.mkdtemp(prefix="w348-state-contrast-"))
atexit.register(shutil.rmtree, _TMP, True)
_SEQ = iter(range(1 << 30))


def write(tmp_path, data, name=None):
    """Write one fixture. The default name is unique per call so two tests
    can never read each other's file."""
    p = tmp_path / (name or f"tokens-{next(_SEQ)}.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data), encoding="utf-8")
    return p

_spec = importlib.util.spec_from_file_location("stc", CLI)
assert _spec and _spec.loader
stc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stc)


def run(*args):
    return subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        capture_output=True, text=True, timeout=120,
    )


def comp(name, **states):
    return {"name": name, "states": states}


def audit(tmp_path, components, tokens=None, surface="#ffffff",
          name="tokens.json"):
    data = {"components": components}
    if tokens is not None:
        data["tokens"] = tokens
    if surface is not None:
        data["surface"] = surface
    return write(tmp_path, data, name)


def findings_of(path, *extra):
    r = run(path, "--json", *extra)
    assert r.returncode in (0, 2), r.stderr
    return json.loads(r.stdout), r.returncode


def laws(doc):
    return sorted(f["law"] for f in doc["findings"])


def errors(doc):
    return [f for f in doc["findings"] if f["severity"] == "error"]


# --- arithmetic -------------------------------------------------------------
def test_luminance_and_ratio_match_wcag_reference_values():
    black, white = stc.parse_color("#000000"), stc.parse_color("#ffffff")
    assert stc.luminance(black) == 0.0
    assert abs(stc.luminance(white) - 1.0) < 1e-12
    assert abs(stc.contrast(black, white) - 21.0) < 1e-9
    # #767676 on white is the canonical 4.54:1 AA boundary case
    grey = stc.parse_color("#767676")
    assert abs(stc.contrast(grey, white) - 4.54) < 0.01
    # symmetric
    assert stc.contrast(grey, white) == stc.contrast(white, grey)


def test_threshold_comparison_is_unrounded():
    """SC 1.4.3: 4.499:1 does NOT meet 4.5:1 — no rounding."""
    assert stc.contrast(stc.parse_color("#767676"),
                        stc.parse_color("#ffffff")) > 4.5
    # no pure grey on white lands inside (4.495, 4.5); #9d629d does (4.4991)
    fg, bg = stc.parse_color("#9d629d"), stc.parse_color("#ffffff")
    r = stc.contrast(fg, bg)
    assert 4.499 < r < 4.5
    assert round(r, 2) == 4.5, "displays as 4.50 but must still fail"
    p = audit(_TMP, [comp("g", default={"fg": "#9d629d",
                                               "bg": "#ffffff"})])
    doc, rc = findings_of(p)
    assert "S1" in laws(doc), "4.499:1 must not be rounded up to a pass"
    assert rc == 2


def test_large_text_uses_3_to_1_and_24px_boundary():
    # #8f8f8f on white = 3.23:1 — clears the 3:1 large bar, misses 4.5:1
    c = [comp("h", default={"fg": "#8f8f8f", "bg": "#ffffff", "size": 24},
              small={"fg": "#8f8f8f", "bg": "#ffffff", "size": 23.9})]
    doc, _ = findings_of(audit(_TMP, c))
    by_state = {f["state"]: f for f in doc["findings"] if f["law"] == "S1"}
    assert "default" not in by_state, "24px is large scale: 3:1 applies"
    assert by_state["small"]["threshold"] == 4.5
    assert doc["census"]["large_text_pairs"] == 1


def test_bold_14pt_is_large_but_only_when_bold():
    c = [comp("b", bold={"fg": "#949494", "bg": "#ffffff", "size": 18.66,
                         "bold": True},
              regular={"fg": "#949494", "bg": "#ffffff", "size": 18.66})]
    doc, _ = findings_of(audit(_TMP, c))
    assert doc["census"]["large_text_pairs"] == 1
    assert [f["state"] for f in doc["findings"] if f["law"] == "S1"] == \
        ["regular"]


# --- S1 / S2 / S3 -----------------------------------------------------------
def test_s1_fires_on_active_hover_text():
    c = [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
              hover={"fg": "#ffffff", "bg": "#a8c7fa"})]
    doc, rc = findings_of(audit(_TMP, c))
    s1 = [f for f in doc["findings"] if f["law"] == "S1"]
    assert len(s1) == 1 and s1[0]["state"] == "hover"
    assert s1[0]["threshold"] == 4.5
    assert rc == 2


def test_s3_only_when_default_complies():
    c = [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
              hover={"fg": "#ffffff", "bg": "#a8c7fa"}),
         comp("both-bad", default={"fg": "#ffffff", "bg": "#a8c7fa"},
              hover={"fg": "#ffffff", "bg": "#b8d0fb"})]
    doc, _ = findings_of(audit(_TMP, c))
    s3 = [f for f in doc["findings"] if f["law"] == "S3"]
    assert [f["component"] for f in s3] == ["btn"]
    assert s3[0]["default_ratio"] > 4.5


def test_s3_is_order_independent():
    """JSON key order must not change the verdict (two-pass measurement)."""
    a = comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
             active={"fg": "#ffffff", "bg": "#a8c7fa"})
    b = comp("btn", active={"fg": "#ffffff", "bg": "#a8c7fa"},
             default={"fg": "#ffffff", "bg": "#0b57d0"})
    da, _ = findings_of(audit(_TMP, [a]))
    db, _ = findings_of(audit(_TMP, [b]))
    assert laws(da) == laws(db)
    assert "S3" in laws(da)


def test_s2_outline_is_adjacent_to_surface_not_own_background():
    """SC 1.4.11: an outline drawn OUTSIDE the component is adjacent to the
    surface it sits on, not to the component's own background."""
    c = [comp("field", default={"fg": "#202124", "bg": "#f1f3f4",
                                "outline": "#e8eaed"})]
    doc, _ = findings_of(audit(_TMP, c, surface="#ffffff"))
    s2 = [f for f in doc["findings"] if f["law"] == "S2"]
    assert len(s2) == 1
    assert s2[0]["bg"] == "#ffffff", "outline judged against the page surface"
    assert s2[0]["threshold"] == 3.0


def test_s2_inner_indicator_is_adjacent_to_own_background():
    """The check in a checkbox / thumb of a slider is adjacent to another part
    of the same component — its own background."""
    c = [comp("checkbox", default={"fg": "#202124", "bg": "#ffffff",
                                   "check": "#e8eaed"})]
    doc, _ = findings_of(audit(_TMP, c, surface="#000000"))
    s2 = [f for f in doc["findings"] if f["law"] == "S2"]
    assert len(s2) == 1
    assert s2[0]["bg"] == "#ffffff", "inner indicator judged against own bg"


def test_explicit_adjacent_key_overrides_the_default():
    c = [comp("f", default={"fg": "#202124", "bg": "#ffffff",
                            "outline": "#e8eaed", "adjacent": "#000000"})]
    doc, _ = findings_of(audit(_TMP, c, surface="#ffffff"))
    s2 = [f for f in doc["findings"] if f["law"] == "S2"]
    assert s2 == [] or s2[0]["bg"] != "#ffffff"


# --- exemptions -------------------------------------------------------------
def test_disabled_state_is_exempt_never_a_finding():
    c = [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
              disabled={"fg": "#9aa0a6", "bg": "#e8eaed"})]
    doc, rc = findings_of(audit(_TMP, c))
    assert [f["law"] for f in doc["findings"]] == ["A1"], \
        "only the default state's AAA miss may appear"
    assert rc == 0, "an exempt disabled state must not fail the audit"
    assert doc["summary"]["exemptions"] == 1
    ex = doc["exemptions"][0]
    assert ex["law"] == "E1" and ex["reason"] == "inactive_exempt"
    assert ex["state"] == "disabled"
    assert "EXEMPT" in ex["message"]


def test_disabled_flag_marks_a_custom_state_name_inactive():
    c = [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
              loading={"fg": "#9aa0a6", "bg": "#e8eaed", "disabled": True})]
    doc, rc = findings_of(audit(_TMP, c))
    assert rc == 0 and [f["law"] for f in doc["findings"]] == ["A1"]
    assert doc["census"]["inactive_states"] == 1
    assert doc["exemptions"][0]["state"] == "loading"


def test_inactive_state_still_gets_no_aaa_advisory():
    c = [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
              inactive={"fg": "#ffffff", "bg": "#0b57d0"})]
    doc, _ = findings_of(audit(_TMP, c))
    assert [f["law"] for f in doc["findings"]] == ["A1"], \
        "the inactive state's own AAA miss is not reported"
    assert doc["exemptions"] == [], \
        "a COMPLIANT inactive pair is not an exemption"
    assert doc["census"]["inactive_pairs"] == 1


# --- advisories -------------------------------------------------------------
def test_a1_aaa_miss_is_advisory_and_not_fatal():
    c = [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"})]
    p = audit(_TMP, c)
    doc, rc = findings_of(p)
    assert rc == 0
    assert laws(doc) == ["A1"]
    _, rc2 = findings_of(p, "--strict-advisories")
    assert rc2 == 2, "--strict-advisories promotes advisories to rc 2"


def test_a2_reports_hover_as_supplemental_not_a_state_vs_state_failure():
    """SC 1.4.11 explicitly does NOT require hover to contrast with default."""
    # both states clear AAA, so A2 is the ONLY finding
    c = [comp("btn", default={"fg": "#000000", "bg": "#ffffff"},
              hover={"fg": "#ffffff", "bg": "#000000"})]
    doc, rc = findings_of(audit(_TMP, c))
    assert rc == 0, "a compliant hover that merely differs from default is fine"
    assert laws(doc) == ["A2"]
    assert "need NOT contrast" in doc["findings"][0]["message"]
    assert doc["findings"][0]["state"] == "hover"


# --- tokens -----------------------------------------------------------------
def test_token_refs_resolve_through_dollar_value():
    tokens = {"color": {"brand": {"600": {"$value": "#0b57d0"}}}}
    c = [comp("btn", default={"fg": "#ffffff", "bg": "{color.brand.600}"})]
    doc, _ = findings_of(audit(_TMP, c, tokens=tokens))
    assert doc["census"]["token_refs_resolved"] >= 1
    assert errors(doc) == []


def test_nested_ref_chain_resolves():
    tokens = {"a": {"$value": "{b}"}, "b": {"$value": "#ffffff"}}
    c = [comp("t", default={"fg": "#000000", "bg": "{a}"})]
    doc, rc = findings_of(audit(_TMP, c, tokens=tokens))
    assert rc == 0 and errors(doc) == []


def test_unresolved_ref_and_cycle_are_counted_not_convicted():
    tokens = {"loop": {"$value": "{loop}"}}
    c = [comp("t", default={"fg": "{nope.missing}", "bg": "{loop}"})]
    doc, rc = findings_of(audit(_TMP, c, tokens=tokens))
    assert doc["findings"] == []
    assert rc == 0
    assert doc["census"]["unresolved_refs"] == 1
    assert doc["census"]["ref_cycles"] == 1


def test_unparseable_colour_syntax_is_counted_not_convicted():
    c = [comp("t", default={"fg": "rebeccapurple", "bg": "lab(50% 40 60)"})]
    doc, rc = findings_of(audit(_TMP, c))
    assert doc["findings"] == [] and rc == 0
    assert doc["census"]["unresolvable_colors"] == 2


def test_alpha_is_composited_before_measuring():
    c = [comp("t", default={"fg": "rgba(0,0,0,1)", "bg": "rgba(0,0,0,0)"})]
    doc, _ = findings_of(audit(_TMP, c, surface="#ffffff"))
    assert doc["census"]["alpha_composited_pairs"] == 1
    row = doc["findings"][0] if doc["findings"] else None
    assert row is None or row["bg"] == "#ffffff"


def test_hex_shorthand_and_rgb_forms_agree():
    a = stc.parse_color("#fff")
    b = stc.parse_color("#ffffff")
    c = stc.parse_color("rgb(255,255,255)")
    d = stc.parse_color("rgb(100% 100% 100%)")
    assert a == b == c
    assert d[0] == 255.0


def test_eight_digit_hex_carries_alpha():
    col = stc.parse_color("#00000000")
    assert col is not None and col[3] == 0.0
    assert stc.parse_color("transparent")[3] == 0.0
    assert stc.parse_color("#000000zz") is None
    assert stc.parse_color("rgb(300,0,0)") is None


# --- scope / exit codes -----------------------------------------------------
def test_zero_components_is_vacuous_scope_not_clean():
    r = run(write(_TMP, {"components": []}))
    assert r.returncode == 2
    assert "vacuous" in r.stderr


def test_component_without_states_is_counted_not_convicted():
    p = audit(_TMP, [{"name": "empty"},
                             comp("real", default={"fg": "#000000",
                                                   "bg": "#ffffff"})])
    doc, rc = findings_of(p)
    assert rc == 0
    assert doc["census"]["components"] == 1
    assert doc["census"]["states_without_pairs"] == 1


def test_missing_input_exits_1():
    assert run("/nonexistent/nope.json").returncode == 1
    assert run("/nonexistent/dir").returncode == 1


def test_malformed_json_exits_1(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    assert run(p).returncode == 1


def test_directory_scan_is_recursive_and_sorted(tmp_path):
    write(tmp_path, {"components": [comp("a", default={"fg": "#000000",
                                                       "bg": "#ffffff"})]},
          "one.json")
    (tmp_path / "sub").mkdir()
    write(tmp_path, {"components": [comp("b", default={"fg": "#000000",
                                                       "bg": "#ffffff"})]},
          "sub/two.json")
    doc, rc = findings_of(tmp_path)
    assert rc == 0
    assert doc["census"]["files_scanned"] == 2
    assert doc["census"]["components"] == 2


# --- determinism / outputs --------------------------------------------------
def test_output_is_byte_deterministic(tmp_path):
    p = audit(tmp_path, [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
                              hover={"fg": "#ffffff", "bg": "#a8c7fa"})])
    a, b = run(p, "--json"), run(p, "--json")
    assert a.stdout == b.stdout
    assert run(p).stdout == run(p).stdout


def test_json_schema_shape(tmp_path):
    p = audit(tmp_path, [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
                              hover={"fg": "#ffffff", "bg": "#a8c7fa"},
                              disabled={"fg": "#9aa0a6", "bg": "#e8eaed"})])
    doc, _ = findings_of(p)
    assert doc["schema"] == "l3-portfolio/state-token-contrast/v1"
    assert doc["wave"] == 348
    assert set(doc["laws"]) == {"S1", "S2", "S3", "A1", "A2"}
    assert doc["summary"]["exit_code"] == 2
    assert doc["summary"]["errors"] == 2
    assert doc["summary"]["advisories"] == 1
    assert doc["summary"]["law_counts"]["S3:state_contrast_regression"] == 1
    for f in doc["findings"]:
        assert f["severity"] in ("error", "advisory")
        assert f["law"] in doc["laws"]
        assert set(("file", "component", "state", "kind", "fg", "bg",
                    "ratio", "threshold", "law", "severity",
                    "message")) <= set(f)


def test_findings_sorted_by_law_then_component(tmp_path):
    p = audit(tmp_path, [
        comp("z", default={"fg": "#ffffff", "bg": "#0b57d0"},
             hover={"fg": "#ffffff", "bg": "#a8c7fa"}),
        comp("a", default={"fg": "#ffffff", "bg": "#0b57d0"},
             hover={"fg": "#ffffff", "bg": "#a8c7fa"}),
    ])
    doc, _ = findings_of(p)
    rank = {law: i for i, law in enumerate(stc.LAW_ORDER)}
    keys = [(rank[f["law"]], f["component"]) for f in doc["findings"]]
    assert keys == sorted(keys), "errors before advisories, then by component"
    assert doc["findings"][0]["law"] == "S1", "errors lead the report"


def test_md_out_and_json_out_are_written(tmp_path):
    p = audit(tmp_path, [comp("btn", default={"fg": "#ffffff", "bg": "#0b57d0"},
                              hover={"fg": "#ffffff", "bg": "#a8c7fa"})])
    j, m = tmp_path / "o.json", tmp_path / "o.md"
    r = run(p, "--json-out", j, "--md-out", m, "--quiet")
    assert r.returncode == 2
    assert r.stdout == ""
    assert json.loads(j.read_text())["schema"] == \
        "l3-portfolio/state-token-contrast/v1"
    md = m.read_text()
    assert "state_contrast_regression" in md
    assert "Exemptions" not in md
    assert md.rstrip().endswith("rc=2")


def test_version_flag():
    r = run("--version")
    assert r.returncode == 0
    assert "l3-portfolio/state-token-contrast/v1" in r.stdout


def test_no_network_or_clock_imports():
    src = CLI.read_text(encoding="utf-8")
    for banned in ("import socket", "import urllib", "import requests",
                   "import time", "import datetime", "datetime.now",
                   "time.time", "random."):
        assert banned not in src, banned


# --- per-state backdrop ---------------------------------------------------
def test_backdrop_composites_translucent_bg_over_backdrop_not_surface(tmp_path):
    """The bug this exists for: a translucent bg composited over the global
    surface gives a different colour than over the element's real backdrop."""
    p = audit(tmp_path, [comp("pill", default={"fg": "#00ff00",
                                              "bg": "rgba(255,255,255,.6)",
                                              "backdrop": "#000000"})],
              surface="#ffffff")
    doc, _ = findings_of(p)
    row = [f for f in doc["findings"] if f["law"] == "S1"][0]
    assert row["bg"] == "#999999", "rgba(255,255,255,.6) over black"
    assert row["ratio"] == 2.0763
    assert doc["census"]["backdrop_overrides"] == 1
    assert doc["census"]["alpha_composited_pairs"] == 1


def test_backdrop_list_stacks_bottom_layer_first(tmp_path):
    """nav glass over the page, then a ::before sheen — no hand arithmetic."""
    p = audit(tmp_path, [comp("pill", default={
        "fg": "#00ff00", "bg": "rgba(255,255,255,.6)",
        "backdrop": ["#000000", "rgba(255,255,255,.6)"]})], surface="#ffffff")
    doc, _ = findings_of(p)
    row = [f for f in doc["findings"] if f["law"] == "S1"][0]
    # black -> #999999 -> #d6d6d6: the SECOND layer stacks on the first
    assert row["bg"] == "#d6d6d6"
    assert row["ratio"] == 1.0571


def test_backdrop_changes_the_answer_vs_surface_only(tmp_path):
    """Same fixture, backdrop declared vs not: the ratio MUST move. Guards
    against the backdrop key being silently ignored."""
    states = {"default": {"fg": "#00ff00", "bg": "rgba(255,255,255,.6)"}}
    with_bd = audit(tmp_path, [comp("pill", **{
        "default": {**states["default"], "backdrop": "#000000"}})],
        surface="#ffffff", name="with.json")
    without = audit(tmp_path, [comp("pill", **states)], surface="#ffffff",
                    name="without.json")
    a = [f for f in findings_of(with_bd)[0]["findings"] if f["law"] == "S1"][0]
    b = [f for f in findings_of(without)[0]["findings"] if f["law"] == "S1"][0]
    assert (a["bg"], a["ratio"]) == ("#999999", 2.0763)
    assert (b["bg"], b["ratio"]) == ("#ffffff", 1.3722)
    assert a["ratio"] != b["ratio"]


def test_unresolvable_backdrop_leaves_state_unmeasured(tmp_path):
    p = audit(tmp_path, [comp("pill", default={"fg": "#00ff00",
                                              "bg": "rgba(255,255,255,.6)",
                                              "backdrop": "{nope}"})])
    doc, rc = findings_of(p)
    assert doc["findings"] == [], "never convict against a guessed colour"
    cen = doc["census"]
    assert cen["backdrop_overrides"] == 0
    assert cen["unresolved_refs"] == 1, "counted once, not once per pair"


def test_translucent_bg_without_surface_or_backdrop_is_unmeasurable(tmp_path):
    p = audit(tmp_path, [comp("pill", default={"fg": "#00ff00",
                                              "bg": "rgba(255,255,255,.6)"})],
              surface=None)
    doc, rc = findings_of(p)
    assert doc["findings"] == []
    assert doc["census"]["missing_backdrop"] == 1


def test_translucent_backdrop_over_missing_surface_fails_closed(tmp_path):
    """A translucent LAYER over nothing has no determinate colour: the state
    is unmeasured rather than silently composited over white."""
    p = audit(tmp_path, [comp("pill", default={
        "fg": "#00ff00", "bg": "#123456", "backdrop": "rgba(255,255,255,.6)"})],
              surface=None)
    doc, _ = findings_of(p)
    assert doc["findings"] == []
    assert doc["census"]["missing_backdrop"] == 1
    assert doc["census"]["backdrop_overrides"] == 0


def test_outer_indicator_uses_backdrop_as_adjacency(tmp_path):
    """An outline paints OUTSIDE the component, so its SC 1.4.11 partner is
    the surface it sits on — and a per-state backdrop beats that surface."""
    p = audit(tmp_path, [comp("tab", focus={
        "fg": "#ffffff", "bg": "#000000", "outline": "#ff0000",
        "backdrop": "#999999"})], surface="#ffffff")
    doc, _ = findings_of(p)
    row = [f for f in doc["findings"] if f["law"] == "S2"][0]
    assert row["bg"] == "#999999"
    assert row["ratio"] == 1.4035
    assert row["indicator"] == "outline"


def test_inner_indicator_still_uses_own_bg_not_backdrop(tmp_path):
    """A check/thumb INSIDE the component sits on the component's own
    background; the backdrop is behind the whole box, not its partner."""
    p = audit(tmp_path, [comp("check", default={
        "bg": "#999999", "check": "#00ff00", "backdrop": "#000000"})])
    doc, _ = findings_of(p)
    rows = [f for f in doc["findings"] if f["law"] == "S2"]
    assert len(rows) == 1
    row = rows[0]
    assert row["bg"] == "#999999", "judged on the box, not the backdrop"
    assert row["ratio"] == 2.0763
    assert row["indicator"] == "check"


# --- shipped landing fixtures ---------------------------------------------
# These pin the REAL page, not a scratch fixture: if a landing.css token moves
# and a state drops below its bar, the suite fails instead of the site.
DARK_FIX = ROOT / "tools" / "state_token_contrast_landing_dark.json"
LIGHT_FIX = ROOT / "tools" / "state_token_contrast_landing_light.json"


def test_shipped_dark_fixture_has_no_errors():
    doc, rc = findings_of(DARK_FIX)
    assert errors(doc) == [], [f["message"] for f in errors(doc)]
    assert rc == 0, "advisories alone are not fatal (rc 2 needs --strict-advisories)"
    assert doc["census"]["unresolved_refs"] == 0
    assert doc["census"]["unresolvable_colors"] == 0
    assert doc["summary"]["law_counts"]["A2:hover_supplemental"] == 6


def test_shipped_light_fixture_pins_the_two_defects():
    doc, rc = findings_of(LIGHT_FIX)
    bad = {(f["law"], f["component"], f["state"], f["ratio"])
           for f in errors(doc)}
    assert bad == {
        ("S1", "lbtn", "active", 3.6135),
        ("S3", "lbtn", "active", 3.6135),
        ("S2", "ex-search-input", "focus", 1.3265),
    }, sorted(bad)
    assert rc == 2


def test_both_fixtures_together_exempts_only_inactive_owner_link():
    doc = json.loads(run(DARK_FIX, LIGHT_FIX, "--json").stdout)
    ex = [(e["component"], e["state"], os.path.basename(e["file"]))
          for e in doc["exemptions"]]
    assert sorted(ex) == [
        ("owner-link-pending", "aria-disabled",
         "state_token_contrast_landing_dark.json"),
        ("owner-link-pending", "aria-disabled",
         "state_token_contrast_landing_light.json"),
    ]
    assert doc["census"]["inactive_exempt_pairs"] == 2
    assert doc["census"]["backdrop_overrides"] == 18
    assert doc["census"]["missing_backdrop"] == 0, "no state left unmeasured"


def test_committed_reports_match_a_fresh_run(tmp_path):
    """The committed reports are the tool's output, not prose retyped."""
    out_json, out_md = (ROOT / "reports" / "W348-STATE-TOKEN-CONTRAST.json",
                        ROOT / "reports" / "W348-STATE-TOKEN-CONTRAST.md")
    assert out_json.exists() and out_md.exists()
    nj, nm = tmp_path / "n.json", tmp_path / "n.md"
    # cwd + relative paths: the committed report names its inputs relative to
    # the checkout, so a rerun must be invoked the same way.
    r = subprocess.run(
        [sys.executable, str(CLI), str(DARK_FIX.relative_to(ROOT)),
         str(LIGHT_FIX.relative_to(ROOT)),
         "--json-out", str(nj), "--md-out", str(nm), "--quiet"],
        capture_output=True, text=True, timeout=120, cwd=ROOT,
    )
    assert r.returncode == 2, r.stderr

    def strip(doc):
        # the absolute path of the checkout is not part of the finding
        for row in list(doc["findings"]) + list(doc["exemptions"]):
            row["file"] = os.path.basename(row["file"])
        doc.pop("inputs", None)
        return doc

    assert strip(json.loads(nj.read_text())) == strip(json.loads(out_json.read_text()))
    assert nm.read_text() == out_md.read_text()
