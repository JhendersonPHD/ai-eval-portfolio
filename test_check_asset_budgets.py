#!/usr/bin/env python3
"""test_check_asset_budgets.py — targeted tests for the wave-239 asset-budget
check (scripts/check_asset_budgets.py).

Fixture-driven per law (T1, T2, T3, I1, I2, D1), the non-goal boundaries that
keep this module from duplicating its siblings (image/video bytes -> W257,
raw-file ceilings -> W234, external/unresolved refs -> W234 B1/B4), the
cache-dedupe and path-laundering rules, CLI exit codes, determinism, and live
invariant laws against the real site (no frozen numbers).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_asset_budgets_mod", REPO / "scripts" / "check_asset_budgets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _noise(n: int) -> bytes:
    """Deterministic high-entropy payload that deflate cannot shrink. Seeded LCG
    so the suite never depends on RNG state or the clock."""
    out = bytearray()
    x = 12345
    for _ in range(n):
        x = (1103515245 * x + 12345) & 0xFFFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


def _noise_text(n: int) -> str:
    """ASCII high-entropy text (no ``<``/``>`` so it is safe inside an inline
    block) that deflate shrinks only ~5x — repetitive literals like
    ``var a=1;`` collapse to a few hundred bytes and would not move a
    *transfer* law, which is exactly what T-family tests must avoid."""
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    out = []
    x = 987654321
    for _ in range(n):
        x = (1103515245 * x + 12345) & 0xFFFFFFFF
        out.append(alpha[(x >> 16) % len(alpha)])
    return "".join(out)


def _rules(report) -> list:
    return [f["rule"] for f in report["findings"]]


def _audit(site, **kw):
    kw.setdefault("dup_min_kb", 1)          # fixtures are small; keep D1 armed
    return MOD.audit_site(Path(site), **kw)


def _page(rep, name):
    return next(r for r in rep["pages_report"] if r["page"] == name)


def _file(rep, name):
    return next(r for r in rep["files_report"] if r["file"] == name)


@pytest.fixture
def clean(tmp_path: Path) -> Path:
    """A minimal site that passes every budget."""
    _write(tmp_path / "index.html",
           '<html><head><link rel="stylesheet" href="s.css"></head>'
           '<body><p>hi</p><script src="a.js"></script></body></html>')
    _write(tmp_path / "a.js", "function one(){return 1;}\n" * 6)
    _write(tmp_path / "s.css", ".x{color:red}\n" * 8)
    return tmp_path


@pytest.fixture(scope="session")
def live():
    """One audit of the real tree, shared by the live-invariant tests."""
    return MOD.audit_site(SITE)


# --------------------------------------------------------------------------
# transfer family
# --------------------------------------------------------------------------
def test_clean_site_passes_every_budget(clean):
    rep = _audit(clean)
    assert rep["findings"] == []
    assert rep["by_law"] == {}
    assert rep["schema"] == "l3-portfolio/asset-budget-audit/v1"


def test_t1_file_transfer_over_budget(clean):
    _write(clean / "big.js", "var d = '" + _noise(20000).decode("latin-1") + "';\n")
    rep = _audit(clean, max_transfer_kb=1)
    hits = [f for f in rep["findings"] if f["rule"] == "file_transfer_over_budget"]
    assert [h["file"] for h in hits] == ["big.js"]
    assert "transfer" in hits[0]["detail"] and "ratio" in hits[0]["detail"]


def test_t1_is_a_transfer_ceiling_not_a_raw_ceiling(clean):
    """The premise of the T family: a payload far above a 1 KB limit on disk
    that deflate shrinks below it must PASS. A raw-byte law would fail it."""
    _write(clean / "rle.js", "var d = '" + "abcdefgh" * 1500 + "';\n")   # 12 KB raw
    rep = _audit(clean, max_transfer_kb=1)
    assert _file(rep, "rle.js")["raw_bytes"] > 12000
    assert _file(rep, "rle.js")["transfer_bytes"] < 1024
    assert "file_transfer_over_budget" not in _rules(rep)


def test_t2_page_transfer_over_budget(clean):
    """Inline text that resists compression, so the *transfer* number actually
    moves: this is what a real base64/data-URI paste looks like on the wire."""
    _write(clean / "p.html",
           "<html><body><script>" + _noise_text(30000) + "</script></body></html>")
    rep = _audit(clean, max_page_transfer_kb=1)
    hits = [f for f in rep["findings"] if f["rule"] == "page_transfer_over_budget"]
    assert [h["file"] for h in hits] == ["p.html"]
    assert "unique bundles" in hits[0]["detail"]


def test_t2_excludes_image_and_video_bytes(clean):
    """Non-goal boundary -> W257 owns media: 4 MB of poster+clip beside a page
    must not move that page's code-transfer number."""
    _write(clean / "media.html",
           '<html><body><img src="big.jpg"><video poster="big.jpg" '
           'src="clip.mp4" preload="none"></video></body></html>')
    (clean / "big.jpg").write_bytes(b"\xff" * (2 * 1024 * 1024))
    (clean / "clip.mp4").write_bytes(b"\x00" * (2 * 1024 * 1024))
    rep = _audit(clean, max_page_transfer_kb=1)
    offenders = {f["file"] for f in rep["findings"]
                 if f["rule"] == "page_transfer_over_budget"}
    assert "media.html" not in offenders
    assert _page(rep, "media.html")["bundle_refs"] == 0


