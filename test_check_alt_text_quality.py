#!/usr/bin/env python3
"""test_check_alt_text_quality.py — targeted pins for
scripts/check_alt_text_quality.py.

W169: one fixture per law on tmp_path only (no full-repo pytest), plus a
live read-only tie asserting DERIVED invariants over the real site (never a
frozen count).

Run: /usr/bin/python3 -m pytest test_check_alt_text_quality.py -q
"""
from __future__ import annotations

import json
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_alt_text_quality.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_alt_text_quality as mod  # noqa: E402

GOOD_ALT = "Bar chart of pass rates across four verifier tiers"


def _png(path: Path, w: int, h: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    head = (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h) + b"\x08\x00\x00\x00\x00")
    path.write_bytes(head)


def _gif(path: Path, w: int, h: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GIF89a" + struct.pack("<HH", w, h) + b"\x00" * 8)


def _svg(path: Path, w: int, h: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" '
                    f'height="{h}"></svg>', encoding="utf-8")


def _site(tmp_path: Path, body: str, *, assets=()) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    (site / "index.html").write_text(
        f"<!doctype html><html><body><main>{body}</main></body></html>",
        encoding="utf-8")
    for name, kind, w, h in assets:
        target = site / name
        {"png": _png, "gif": _gif, "svg": _svg}[kind](target, w, h)
    return site


def _img(**attrs) -> str:
    rendered = " ".join(f'{k}="{v}"' for k, v in attrs.items())
    return f"<img {rendered}>"


def _audit(site: Path, **kw) -> dict:
    return mod.audit_site(site, None, **kw)


def _laws(payload: dict, page: str = "index.html") -> set:
    return {f["law"] for f in payload["findings"] if f["page"] == page}


CLEAN = _img(src="a.png", alt=GOOD_ALT, width="10", height="10")
CLEAN_ASSETS = [("a.png", "png", 10, 10)]


# -- shape / determinism ------------------------------------------------
def test_clean_page_has_no_findings(tmp_path):
    payload = _audit(_site(tmp_path, CLEAN, assets=CLEAN_ASSETS))
    assert payload["finding_count"] == 0, payload["findings"]
    assert payload["clean"] is True


def test_payload_shape_and_determinism(tmp_path):
    site = _site(tmp_path, CLEAN, assets=CLEAN_ASSETS)
    a, b = _audit(site), _audit(site)
    assert a == b
    assert a["schema"] == "l3-portfolio/alt-text-quality/v1"
    assert a["pages_audited"] == 1
    assert a["images_audited"] == 1
    assert a["decorative_images"] == 0
    assert a["non_decorative_images"] == 1
    assert a["finding_count"] == len(a["findings"])
    assert sum(a["by_law"].values()) == a["finding_count"]


def test_findings_are_sorted(tmp_path):
    body = "".join([
        _img(src="a.png", alt="x", width="1", height="1"),
        _img(src="gone.png", alt=GOOD_ALT, width="1", height="1"),
        _img(alt=GOOD_ALT, width="1", height="1"),
    ])
    findings = _audit(_site(tmp_path, body, assets=CLEAN_ASSETS))["findings"]
    keys = [(f["page"], f["law"], f["element"], f["detail"])
            for f in findings]
    assert keys == sorted(keys)


# -- decorative classification -----------------------------------------
def test_empty_alt_is_decorative_and_exempt(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt="", width="10", height="10"),
                           assets=CLEAN_ASSETS))
    assert payload["decorative_images"] == 1
    assert _laws(payload) == {"D1"}


def test_role_presentation_declares_decorative(tmp_path):
    payload = _audit(_site(
        tmp_path,
        _img(src="a.png", alt="", role="presentation", width="10", height="10"),
        assets=CLEAN_ASSETS))
    assert payload["finding_count"] == 0, payload["findings"]


def test_aria_hidden_declares_decorative(tmp_path):
    payload = _audit(_site(
        tmp_path,
        _img(src="a.png", alt="", **{"aria-hidden": "true"}, width="10",
             height="10"),
        assets=CLEAN_ASSETS))
    assert payload["finding_count"] == 0


def test_decorative_still_reports_broken_path(tmp_path):
    payload = _audit(_site(tmp_path, _img(src="gone.png", alt="")))
    assert "P2" in _laws(payload)


def test_decorative_count_is_reported(tmp_path):
    body = (_img(src="a.png", alt=GOOD_ALT, width="10", height="10")
            + _img(src="a.png", alt="", role="none", width="10", height="10"))
    payload = _audit(_site(tmp_path, body, assets=CLEAN_ASSETS))
    assert payload["decorative_images"] == 1
    assert payload["non_decorative_images"] == 1


# -- Q laws -------------------------------------------------------------
def test_alt_missing(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", width="10", height="10"),
                           assets=CLEAN_ASSETS))
    assert "Q1" in _laws(payload)


def test_alt_too_short(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt="Chart", width="10",
                                height="10"), assets=CLEAN_ASSETS))
    assert "Q2" in _laws(payload)


def test_alt_too_long(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt="x" * 126, width="10",
                                height="10"), assets=CLEAN_ASSETS))
    assert "Q3" in _laws(payload)


