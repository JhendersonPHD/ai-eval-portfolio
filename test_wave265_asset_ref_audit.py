"""Wave 265 — asset-cache-busting version-query audit CLI (check_asset_refs.py).

Targeted tests for scripts/check_asset_refs.py (schema
l3-portfolio/asset-ref-auditors/v1): resolution law, version-consistency
law, opt-in version-missing law, external-ref skip, --files subset,
rc 0/1/2 law, deterministic --json, and the live-site tie.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_asset_refs.py"
SITE = REPO / "site"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, timeout=120,
    )


def make_site(tmp_path: Path, pages: dict[str, str],
              assets: list[str]) -> Path:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    for name in assets:
        (site / name).write_text("/* asset */", encoding="utf-8")
    for rel, body in pages.items():
        page = site / rel
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(body, encoding="utf-8")
    return site


def test_l1_schema_and_rc_law(tmp_path: Path) -> None:
    """L1: clean fixture rc 0, violation rc 1, missing site root rc 2."""
    clean = make_site(tmp_path / "a", {"index.html":
        '<link rel="stylesheet" href="style.css?v=1">'
        '<script src="app.js?v=1"></script>'}, ["style.css", "app.js"])
    ok = run_cli("--site", str(clean), "--json")
    assert ok.returncode == 0, ok.stderr
    report = json.loads(ok.stdout)
    assert report["schema"] == "l3-portfolio/asset-ref-auditors/v1"
    assert report["refs_scanned"] == 2 and report["versioned_refs"] == 2
    assert report["violations"] == []

    bad = make_site(tmp_path / "b", {"index.html":
        '<link rel="stylesheet" href="ghost.css">'}, [])
    violation = run_cli("--site", str(bad))
    assert violation.returncode == 1, violation.stdout
    assert "asset_missing" in violation.stdout

    nowhere = run_cli("--site", str(tmp_path / "nope"))
    assert nowhere.returncode == 2
    assert "not a directory" in nowhere.stderr


def test_l2_asset_missing(tmp_path: Path) -> None:
    """L2: missing CSS and JS targets each flagged with kind + path."""
    site = make_site(tmp_path, {"index.html":
        '<link rel="stylesheet" href="missing.css">'
        '<script src="also-missing.js"></script>'
        '<link rel="stylesheet" href="style.css">'}, ["style.css"])
    proc = run_cli("--site", str(site), "--json")
    assert proc.returncode == 1
    report = json.loads(proc.stdout)
    rules = [v["rule"] for v in report["violations"]]
    assert rules.count("asset_missing") == 2
    details = " ".join(v["detail"] for v in report["violations"])
    assert "link target not found: missing.css" in details
    assert "script target not found: also-missing.js" in details


def test_l3_version_consistency_law(tmp_path: Path) -> None:
    """L3: mixed ?v= values across pages flagged; matching values clean."""
    mixed = make_site(tmp_path / "mixed", {
        "index.html": '<link rel="stylesheet" href="style.css?v=1">',
        "case-studies/x.html":
            '<link rel="stylesheet" href="../style.css?v=2">',
    }, ["style.css"])
    proc = run_cli("--site", str(mixed), "--json")
    assert proc.returncode == 1
    report = json.loads(proc.stdout)
    inconsistent = [v for v in report["violations"]
                    if v["rule"] == "version_inconsistent"]
    assert len(inconsistent) == 1
    assert "versions: 1, 2" in inconsistent[0]["detail"]

    consistent = make_site(tmp_path / "consistent", {
        "index.html": '<link rel="stylesheet" href="style.css?v=7">',
        "case-studies/x.html":
            '<link rel="stylesheet" href="../style.css?v=7">',
    }, ["style.css"])
    ok = run_cli("--site", str(consistent), "--json")
    assert ok.returncode == 0, ok.stdout
    assert json.loads(ok.stdout)["versioned_refs"] == 2


def test_l4_require_version_and_external_skip(tmp_path: Path) -> None:
    """L4: --require-version flags unmarked refs; externals never counted."""
    site = make_site(tmp_path, {"index.html":
        '<link rel="stylesheet" href="style.css">'
        '<script src="app.js"></script>'
        '<link rel="stylesheet" href="https://cdn.example.com/x.css">'
        '<link rel="stylesheet" href="//cdn.example.com/y.css">'
        '<link rel="stylesheet" href="data:text/css,body{}">'
        '<link rel="stylesheet" href="#frag">'},
        ["style.css", "app.js"])
    lax = run_cli("--site", str(site), "--json")
    assert lax.returncode == 0, lax.stdout
    loose = json.loads(lax.stdout)
    assert loose["refs_scanned"] == 2 and loose["versioned_refs"] == 0
    assert loose["require_version"] is False

    strict = run_cli("--site", str(site), "--require-version", "--json")
    assert strict.returncode == 1
    tight = json.loads(strict.stdout)
    assert tight["require_version"] is True
    missing = [v for v in tight["violations"]
               if v["rule"] == "version_missing"]
    assert len(missing) == 2  # externals skipped, only the 2 local refs


def test_l5_subdirectory_resolution(tmp_path: Path) -> None:
    """L5: ../ asset refs from case-studies/ resolve against the page dir."""
    site = make_site(tmp_path, {
        "case-studies/x.html":
            '<link rel="stylesheet" href="../style.css?v=3">'
            '<script src="../app.js?v=3"></script>',
    }, ["style.css", "app.js"])
    proc = run_cli("--site", str(site), "--json")
    assert proc.returncode == 0, proc.stdout
    report = json.loads(proc.stdout)
    assert report["refs_scanned"] == 2
    assert report["files_scanned"] == 1


def test_l6_json_determinism(tmp_path: Path) -> None:
    """L6: repeated --json runs are byte-identical (sorted violations)."""
    site = make_site(tmp_path, {
        "index.html": '<link rel="stylesheet" href="a.css">'
                      '<link rel="stylesheet" href="b.css">',
        "case-studies/x.html": '<script src="../c.js"></script>',
    }, [])
    first = run_cli("--site", str(site), "--json").stdout
    second = run_cli("--site", str(site), "--json").stdout
    assert first == second
    report = json.loads(first)
    keys = [(v["file"], v["rule"], v["ref"]) for v in report["violations"]]
    assert keys == sorted(keys)
    assert report["violation_counts"] == {"asset_missing": 3}


def test_l7_files_subset(tmp_path: Path) -> None:
    """L7: --files audits only the named pages."""
    site = make_site(tmp_path, {
        "index.html": '<link rel="stylesheet" href="style.css">',
        "other.html": '<link rel="stylesheet" href="ghost.css">',
    }, ["style.css"])
    proc = run_cli("--site", str(site), "--files", str(site / "index.html"),
                   "--json")
    assert proc.returncode == 0, proc.stdout
    report = json.loads(proc.stdout)
    assert report["files_scanned"] == 1 and report["refs_scanned"] == 1


def test_l8_live_site_tie() -> None:
    """L8: the live site — every local ref resolves; pre-marker measured."""
    default = run_cli("--site", str(SITE), "--json")
    assert default.returncode == 0, default.stdout
    report = json.loads(default.stdout)
    assert report["files_scanned"] >= 44
    assert report["refs_scanned"] > 0
    assert report["violation_counts"] == {}
    strict = run_cli("--site", str(SITE), "--require-version", "--json")
    assert strict.returncode == 1
    tight = json.loads(strict.stdout)
    counts = tight["violation_counts"]
    assert counts.get("version_missing", 0) == tight["refs_scanned"]
    assert tight["versioned_refs"] == 0  # site is pre-marker today
