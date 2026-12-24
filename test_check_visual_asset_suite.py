"""W110c pins for scripts/check_visual_asset_suite.py.

Six behavioural tests: clean roll-up + determinism + live census trip-wire,
error aggregation into one combined rc, per-member gate forwarding, --member
subsetting of rc semantics, SFW fail-closed (nothing written, no token echo),
and the child-invocation error taxonomy. Site fixtures are tmp_path only;
the live-site block reads the shipped tree.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI = HERE / "scripts" / "check_visual_asset_suite.py"
SITE = HERE / "site"

PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)
ICO = b"\x00\x00\x01\x00" + b"\x00" * 40


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_visual_asset_suite_w110c", CLI)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


imp = _load()


def run(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), *argv],
        capture_output=True, text=True)


def jrun(root: Path, *argv: str) -> tuple:
    p = run(root, "--json", *argv)
    return (json.loads(p.stdout) if p.stdout.strip() else None), p


def build(tmp_path: Path, pages: dict, files: dict | None = None) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for rel, body in (files or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
    for rel, html in pages.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return root


CLEAN_PAGE = """<!doctype html><html><head>
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="manifest.webmanifest">
</head><body>
<img src="logo.png" srcset="logo.png 32w, logo-2x.png 64w"
     sizes="(max-width: 40rem) 32px, 64px" width="32" height="32"
     alt="logo">
<a href="https://example.com" target="_blank"
   rel="noopener noreferrer">external</a>