def test_alt_bounds_are_configurable(tmp_path):
    site = _site(tmp_path, _img(src="a.png", alt=GOOD_ALT, width="10",
                                height="10"), assets=CLEAN_ASSETS)
    assert "Q2" in _laws(_audit(site, min_alt_chars=100))
    assert "Q3" in _laws(_audit(site, max_alt_chars=20))


def test_alt_redundant_prefix(tmp_path):
    for bad in ("Image of a bar chart of pass rates across tiers",
                "A photo of the fleet rack in the lab",
                "Screenshot of the dashboard with latency panels"):
        payload = _audit(_site(tmp_path,
                               _img(src="a.png", alt=bad, width="10",
                                    height="10"), assets=CLEAN_ASSETS))
        assert "Q4" in _laws(payload), bad


def test_alt_is_filename(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="media/reward-hacking-chart.png",
                                alt="reward hacking chart", width="10",
                                height="10"),
                           assets=[("media/reward-hacking-chart.png", "png",
                                    10, 10)]))
    assert "Q5" in _laws(payload)


def test_alt_filename_law_does_not_fire_on_real_prose(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt=GOOD_ALT, width="10",
                                height="10"), assets=CLEAN_ASSETS))
    assert "Q5" not in _laws(payload)


def test_alt_duplicate_on_one_page(tmp_path):
    body = (_img(src="a.png", alt=GOOD_ALT, width="10", height="10") * 2)
    payload = _audit(_site(tmp_path, body, assets=CLEAN_ASSETS))
    dups = [f for f in payload["findings"] if f["law"] == "Q6"]
    assert len(dups) == 2


def test_same_alt_on_different_pages_is_not_a_duplicate(tmp_path):
    site = _site(tmp_path, CLEAN, assets=CLEAN_ASSETS)
    (site / "other.html").write_text(
        f"<!doctype html><html><body>{CLEAN}</body></html>", encoding="utf-8")
    assert "Q6" not in _laws(_audit(site))


def test_alt_placeholder(tmp_path):
    for bad in ("image", "Photo", "TODO", "n/a", "untitled"):
        payload = _audit(_site(tmp_path,
                               _img(src="a.png", alt=bad, width="10",
                                    height="10"), assets=CLEAN_ASSETS))
        assert "Q7" in _laws(payload), bad


# -- P laws -------------------------------------------------------------
def test_src_missing(tmp_path):
    payload = _audit(_site(tmp_path, _img(alt=GOOD_ALT, width="10",
                                          height="10")))
    assert "P1" in _laws(payload)


def test_src_unresolved(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="nope.png", alt=GOOD_ALT, width="10",
                                height="10")))
    assert "P2" in _laws(payload)


def test_src_remote_is_advisory_not_broken(tmp_path):
    payload = _audit(_site(
        tmp_path,
        _img(src="https://cdn.example/a.png", alt=GOOD_ALT, width="10",
             height="10")))
    assert "P3" in _laws(payload)
    assert "P2" not in _laws(payload)


def test_data_uri_is_never_a_broken_path(tmp_path):
    payload = _audit(_site(
        tmp_path,
        _img(src="data:image/gif;base64,R0lGOD", alt=GOOD_ALT, width="10",
             height="10")))
    assert "P1" not in _laws(payload)
    assert "P2" not in _laws(payload)
    assert "P3" not in _laws(payload)


def test_srcset_entries_are_resolved(tmp_path):
    payload = _audit(_site(
        tmp_path,
        _img(src="a.png", srcset="a.png 1x, gone.png 2x", alt=GOOD_ALT,
             width="10", height="10"), assets=CLEAN_ASSETS))
    assert "P2" in _laws(payload)


def test_root_relative_src_resolves_against_site(tmp_path):
    payload = _audit(_site(
        tmp_path, _img(src="/a.png", alt=GOOD_ALT, width="10", height="10"),
        assets=CLEAN_ASSETS))
    assert "P2" not in _laws(payload)


# -- M laws -------------------------------------------------------------
def test_dimensions_missing(tmp_path):
    payload = _audit(_site(tmp_path, _img(src="a.png", alt=GOOD_ALT),
                           assets=CLEAN_ASSETS))
    assert "M1" in _laws(payload)


def test_inline_aspect_ratio_reserves_the_box(tmp_path):
    payload = _audit(_site(
        tmp_path, _img(src="a.png", alt=GOOD_ALT, style="aspect-ratio:1/1"),
        assets=CLEAN_ASSETS))
    assert "M1" not in _laws(payload)


def test_dimensions_mismatch(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt=GOOD_ALT, width="99",
                                height="10"), assets=CLEAN_ASSETS))
    assert "M2" in _laws(payload)


def test_dimensions_within_tolerance_are_clean(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt=GOOD_ALT, width="11",
                                height="11"), assets=CLEAN_ASSETS))
    assert "M2" not in _laws(payload)


def test_dimension_tolerance_is_configurable(tmp_path):
    site = _site(tmp_path, _img(src="a.png", alt=GOOD_ALT, width="11",
                                height="11"), assets=CLEAN_ASSETS)
    assert "M2" in _laws(_audit(site, dim_tolerance=0))


