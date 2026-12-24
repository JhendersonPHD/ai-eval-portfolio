"""Wave 249 (2026-12-24) — pytest pins for scripts/check_page_asset_weight.py.

Per-page HTML/CSS/JS/image byte ledger split by load class (eager vs deferred),
flagging assets over 250 KiB and pages whose eager navigation payload exceeds
its budget.

Divergence measured live before writing: W257 scripts/check_page_weight.py has
no ``<script src>`` regex at all and folds everything into one 20 MB page
total, so JS bytes are invisible and a ``preload="none"`` explainer is
indistinguishable from an eager fetch; W239 scripts/check_asset_budgets.py
budgets compressed .js/.css transfer only (images/video excluded by its own
docstring); tools/route_weight_budget.py audits a manifest, not the site tree.
Live: 1 eager asset over 250 KiB vs 46 deferred ones — an undifferentiated flag
would be all noise, which is why A2 is an advisory and A1 is the finding.

Root-pin convention per test_wave247/test_wave248 (nested CI collects from the
repo root); importlib unique-spec, no sys.path binding. tmp_path fixtures only.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "w249_page_asset_weight", _ROOT / "scripts" / "check_page_asset_weight.py")
assert _SPEC and _SPEC.loader
W = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(W)


def _site(tmp_path: Path, pages: dict, files: dict = None) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for rel, body in {**pages, **(files or {})}.items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
    return site


def _refs(text: str) -> set:
    return {(r["tag"], r["attr"], r["url"], r["load"]) for r in W.iter_refs(text)}


# ---------- collectors ----------

def test_attrs_of_both_quotes_and_case():
    a = W.attrs_of(' SRC="a.png" loading=\'lazy\' data-x=unquoted')
    assert a["src"] == "a.png" and a["loading"] == "lazy"
    assert "data-x" not in a  # unquoted values are ignored, documented


def test_local_ref_skips_external_data_and_anchor():
    assert W.local_ref("a.png") == "a.png"
    assert W.local_ref("a.png?v=2#x") == "a.png"
    assert W.local_ref("/a.png") == "/a.png"
    for bad in ("", "   ", "data:image/png;base64,AA", "#top", "mailto:a@b.c",
                "javascript:void(0)", "about:blank", "tel:+1", "http://x.dev/a",
                "https://x.dev/a", "//x.dev/a", None):
        assert W.local_ref(bad) is None


def test_resolve_root_relative_then_page_dir(tmp_path):
    site = _site(tmp_path, {"index.html": "x", "d/p.html": "x",
                            "shared.css": "c", "d/local.css": "c"})
    assert W.resolve(site, site / "index.html", "/shared.css").name == "shared.css"
    assert W.resolve(site, site / "d" / "p.html", "shared.css").name == "shared.css"
    assert W.resolve(site, site / "d" / "p.html", "local.css").name == "local.css"
    assert W.resolve(site, site / "index.html", "ghost.css") is None


def test_kind_of_suffixes():
    assert W.kind_of(Path("a.css")) == "css"
    assert W.kind_of(Path("a.mjs")) == "js"
    assert W.kind_of(Path("a.WEBP")) == "image"
    assert W.kind_of(Path("a.mp4")) == "video"
    assert W.kind_of(Path("a.woff2")) == "font"
    assert W.kind_of(Path("a.vtt")) == "other"


def test_srcset_returns_every_candidate():
    assert W._srcset_urls("a.png 1x, b.png 2x") == ["a.png", "b.png"]
    assert W._srcset_urls("only.png") == ["only.png"]
    assert W._srcset_urls(None) == []


# ---------- load-class laws ----------

def test_img_lazy_is_deferred_and_default_is_eager():
    assert _refs('<img src="a.png" loading="lazy">') == {("img", "src", "a.png", "deferred")}
    assert _refs('<img src="a.png">') == {("img", "src", "a.png", "eager")}
    assert _refs('<img src="a.png" loading="LAZY">') == {("img", "src", "a.png", "deferred")}
    # lazy applies to the whole srcset, every candidate
    got = _refs('<img srcset="a.png 1x, b.png 2x" loading="lazy">')
    assert got == {("img", "srcset", "a.png", "deferred"),
                   ("img", "srcset", "b.png", "deferred")}


def test_video_preload_none_defers_sources_but_not_poster():
    html = ('<video poster="p.webp" preload="none">'
            '<source src="a.mp4"><source src="b.webm"></video>')
    assert _refs(html) == {("video", "poster", "p.webp", "eager"),
                           ("source", "src", "a.mp4", "deferred"),
                           ("source", "src", "b.webm", "deferred")}


def test_video_without_preload_none_is_eager():
    html = '<video src="a.mp4" poster="p.webp"><source src="b.mp4"></video>'
    assert _refs(html) == {("video", "src", "a.mp4", "eager"),
                           ("video", "poster", "p.webp", "eager"),
                           ("source", "src", "b.mp4", "eager")}


def test_source_outside_video_is_eager():
    assert _refs('<source src="a.mp4">') == {("source", "src", "a.mp4", "eager")}


def test_script_defer_and_async_are_still_eager_bytes():
    assert _refs('<script src="a.js" defer></script>') == {("script", "src", "a.js", "eager")}
    assert _refs('<script src="a.js" async></script>') == {("script", "src", "a.js", "eager")}


def test_link_eager_rels_only():
    assert _refs('<link rel="stylesheet" href="a.css">') == {("link", "href", "a.css", "eager")}
    assert _refs('<link rel="preload" href="a.woff2" as="font">') == {("link", "href", "a.woff2", "eager")}
    assert _refs('<link rel="modulepreload" href="a.js">') == {("link", "href", "a.js", "eager")}
    assert _refs('<link rel="canonical" href="/x.html">') == set()
    assert _refs('<link rel="icon" href="/f.ico">') == set()
    assert _refs('<link rel="preload stylesheet" href="a.css">') == {("link", "href", "a.css", "eager")}


def test_iter_refs_line_numbers_and_sorting():
    text = '<img src="b.png">\n\n<script src="a.js"></script>'
    refs = W.iter_refs(text)
    assert [(r["url"], r["line"]) for r in refs] == [("b.png", 1), ("a.js", 3)]
    assert refs == sorted(refs, key=lambda r: (r["line"], r["tag"], r["attr"],
                                               r["url"], r["load"]))


# ---------- audit arithmetic ----------

def test_asset_counted_once_per_page_and_per_kind(tmp_path):
    big = b"x" * 300_000
    site = _site(tmp_path,
                 {"p.html": '<img src="a.png"><img src="a.png">'
                            '<link rel="stylesheet" href="s.css">'},
                 {"a.png": big, "s.css": b"c" * 1000})
    p = W.audit_site(site)
    row = p["pages"][0]
    assert row["assets"] == 2 and row["refs"] == 3
    assert row["eager"]["image"] == 300_000
    assert row["eager"]["css"] == 1000
    assert row["eager_total"] == row["html_bytes"] + 300_000 + 1000


def test_a1_finding_vs_a2_advisory_split(tmp_path):
    big = b"x" * 300_000
    site = _site(tmp_path, {"p.html": '<img src="e.png">'
                                     '<img src="d.png" loading="lazy">'},
                 {"e.png": big, "d.png": big})
    p = W.audit_site(site)
    assert [(f["law"], f["kind"], f["asset"]) for f in p["findings"]] == [
        ("A1", "eager_asset_over_limit", "e.png")]
    assert [(a["law"], a["kind"], a["asset"]) for a in p["advisories"]] == [
        ("A2", "deferred_asset_over_limit", "d.png")]
    assert p["by_law"] == {"A1": 1, "P1": 0} and not p["clean"]
    assert len(p["over_limit_assets"]) == 2


def test_limit_boundary_is_strict_greater(tmp_path):
    exact = b"x" * (250 * 1024)
    over = b"x" * (250 * 1024 + 1)
    site = _site(tmp_path, {"p.html": '<img src="e.png"><img src="o.png">'},
                 {"e.png": exact, "o.png": over})
    p = W.audit_site(site)
    assert [f["asset"] for f in p["findings"]] == ["o.png"]


def test_page_eager_budget_law(tmp_path):
    site = _site(tmp_path, {"p.html": '<img src="a.png">'}, {"a.png": b"x" * 5000})
    assert W.audit_site(site, max_eager_kb=1024)["clean"]
    p = W.audit_site(site, max_eager_kb=1)
    row = [f for f in p["findings"] if f["law"] == "P1"]
    assert len(row) == 1 and row[0]["kind"] == "page_eager_over_budget"
    assert row[0]["bytes"] == p["pages"][0]["eager_total"]
    assert p["by_law"] == {"A1": 0, "P1": 1}


def test_deferred_bytes_never_trip_page_budget(tmp_path):
    site = _site(tmp_path, {"p.html": '<img src="d.png" loading="lazy">'},
                 {"d.png": b"x" * 3_000_000})
    p = W.audit_site(site, max_eager_kb=1)
    assert p["clean"] and p["pages"][0]["deferred_total"] == 3_000_000
    assert p["pages"][0]["eager_total"] == p["pages"][0]["html_bytes"]
    assert len(p["advisories"]) == 1  # still listed, still rc-neutral


def test_unresolved_ref_is_census_not_finding(tmp_path):
    site = _site(tmp_path, {"p.html": '<img src="ghost.png">'})
    p = W.audit_site(site)
    assert p["unresolved_refs"] == 1 and p["findings"] == [] and p["clean"]
    assert p["pages"][0]["assets"] == 0


def test_inline_bytes_counted_but_not_double_added(tmp_path):
    body = "y" * 4000
    site = _site(tmp_path, {"p.html": f"<style>{body}</style>"
                                     f"<script>{body}</script><p>x</p>"})
    row = W.audit_site(site)["pages"][0]
    assert row["inline_bytes"] == 8000
    assert row["eager_total"] == row["html_bytes"]  # already inside html_bytes


def test_pages_sorted_heaviest_eager_first(tmp_path):
    site = _site(tmp_path, {"light.html": "<p>x</p>",
                            "heavy.html": '<img src="a.png">'},
                 {"a.png": b"x" * 50_000})
    rows = W.audit_site(site)["pages"]
    assert [r["page"] for r in rows] == ["heavy.html", "light.html"]
    assert W.audit_site(site)["max_page_eager_bytes"] == rows[0]["eager_total"]


# ---------- CLI contract ----------

def test_main_rc_out_json_and_strict(tmp_path, capsys):
    site = _site(tmp_path, {"p.html": '<img src="d.png" loading="lazy">'},
                 {"d.png": b"x" * 300_000})
    out = tmp_path / "r.md"
    assert W.main(["--site", str(site), "--quiet"]) == 0  # advisory only
    assert W.main(["--site", str(site), "--strict", "--quiet"]) == 1
    assert W.main(["--site", str(site), "--out", str(out), "--quiet"]) == 0
    assert "## Advisories" in out.read_text()
    assert W.main(["--site", str(site), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == W.SCHEMA and d["clean"]
    (site / "p.html").write_text('<img src="d.png">')
    assert W.main(["--site", str(site), "--quiet"]) == 1


def test_main_usage_errors(tmp_path):
    site = _site(tmp_path, {"p.html": "x"})
    assert W.main(["--site", str(tmp_path / "nope")]) == 2
    assert W.main(["--site", str(site), "--max-asset-kb", "0"]) == 2
    assert W.main(["--site", str(site), "--max-eager-kb", "-1"]) == 2


def test_report_md_sections_and_no_clock(tmp_path):
    site = _site(tmp_path, {"p.html": '<img src="e.png"><img src="g.png" loading="lazy">'},
                 {"e.png": b"x" * 300_000, "g.png": b"x" * 300_000})
    md = W.render_md(W.audit_site(site))
    assert "## Per-page ledger" in md and "## Findings (gating)" in md
    assert "## Advisories" in md and "## Distinct assets over the ceiling" in md
    assert "2026-" not in md


def test_determinism_two_runs(tmp_path):
    site = _site(tmp_path, {"p.html": '<img src="a.png"><script src="b.js"></script>'},
                 {"a.png": b"x" * 1000, "b.js": b"y" * 2000})
    a = json.dumps(W.audit_site(site), sort_keys=True)
    b = json.dumps(W.audit_site(site), sort_keys=True)
    assert a == b


# ---------- live corpus (derived invariants) ----------

def test_live_page_count_and_refs_partition():
    p = W.audit_site(W.DEFAULT_SITE)
    htmls = sorted(x.relative_to(W.DEFAULT_SITE).as_posix()
                   for x in W.DEFAULT_SITE.rglob("*.html"))
    assert sorted(r["page"] for r in p["pages"]) == htmls
    assert p["page_count"] == len(htmls) >= 89
    assert p["unresolved_refs"] == 0  # W247 L1 clean
    assert p["refs_total"] >= 300


def test_live_ledger_arithmetic_is_internally_consistent():
    p = W.audit_site(W.DEFAULT_SITE)
    for r in p["pages"]:
        assert r["eager_total"] == r["html_bytes"] + sum(r["eager"].values())
        assert r["deferred_total"] == sum(r["deferred"].values())
        assert r["total"] == r["eager_total"] + r["deferred_total"]
        assert r["inline_bytes"] <= r["html_bytes"]
    assert p["max_page_eager_bytes"] == max(r["eager_total"] for r in p["pages"])
    assert p["site_eager_bytes"] == sum(r["eager_total"] for r in p["pages"])


def test_live_findings_are_eager_only_and_advisories_deferred():
    p = W.audit_site(W.DEFAULT_SITE)
    pages = {r["page"] for r in p["pages"]}
    for f in p["findings"]:
        assert f["law"] in {"A1", "P1"} and f["page"] in pages
        assert f["bytes"] > p["max_asset_kb"] * 1024 or f["law"] == "P1"
    for a in p["advisories"]:
        assert a["law"] == "A2" and a["bytes"] > p["max_asset_kb"] * 1024
        assert a["kind"] == "deferred_asset_over_limit"
    assert sum(p["by_law"].values()) == len(p["findings"])
    assert p["clean"] == (not p["findings"])


def test_live_main_rc_matches_findings():
    p = W.audit_site(W.DEFAULT_SITE)
    assert W.main(["--quiet"]) == (0 if p["clean"] else 1)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
