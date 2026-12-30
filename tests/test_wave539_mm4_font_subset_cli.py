"""W539 mm4 — tests for scripts/port_font_subset_cli.py.

Offline, tmp_path synthetic JSON fixtures only, no network/clock/site reads.
Each test names the law or rc contract it pins. Run:
  cd l3-portfolio/ai-eval-portfolio && python3 -m pytest \
      tests/test_wave539_mm4_font_subset_cli.py -q -p no:cacheprovider
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import port_font_subset_cli as pfs  # noqa: E402

CLI = REPO / "scripts" / "port_font_subset_cli.py"


def clean_model():
    """A fully legal declared font model: two subset faces, both used,
    one preload with the web.dev crossorigin contract, and the site's real
    --sans system stack (local fallbacks + generic terminal)."""
    return {
        "fonts": [
            {"family": "Inter", "kind": "web",
             "faces": [{"weight": 400, "style": "normal", "file": "inter-400.woff2"},
                       {"weight": 700, "style": "normal", "file": "inter-700.woff2"}]},
        ],
        "used_weights": [400, 700],
        "preloads": [{"href": "inter-400.woff2", "as": "font", "crossorigin": True}],
        "stacks": [{"name": "--sans",
                    "list": ["-apple-system", "BlinkMacSystemFont", "Segoe UI",
                             "Inter", "Roboto", "system-ui", "sans-serif"],
                    "font_display": "swap"}],
        "pages": [{"stack_refs": ["--sans"]}],
    }


def laws(model):
    findings, _ = pfs.audit(model)
    return sorted(f["law"] for f in findings)


def run_cli(args, expect_rc=None):
    p = subprocess.run([sys.executable, str(CLI)] + args,
                       capture_output=True, text=True)
    if expect_rc is not None:
        assert p.returncode == expect_rc, (p.returncode, p.stdout[-400:], p.stderr[-400:])
    return p


# --------------------------------------------------------------- clean model
def test_clean_fixture_raises_nothing():
    assert laws(clean_model()) == []


def test_rc0_clean_and_rc1_with_errors(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(clean_model()), encoding="utf-8")
    run_cli(["--fixture", str(good), "--quiet"], expect_rc=0)
    bad = clean_model()
    bad["used_weights"] = [400, 700, 650]
    b = tmp_path / "bad.json"
    b.write_text(json.dumps(bad), encoding="utf-8")
    p = run_cli(["--fixture", str(b), "--quiet"], expect_rc=1)
    # --json payload separates errors from advisories
    p2 = run_cli(["--fixture", str(b), "--json"], expect_rc=1)
    payload = json.loads(p2.stdout)
    assert payload["schema"] == pfs.SCHEMA
    assert [x["law"] for x in payload["findings"]] == ["W1"]
    assert [x["law"] for x in payload["advisories"]] == ["A1"]


def test_rc2_on_unreadable_and_invalid_json(tmp_path):
    run_cli(["--fixture", str(tmp_path / "nope.json"), "--quiet"], expect_rc=2)
    junk = tmp_path / "junk.json"
    junk.write_text("{not json", encoding="utf-8")
    run_cli(["--fixture", str(junk), "--quiet"], expect_rc=2)
    arr = tmp_path / "arr.json"
    arr.write_text("[1,2]", encoding="utf-8")
    run_cli(["--fixture", str(arr), "--quiet"], expect_rc=2)


def test_missing_fixture_arg_is_rc2(tmp_path):
    run_cli([], expect_rc=2)


# ---------------------------------------------------------------- weight laws
def test_w1_uncovered_used_weight_and_a1_near_miss():
    m = clean_model()
    m["used_weights"] = [400, 700, 650]
    assert laws(m) == ["A1", "W1"]


def test_zero_webfont_system_stack_is_clean():
    """The real site case: zero-CDN, no @font-face, only system families.
    Weight coverage is a webfont law, so a system-only model must stay clean."""
    m = {"fonts": [], "used_weights": [400, 700], "preloads": [],
         "stacks": [{"name": "--sans",
                     "list": ["-apple-system", "BlinkMacSystemFont", "Segoe UI",
                              "Inter", "Roboto", "system-ui", "sans-serif"]}],
         "pages": [{"stack_refs": ["--sans"]}]}
    assert laws(m) == []



def test_w2_shipped_face_never_used():
    m = clean_model()
    m["fonts"][0]["faces"].append({"weight": 900, "file": "inter-900.woff2"})
    got = pfs.audit(m)[0]
    w2 = [x for x in got if x["law"] == "W2"]
    assert len(w2) == 1 and w2[0]["target"] == "inter:900"


def test_w3_static_face_inside_variable_range():
    m = clean_model()
    m["fonts"].append({"family": "InterVar", "kind": "variable",
                       "weight_range": [300, 700],
                       "faces": [{"weight": 400, "file": "intervar-400.woff2"}]})
    got = pfs.audit(m)[0]
    assert [x["law"] for x in got if x["level"] == "E"] == ["W3"]


def test_variable_range_alone_covers_used_weights():
    m = clean_model()
    m["fonts"] = [{"family": "InterVar", "kind": "variable",
                   "weight_range": [100, 900], "faces": []}]
    m["used_weights"] = [400, 650, 700]
    m["preloads"] = []
    m["stacks"][0]["list"] = ["InterVar", "-apple-system", "sans-serif"]
    assert laws(m) == []


# ---------------------------------------------------------------- preload laws
def test_p1_and_p2_bad_preload_contract():
    m = clean_model()
    m["preloads"] = [{"href": "inter-400.woff2", "as": "style", "crossorigin": False}]
    got = laws(m)
    assert "P1" in got and "P2" in got


def test_p3_orphan_preload():
    m = clean_model()
    m["preloads"].append({"href": "ghost.woff2", "as": "font", "crossorigin": True})
    assert "P3" in laws(m)


def test_p4_duplicate_preload():
    m = clean_model()
    m["preloads"] = [
        {"href": "inter-400.woff2", "as": "font", "crossorigin": True},
        {"href": "inter-400.woff2", "as": "font", "crossorigin": True},
    ]
    assert "P4" in laws(m)


def test_p5_three_preloads_one_family():
    m = clean_model()
    m["preloads"] = [
        {"href": "inter-400.woff2", "as": "font", "crossorigin": True},
        {"href": "inter-700.woff2", "as": "font", "crossorigin": True},
        {"href": "sub/inter-400.woff2", "as": "font", "crossorigin": True},
    ]
    assert "P5" in laws(m)


def test_a2_preload_type_mismatch():
    m = clean_model()
    m["preloads"] = [{"href": "inter-400.woff2", "as": "font", "crossorigin": True,
                      "type": "font/woff"}]
    got = [x["law"] for x in pfs.audit(m)[0] if x["level"] == "A"]
    assert got == ["A2"]


def test_strict_advisory_moves_rc():
    m = clean_model()
    m["stacks"][0]["font_display"] = "block"
    p = tmp = None
    import tempfile, os
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "a3.json"
        f.write_text(json.dumps(m), encoding="utf-8")
        run_cli(["--fixture", str(f), "--quiet"], expect_rc=0)
        run_cli(["--fixture", str(f), "--quiet", "--strict"], expect_rc=1)


# ----------------------------------------------------------------- stack laws
def test_s1_missing_generic_terminal():
    m = clean_model()
    m["stacks"][0]["list"] = ["Inter", "Roboto"]
    assert "S1" in laws(m)


def test_s2_no_local_fallback_before_generic():
    m = clean_model()
    m["stacks"][0]["list"] = ["Inter", "sans-serif"]
    got = [x["law"] for x in pfs.audit(m)[0] if x["level"] == "E"]
    assert got == ["S2"]  # S1 clean: generic terminal present


def test_s3_undeclared_family_in_webfont_stack():
    m = clean_model()
    m["stacks"][0]["list"] = ["Inter", "Foo Sans", "Roboto", "sans-serif"]
    got = [x for x in pfs.audit(m)[0] if x["law"] == "S3"]
    assert len(got) == 1 and "foo sans" in got[0]["target"]


def test_pure_system_stack_stays_clean():
    m = clean_model()
    m["stacks"].append({"name": "--mono",
                        "list": ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"]})
    assert laws(m) == []


# -------------------------------------------------------------------- output
def test_out_writes_markdown_report(tmp_path):
    m = clean_model()
    m["used_weights"] = [400, 650]
    fx = tmp_path / "m.json"
    fx.write_text(json.dumps(m), encoding="utf-8")
    rep = tmp_path / "sub/reports/font.md"
    run_cli(["--fixture", str(fx), "--out", str(rep), "--quiet"], expect_rc=1)
    txt = rep.read_text(encoding="utf-8")
    assert pfs.SCHEMA in txt and "`W1`" in txt and "Advisories" in txt