def test_dimensions_upscaled(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt=GOOD_ALT, width="100",
                                height="100"), assets=CLEAN_ASSETS))
    assert "M3" in _laws(payload)


def test_upscaled_on_one_axis_only_is_not_M3(tmp_path):
    payload = _audit(_site(tmp_path,
                           _img(src="a.png", alt=GOOD_ALT, width="100",
                                height="10"), assets=CLEAN_ASSETS))
    assert "M3" not in _laws(payload)


def test_intrinsic_size_decoders(tmp_path):
    png, gif, svg = tmp_path / "a.png", tmp_path / "a.gif", tmp_path / "a.svg"
    _png(png, 32, 16)
    _gif(gif, 8, 4)
    _svg(svg, 20, 10)
    assert mod.intrinsic_size(png) == (32, 16)
    assert mod.intrinsic_size(gif) == (8, 4)
    assert mod.intrinsic_size(svg) == (20, 10)
    assert mod.intrinsic_size(tmp_path / "missing.png") is None


def test_undecodable_asset_skips_dimension_laws(tmp_path):
    site = _site(tmp_path, _img(src="a.bin", alt=GOOD_ALT, width="10",
                                height="10"))
    (site / "a.bin").write_bytes(b"not an image")
    payload = _audit(site)
    assert "M2" not in _laws(payload)
    assert "M3" not in _laws(payload)


# -- CLI ----------------------------------------------------------------
def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True)


def test_cli_rc_json_and_outputs(tmp_path):
    site = _site(tmp_path, _img(src="a.png", width="10", height="10"),
                 assets=CLEAN_ASSETS)
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    proc = _run("--site", str(site), "--md-out", str(md),
                "--json-out", str(js), "--json")
    assert proc.returncode == 1, proc.stderr
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA
    assert md.read_text(encoding="utf-8").startswith("# Alt-text quality")
    assert json.loads(js.read_text(encoding="utf-8"))["by_law"] == {"Q1": 1}


def test_cli_clean_site_is_rc0(tmp_path):
    proc = _run("--site", str(_site(tmp_path, CLEAN, assets=CLEAN_ASSETS)))
    assert proc.returncode == 0, proc.stdout


def test_cli_single_page_mode(tmp_path):
    site = _site(tmp_path, CLEAN, assets=CLEAN_ASSETS)
    (site / "other.html").write_text(
        "<!doctype html><html><body><img src='a.png'></body></html>",
        encoding="utf-8")
    proc = _run("--site", str(site), "--page", "other.html", "--json")
    payload = json.loads(proc.stdout)
    assert payload["pages_audited"] == 1
    assert payload["pages"][0]["page"] == "other.html"


def test_cli_missing_site_is_rc2(tmp_path):
    proc = _run("--site", str(tmp_path / "nope"))
    assert proc.returncode == 2
    assert "IO error" in proc.stderr


def test_cli_bound_flags_thread_through(tmp_path):
    site = _site(tmp_path, _img(src="a.png", alt=GOOD_ALT, width="10",
                                height="10"), assets=CLEAN_ASSETS)
    assert _run("--site", str(site), "--min-alt-chars", "5").returncode == 0
    assert _run("--site", str(site),
                "--min-alt-chars", str(len(GOOD_ALT) + 1)).returncode == 1


def test_render_md_table_and_findings(tmp_path):
    payload = _audit(_site(tmp_path, _img(src="a.png", width="10",
                                          height="10"),
                           assets=CLEAN_ASSETS))
    md = mod.render_md(payload)
    assert "| law | count |" in md
    assert "`Q1`" in md


# -- live tie: derived invariants only ---------------------------------
def test_live_site_derived_invariants():
    payload = mod.audit_site(SITE, None)
    assert payload["pages_audited"] == len(payload["pages"])
    assert payload["images_audited"] == sum(r["images"] for r in payload["pages"])
    assert payload["decorative_images"] + payload["non_decorative_images"] == \
        payload["images_audited"]
    assert payload["finding_count"] == len(payload["findings"])
    assert sum(payload["by_law"].values()) == payload["finding_count"]
    assert payload["clean"] == (payload["finding_count"] == 0)
    known = {"Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "D1",
             "P1", "P2", "P3", "M1", "M2", "M3"}
    pages = {r["page"] for r in payload["pages"]}
    for f in payload["findings"]:
        assert f["page"] in pages
        assert f["law"] in known
        assert f["detail"]
    # a Q3 finding always quotes a length over the configured bound
    b = payload["budgets"]
    for f in payload["findings"]:
        if f["law"] == "Q3":
            assert f"chars > {b['max_alt_chars']}" in f["detail"]
        if f["law"] == "Q2":
            assert f"chars < {b['min_alt_chars']}" in f["detail"]
    # a decorative image never carries a Q law on the same element
    for row in payload["pages"]:
        dec = {f["element"] for f in row["findings"] if f["law"] == "D1"}
        q = {f["element"] for f in row["findings"] if f["law"].startswith("Q")}
        assert not (dec & q), row["page"]
