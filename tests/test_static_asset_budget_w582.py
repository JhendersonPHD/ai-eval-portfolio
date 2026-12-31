"""W582 — static asset byte-budget CLI fix-ledger tests.

Fixture-driven (tmp_path only, tiny); one live pin against the real repo.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "static_asset_budget_cli_w582.py"


def run(args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, cwd=cwd,
    )


def page(html):
    return "<html><body>" + html + "</body></html>"


def build_tree(tmp: Path, poster_bytes=100, css=50, js=50):
    """site/ with p.html referencing media/hero-poster.webp (poster_bytes),
    a big.css / big.js, and NO jpg sibling unless a test adds one."""
    site = tmp / "site"
    (site / "media").mkdir(parents=True)
    (site / "p.html").write_text(page(
        '<video poster="media/hero-poster.webp"></video>'
    ))
    (site / "media" / "hero-poster.webp").write_bytes(b"a" * poster_bytes)
    (site / "big.css").write_text("/*x*/" + "a" * css)
    (site / "big.js").write_text("//x" + "b" * js)
    return site


def load(tmp, name="o.json"):
    return json.loads((tmp / name).read_text())


def test_clean_tree_rc0(tmp_path):
    build_tree(tmp_path)
    r = run(["--root", str(tmp_path), "--max-poster-bytes", "200",
             "--max-css-bytes", "1000", "--max-js-bytes", "1000"])
    assert r.returncode == 0, r.stdout + r.stderr


def test_p1_no_sibling_reencode_action(tmp_path):
    site = build_tree(tmp_path)
    (site / "media" / "hero-poster.webp").write_bytes(b"a" * 5000)
    r = run(["--root", str(tmp_path), "--max-poster-bytes", "200",
             "--max-css-bytes", "100000", "--max-js-bytes", "100000",
             "--json-out", str(tmp_path / "o.json")])
    assert r.returncode == 1
    d = load(tmp_path)
    assert [f["law"] for f in d["findings"]] == ["poster_over_budget"]
    a = d["actions"][0]
    assert a["kind"] == "media-pipeline" and a["saving_bytes"] == 5000 - 200


def test_p2_sibling_repoint_per_page_saving(tmp_path):
    site = build_tree(tmp_path, poster_bytes=1000)  # webp stays at 1000
    (site / "media" / "hero-poster.jpg").write_bytes(b"a" * 5000)
    for name in ("a.html", "b.html"):
        (site / name).write_text(
            page('<video poster="media/hero-poster.jpg"></video>'))
    r = run(["--root", str(tmp_path), "--max-poster-bytes", "200",
             "--max-css-bytes", "100000", "--max-js-bytes", "100000",
             "--json-out", str(tmp_path / "o.json")])
    assert r.returncode == 1
    d = load(tmp_path)
    jpg = [f for f in d["findings"] if f["asset"].endswith("hero-poster.jpg")]
    assert {f["law"] for f in jpg} == {"poster_over_budget", "poster_format_waste"}
    waste = next(f for f in jpg if f["law"] == "poster_format_waste")
    assert waste["saving_bytes_total"] == (5000 - 1000) * 2
    assert waste["pages"] == ["site/a.html", "site/b.html"]
    act = next(a for a in d["actions"] if a["asset"].endswith("hero-poster.jpg"))
    assert "repoint 2 page(s)" in act["action"]
    assert act["kind"].startswith("copy-edit")


def test_p2_unreferenced_poster_is_asset_prune(tmp_path):
    site = build_tree(tmp_path, poster_bytes=1000)
    # orphan-adjacent class: named *poster* in media, over budget, lighter
    # sibling exists, but NO poster=/src= attribute references the jpg —
    # the basename survives only in page prose, which W260's token match
    # counts as a reference, hiding it from the orphan gate.
    (site / "media" / "hero-poster.jpg").write_bytes(b"a" * 5000)
    (site / "p.html").write_text(page("<p>hero-poster.jpg was the old master</p>"))
    r = run(["--root", str(tmp_path), "--max-poster-bytes", "200",
             "--max-css-bytes", "100000", "--max-js-bytes", "100000",
             "--json-out", str(tmp_path / "o.json")])
    assert r.returncode == 1
    d = load(tmp_path)
    act = next(a for a in d["actions"] if a["asset"].endswith("hero-poster.jpg"))
    assert act["kind"].startswith("asset-prune")
    assert act["saving_bytes"] == 5000 - 1000  # one-shot, not per page


def test_p3_p4_css_js_ranked_by_saving(tmp_path):
    build_tree(tmp_path, css=5000, js=9000)
    r = run(["--root", str(tmp_path), "--max-poster-bytes", "200",
             "--max-css-bytes", "1000", "--max-js-bytes", "1000",
             "--json-out", str(tmp_path / "o.json")])
    assert r.returncode == 1
    d = load(tmp_path)
    assert {f["law"] for f in d["findings"]} == {"css_over_budget", "js_over_budget"}
    assert [a["asset"] for a in d["actions"]] == ["site/big.js", "site/big.css"]
    assert [a["rank"] for a in d["actions"]] == [1, 2]


def test_input_laws_rc2(tmp_path):
    assert run(["--root", str(tmp_path)]).returncode == 2          # L1 no site
    (tmp_path / "site").mkdir()
    assert run(["--root", str(tmp_path)]).returncode == 2          # L2 no pages
    (tmp_path / "site" / "p.html").write_text(page(""))
    assert run(["--root", str(tmp_path)]).returncode == 2          # L3 no css/js


def test_boundary_rc3(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("sab", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "BOUNDARY_PREFIXES", (str(tmp_path),))
    (tmp_path / "site").mkdir(parents=True)
    (tmp_path / "site" / "p.html").write_text(page("<h1>x</h1>"))
    (tmp_path / "site" / "a.css").write_text("x")

    class A:
        pass

    a = A()
    a.root, a.site_dir, a.media_dir = tmp_path, "site", "site/media"
    a.max_poster_bytes, a.max_css_bytes = 200, 200
    a.max_js_bytes, a.sibling_rel_fraction, a.json_out = 200, 0.75, None
    assert mod.run(a) == 3


def test_json_out_deterministic(tmp_path):
    build_tree(tmp_path)
    run(["--root", str(tmp_path), "--json-out", str(tmp_path / "a.json")])
    run(["--root", str(tmp_path), "--json-out", str(tmp_path / "b.json")])
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()


def test_live_repo_names_the_format_waste_poster():
    """Pin: on the real site the gate's rank-1 fix is the intro-reel poster
    JPG (203,831 B) whose lighter .webp sibling already ships; CSS/JS pass
    their default raw budgets so no engineering noise ranks above it."""
    r = run(["--root", str(ROOT), "--json-out", "/tmp/w582-live-pin.json"])
    assert r.returncode == 1, r.stdout
    d = json.loads(Path("/tmp/w582-live-pin.json").read_text())
    assert d["schema"] == "l3-portfolio/static-asset-budget/v1"
    assert d["files_scanned"]["pages"] >= 100
    css_js = [f for f in d["findings"] if f["law"].startswith(("css", "js"))]
    assert css_js == []
    w = [f for f in d["findings"] if f["law"] == "poster_format_waste"]
    assert len(w) == 1
    f = w[0]
    assert f["asset"] == "site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg"
    assert f["size_bytes"] == 203831
    assert f["sibling"] == "site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp"
    assert f["sibling_bytes"] == 72326
    assert d["actions"][0]["asset"] == f["asset"]
    assert d["actions"][0]["kind"].startswith(("copy-edit", "asset-prune"))
