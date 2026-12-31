"""W328 (2026-12-25) mm4_ci_portfolio — tests for
``scripts/jsonld_summary_table_cli.py``: the aggregate two-tier
(page x type / site x type) JSON-LD readiness table.

These pin the behaviour the W324/W346/W343/W307 siblings do NOT provide:
value-aware slot presence, Google-alternative slots collapsed to one label,
worst-first ranking, no-required-tier dashes, census delegation, and the
exit-code ladder. Fixture files are tiny and live under ``tmp_path`` only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import jsonld_summary_table_cli as mod  # noqa: E402
import pytest  # noqa: E402

CLI = SCRIPTS / "jsonld_summary_table_cli.py"
BANNED_ROOT = "/home/jonathon/ZWork"


def page(html: str) -> str:
    return (f"<!doctype html><html><head>{html}</head>"
            f"<body><p>x</p></body></html>")


def ld(data) -> str:
    return ('<script type="application/ld+json">'
            + json.dumps(data) + "</script>")


VIDEO_FULL = {
    "@type": "VideoObject", "name": "Intro",
    "thumbnailUrl": "https://e.com/t.jpg", "uploadDate": "2026-01-02",
    "description": "d", "duration": "PT1M",
    "contentUrl": "https://e.com/v.mp4",
}
VIDEO_THIN = {"@type": "VideoObject", "name": "Clip", "thumbnailUrl": "",
              "uploadDate": "2026-01-02", "duration": None, "embedUrl": []}


# --- 1. value-aware presence (the claim W324's key-name props can't make) --
def test_value_presence_is_value_aware():
    vp = mod.value_present
    assert vp({"a": "x"}, "a") is True
    assert vp({"a": 0}, "a") is True          # a $0 offer price is a value
    assert vp({"a": "0"}, "a") is True
    assert vp({"a": [" "]}, "a") is True      # non-empty list counts
    assert vp({"a": ""}, "a") is False        # blank string is not filled
    assert vp({"a": "   "}, "a") is False
    assert vp({"a": None}, "a") is False      # explicit null is not filled
    assert vp({"a": []}, "a") is False        # empty list is not filled
    assert vp({"a": {}}, "a") is False        # empty object is not filled
    assert vp({}, "a") is False


# --- 2. Google-stated alternatives collapse to one slot ---------------------
def test_alternative_slots_fill_through_any_member():
    req = mod.CONTRACT["VideoObject"][1]
    rec = mod.CONTRACT["VideoObject"][2]
    assert mod.score_slots(VIDEO_FULL, req) == (3, [])
    assert mod.score_slots(VIDEO_FULL, rec) == (3, [])
    # playable filled by embedUrl alone (Google: contentUrl OR embedUrl)
    node = {"name": "n", "description": "d", "duration": "PT1M",
            "embedUrl": "https://e.com/emb"}
    assert mod.score_slots(node, rec) == (3, [])
    # but null/blank alternatives do NOT fill playable
    assert mod.score_slots({"contentUrl": None, "embedUrl": ""}, rec) == \
        (0, ["description", "duration", "playable"])
    # thin node: blank thumbnailUrl, null duration, empty embedUrl missing
    hit, missing = mod.score_slots(VIDEO_THIN, rec)
    assert (hit, missing) == (0, ["description", "duration", "playable"])
    hit, missing = mod.score_slots(VIDEO_THIN, req)
    assert (hit, missing) == (2, ["thumbnailUrl"])  # name + uploadDate ok


def test_rating_or_review_and_name_or_alternate():
    sw_req = mod.CONTRACT["SoftwareApplication"][1]
    assert mod.score_slots({"name": "a",
                            "offers": {"@type": "Offer", "price": 0},
                            "aggregateRating": {"x": 1}}, sw_req) == (3, [])
    assert mod.score_slots({"name": "a", "offers": {}, "review": []},
                           sw_req) == (1, ["offers", "rating_or_review"])
    person_req = mod.CONTRACT["Person"][1]
    assert mod.score_slots({"alternateName": "dd"}, person_req) == (1, [])
    assert mod.score_slots({"name": ""}, person_req) == \
        (0, ["name_or_alternate"])


# --- 3. aggregate math: multi-type, tiers, ranking --------------------------
def test_aggregate_counts_per_page_and_worst_first(tmp_path):
    (tmp_path / "a.html").write_text(page(ld(VIDEO_FULL)), encoding="utf-8")
    (tmp_path / "b.html").write_text(page(ld(VIDEO_THIN) + ld(
        {"@type": ["Person", "Organization"], "name": "Jonathon"})),
        encoding="utf-8")
    agg = mod.aggregate(mod.iter_nodes(tmp_path))
    rows = {(r["page"], r["type"]): r for r in agg["page_rows"]}
    assert rows[("a.html", "VideoObject")]["req_hit"] == 3
    assert rows[("a.html", "VideoObject")]["rec_pct"] == 100.0
    b = rows[("b.html", "VideoObject")]
    assert (b["req_hit"], b["req_slots"]) == (2, 3)
    assert (b["rec_hit"], b["rec_slots"]) == (0, 3)
    assert "thumbnailUrl x1" in b["gaps"] and "playable x1" in b["gaps"]
    # one node with two @type members lands in BOTH buckets
    assert rows[("b.html", "Person")]["nodes"] == 1
    assert rows[("b.html", "Organization")]["nodes"] == 1
    person = [r for r in agg["type_rows"] if r["type"] == "Person"][0]
    assert person["pages"] == 1 and person["req_pct"] == 100.0
    # worst-first: b/VideoObject (66.7/0) precedes a/VideoObject (100/100)
    order = [r["page"] for r in agg["page_rows"]
             if r["type"] == "VideoObject"]
    assert order == ["b.html", "a.html"]


def test_unmapped_types_get_census_rows_with_dashes(tmp_path):
    (tmp_path / "c.html").write_text(
        page(ld({"@type": "FAQPage", "mainEntity": []})), encoding="utf-8")
    payload = mod.build_payload(tmp_path, "**/*.html", "")
    faq = [r for r in payload["type_rows"] if r["type"] == "FAQPage"][0]
    assert faq["grounded"] is False and faq["doc"] == ""
    assert (faq["nodes"], faq["pages"], faq["declared"]) == (1, 1, 1)
    assert faq["req_pct"] is None and faq["rec_pct"] is None
    assert faq["gaps"] == "—"
    md = mod.render_md(payload, "")
    assert ("| `FAQPage` | 1 | 1 | 1 | 0 | — | — | — | — | — |" in md)


def test_article_family_has_no_required_tier(tmp_path):
    (tmp_path / "d.html").write_text(page(ld(
        {"@type": "TechArticle", "headline": "h"})), encoding="utf-8")
    payload = mod.build_payload(tmp_path, "**/*.html", "")
    art = [r for r in payload["type_rows"] if r["type"] == "TechArticle"][0]
    assert art["req_pct"] is None and art["req_slots"] == 0
    assert art["rec_pct"] == 25.0
    assert "author x1" in art["gaps"] and "datePublished x1" in art["gaps"]
    md = mod.render_md(payload, "")
    assert "Article family: Google lists **no required properties**" in md


def test_fragments_skipped_and_census_delegated(tmp_path):
    # include-fragment partial (no <html>) skipped for scoring AND census
    (tmp_path / "frag.html").write_text(
        '<div id="f">' + json.dumps(VIDEO_FULL) + "</div>", encoding="utf-8")
    (tmp_path / "e.html").write_text(page(ld(VIDEO_FULL)), encoding="utf-8")
    (tmp_path / "bad.html").write_text(
        page('<script type="application/ld+json">{oops</script>'),
        encoding="utf-8")
    payload = mod.build_payload(tmp_path, "**/*.html", "")
    # identical to W324's scan numbers (no forked parser)
    import jsonld_node_summary_cli as w324
    census = w324.scan(tmp_path, "**/*.html")
    for key in ("pages_scanned", "blocks", "nodes", "declared", "embedded",
                "blocks_unparseable"):
        assert payload[key] == census[key], key
    assert payload["pages_scanned"] == 2       # frag excluded
    assert payload["blocks_unparseable"] == 1  # bad counted, never scored
    assert sum(r["nodes"] for r in payload["page_rows"]) == 1


# --- 4. rendering + determinism --------------------------------------------
def test_render_tables_and_filter(tmp_path):
    (tmp_path / "a.html").write_text(page(ld(VIDEO_FULL) + ld(
        {"@type": "BreadcrumbList", "itemListElement": []})),
        encoding="utf-8")
    payload = mod.build_payload(tmp_path, "**/*.html", "")
    md = mod.render_md(payload, "")
    assert md.startswith("# JSON-LD structured-data summary table")
    assert "## Site rollup by type" in md and "## Pages by type" in md
    assert ("| `VideoObject` | 1 | 1 | 1 | 0 | 3/3 | 100.0% | 3/3 | "
            "100.0% | — |") in md
    assert ("| `BreadcrumbList` | 1 | 1 | 1 | 0 | 0/1 | 0.0% | — | — | "
            "itemListElement x1 |") in md
    only = mod.render_md(
        mod.build_payload(tmp_path, "**/*.html", "VideoObject"),
        "VideoObject")
    assert "Filtered to `@type = VideoObject`" in only
    assert "BreadcrumbList" not in only.split("## Pages by type")[0]
    assert mod.render_md(payload, "") == mod.render_md(payload, "")


# --- 5. CLI exit-code ladder + --out ---------------------------------------
def run(args, cwd):
    return subprocess.run([sys.executable, str(CLI)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def test_cli_exit_codes(tmp_path):
    root = tmp_path / "site"          # outputs live OUTSIDE the scanned root
    root.mkdir()
    (root / "a.html").write_text(page(ld(VIDEO_FULL)), encoding="utf-8")
    r = run(["--root", str(root)], tmp_path)
    assert r.returncode == 0 and "## Site rollup by type" in r.stdout
    r = run(["--root", BANNED_ROOT], tmp_path)
    assert r.returncode == 3 and "banned tree" in r.stderr and not r.stdout
    r = run(["--root", str(tmp_path / "nope")], tmp_path)
    assert r.returncode == 2 and "root not found" in r.stderr
    r = run(["--root", str(root), "--pattern", "*.nope"], tmp_path)
    assert r.returncode == 2 and "no page matched" in r.stderr
    r = run(["--root", str(root), "--out", str(root / "in.md")], tmp_path)
    assert r.returncode == 2 and "output inside scanned root" in r.stderr
    assert not (root / "in.md").exists()      # rejected before any write
    out = tmp_path / "reports" / "table.md"
    r = run(["--root", str(root), "--out", str(out), "--quiet"], tmp_path)
    assert r.returncode == 0 and not r.stdout
    assert out.read_text(encoding="utf-8").startswith(
        "# JSON-LD structured-data summary table")
    jr = tmp_path / "reports" / "payload.json"
    r = run(["--root", str(root), "--json-out", str(jr), "--quiet"],
            tmp_path)
    assert r.returncode == 0
    doc = json.loads(jr.read_text(encoding="utf-8"))
    assert doc["schema"] == "ai-eval-portfolio/jsonld-summary-table/v1"
    assert doc["contract_types"] == sorted(mod.CONTRACT)
    r = run(["--root", str(root), "--json"], tmp_path)
    assert r.returncode == 0
    assert json.loads(r.stdout)["type_rows"][0]["type"] == "VideoObject"


def test_live_site_rollup_is_deterministic():
    root = Path(mod.DEFAULT_ROOT)
    if not root.is_dir():
        pytest.skip("live site absent")
    payload = mod.build_payload(root, "**/*.html", "")
    assert payload["nodes"] >= 600 and payload["blocks_unparseable"] == 0
    by_type = {r["type"]: r for r in payload["type_rows"]}
    v = by_type["VideoObject"]
    assert v["req_slots"] == 3 * v["nodes"] and v["req_pct"] == 100.0
    assert v["rec_slots"] == 3 * v["nodes"] and v["rec_pct"] == 100.0
    # contract types carry tier numbers; unmapped carry dashes
    assert by_type["TechArticle"]["req_pct"] is None
    assert by_type["FAQPage"]["req_pct"] is None
    assert by_type["SoftwareApplication"]["req_pct"] < 100.0
    # worst-first ordering holds across the whole live page table
    def key(r):
        return (r["req_pct"] if r["req_pct"] is not None else 101.0,
                r["rec_pct"] if r["rec_pct"] is not None else 101.0)
    rows = payload["page_rows"]
    assert all(key(rows[i]) <= key(rows[i + 1]) for i in range(len(rows) - 1))
    md = mod.render_md(payload, "")
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
                         md)  # no email-shaped text leaks into the report
    assert mod.render_md(
        mod.build_payload(root, "**/*.html", ""), "") == md


if __name__ == "__main__":  # pragma: no cover
    sys.exit(pytest.main([__file__, "-q"]))