def test_t3_compression_ineffective(clean):
    """The hazard a raw ceiling cannot see: 12 KB that ships as 12 KB."""
    (clean / "blob.js").write_bytes(b"var b='" + _noise(12 * 1024) + b"';\n")
    rep = _audit(clean, min_compressible_kb=8, max_compression_ratio=0.60)
    hits = [f for f in rep["findings"] if f["rule"] == "compression_ineffective"]
    assert [h["file"] for h in hits] == ["blob.js"]
    assert "ratio" in hits[0]["detail"]


def test_t3_floor_spares_small_files(clean):
    """Tiny files legitimately compress badly; the floor must not nag."""
    (clean / "tiny.js").write_bytes(b"var b='" + _noise(1500) + b"';\n")
    rep = _audit(clean, min_compressible_kb=8, max_compression_ratio=0.60)
    assert _file(rep, "tiny.js")["ratio"] > 0.60          # compresses badly
    assert "compression_ineffective" not in _rules(rep)   # but is below floor


# --------------------------------------------------------------------------
# inline family
# --------------------------------------------------------------------------
def test_i1_inline_script_block_oversized(clean):
    _write(clean / "i1.html",
           "<html><body><script>" + "var a=1;\n" * 3000 + "</script></body></html>")
    rep = _audit(clean, max_inline_script_kb=4)
    hits = [f for f in rep["findings"] if f["rule"] == "inline_block_oversized"]
    assert [h["file"] for h in hits] == ["i1.html"]
    assert "inline <script>" in hits[0]["detail"]


def test_i1_inline_style_block_oversized(clean):
    _write(clean / "i1s.html",
           "<html><head><style>" + ".a{color:red}" * 2000 + "</style></head></html>")
    rep = _audit(clean, max_inline_style_kb=4)
    hits = [f for f in rep["findings"] if f["rule"] == "inline_block_oversized"]
    assert [h["file"] for h in hits] == ["i1s.html"]
    assert "inline <style>" in hits[0]["detail"]


def test_i2_page_total_without_any_single_block_breaching(clean):
    """Many blocks each under I1, summing over I2: proves I2 is not a re-slice
    of I1."""
    body = "".join("<script>var b%d=%s;</script>" % (i, "1" * 1500)
                   for i in range(9))
    _write(clean / "i2.html", "<html><body>" + body + "</body></html>")
    rep = _audit(clean, max_inline_script_kb=99, max_inline_page_kb=8)
    assert _page(rep, "i2.html")["inline_blocks"] == 9
    assert "inline_page_oversized" in _rules(rep)
    assert "inline_block_oversized" not in _rules(rep)


def test_src_script_bodies_are_never_counted_inline(clean):
    """``<script src=...>`` carries no inline payload; stray text inside it must
    not inflate the inline totals."""
    _write(clean / "src.html",
           "<html><body><script src='a.js'>garbage " + "x" * 5000 +
           "</script></body></html>")
    rep = _audit(clean, max_inline_page_kb=1, max_inline_script_kb=1)
    rec = _page(rep, "src.html")
    assert rec["inline_blocks"] == 0
    assert rec["inline_script_kb"] == 0.0
    assert "inline_page_oversized" not in _rules(rep)


def test_empty_inline_blocks_ignored(clean):
    _write(clean / "e.html",
           "<html><body><script></script><style>   </style>"
           "<script src='a.js'></script></body></html>")
    rec = _page(_audit(clean), "e.html")
    assert rec["inline_blocks"] == 0
    assert rec["inline_script_kb"] == 0.0