</body></html>
"""

MANIFEST = json.dumps({"name": "suite fixture", "icons": [
    {"src": "logo.png", "sizes": "32x32", "type": "image/png"},
    {"src": "logo-2x.png", "sizes": "64x64", "type": "image/png"}]},
    sort_keys=True)

# every member emits ONLY advisories here (Y3, M2, A1/A2) -> rc 0 at
# default, rc 1 under strict
ADV_PAGE = """<html><head></head><body>
<img src="logo.png" alt="l">
<img src="hero.png" width="1600" height="900" alt="h">
<a href="https://example.com" target="_blank" rel="noopener">x</a>
</body></html>
"""

# anchor N1 error only; icon + srcset stay advisory/clean -> full rc 1 but
# a non-selected subset runs rc 0
ERR_ANCHOR_PAGE = """<html><head>
<link rel="icon" href="favicon.ico" sizes="32x32">
</head><body>
<a href="https://example.com" target="_blank">x</a>
</body></html>
"""


def test_clean_rollup_determinism_and_live_census(tmp_path):
    root = build(tmp_path, {"index.html": CLEAN_PAGE},
                 {"favicon.ico": ICO, "apple-touch-icon.png": PNG,
                  "logo.png": PNG, "logo-2x.png": PNG,
                  "manifest.webmanifest": MANIFEST.encode("utf-8")})
    rep, p = jrun(root)
    assert p.returncode == 0 and rep["rc"] == 0 and rep["clean"]
    assert [m["member"] for m in rep["members"]] == \
        ["srcset-width", "anchor-rel", "icon-manifest"]
    assert all(m["ran"] and m["rc"] == 0 for m in rep["members"])
    assert rep["combined"]["errors"] == 0
    again, _ = jrun(root)
    assert json.dumps(again, sort_keys=True) == json.dumps(rep,
                                                           sort_keys=True)
    assert rep["member_output_sha256"] == again["member_output_sha256"]
    md1 = run(root).stdout
    assert md1 == run(root).stdout
    assert "| srcset-width | 0 | PASS |" in md1
    assert "member-output fingerprint:" in md1
    # live-site census pin (drift trip-wire -> re-pin vs CONTINUOUS-VISUAL-QA)
    rep2, p2 = jrun(SITE)
    assert p2.returncode == 0 and rep2["rc"] == 0
    assert rep2["combined"] == {"advisories": 282, "errors": 0,
                                "findings": 282}, \
        "live census moved: re-pin W110c against CONTINUOUS-VISUAL-QA.md"
    assert set(rep2["combined_census"]) == {
        "srcset-width:img_no_srcset",
        "anchor-rel:referrer_exposed",
        "icon-manifest:icon_set_mismatch",
        "icon-manifest:no_apple_touch_icon",
        "icon-manifest:no_manifest_link"}


def test_error_aggregation_single_rc(tmp_path):
    # one error per member: X7 img_src_missing, N1 blank_without_noopener,
    # I1 icon_ref_missing -> combined rc 1, roll-up names each member
    root = build(tmp_path, {"index.html":
                            '<html><head><link rel="icon" href="gone.ico">'
                            '</head><body>'
                            '<img src="missing.png">'
                            '<a href="https://example.com" target="_blank">'
                            'x</a></body></html>'})
    md = root / "rollup.md"
    js = root / "rollup.json"
    p = run(root, "--json", "--md-out", str(md), "--json-out", str(js))
    assert p.returncode == 1
    rep = json.loads(p.stdout)
    assert rep["rc"] == 1 and not rep["clean"]
    byid = {m["member"]: m for m in rep["members"]}
    assert all(byid[k]["rc"] == 1 for k in byid)
    assert rep["combined"]["errors"] == 3
    want = {"anchor-rel:blank_without_noopener": 1,
            "icon-manifest:icon_ref_missing_file": 1,
            "srcset-width:img_src_missing_file": 1}
    assert want.items() <= rep["combined_census"].items()
    assert md.is_file() and json.loads(js.read_text())["rc"] == 1
    text = md.read_text()
    assert "| srcset-width | 1 | FAIL |" in text
    assert "combined rc **1** (FAIL)" in text


def test_gate_forwarding_is_per_member(tmp_path):
    root = build(tmp_path, {"index.html": ADV_PAGE},
                 {"logo.png": PNG, "hero.png": PNG})
    rep, p = jrun(root)
    assert p.returncode == 0 and rep["rc"] == 0
    assert rep["active_gates"] == []
    assert rep["combined"]["advisories"] > 0 and rep["combined"]["errors"] == 0
    rep, p = jrun(root, "--require-manifest")
    assert p.returncode == 1 and rep["rc"] == 1
    byid = {m["member"]: m for m in rep["members"]}
    assert byid["icon-manifest"]["rc"] == 1
    assert byid["srcset-width"]["rc"] == 0 and byid["anchor-rel"]["rc"] == 0
    assert rep["active_gates"] == ["--require-manifest"]
    assert "active gates: `--require-manifest`" in run(
        root, "--require-manifest").stdout
    rep, p = jrun(root, "--strict-advisories")
    assert p.returncode == 1
    assert all(m["rc"] == 1 for m in rep["members"])


def test_member_subset_scopes_rc(tmp_path):
    root = build(tmp_path, {"index.html": ERR_ANCHOR_PAGE},
                 {"favicon.ico": ICO})
    rep, p = jrun(root)
    assert p.returncode == 1                      # full run sees N1
    rep, p = jrun(root, "--member", "icon-manifest")
    assert p.returncode == 0 and rep["rc"] == 0
    assert [m["member"] for m in rep["members"]] == ["icon-manifest"]
    assert not any(k.startswith("anchor-rel:")
                   for k in rep["combined_census"])
    assert rep["combined"]["errors"] == 0


def test_sfw_fail_closed_writes_nothing(tmp_path):
    # banned token in a page path: a child trips rc 3 (or its stderr trips
    # the suite's own screen); either way suite rc 3, nothing written, and
    # the suite never echoes the violating name
    root = build(tmp_path, {"porn.html":
                            '<html><body><a href="https://example.com" '
                            'target="_blank">x</a></body></html>',
                            "index.html": "<html><body>ok</body></html>"})
    md = root / "rollup.md"
    js = root / "rollup.json"
    p = run(root, "--json", "--md-out", str(md), "--json-out", str(js))
    assert p.returncode == 3
    assert not md.exists() and not js.exists()
    assert "porn" not in p.stdout and "porn" not in p.stderr
    assert "SFW" in p.stderr


def test_child_invocation_error_taxonomy(tmp_path):
    assert run(tmp_path / "nope").returncode == 2          # bad root
    assert run(SITE, "--member", "bogus").returncode == 2  # argparse choices
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    root = build(tmp_path, {"index.html": "<html></html>"})
    ns = argparse.Namespace(root=str(root), exclude=[],
                            strict_advisories=False, require_manifest=False,
                            require_apple_touch_icon=False)

    def probe(script_body: str | None):
        target = scripts / "check_icon_manifest_parity.py"
        if script_body is None:
            target.unlink(missing_ok=True)
        else:
            target.write_text(script_body)
        return imp.run_member(
            "icon-manifest", "check_icon_manifest_parity.py",
            "l3-portfolio/icon-manifest-parity/v1", "x", ns)

    real_here = getattr(imp, "HERE")
    setattr(imp, "HERE", scripts)
    try:
        m = probe(None)
        assert m["rc"] == 2 and "missing" in m["note"]
        m = probe('print(\'{"schema":"bogus"}\')')
        assert m["rc"] == 2 and "schema mismatch" in m["note"]
        m = probe("print('not json')")
        assert m["rc"] == 2 and "not JSON" in m["note"]
        m = probe("import sys; sys.exit(7)")
        assert m["rc"] == 2 and "outside 0/1/2/3" in m["note"]
        m = probe("import sys; sys.exit(3)")
        assert m["rc"] == 3 and not m["ran"]      # child SFW trip -> rc 3
    finally:
        setattr(imp, "HERE", real_here)
