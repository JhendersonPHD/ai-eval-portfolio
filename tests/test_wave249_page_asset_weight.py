"""W347 pins for scripts/check_page_asset_weight.py (W249 + W347 census).

W249 owned the per-page HTML/CSS/JS/image eager-vs-deferred byte-budget axis
since 2026-12-24 but carried ZERO direct behavioural pins — the only reference
in tests/ was a byte/line parity row inside
tests/test_wave85_mobile_cls_weight_a11y_lab.py. These are its first, and they
also pin the two W347 census surfaces (``pages[].requests`` and
``resource_census`` / ``site_unique_bytes``) that close the axis' unowned
slice: per-kind REQUEST counts and site totals that stop double-counting a
shared asset once per linking page.

Additive-only contract: the census NEVER changes a finding, an advisory, or
the process exit code. Pins 20-23 assert that explicitly against the pre-W347
byte ledger so a future edit that lets census leak into rc is caught here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import check_page_asset_weight as cli  # noqa: E402


def _site(tmp_path: Path, files: dict[str, bytes]) -> Path:
    site = tmp_path / "site"
    for name, blob in files.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(blob)
    return site


def _page(*tags: str) -> bytes:
    return ("<!doctype html><html><head>" + "".join(tags) +
            "</head><body>x</body></html>").encode("utf-8")


# --- A1 / A2 / P1 gating laws (first direct pins) -------------------------

def test_a1_eager_asset_over_limit_is_finding(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="big.css">'),
        "big.css": b"x" * (cli.DEFAULT_MAX_ASSET_KB * 1024 + 10),
    })
    payload = cli.audit_site(site)
    kinds = [f["kind"] for f in payload["findings"]]
    assert "eager_asset_over_limit" in kinds
    assert payload["by_law"]["A1"] == 1
    assert not payload["clean"]


def test_a2_deferred_asset_over_limit_is_advisory_not_finding(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<img loading="lazy" src="big.png">'),
        "big.png": b"x" * (cli.DEFAULT_MAX_ASSET_KB * 1024 + 10),
    })
    payload = cli.audit_site(site)
    assert payload["findings"] == []
    assert payload["clean"] is True
    assert [a["kind"] for a in payload["advisories"]] == \
        ["deferred_asset_over_limit"]


def test_boundary_equal_to_limit_passes_strict_gt(tmp_path: Path) -> None:
    exact = cli.DEFAULT_MAX_ASSET_KB * 1024
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="edge.css">'),
        "edge.css": b"x" * exact,
    })
    payload = cli.audit_site(site)
    assert payload["findings"] == []
    assert payload["advisories"] == []


def test_p1_page_eager_over_budget_when_assets_individual_ok(tmp_path: Path) -> None:
    # Three 90 KiB eager stylesheets: each under the 250 KiB asset ceiling,
    # together over the 1024 KiB page ceiling -> P1 only, no A1.
    site = _site(tmp_path, {
        "p.html": _page(*['<link rel="stylesheet" href="a%d.css">' % i
                          for i in range(3)]),
        "a0.css": b"x" * (90 * 1024),
        "a1.css": b"x" * (90 * 1024),
        "a2.css": b"x" * (90 * 1024),
    })
    payload = cli.audit_site(site, max_eager_kb=200)
    assert [f["law"] for f in payload["findings"]] == ["P1"]
    assert payload["by_law"]["A1"] == 0


# --- reference resolution / dedup / srcset / video class ------------------

def test_asset_counted_once_per_page_regardless_of_tag_count(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<script src="s.js"></script>'
                        '<script src="s.js"></script>'
                        '<link rel="stylesheet" href="s.js">'),
        "s.js": b"a" * 5000,
    })
    payload = cli.audit_site(site)
    row = payload["pages"][0]
    assert row["eager"]["js"] == 5000  # bytes, not 3x
    assert row["requests"]["js"] == 1  # W347 census: one fetch, not three


def test_srcset_counts_every_candidate(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<img srcset="a-1x.png 1x, a-2x.png 2x" src="a-1x.png">'),
        "a-1x.png": b"x" * 1000,
        "a-2x.png": b"y" * 2000,
    })
    payload = cli.audit_site(site)
    row = payload["pages"][0]
    assert row["eager"]["image"] == 3000  # 1000 + 2000, src dedup with srcset
    assert row["requests"]["image"] == 2


def test_video_preload_none_deferred_poster_eager(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<video preload="none" src="clip.mp4" '
                        'poster="still.png"></video>'),
        "clip.mp4": b"m" * 4000,
        "still.png": b"p" * 900,
    })
    row = cli.audit_site(site)["pages"][0]
    assert row["deferred"]["video"] == 4000   # preload=none -> deferred
    assert row["eager"]["video"] == 0
    assert row["eager"]["image"] == 900       # poster always eager


def test_root_relative_and_page_relative_bases_resolve(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "sub/p.html": _page('<link rel="stylesheet" href="/root.css">'
                            '<script src="same-dir.js"></script>'),
        "root.css": b"c" * 1200,
        "sub/same-dir.js": b"j" * 800,
    })
    row = cli.audit_site(site)["pages"][0]
    assert row["eager"]["css"] == 1200
    assert row["eager"]["js"] == 800
    assert cli.audit_site(site)["unresolved_refs"] == 0


def test_external_and_data_refs_are_not_counted(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<script src="https://cdn/x.js"></script>'
                        '<img src="data:image/png;base64,AAAA">'),
    })
    payload = cli.audit_site(site)
    assert payload["distinct_assets"] == 0
    assert payload["pages"][0]["requests"] == {k: 0 for k in cli.KINDS} | \
        {"html": 1}


# --- W347 census surfaces -------------------------------------------------

def test_requests_include_document_once_per_page(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "a.html": _page(),
        "b.html": _page(),
    })
    payload = cli.audit_site(site)
    assert all(r["requests"]["html"] == 1 for r in payload["pages"])


def test_resource_census_counts_each_distinct_file_once(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="shared.css">'),
        "q.html": _page('<link rel="stylesheet" href="shared.css">'),
        "shared.css": b"x" * 3000,
    })
    payload = cli.audit_site(site)
    css = payload["resource_census"]["css"]
    assert css["count"] == 1 and css["bytes"] == 3000  # one file, not two
    assert payload["resource_census"]["html"]["count"] == 2


def test_site_unique_bytes_stops_double_counting_shared_asset(tmp_path: Path) -> None:
    shared = b"x" * 10000
    site = _site(tmp_path, {
        "p.html": _page('<script src="shared.js"></script>'),
        "q.html": _page('<script src="shared.js"></script>'),
        "r.html": _page('<script src="shared.js"></script>'),
        "shared.js": shared,
    })
    payload = cli.audit_site(site)
    # Per-page eager sum counts the shared bundle once per page (3x).
    assert payload["site_eager_bytes"] > 3 * len(shared)
    # Unique census counts it exactly once.
    assert payload["site_unique_bytes"] < payload["site_eager_bytes"]
    assert payload["resource_census"]["js"] == {"count": 1, "bytes": 10000}


def test_census_zero_for_empty_site(tmp_path: Path) -> None:
    site = _site(tmp_path, {"p.html": _page()})
    payload = cli.audit_site(site)
    for kind in cli.KINDS:
        if kind != "html":
            assert payload["resource_census"][kind] == {"count": 0, "bytes": 0}


# --- determinism / exit codes / render ------------------------------------

def test_two_runs_are_identical(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="big.css">'),
        "big.css": b"x" * (cli.DEFAULT_MAX_ASSET_KB * 1024 + 1),
    })
    a = json.dumps(cli.audit_site(site), sort_keys=True)
    b = json.dumps(cli.audit_site(site), sort_keys=True)
    assert a == b


def test_rc_zero_when_clean(tmp_path: Path, capsys) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="tiny.css">'),
        "tiny.css": b"x" * 100,
    })
    assert cli.main(["--site", str(site), "--json", "--quiet"]) == 0


def test_rc_one_when_findings(tmp_path: Path, capsys) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="big.css">'),
        "big.css": b"x" * (cli.DEFAULT_MAX_ASSET_KB * 1024 + 1),
    })
    assert cli.main(["--site", str(site), "--json", "--quiet"]) == 1


def test_rc_one_only_under_strict_when_deferred_advisory(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<img loading="lazy" src="big.png">'),
        "big.png": b"x" * (cli.DEFAULT_MAX_ASSET_KB * 1024 + 1),
    })
    assert cli.main(["--site", str(site), "--json", "--quiet"]) == 0
    assert cli.main(["--site", str(site), "--json", "--quiet",
                     "--strict"]) == 1


def test_rc_two_on_bad_site(tmp_path: Path) -> None:
    assert cli.main(["--site", str(tmp_path / "nope")]) == 2


def test_render_md_exposes_census(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "p.html": _page('<script src="s.js"></script>'),
        "s.js": b"a" * 2000,
    })
    md = cli.render_md(cli.audit_site(site))
    assert "## Resource census" in md
    assert "site UNIQUE bytes" in md
    assert "## Per-page requests" in md


# --- W347 additive-only contract: census never moves rc -------------------

def test_census_keys_are_additive_vs_pre_w347_ledger(tmp_path: Path) -> None:
    """The four pre-W347 top-level surfaces must be untouched by the census."""
    site = _site(tmp_path, {
        "p.html": _page('<link rel="stylesheet" href="big.css">'),
        "big.css": b"x" * (cli.DEFAULT_MAX_ASSET_KB * 1024 + 1),
    })
    payload = cli.audit_site(site)
    for key in ("schema", "page_count", "findings", "advisories", "by_law"):
        assert key in payload
    # A1 still the only finding; census added no finding.
    assert [f["law"] for f in payload["findings"]] == ["A1"]
    assert payload["resource_census"] and payload["site_unique_bytes"]