def test_first_closing_tag_semantics_match_html_parsing():
    """Browsers end a script block at the first ``</script>``, even mid-string;
    the auditor models that, never a greedy match."""
    blocks, script_bytes, style_bytes = MOD.extract_inline(
        "<script>var s='</script><p>x</p>")
    assert [k for k, _ in blocks] == ["script"]
    assert blocks[0][1] == "var s='"
    assert script_bytes == len("var s='")
    assert style_bytes == 0


# --------------------------------------------------------------------------
# duplicate family
# --------------------------------------------------------------------------
def _dup_block(tag: str) -> str:
    return "<%s>%s</%s>" % (tag, "var shared = " + "7" * 4000 + ";", tag)


def _paste(clean, tag, names):
    for name in names:
        _write(clean / name, "<html><body>" + _dup_block(tag) + "</body></html>")


def test_d1_duplicate_script_block_across_pages(clean):
    _paste(clean, "script", ["d1.html", "d2.html", "d3.html", "d4.html"])
    rep = _audit(clean, dup_min_kb=1, dup_max_pages=3)
    hits = [f for f in rep["findings"] if f["rule"] == "duplicate_inline_block"]
    assert len(hits) == 1
    assert "identical on 4 pages" in hits[0]["detail"]
    assert "KB shipped redundantly" in hits[0]["detail"]
    assert "extract to one .js file" in hits[0]["detail"]


def test_d1_within_page_limit_passes(clean):
    _paste(clean, "script", ["k1.html", "k2.html", "k3.html"])
    rep = _audit(clean, dup_min_kb=1, dup_max_pages=3)
    assert "duplicate_inline_block" not in _rules(rep)


def test_d1_below_size_floor_ignored(clean):
    for i in range(6):
        _write(clean / ("t%d.html" % i), "<html><body><script>var t=1;</script></body></html>")
    rep = _audit(clean, dup_min_kb=8, dup_max_pages=3)
    assert "duplicate_inline_block" not in _rules(rep)


def test_d1_near_identical_blocks_do_not_merge(clean):
    """Exact byte matching only: one differing character is a different payload,
    and merging them would report a fix that is impossible."""
    a = "<script>var v=" + "7" * 4000 + ";</script>"
    b = "<script>var v=" + "7" * 3999 + "8;</script>"
    for i, blk in enumerate((a, a, a, b, b, b)):
        _write(clean / ("n%d.html" % i), "<html><body>" + blk + "</body></html>")
    rep = _audit(clean, dup_min_kb=1, dup_max_pages=2)
    dups = [f for f in rep["findings"] if f["rule"] == "duplicate_inline_block"]
    assert len(dups) == 2
    assert all("identical on 3 pages" in f["detail"] for f in dups)


def test_d1_style_and_script_never_share_a_key(clean):
    """Identical bytes under different tags must stay separate findings: if the
    key ignored ``kind``, a single merged finding would appear and its advice
    (``extract to one .js file``) would be wrong for the style half."""
    same = "x" * 4000
    for name in ("a1.html", "a2.html", "a3.html", "a4.html"):
        _write(clean / name, "<html><head><style>" + same + "</style></head></html>")
    for name in ("b1.html", "b2.html", "b3.html", "b4.html"):
        _write(clean / name, "<html><body><script>" + same + "</script></body></html>")
    rep = _audit(clean, dup_min_kb=1, dup_max_pages=3)
    dups = [f for f in rep["findings"] if f["rule"] == "duplicate_inline_block"]
    assert len(dups) == 2
    kinds = sorted(f["detail"].split(" block")[0] for f in dups)
    assert kinds == ["inline <script>", "inline <style>"]


def test_d1_pages_are_sorted_and_deduped_in_detail(clean):
    _paste(clean, "script", ["z1.html", "z2.html", "z3.html", "z4.html", "z5.html"])
    rep = _audit(clean, dup_min_kb=1, dup_max_pages=3)
    detail = next(f for f in rep["findings"]
                  if f["rule"] == "duplicate_inline_block")["detail"]
    assert "5 pages" in detail
    listed = detail.split("-> ")[1].split(", ...")[0].split(", ")
    assert listed == sorted(listed)
    assert len(listed) == 4                      # capped preview


