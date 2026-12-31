"""W444 pins: benchmark_footnote_integrity — cited snapshot/script paths
must exist, parse, compile, and carry data (gate), citations census full."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import benchmark_footnote_integrity as bfi  # noqa: E402

TOOL = ROOT / "tools" / "benchmark_footnote_integrity.py"

CLEAN_PAGE = """<html><body>
<section class="metric-card"><p>Refusal ceiling from
<code>runs/refusal-frontier/results.json</code>, produced by
<code>tools/refusal_helpfulness_frontier_html.py</code>.</p></section>
</body></html>"""

BAD_PAGE = """<html><body>
<p>Replay <code>runs/ghost/missing.json</code> via
<code>scripts/ghost.py</code>; counts in
<code>runs/broken.json</code>; empty in <code>runs/empty.json</code>;
syntax in <code>tools/bad.py</code>.</p>
</body></html>"""


def build_site(tmp_path: Path, pages: dict) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, text in pages.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf8")
    return site


def make_good_artifacts(root: Path):
    (root / "runs" / "refusal-frontier").mkdir(parents=True)
    (root / "runs" / "refusal-frontier" / "results.json").write_text(
        json.dumps({"frontier": [{"refusal": 0.95}]}), encoding="utf8")
    (root / "tools").mkdir(exist_ok=True)
    (root / "tools" / "refusal_helpfulness_frontier_html.py").write_text(
        "import json\nprint(json.loads(1))\n", encoding="utf8")  # valid syntax


def make_bad_artifacts(root: Path):
    (root / "runs").mkdir(parents=True)
    (root / "runs" / "broken.json").write_text("{oops", encoding="utf8")
    (root / "runs" / "empty.json").write_text("{}", encoding="utf8")
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "ghost.py").write_text("def (:\n", encoding="utf8")


# ------------------------------------------------------------- unit laws


def test_clean_site_no_defects(tmp_path):
    site = build_site(tmp_path, {"index.html": CLEAN_PAGE})
    make_good_artifacts(tmp_path)
    rep = bfi.audit(site, tmp_path)
    assert rep["summary"]["clean"] is True, rep["defects"]
    assert rep["summary"]["n_artifacts"] == 2


def test_missing_json_and_py_flagged(tmp_path):
    site = build_site(tmp_path, {"lab.html": BAD_PAGE})
    make_bad_artifacts(tmp_path)
    rep = bfi.audit(site, tmp_path)
    codes = {(d["path"], d["code"]) for d in rep["defects"]}
    assert ("runs/ghost/missing.json", "MISSING_PATH") in codes
    assert ("tools/bad.py", "MISSING_PATH") in codes
    assert ("scripts/ghost.py", "PY_SYNTAX") in codes  # present, def ( :
    assert ("runs/broken.json", "JSON_INVALID") in codes
    assert ("runs/empty.json", "JSON_EMPTY") in codes
    assert rep["summary"]["n_defects"] == 5 and not rep["summary"]["clean"]


def test_py_syntax_and_valid_json_pass(tmp_path):
    site = build_site(tmp_path, {"a.html": "<code>tools/ok.py</code>"
                                          "<code>runs/ok.json</code>"})
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "ok.py").write_text("x = [1, 2]\n", encoding="utf8")
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs" / "ok.json").write_text("[0]", encoding="utf8")  # non-empty
    rep = bfi.audit(site, tmp_path)
    assert rep["summary"]["clean"] is True
    (tmp_path / "tools" / "ok.py").write_text("x = (1\n", encoding="utf8")
    rep2 = bfi.audit(site, tmp_path)
    assert [d["code"] for d in rep2["defects"]] == ["PY_SYNTAX"]


def test_citations_dedupe_per_page(tmp_path):
    page = ("<code>runs/a.json</code> then again <code>runs/a.json</code>"
            "<code>sub/b.html</code> not a path <code>vendor/x.js</code>")
    site = build_site(tmp_path, {"p1.html": page, "p2.html": "<code>runs/a.json</code>"})
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs" / "a.json").write_text('{"k": 1}', encoding="utf8")
    cits = bfi.collect_citations(site)
    assert cits == {"runs/a.json": ["p1.html", "p2.html"]}  # dedupe + sorted


# --------------------------------------------------------------- CLI

def test_cli_rc_and_files(tmp_path):
    site = build_site(tmp_path, {"index.html": CLEAN_PAGE})
    make_good_artifacts(tmp_path)
    out = tmp_path / "r"
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--site", str(site), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "FOOTNOTE_INTEGRITY CLEAN" in r.stdout
    assert (out / "results.json").is_file() and (out / "report.md").is_file()


def test_cli_dirty_rc1(tmp_path):
    site = build_site(tmp_path, {"lab.html": BAD_PAGE})
    make_bad_artifacts(tmp_path)
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--site", str(site)], capture_output=True, text=True)
    assert r.returncode == 1 and "MISSING_PATH=2" in r.stdout


def test_cli_missing_site_rc2(tmp_path):
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--site", str(tmp_path / "nope")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "SITE_DIR_MISSING" in r.stderr


# ------------------------------------------------- determinism + real census

def test_deterministic_bytes(tmp_path):
    site = build_site(tmp_path, {"lab.html": BAD_PAGE, "ok.html": CLEAN_PAGE})
    make_bad_artifacts(tmp_path)
    make_good_artifacts(tmp_path)
    o1, o2 = tmp_path / "r1", tmp_path / "r2"
    for out in (o1, o2):
        subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--site", str(site), "--out", str(out)], check=False)
    assert (o1 / "results.json").read_bytes() == (o2 / "results.json").read_bytes()


def test_real_site_census_and_defects():
    rep = bfi.audit(ROOT / "site", ROOT)
    s = rep["summary"]
    assert s["n_artifacts"] >= 150  # whole-site footnote census (216 live)
    assert all(a["code"] in {"MISSING_PATH", "JSON_INVALID", "JSON_EMPTY",
                             "PY_SYNTAX"} for a in rep["defects"])
    # committed evidence must match disk exactly — rerun is idempotent
    ev = json.loads((ROOT / "runs" / "benchmark-footnote-integrity" /
                     "results.json").read_text(encoding="utf8"))
    assert ev["summary"]["n_defects"] == s["n_defects"]
    assert {d["path"] for d in ev["defects"]} == {d["path"] for d in rep["defects"]}
