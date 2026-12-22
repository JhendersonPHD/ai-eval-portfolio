#!/usr/bin/env python3
"""test_check_meta_description_bounds.py — targeted pins for
scripts/check_meta_description_bounds.py.

W167: one fixture per law on tmp_path only (no full-repo pytest), plus a
live read-only tie asserting DERIVED invariants over the real site (never a
frozen count).

Run: /usr/bin/python3 -m pytest test_check_meta_description_bounds.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_meta_description_bounds.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_meta_description_bounds as mod  # noqa: E402


def _site(tmp_path: Path, pages: dict) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return site


def _page(*, title="A perfectly ordinary portfolio title",
          desc="A description of exactly the sort of length that a search "
               "engine will render without truncating it anywhere.",
          og=None, skip=False, head_extra="") -> str:
    parts = [f"<title>{title}</title>"] if title is not None else []
    if desc is not None:
        parts.append(f'<meta name="description" content="{desc}">')
    if og is not None:
        parts.append(f'<meta property="og:description" content="{og}">')
    if skip:
        parts.append(f'<meta name="{mod.SKIP_META}" content="skip">')
    parts.append(head_extra)
    return (f"<!doctype html><html><head>{''.join(parts)}</head>"
            f"<body><main>x</main></body></html>")


def _audit(site: Path, **kw) -> dict:
    return mod.audit_site(site, None, **kw)


def _rules(payload: dict, page: str = None) -> set:
    return {f["rule"] for f in payload["findings"]
            if page is None or f["page"] == page}


CLEAN = _page(og="A description of exactly the sort of length that a search "
                 "engine will render without truncating it anywhere.")


# -- shape / determinism ------------------------------------------------
def test_clean_page_has_no_findings(tmp_path):
    payload = _audit(_site(tmp_path, {"index.html": CLEAN}))
    assert payload["finding_count"] == 0, payload["findings"]
    assert payload["clean"] is True
    assert payload["error_count"] == 0


def test_payload_shape_and_determinism(tmp_path):
    site = _site(tmp_path, {"index.html": CLEAN, "b.html": CLEAN})
    a, b = _audit(site), _audit(site)
    assert a == b
    assert a["schema"] == "l3-portfolio/meta-description-bounds/v1"
    assert a["pages_audited"] == 2
    assert set(a["pages"][0]) == {"page", "title_chars", "description_chars",
                                  "skipped"}
    assert a["finding_count"] == len(a["findings"])
    assert a["error_count"] == sum(1 for f in a["findings"]
                                   if f["severity"] == "error")


def test_findings_are_sorted(tmp_path):
    pages = {f"p{i}.html": _page(title=f"t{i}" * 40) for i in range(4)}
    findings = _audit(_site(tmp_path, pages))["findings"]
    keys = [(f["page"], f["rule"], f["detail"]) for f in findings]
    assert keys == sorted(keys)


# -- T1..T4 titles ------------------------------------------------------
def test_title_missing(tmp_path):
    html = _page(title=None)
    payload = _audit(_site(tmp_path, {"a.html": html}))
    assert "title_missing" in _rules(payload)
    assert payload["pages"][0]["title_chars"] is None


def test_title_empty(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(title="   &nbsp; ")}))
    assert "title_empty" in _rules(payload)


def test_title_too_long(tmp_path):
    long = "A" * 61
    payload = _audit(_site(tmp_path, {"a.html": _page(title=long)}))
    hit = [f for f in payload["findings"] if f["rule"] == "title_too_long"]
    assert len(hit) == 1
    assert hit[0]["severity"] == "advisory"
    assert "61 chars > 60" in hit[0]["detail"]
    assert "~600px" in hit[0]["detail"]


def test_title_at_bound_is_clean(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(title="A" * 60)}))
    assert "title_too_long" not in _rules(payload)


def test_title_too_short(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(title="Too short")}))
    assert "title_too_short" in _rules(payload)


def test_title_bounds_are_configurable(tmp_path):
    html = _page(title="A" * 61)
    assert "title_too_long" not in _rules(
        _audit(_site(tmp_path, {"a.html": html}), max_title_chars=80))
    assert "title_too_short" not in _rules(
        _audit(_site(tmp_path, {"a.html": html}), min_title_chars=1))


def test_title_entity_and_whitespace_normalisation(tmp_path):
    # &mdash; decodes to one char; runs of whitespace collapse -> length law
    # judges the DECODED length, not the raw source length.
    raw = "Eval&nbsp;&mdash;&nbsp;portfolio   case studies and more"
    payload = _audit(_site(tmp_path, {"a.html": _page(title=raw)}))
    assert payload["pages"][0]["title_chars"] == len(mod.norm(raw))


# -- D1..D4 descriptions ------------------------------------------------
def test_description_missing(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(desc=None)}))
    assert "description_missing" in _rules(payload)
    assert payload["pages"][0]["description_chars"] is None


def test_description_empty(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(desc="  ")}))
    assert "description_empty" in _rules(payload)


def test_description_too_long(tmp_path):
    long = "d" * 161
    hit = [f for f in _audit(_site(tmp_path, {"a.html": _page(desc=long)}))
           ["findings"] if f["rule"] == "description_too_long"]
    assert len(hit) == 1
    assert hit[0]["severity"] == "advisory"
    assert "161 chars > 160" in hit[0]["detail"]
    assert "~920px desktop" in hit[0]["detail"]


def test_description_at_bound_is_clean(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(desc="d" * 160)}))
    assert "description_too_long" not in _rules(payload)


def test_description_too_short(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(desc="Short.")}))
    assert "description_too_short" in _rules(payload)


# -- X1..X4 duplicates --------------------------------------------------
def test_title_duplicate_across_pages(tmp_path):
    pages = {"a.html": _page(), "b.html": _page()}
    payload = _audit(_site(tmp_path, pages))
    dups = [f for f in payload["findings"] if f["rule"] == "title_duplicate"]
    assert {f["page"] for f in dups} == {"a.html", "b.html"}
    assert all(f["severity"] == "error" for f in dups)


def test_title_duplicate_ignores_entity_form(tmp_path):
    pages = {"a.html": _page(title="Eval &mdash; portfolio case study page"),
             "b.html": _page(title="Eval — portfolio case study page")}
    payload = _audit(_site(tmp_path, pages))
    assert "title_duplicate" in _rules(payload)


def test_description_duplicate_across_pages(tmp_path):
    pages = {"a.html": _page(), "b.html": _page(), "c.html": _page()}
    payload = _audit(_site(tmp_path, pages))
    dups = [f for f in payload["findings"]
            if f["rule"] == "description_duplicate"]
    assert {f["page"] for f in dups} == {"a.html", "b.html", "c.html"}


def test_near_duplicate_titles_are_flagged(tmp_path):
    a = "Portfolio case study on retrieval augmented generation evals"
    b = "Portfolio case study on retrieval augmented generation evals v2"
    payload = _audit(_site(tmp_path, {"a.html": _page(title=a),
                                      "b.html": _page(title=b)}))
    near = [f for f in payload["findings"]
            if f["rule"] == "title_near_duplicate"]
    assert {f["page"] for f in near} == {"a.html", "b.html"}
    assert all(f["severity"] == "advisory" for f in near)


def test_exact_duplicates_do_not_also_emit_near_duplicate(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(), "b.html": _page()}))
    assert "title_near_duplicate" not in _rules(payload)
    assert "description_near_duplicate" not in _rules(payload)


def test_unrelated_titles_are_not_near_duplicates(tmp_path):
    a = "Portfolio case study on retrieval augmented generation evals"
    b = "Fixed scope red team sprint for agent tool calls and prompts"
    payload = _audit(_site(tmp_path, {"a.html": _page(title=a),
                                      "b.html": _page(title=b)}))
    assert "title_near_duplicate" not in _rules(payload)


def test_near_duplicate_threshold_is_configurable(tmp_path):
    a = "Portfolio case study on retrieval augmented generation evals"
    b = "Portfolio case study on retrieval augmented generation evals v2"
    site = _site(tmp_path, {"a.html": _page(title=a), "b.html": _page(title=b)})
    assert "title_near_duplicate" not in _rules(
        _audit(site, near_dup_threshold=1.0))


def test_similarity_bounds_and_symmetry():
    assert mod.similarity("", "") == 0.0
    assert mod.similarity("a b c", "a b c") == 1.0
    assert mod.similarity("a b c", "x y z") == 0.0
    assert mod.similarity("a b c", "a b c d") == mod.similarity("a b c d",
                                                                "a b c")
    assert 0.0 <= mod.similarity("a b", "a c") <= 1.0


# -- G1/G2 og parity ---------------------------------------------------
def test_og_description_mismatch(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(og="A different "
                                                           "sentence.")}))
    assert "og_description_mismatch" in _rules(payload)


def test_og_description_missing(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page()}))
    assert "og_description_missing" in _rules(payload)


def test_og_description_matching_is_clean(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": CLEAN}))
    assert "og_description_mismatch" not in _rules(payload)
    assert "og_description_missing" not in _rules(payload)


# -- P1 opt-out ---------------------------------------------------------
def test_skip_meta_records_the_exclusion(tmp_path):
    pages = {"a.html": _page(title="x", desc="y", skip=True),
             "b.html": _page(title="x", desc="y")}
    payload = _audit(_site(tmp_path, pages))
    assert payload["pages"][0]["skipped"] is True
    assert payload["pages"][1]["skipped"] is False
    skip_findings = [f for f in payload["findings"]
                     if f["rule"] == "page_excluded"]
    assert [f["page"] for f in skip_findings] == ["a.html"]
    # the skipped page is exempt from the length laws AND from duplicates
    assert not [f for f in payload["findings"]
                if f["page"] == "a.html" and f["rule"] != "page_excluded"]
    assert "title_duplicate" not in _rules(payload)


# -- CLI ----------------------------------------------------------------
def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True)


def test_cli_rc_json_and_outputs(tmp_path):
    site = _site(tmp_path, {"a.html": _page(title=None)})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    proc = _run("--site", str(site), "--md-out", str(md),
                "--json-out", str(js), "--json")
    assert proc.returncode == 1, proc.stderr
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA
    assert md.read_text(encoding="utf-8").startswith(
        "# Meta-description bounds")
    assert json.loads(js.read_text(encoding="utf-8"))["error_count"] == 1


def test_cli_clean_site_is_rc0(tmp_path):
    proc = _run("--site", str(_site(tmp_path, {"a.html": CLEAN})))
    assert proc.returncode == 0, proc.stdout


def test_cli_single_page_mode(tmp_path):
    site = _site(tmp_path, {"a.html": CLEAN, "b.html": _page(title=None)})
    proc = _run("--site", str(site), "--page", "b.html", "--json")
    payload = json.loads(proc.stdout)
    assert payload["pages_audited"] == 1
    assert payload["pages"][0]["page"] == "b.html"


def test_cli_missing_site_is_rc2(tmp_path):
    proc = _run("--site", str(tmp_path / "nope"))
    assert proc.returncode == 2
    assert "IO error" in proc.stderr


def test_cli_bound_flags_thread_through(tmp_path):
    site = _site(tmp_path, {"a.html": _page(desc="d" * 161, og="d" * 161)})
    assert _run("--site", str(site),
                "--max-description-chars", "200").returncode == 0
    assert _run("--site", str(site),
                "--max-description-chars", "160").returncode == 1


def test_render_md_table_and_findings(tmp_path):
    payload = _audit(_site(tmp_path, {"a.html": _page(title=None)}))
    md = mod.render_md(payload)
    assert "| rule | count |" in md
    assert "`title_missing` [error]" in md


# -- live tie: derived invariants only ---------------------------------
def test_live_site_derived_invariants():
    payload = mod.audit_site(SITE, None)
    assert payload["pages_audited"] == len(payload["pages"])
    assert payload["pages_audited"] > 0
    assert payload["finding_count"] == len(payload["findings"])
    assert payload["error_count"] == sum(1 for f in payload["findings"]
                                         if f["severity"] == "error")
    assert payload["clean"] == (payload["finding_count"] == 0)
    assert sum(payload["by_rule"].values()) == payload["finding_count"]
    known = {"title_missing", "title_empty", "title_too_long",
             "title_too_short", "description_missing", "description_empty",
             "description_too_long", "description_too_short",
             "title_duplicate", "description_duplicate",
             "title_near_duplicate", "description_near_duplicate",
             "og_description_mismatch", "og_description_missing",
             "page_excluded"}
    pages = {r["page"] for r in payload["pages"]}
    b = payload["budgets"]
    for row in payload["pages"]:
        if row["title_chars"] is not None:
            assert row["title_chars"] >= 0
            assert row["title_chars"] <= payload["max_title_chars_seen"]
        if row["description_chars"] is not None:
            assert row["description_chars"] <= \
                payload["max_description_chars_seen"]
    for f in payload["findings"]:
        assert f["page"] in pages
        assert f["rule"] in known
        assert f["severity"] in {"error", "advisory", "info"}
    # a page flagged too long is genuinely over the configured bound
    for f in payload["findings"]:
        if f["rule"] == "description_too_long":
            assert f"chars > {b['max_description_chars']}" in f["detail"]
        if f["rule"] == "title_too_long":
            assert f"chars > {b['max_title_chars']}" in f["detail"]