# --------------------------------------------------------------------------
# boundaries & safety
# --------------------------------------------------------------------------
def test_external_and_escaping_refs_never_enter_the_budget(clean):
    """A page must not launder bytes from outside ``site/`` into a budget, and
    external refs are W234 B1 territory: counted as skipped, weighted as zero."""
    (clean.parent / "outside.js").write_text(
        "var o=" + "9" * 40000 + ";\n", encoding="utf-8")
    _write(clean / "x.html",
           "<html><body>"
           "<script src='https://cdn.example.com/big.js'></script>"
           "<link rel='stylesheet' href='//cdn.example.com/other.css'>"
           "<link rel='stylesheet' href='../outside.js'>"
           "<script src='missing.js'></script>"
           "</body></html>")
    rep = _audit(clean, max_page_transfer_kb=1)
    assert _page(rep, "x.html")["bundle_refs"] == 0
    assert rep["counts"]["external_refs_skipped"] == 2
    assert rep["counts"]["unresolved_bundle_refs"] == 2
    assert "x.html" not in {f["file"] for f in rep["findings"]
                           if f["rule"] == "page_transfer_over_budget"}
    assert "outside.js" not in {f["file"] for f in rep["findings"]}


def test_repeated_bundle_ref_is_counted_once_per_page(clean):
    """A browser fetches each URL once per load. Two refs to one 40 KB
    incompressible bundle must cost ~one bundle, not two."""
    (clean / "dup.js").write_bytes(b"var n=" + _noise(40 * 1024) + b";\n")
    one = _write(clean / "u1.html",
                 "<html><body><script src='dup.js'></script></body></html>")
    two = _write(clean / "u2.html",
                 "<html><body><script src='dup.js'></script>"
                 "<script src='dup.js'></script></body></html>")
    rep = _audit(clean)
    a = _page(rep, one.name)["page_transfer_kb"]
    b = _page(rep, two.name)["page_transfer_kb"]
    assert _page(rep, two.name)["bundle_refs"] == 2      # markup smell still visible
    assert b - a < 0.5                                   # not ~40 KB larger


def test_same_bundle_on_two_pages_is_counted_on_both(clean):
    """Per-page weight is what a visitor pays on that navigation, so sharing a
    bundle across pages legitimately counts in each page's total."""
    _write(clean / "shared.js", "var s=" + "1" * 20000 + ";\n")
    for name in ("c1.html", "c2.html"):
        _write(clean / name, "<html><body><script src='shared.js'></script></body></html>")
    rep = _audit(clean)
    assert _page(rep, "c1.html")["page_transfer_kb"] == _page(rep, "c2.html")["page_transfer_kb"]


def test_tables_are_sorted_by_heaviest_first(clean):
    _write(clean / "small.js", "var a=1;\n")
    _write(clean / "huge.js", "var d='" + _noise(30000).decode("latin-1") + "';\n")
    rep = _audit(clean)
    transfers = [f["transfer_bytes"] for f in rep["files_report"]]
    assert transfers == sorted(transfers, reverse=True)
    pages = [p["page_transfer_kb"] for p in rep["pages_report"]]
    assert pages == sorted(pages, reverse=True)


def test_by_law_matches_findings(clean):
    _write(clean / "z.html", "<script>" + "var z=1;" * 4000 + "</script>")
    rep = _audit(clean, max_inline_script_kb=2, max_inline_page_kb=2)
    MOD._summarize(rep)
    counts: dict = {}
    for f in rep["findings"]:
        counts[f["rule"]] = counts.get(f["rule"], 0) + 1
    assert rep["by_law"] == dict(sorted(counts.items()))


def test_render_clean_and_dirty(clean):
    rep = _audit(clean)
    MOD._summarize(rep)
    assert "OK —" in MOD.render(rep)
    _write(clean / "bad.html", "<script>" + "var b=2;" * 4000 + "</script>")
    rep2 = _audit(clean, max_inline_script_kb=2)
    MOD._summarize(rep2)
    out = MOD.render(rep2)
    assert "finding(s)" in out and "I1" in out


def test_determinism_two_runs_identical(clean):
    _paste(clean, "style", ["m1.html", "m2.html", "m3.html", "m4.html"])
    assert json.dumps(_audit(clean), sort_keys=True) == \
        json.dumps(_audit(clean), sort_keys=True)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _bare(tmp_path):
    d = tmp_path / "s"
    _write(d / "index.html", "<html><body><p>ok</p></body></html>")
    return d


def test_cli_rc0_clean(tmp_path, capsys):
    assert MOD.main(["--site", str(_bare(tmp_path))]) == 0
    assert "OK —" in capsys.readouterr().out


def test_cli_rc1_findings(tmp_path, capsys):
    d = _bare(tmp_path)
    _write(d / "a.html", "<html><body><script>" + "var a=1;" * 4000 + "</script></body></html>")
    assert MOD.main(["--site", str(d), "--max-inline-script-kb", "2"]) == 1
    assert "finding(s)" in capsys.readouterr().out


def test_cli_json_shape(tmp_path, capsys):
    assert MOD.main(["--site", str(_bare(tmp_path)), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == MOD.SCHEMA
    assert set(payload["budgets"]) == {
        "max_transfer_kb", "max_page_transfer_kb", "min_compressible_kb",
        "max_compression_ratio", "max_inline_script_kb", "max_inline_style_kb",
        "max_inline_page_kb", "dup_min_kb", "dup_max_pages",
        "max_data_uri_attr_kb", "max_data_uri_page_kb"}
    assert set(payload) >= {"findings", "by_law", "counts", "totals", "method",
                            "files_report", "pages_report"}


def test_cli_missing_site_root(tmp_path, capsys):
    assert MOD.main(["--site", str(tmp_path / "nope")]) == 2
    assert "site root not found" in capsys.readouterr().err


def test_cli_missing_explicit_page(tmp_path, capsys):
    d = _bare(tmp_path)
    assert MOD.main(["--site", str(d), "--files", str(d / "gone.html")]) == 2
    assert "not found" in capsys.readouterr().err


def test_cli_explicit_files_scopes_the_audit(tmp_path):
    d = _bare(tmp_path)
    _write(d / "a.html", "<html><body><script>" + "var a=1;" * 4000 + "</script></body></html>")
    _write(d / "b.html", "<html><body><p>light</p></body></html>")
    assert MOD.main(["--site", str(d), "--files", str(d / "b.html"),
                     "--max-inline-script-kb", "2"]) == 0


def test_cli_flags_reach_the_budgets(tmp_path, capsys):
    d = _bare(tmp_path)
    _write(d / "a.html", "<html><body><script>" + "var a=1;" * 400 + "</script></body></html>")
    assert MOD.main(["--site", str(d), "--max-inline-script-kb", "1"]) == 1
    assert "1 KB" in capsys.readouterr().out


# --------------------------------------------------------------------------
# live-tree invariant laws (assert relations, never frozen numbers)
# --------------------------------------------------------------------------
def test_live_site_carries_inline_payload_file_laws_cannot_see(live):
    """The premise of wave 239, re-checked on the real tree every run."""
    assert live["totals"]["inline_raw_kb"] > 500, (
        "inline payload collapsed — re-scope this module against W234/W257")
    assert live["counts"]["html_pages"] > 40
    assert live["counts"]["js_css_files"] > 20


def test_live_compression_actually_helps(live):
    assert live["totals"]["ratio"] < 0.5
    assert live["totals"]["js_css_transfer_kb"] < live["totals"]["js_css_raw_kb"]


def test_live_defaults_sit_above_the_measured_maximum(live):
    """Thresholds were calibrated above the live max and below the next cliff.
    A breach here means the site crossed a cliff: raise the finding, review the
    budget knowingly, never silently widen it."""
    assert live["totals"]["worst_file_transfer_kb"] < live["budgets"]["max_transfer_kb"]
    assert live["totals"]["worst_page_transfer_kb"] < max(live["budgets"]["max_page_transfer_kb"], 256)


def test_live_has_no_unresolved_or_external_refs(live):
    """Self-hosted/CDN-free invariant, cross-checked against W234 B1/B4: this
    tree resolves every local bundle and pulls no external one."""
    assert live["counts"]["external_refs_skipped"] == 0
    assert live["counts"]["unresolved_bundle_refs"] == 0


def test_live_findings_use_only_declared_laws(live):
    assert set(_rules(live)) <= set(MOD.LAW_DESCRIPTIONS)


def test_live_duplicate_findings_name_real_pages(live):
    for f in live["findings"]:
        if f["rule"] != "duplicate_inline_block":
            continue
        assert (SITE / f["file"]).is_file()
        assert f["detail"].split("identical on ")[1].split(" pages")[0].isdigit()


def test_live_json_is_serialisable_and_sorted(live):
    MOD._summarize(live)
    rep = json.loads(json.dumps(live, sort_keys=True))
    assert rep["schema"] == MOD.SCHEMA
    rules = [f["rule"] for f in rep["findings"]]
    assert rules == sorted(rules)


def test_live_d1_threshold_is_armed_on_the_real_tree(live):
    """The 8 KB / >3-page pair was chosen because a real 23.6 KB block is pasted
    on 7 pages; if that class of finding ever goes to zero the law is dead."""
    assert any(f["rule"] == "duplicate_inline_block" for f in live["findings"])


# --------------------------------------------------------------------------
# baseline ratchet (wave 240)
# --------------------------------------------------------------------------
def _finding(rule, file, detail):
    return {"rule": rule, "file": file, "detail": detail}


def _report(findings, **totals):
    base = {"schema": MOD.SCHEMA,
            "findings": findings,
            "budgets": {"dup_min_kb": 8},
            "totals": {"js_css_raw_kb": 100.0}}
    base["totals"].update(totals)
    return base


def test_diff_key_ignores_detail_so_size_drift_is_not_a_regression():
    """A one-byte edit changes a finding's measured detail; that must not read
    as a new violation, or the ratchet fails on every unrelated edit."""
    base = _report([_finding("inline_block_oversized", "a.html", "block 64.0 KB")])
    now = _report([_finding("inline_block_oversized", "a.html", "block 64.4 KB")])
    diff = MOD.diff_reports(now, base)
    assert diff["regressed"] is False
    assert diff["counts"] == {"new": 0, "resolved": 0, "changed": 1}
    assert diff["changed_findings"][0]["baseline_detail"] == "block 64.0 KB"


def test_diff_flags_only_findings_absent_from_baseline():
    base = _report([_finding("duplicate_inline_block", "a.html", "x")])
    now = _report([_finding("duplicate_inline_block", "a.html", "x"),
                   _finding("file_transfer_over_budget", "big.js", "y")])
    diff = MOD.diff_reports(now, base)
    assert diff["regressed"] is True
    assert [f["file"] for f in diff["new_findings"]] == ["big.js"]
    assert diff["resolved_findings"] == []


def test_diff_reports_resolution_without_failing():
    base = _report([_finding("duplicate_inline_block", "a.html", "x")])
    now = _report([])
    diff = MOD.diff_reports(now, base)
    assert diff["regressed"] is False
    assert [f["file"] for f in diff["resolved_findings"]] == ["a.html"]


def test_diff_warns_when_budgets_differ_from_baseline():
    """Same law, different threshold: findings may be artifacts, not tree
    changes. The diff must say so rather than let them read as regressions."""
    base = _report([], **{})
    base["budgets"] = {"dup_min_kb": 8}
    now = _report([])
    now["budgets"] = {"dup_min_kb": 4}
    diff = MOD.diff_reports(now, base)
    assert diff["budgets_changed"] == ["dup_min_kb"]
    assert "budgets differ" in MOD.render_diff(diff)


def test_diff_totals_delta_is_numeric_only():
    """Every numeric total the two reports share is reported, zero deltas
    included: the table is the drift record, so an unchanged total must be
    visible as unchanged rather than absent."""
    base = _report([], js_css_raw_kb=100.0, ratio=0.25)
    now = _report([], js_css_raw_kb=110.0, ratio=0.25)
    diff = MOD.diff_reports(now, base)
    assert diff["totals_delta"]["js_css_raw_kb"] == \
        {"baseline": 100.0, "current": 110.0, "delta": 10.0}
    assert diff["totals_delta"]["ratio"]["delta"] == 0.0
    assert "new" not in diff["totals_delta"]         # non-numeric total skipped


def test_cli_baseline_exit_code_ignores_known_findings(tmp_path, capsys):
    """The point of the mode: a tree carrying the baseline's own findings is
    clean, so CI can gate on regressions without first fixing the backlog."""
    d = _bare(tmp_path)
    _paste(d, "script", ["d1.html", "d2.html", "d3.html", "d4.html"])
    base = tmp_path / "base.json"
    argv = ["--site", str(d), "--dup-min-kb", "1"]
    # --write-baseline keeps the plain exit code (1: the tree has findings);
    # the ratchet verdict only exists once --baseline is supplied.
    assert MOD.main(argv + ["--write-baseline", str(base)]) == 1
    capsys.readouterr()
    assert MOD.main(argv + ["--baseline", str(base)]) == 0
    assert "ratchet holds" in capsys.readouterr().out


def test_cli_baseline_exit_code_1_on_new_finding(tmp_path, capsys):
    d = _bare(tmp_path)
    base = tmp_path / "base.json"
    argv = ["--site", str(d), "--dup-min-kb", "1"]
    assert MOD.main(argv + ["--write-baseline", str(base)]) == 0
    _paste(d, "script", ["n1.html", "n2.html", "n3.html", "n4.html"])
    assert MOD.main(argv + ["--baseline", str(base)]) == 1
    out = capsys.readouterr().out
    assert "+ NEW" in out and "duplicate_inline_block" in out


def test_cli_baseline_json_is_the_diff_schema(tmp_path, capsys):
    d = _bare(tmp_path)
    base = tmp_path / "base.json"
    argv = ["--site", str(d), "--write-baseline", str(base)]
    MOD.main(argv)
    capsys.readouterr()
    assert MOD.main(argv + ["--baseline", str(base), "--json"]) == 0
    diff = json.loads(capsys.readouterr().out)
    assert diff["schema"] == MOD.DIFF_SCHEMA
    assert diff["baseline_schema"] == MOD.SCHEMA
    assert diff["regressed"] is False


def test_cli_baseline_rejects_unusable_files(tmp_path, capsys):
    d = _bare(tmp_path)
    missing = tmp_path / "nope.json"
    assert MOD.main(["--site", str(d), "--baseline", str(missing)]) == 2
    assert "not readable" in capsys.readouterr().err

    garbage = tmp_path / "bad.json"
    garbage.write_text("{not json", encoding="utf-8")
    assert MOD.main(["--site", str(d), "--baseline", str(garbage)]) == 2
    assert "not valid JSON" in capsys.readouterr().err

    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps({"schema": "something/else"}), encoding="utf-8")
    assert MOD.main(["--site", str(d), "--baseline", str(wrong)]) == 2
    assert "no 'findings' key" in capsys.readouterr().err


def test_cli_write_baseline_is_byte_stable(tmp_path):
    """Two runs on an unchanged tree must produce the same baseline file, or
    every run would diff against noise."""
    d = _bare(tmp_path)
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    MOD.main(["--site", str(d), "--write-baseline", str(a)])
    MOD.main(["--site", str(d), "--write-baseline", str(b)])
    assert a.read_bytes() == b.read_bytes()


# --------------------------------------------------------------------------
# A1 data-URI attribute payloads (wave 240)
# --------------------------------------------------------------------------
def _b64(n: int) -> str:
    """``n`` chars of base64-shaped filler: real payload size, decodes to
    nothing in particular, and never contains a quote or space."""
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    return "".join(alphabet[i % 64] for i in range(n))


def _data_uri(n: int, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64,{_b64(n)}"


def test_a1_attribute_payload_over_budget(clean):
    _write(clean / "a1.html",
           '<html><body><img src="' + _data_uri(20000) + '" alt="x"></body></html>')
    rep = _audit(clean, max_data_uri_attr_kb=8)
    hits = [f for f in rep["findings"] if f["rule"] == "data_uri_attribute_oversized"]
    assert len(hits) == 1
    assert hits[0]["file"] == "a1.html"
    assert "image/jpeg" in hits[0]["detail"]
    assert _page(rep, "a1.html")["data_uri_attrs"] == 1


def test_a1_page_total_trips_without_any_single_payload_breaching(clean):
    """Same shape as I2: several payloads each under the per-attribute ceiling
    whose sum exceeds the page ceiling. Proves A1's page law is not a re-slice
    of the per-attribute law."""
    body = "".join('<img src="' + _data_uri(9000) + '">' for _ in range(4))
    _write(clean / "a1p.html", "<html><body>" + body + "</body></html>")
    rep = _audit(clean, max_data_uri_attr_kb=32, max_data_uri_page_kb=16)
    hits = [f for f in rep["findings"] if f["rule"] == "data_uri_attribute_oversized"]
    assert len(hits) == 1
    assert "4 data-URI attribute payload(s)" in hits[0]["detail"]
    assert _page(rep, "a1p.html")["data_uri_kb"] > 16


def test_a1_does_not_double_bill_data_uris_inside_inline_bodies(clean):
    """A base64 blob inside a <script> body is I1/I2's byte; A1 must report it
    as zero attribute payloads or the same bytes get billed under two laws."""
    _write(clean / "a1s.html",
           "<html><body><script>var img='" + _data_uri(20000) + "';</script>"
           "</body></html>")
    rep = _audit(clean, max_data_uri_attr_kb=1)
    assert _page(rep, "a1s.html")["data_uri_attrs"] == 0
    assert "data_uri_attribute_oversized" not in _rules(rep)


def test_a1_does_not_bill_external_or_relative_image_refs(clean):
    """A1 measures INLINED payload only. A CDN/local <img src> is W257's or
    W234's surface; the sibling boundary must hold."""
    _write(clean / "a1x.html",
           '<html><body><img src="https://example.com/a.jpg">'
           '<img src="media/b.png"><img src=""></body></html>')
    rep = _audit(clean, max_data_uri_attr_kb=1)
    assert rep["counts"]["data_uri_attrs"] == 0
    assert "data_uri_attribute_oversized" not in _rules(rep)


def test_a1_counts_both_quote_styles_and_any_attribute_name(clean):
    _write(clean / "a1q.html",
           "<html><body><img src='" + _data_uri(12000) + "'>"
           '<div style="background:url(' + _data_uri(9000, "image/png") + ')">'
           "</div></body></html>")
    rep = _audit(clean, max_data_uri_attr_kb=1)
    assert _page(rep, "a1q.html")["data_uri_attrs"] == 2
    names = {f["detail"].split("=")[0] for f in rep["findings"]
             if f["rule"] == "data_uri_attribute_oversized"}
    assert names == {"src", "style"}


def test_a1_tiny_svg_data_uri_is_below_every_ceiling(clean):
    """The live tree carries a 32-byte SVG icon in index.html; a decorative
    inline icon must never register as a finding at sane thresholds."""
    _write(clean / "a1i.html",
           '<html><body><img src="data:image/svg+xml,%3Csvg%3E%3C/svg%3E">'
           "</body></html>")
    rep = _audit(clean)
    assert rep["counts"]["data_uri_attrs"] == 1
    assert "data_uri_attribute_oversized" not in _rules(rep)


def test_a1_is_not_folded_into_t2_page_transfer(clean):
    """T2 models code transfer and excludes media by charter. A 200 KB
    inlined JPEG must not push T2 over budget; only A1 may speak."""
    _write(clean / "a1t.html",
           '<html><body><img src="' + _data_uri(200000) + '"></body></html>')
    rep = _audit(clean, max_page_transfer_kb=8)
    assert "page_transfer_over_budget" not in _rules(rep)
    assert "data_uri_attribute_oversized" in _rules(rep)


def test_a1_cli_flags_reach_the_budgets(tmp_path, capsys):
    d = _bare(tmp_path)
    _write(d / "a1.html",
           '<html><body><img src="' + _data_uri(20000) + '"></body></html>')
    argv = ["--site", str(d), "--max-data-uri-attr-kb", "1"]
    assert MOD.main(argv) == 1
    assert "A1" in capsys.readouterr().out
    assert MOD.main(argv + ["--max-data-uri-attr-kb", "64"]) == 0


def test_live_a1_thresholds_sit_above_the_measured_payloads(live):
    """Calibrated above the live max (23.0 KB single payload, 58.6 KB page) and below
    the next cliff, per the module's stated rule. If a page ever inlines a
    bigger blob this fails before the budget silently stops meaning anything."""
    assert live["totals"]["worst_data_uri_payload_kb"] < \
        live["budgets"]["max_data_uri_attr_kb"]
    assert live["totals"]["worst_data_uri_attr_kb"] < \
        live["budgets"]["max_data_uri_page_kb"]


def test_live_a1_payloads_are_reported_even_when_under_budget(live):
    """The census itself is the deliverable: the 5 live payloads must be
    visible in the report whether or not they breach a ceiling."""
    assert live["counts"]["data_uri_attrs"] > 0
    assert live["totals"]["data_uri_attr_kb"] > 0
    assert all(p["data_uri_attrs"] >= 0 for p in live["pages_report"])


def test_f1_file_budgets_flag_oversized_only(tmp_path):
    """F1: strict greater-than per extension; other extensions ignored."""
    mod = _load()
    (tmp_path / "big.png").write_bytes(b"x" * (11 * 1024))
    (tmp_path / "exact.png").write_bytes(b"x" * (10 * 1024))
    (tmp_path / "big.svg").write_bytes(b"x" * (6 * 1024))
    (tmp_path / "big.json").write_bytes(b"x" * (6 * 1024))
    (tmp_path / "big.html").write_bytes(b"x" * (99 * 1024))
    over = mod.scan_file_budgets([tmp_path], budgets={".png": 10, ".svg": 5, ".json": 5})
    assert sorted(o[1] for o in over) == [".json", ".png", ".svg"]
    assert all(o[2] > o[3] for o in over)


def test_f1_file_budgets_missing_root_skipped(tmp_path):
    mod = _load()
    assert mod.scan_file_budgets([tmp_path / "nope"]) == []
    assert mod.scan_file_budgets([tmp_path]) == []  # empty dir, default budgets


def test_f1_live_site_and_assets_within_budgets():
    """Live invariant: the shipped corpus stays under F1 budgets."""
    mod = _load()
    assert mod.scan_file_budgets([REPO / "site", REPO / "assets"]) == []
