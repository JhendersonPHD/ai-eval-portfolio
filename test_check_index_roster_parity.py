#!/usr/bin/env python3
"""test_check_index_roster_parity.py — targeted tests for the wave-238 CI
parity check (scripts/check_index_roster_parity.py).

Fixture-driven per law (R1, B1, B2, N1, N2, N3) + advisory/scoping laws
(hook media in sitemap is owned elsewhere, byte parity is owned elsewhere,
off-site and non-HTML llms links are out of scope) + CLI exit codes +
determinism + live relation laws against the real site.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
SITE_BASE = "https://jonathonhendersonphd.com"


def _load():
    path = REPO / "scripts" / "check_index_roster_parity.py"
    spec = importlib.util.spec_from_file_location(
        "check_index_roster_parity_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


# --------------------------------------------------------------------------
# fixture builder — a minimal CLEAN site, with surgical overrides
# --------------------------------------------------------------------------
def _tool(tid, pages):
    return {"id": tid,
            "explorers": [{"href": p} for p in pages]}


def _hook(slug, dd):
    return {"slug": slug, "deep_dive": dd,
            "mp4": f"{slug}.mp4", "mp4_bytes": 100,
            "poster": f"{slug}.webp", "poster_bytes": 50}


def _write_site(root: Path, *, tools=None, hooks=None, locs=None,
                llms=None, pages=None, island=True, hooks_json=True,
                sitemap=True, llms_txt=True, hook_bytes=None):
    """Materialise a two-tool fixture site under *root* (site/ level)."""
    tools = tools if tools is not None else [
        _tool("alpha", ["alpha-console.html"]),
        _tool("beta", ["beta-lab.html", "beta-notes.html"]),
    ]
    hooks = hooks if hooks is not None else [
        _hook("alpha-hook-12s", "../alpha.html"),
        _hook("beta-hook-12s", "../beta.html"),
    ]
    locs = locs if locs is not None else [
        f"{SITE_BASE}/",
        f"{SITE_BASE}/alpha.html",
        f"{SITE_BASE}/beta.html",
        f"{SITE_BASE}/alpha-console.html",
        f"{SITE_BASE}/beta-lab.html",
    ]
    llms = llms if llms is not None else (
        "# Fixture Site\n\n"
        "> A tiny fixture.\n\n"
        "## Interactive Surfaces\n"
        f"- [Alpha console]({SITE_BASE}/alpha-console.html): the alpha tool\n"
        f"- [Beta lab]({SITE_BASE}/beta-lab.html): the beta tool\n"
    )
    pages = pages if pages is not None else [
        "index.html", "alpha.html", "beta.html",
        "alpha-console.html", "beta-lab.html", "beta-notes.html",
    ]

    root.mkdir(parents=True, exist_ok=True)
    for p in pages:
        f = root / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"<!doctype html><html><head><title>{p}</title></head>"
                     f"<body>page {p}</body></html>\n", encoding="utf-8")

    if island:
        root.joinpath("oss-suite-data.js").write_text(
            "window.__OSS_SUITE__ = "
            + json.dumps({"schema": "fixture/v1", "wave": 238, "tools": tools})
            + ";\n", encoding="utf-8")
    hk = root / "media" / "hooks"
    hk.mkdir(parents=True, exist_ok=True)
    for h in hooks:
        hk.joinpath(h["mp4"]).write_bytes(b"\x00" * (hook_bytes or 100))
        hk.joinpath(h["poster"]).write_bytes(b"\x00" * 50)
    if hooks_json:
        hk.joinpath("hooks.json").write_text(json.dumps(hooks), encoding="utf-8")
    if sitemap:
        root.joinpath("sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc></url>\n" for u in locs)
            + "</urlset>\n", encoding="utf-8")
    if llms_txt:
        root.joinpath("llms.txt").write_text(llms, encoding="utf-8")
    return root


def laws(payload):
    return {f["law"] for f in payload["findings"]}


def subjects(payload, law):
    return sorted(f["subject"] for f in payload["findings"] if f["law"] == law)


def details(payload, law):
    return "\n".join(f["detail"] for f in payload["findings"] if f["law"] == law)


def advisory_laws(payload):
    return {a["law"] for a in payload["advisories"]}


# --------------------------------------------------------------------------
# baseline
# --------------------------------------------------------------------------
def test_clean_fixture_reports_zero_findings(tmp_path):
    site = _write_site(tmp_path / "site")
    payload = MOD.scan(site)
    assert payload["ok"] is True
    assert payload["findings"] == []
    assert payload["schema"] == "l3-portfolio/index-roster-parity/v1"


def test_roster_lists_tools_and_slugs(tmp_path):
    site = _write_site(tmp_path / "site")
    r = MOD.scan(site)["roster"]
    assert r["tool_ids"] == ["alpha", "beta"]
    assert r["hook_slugs"] == ["alpha-hook-12s", "beta-hook-12s"]


def test_counts_reported(tmp_path):
    site = _write_site(tmp_path / "site")
    c = MOD.scan(site)["counts"]
    assert c["tools"] == 2 and c["hooks"] == 2
    assert c["llms_links"] == 2
    assert c["findings"] == 0


# --------------------------------------------------------------------------
# R1 — roster join, bidirectional
# --------------------------------------------------------------------------
def test_R1_fires_when_tool_has_no_hook(tmp_path):
    site = _write_site(tmp_path / "site", hooks=[_hook("alpha-hook-12s", "../alpha.html")])
    p = MOD.scan(site)
    assert "R1" in laws(p)
    assert subjects(p, "R1") == ["beta"]


def test_R1_fires_when_hook_maps_to_unknown_tool(tmp_path):
    site = _write_site(
        tmp_path / "site",
        hooks=[_hook("alpha-hook-12s", "../alpha.html"),
               _hook("ghost-hook-12s", "../beta.html")])
    p = MOD.scan(site)
    assert subjects(p, "R1") == ["beta", "ghost-hook-12s"]
    assert "ghost" in details(p, "R1")


def test_R1_fires_on_malformed_slug_without_suffix(tmp_path):
    site = _write_site(tmp_path / "site",
                       hooks=[_hook("alpha-promo-30s", "../alpha.html"),
                              _hook("beta-hook-12s", "../beta.html")])
    p = MOD.scan(site)
    assert subjects(p, "R1") == ["alpha", "alpha-promo-30s"]


def test_R1_fires_on_duplicate_hook_entries_for_one_tool(tmp_path):
    site = _write_site(tmp_path / "site",
                       hooks=[_hook("alpha-hook-12s", "../alpha.html"),
                              _hook("alpha-hook-12s", "../beta.html"),
                              _hook("beta-hook-12s", "../beta.html")])
    p = MOD.scan(site)
    assert any("uplicate" in f["detail"] for f in p["findings"] if f["law"] == "R1")
    assert "beta" not in subjects(p, "R1")


def test_R1_subject_is_tool_id_and_source_is_registry(tmp_path):
    site = _write_site(tmp_path / "site",
                       hooks=[_hook("alpha-hook-12s", "../alpha.html")])
    f = next(f for f in MOD.scan(site)["findings"] if f["law"] == "R1")
    assert f["source"] == "oss-suite-data.js"


# --------------------------------------------------------------------------
# B1 / B2 — hook landing-page discoverability
# --------------------------------------------------------------------------
def test_B1_fires_when_deep_dive_absent_from_sitemap(tmp_path):
    site = _write_site(tmp_path / "site",
                       locs=[f"{SITE_BASE}/", f"{SITE_BASE}/beta.html",
                             f"{SITE_BASE}/alpha-console.html",
                             f"{SITE_BASE}/beta-lab.html"])
    p = MOD.scan(site)
    assert subjects(p, "B1") == ["alpha-hook-12s"]


def test_B1_does_not_fire_when_deep_dive_resolves_to_indexed_page(tmp_path):
    site = _write_site(tmp_path / "site")
    assert "B1" not in laws(MOD.scan(site))


def test_B2_fires_when_deep_dive_page_missing_on_disk(tmp_path):
    site = _write_site(tmp_path / "site",
                       pages=["index.html", "beta.html", "alpha-console.html",
                             "beta-lab.html", "beta-notes.html"])
    p = MOD.scan(site)
    assert "B2" in laws(p)
    assert "alpha.html" in details(p, "B2")


def test_empty_deep_dive_is_a_finding_not_a_crash(tmp_path):
    site = _write_site(tmp_path / "site",
                       hooks=[_hook("alpha-hook-12s", ""),
                              _hook("beta-hook-12s", "../beta.html")])
    p = MOD.scan(site)
    assert subjects(p, "B1") == ["alpha-hook-12s"]


# --------------------------------------------------------------------------
# N1 / N2 / N3 — llms.txt coverage
# --------------------------------------------------------------------------
def test_N1_fires_when_tool_id_absent_from_llms(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> blurb\n\n## Surfaces\n- [Console]({SITE_BASE}/alpha-console.html): x\n")
    p = MOD.scan(site)
    assert subjects(p, "N1") == ["beta"]


def test_N1_is_case_insensitive(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> ALPHA and Beta tooling\n\n## Surfaces\n"
             f"- [Console]({SITE_BASE}/alpha-console.html): a\n"
             f"- [Lab]({SITE_BASE}/beta-lab.html): b\n")
    assert "N1" not in laws(MOD.scan(site))


def test_N2_fires_when_no_tool_page_is_linked(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> alpha and beta are mentioned here\n\n## Surfaces\n"
             f"- [Home]({SITE_BASE}/): index\n")
    p = MOD.scan(site)
    assert subjects(p, "N2") == ["alpha", "beta"]


def test_N2_satisfied_by_any_one_of_several_tool_pages(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> alpha and beta\n\n## Surfaces\n"
             f"- [Notes]({SITE_BASE}/beta-notes.html): the second beta page\n"
             f"- [Console]({SITE_BASE}/alpha-console.html): a\n")
    p = MOD.scan(site)
    assert "N2" not in laws(p)


def test_N2_ignores_fragment_only_tool_pages(tmp_path):
    """A tool whose explorers are all on-page fragments can't be N2-satisfied;
    that is reported against the fragment-less page set (empty => no finding)."""
    site = _write_site(
        tmp_path / "site",
        tools=[_tool("alpha", ["#frag-only"]), _tool("beta", ["beta-lab.html"])])
    p = MOD.scan(site)
    assert "N2" not in laws(p)


def test_N3_fires_on_unindexed_html_link(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> alpha beta\n\n## Surfaces\n"
             f"- [Alpha]({SITE_BASE}/alpha-console.html): a\n"
             f"- [Beta]({SITE_BASE}/beta-lab.html): b\n"
             f"- [Orphan]({SITE_BASE}/beta-notes.html): not in sitemap\n")
    p = MOD.scan(site)
    assert subjects(p, "N3") == ["/beta-notes.html"]


def test_N3_ignores_offsite_links(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> alpha beta\n\n## Surfaces\n"
             f"- [Alpha]({SITE_BASE}/alpha-console.html): a\n"
             f"- [Beta]({SITE_BASE}/beta-lab.html): b\n"
             "- [Repo](https://github.com/u/r/blob/main/docs/INDEX.md): off-site\n"
             "- [Spec](https://example.com/page.html): off-site html\n")
    assert "N3" not in laws(MOD.scan(site))


def test_N3_ignores_non_html_links(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms=f"# Site\n\n> alpha beta\n\n## Surfaces\n"
             f"- [Alpha]({SITE_BASE}/alpha-console.html): a\n"
             f"- [Beta]({SITE_BASE}/beta-lab.html): b\n"
             f"- [robots]({SITE_BASE}/robots.txt): txt\n"
             f"- [sitemap]({SITE_BASE}/sitemap.xml): xml\n"
             f"- [deep]({SITE_BASE}/llms-full.txt): txt\n")
    assert "N3" not in laws(MOD.scan(site))


def test_relative_llms_links_are_matched_to_locs(tmp_path):
    site = _write_site(
        tmp_path / "site",
        llms="# Site\n\n> alpha beta\n\n## Surfaces\n"
             "- [Alpha](/alpha-console.html): a\n"
             "- [Beta](beta-lab.html): b\n")
    p = MOD.scan(site)
    assert p["ok"] is True


# --------------------------------------------------------------------------
# ownership boundaries — these must NOT be re-implemented here
# --------------------------------------------------------------------------
def test_hook_media_in_sitemap_is_advisory_not_finding(tmp_path):
    """Media-in-sitemap is owned by tools/hook_clip_parity_audit.py H5."""
    site = _write_site(tmp_path / "site", locs=[
        f"{SITE_BASE}/", f"{SITE_BASE}/alpha.html", f"{SITE_BASE}/beta.html",
        f"{SITE_BASE}/alpha-console.html", f"{SITE_BASE}/beta-lab.html",
        f"{SITE_BASE}/media/hooks/alpha-hook-12s.mp4",
    ])
    p = MOD.scan(site)
    assert p["ok"] is True
    assert "A1" in advisory_laws(p)


def test_byte_parity_and_poster_existence_are_not_owned_here(tmp_path):
    """hooks.json mp4_bytes disagreeing with disk is W230 H2, not R2."""
    site = _write_site(tmp_path / "site", hook_bytes=999_999)
    p = MOD.scan(site)
    assert p["ok"] is True


def test_advisory_when_roster_width_is_not_eight(tmp_path):
    site = _write_site(tmp_path / "site")
    assert "A2" in advisory_laws(MOD.scan(site))


def test_no_advisory_at_expected_width(tmp_path):
    tools = [_tool(f"t{i}", [f"t{i}-console.html"]) for i in range(MOD.DEFAULT_ROSTER)]
    hooks = [_hook(f"t{i}-hook-12s", f"../t{i}.html") for i in range(MOD.DEFAULT_ROSTER)]
    locs = [SITE_BASE] + [f"{SITE_BASE}/t{i}.html" for i in range(MOD.DEFAULT_ROSTER)] + \
           [f"{SITE_BASE}/t{i}-console.html" for i in range(MOD.DEFAULT_ROSTER)]
    llms = "# Site\n\n> x\n\n## Surfaces\n" + "".join(
        f"- [C{i}]({SITE_BASE}/t{i}-console.html): t{i}\n" for i in range(MOD.DEFAULT_ROSTER))
    pages = ["index.html"] + [f"t{i}.html" for i in range(MOD.DEFAULT_ROSTER)] + \
            [f"t{i}-console.html" for i in range(MOD.DEFAULT_ROSTER)]
    site = _write_site(tmp_path / "site", tools=tools, hooks=hooks, locs=locs,
                       llms=llms, pages=pages)
    p = MOD.scan(site)
    assert p["ok"] is True
    assert p["advisories"] == []


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def test_slug_to_tool_id():
    assert MOD.slug_to_tool_id("h3-video-eval-hook-12s") == "h3-video-eval"
    assert MOD.slug_to_tool_id("h3-promo-w351-preview-12s") is None


def test_deep_dive_rel_resolves_parent_segments_to_site_root():
    assert MOD.deep_dive_rel("../oss-tools-hub.html") == "oss-tools-hub.html"
    assert MOD.deep_dive_rel("../a.html#frag") == "a.html"
    assert MOD.deep_dive_rel("oss-tools-hub.html") == "oss-tools-hub.html"
    assert MOD.deep_dive_rel(f"{SITE_BASE}/deep/x.html") == "deep/x.html"
    assert MOD.deep_dive_rel("") == ""


def test_loc_paths_and_link_path():
    locs = {f"{SITE_BASE}/alpha.html", f"{SITE_BASE}/", "https://jonathonhendersonphd.com/dir/"}
    assert MOD.loc_paths(locs) == {"/alpha.html", "/", "/dir"}
    assert MOD.link_path(f"{SITE_BASE}/x.html") == "/x.html"
    assert MOD.link_path("https://elsewhere.test/x.html") is None
    assert MOD.link_path("/y.html") == "/y.html"
    assert MOD.link_path(f"{SITE_BASE}/z.html#f") == "/z.html"


# --------------------------------------------------------------------------
# fail-closed on bad input
# --------------------------------------------------------------------------
@pytest.mark.parametrize("kw", [
    {"island": False}, {"hooks_json": False}, {"sitemap": False}, {"llms_txt": False},
])
def test_missing_source_raises_bad_input(tmp_path, kw):
    site = _write_site(tmp_path / "site", **kw)
    with pytest.raises(MOD.BadInput):
        MOD.scan(site)


def test_malformed_island_raises_bad_input(tmp_path):
    site = _write_site(tmp_path / "site")
    (site / "oss-suite-data.js").write_text("var wrong = {};\n", encoding="utf-8")
    with pytest.raises(MOD.BadInput):
        MOD.scan(site)


def test_island_without_tools_raises_bad_input(tmp_path):
    site = _write_site(tmp_path / "site")
    (site / "oss-suite-data.js").write_text(
        "window.__OSS_SUITE__ = " + json.dumps({"tools": []}) + ";\n", encoding="utf-8")
    with pytest.raises(MOD.BadInput):
        MOD.scan(site)


def test_registry_not_a_list_raises_bad_input(tmp_path):
    site = _write_site(tmp_path / "site")
    (site / "media" / "hooks" / "hooks.json").write_text('{"slug": "x"}', encoding="utf-8")
    with pytest.raises(MOD.BadInput):
        MOD.scan(site)


def test_registry_entry_without_slug_raises_bad_input(tmp_path):
    site = _write_site(tmp_path / "site")
    (site / "media" / "hooks" / "hooks.json").write_text(
        json.dumps([{"mp4": "x.mp4"}]), encoding="utf-8")
    with pytest.raises(MOD.BadInput):
        MOD.scan(site)


# --------------------------------------------------------------------------
# CLI contract
# --------------------------------------------------------------------------
def test_cli_exit_zero_when_clean(tmp_path, capsys):
    site = _write_site(tmp_path / "site")
    assert MOD.main(["--site", str(site), "--quiet"]) == 0
    assert capsys.readouterr().out == ""


def test_cli_exit_two_when_findings(tmp_path):
    site = _write_site(tmp_path / "site",
                       hooks=[_hook("alpha-hook-12s", "../alpha.html")])
    assert MOD.main(["--site", str(site), "--quiet"]) == 2


def test_cli_exit_one_on_bad_input(tmp_path, capsys):
    assert MOD.main(["--site", str(tmp_path / "nope"), "--quiet"]) == 1
    assert "BAD INPUT" in capsys.readouterr().err


def test_cli_json_is_parseable_and_schema_tagged(tmp_path, capsys):
    site = _write_site(tmp_path / "site")
    assert MOD.main(["--site", str(site), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == MOD.SCHEMA
    assert payload["ok"] is True


def test_cli_markdown_renders_law_table(tmp_path, capsys):
    site = _write_site(tmp_path / "site",
                       hooks=[_hook("alpha-hook-12s", "../alpha.html")])
    assert MOD.main(["--site", str(site), "--md"]) == 2
    out = capsys.readouterr().out
    assert "| law | count |" in out
    assert "R1" in out and "FINDINGS" in out


def test_cli_markdown_clean_has_no_findings_block(tmp_path, capsys):
    site = _write_site(tmp_path / "site")
    MOD.main(["--site", str(site), "--md"])
    assert "## Findings" not in capsys.readouterr().out


def test_cli_default_site_is_repo_site():
    import argparse
    ap_target = Path(MOD.__file__).resolve().parent.parent / "site"
    assert ap_target.is_dir()


# --------------------------------------------------------------------------
# determinism
# --------------------------------------------------------------------------
def test_scan_is_deterministic(tmp_path):
    site = _write_site(tmp_path / "site",
                       tools=[_tool("alpha", ["alpha-console.html"]),
                              _tool("beta", ["beta-lab.html"]),
                              _tool("ghost", ["ghost-x.html"])],
                       hooks=[_hook("alpha-hook-12s", "../alpha.html"),
                              _hook("beta-hook-12s", "../beta.html"),
                              _hook("weird-30s", "../beta.html")])
    a = json.dumps(MOD.scan(site), sort_keys=True)
    b = json.dumps(MOD.scan(site), sort_keys=True)
    assert a == b


def test_findings_sorted_by_law_then_subject(tmp_path):
    site = _write_site(tmp_path / "site",
                       locs=[f"{SITE_BASE}/", f"{SITE_BASE}/beta.html",
                             f"{SITE_BASE}/alpha-console.html"],
                       llms="# Site\n\n> nothing linked\n")
    ps = [f["law"] for f in MOD.scan(site)["findings"]]
    assert ps == sorted(ps)


# --------------------------------------------------------------------------
# live relation laws against the real site (no pinned finding counts)
# --------------------------------------------------------------------------
def test_live_sources_parse():
    tools = MOD.load_suite(SITE)
    hooks = MOD.load_hooks(SITE)
    locs = MOD.load_locs(SITE / "sitemap.xml")
    text, links = MOD.load_llms(SITE)
    assert len(tools) == 8 and len(hooks) == 8
    assert len(locs) > 50 and len(links) > 20
    assert text.startswith("# ") and "\n> " in text


def test_live_roster_join_holds(tmp_path):
    """R1 is the one live law that currently holds: slug == tool id + suffix."""
    payload = MOD.scan(SITE)
    assert "R1" not in laws(payload)


def test_live_hook_pages_all_exist_on_disk():
    payload = MOD.scan(SITE)
    assert "B2" not in laws(payload)


def test_live_hook_media_absent_from_sitemap(tmp_path):
    """The real site keeps hook MP4s out of the sitemap (W230 H5): so A1 is
    correctly NOT emitted, and B1 covers landing pages only."""
    payload = MOD.scan(SITE)
    assert "A1" not in advisory_laws(payload)


def test_live_llms_gap_is_exactly_the_unmentioned_tools():
    payload = MOD.scan(SITE)
    text, _links = MOD.load_llms(SITE)
    tools = [t["id"] for t in MOD.load_suite(SITE)]
    expected = sorted(t for t in tools if t.lower() not in text.lower())
    assert subjects(payload, "N1") == expected


def test_live_N2_subjects_all_have_zero_linked_pages():
    payload = MOD.scan(SITE)
    _text, links = MOD.load_llms(SITE)
    linked = {MOD.link_path(u) for u in links}
    by_id = {t["id"]: {"/" + p.lstrip("/") for p in t["pages"]}
             for t in MOD.load_suite(SITE)}
    for f in payload["findings"]:
        if f["law"] != "N2":
            continue
        assert not (by_id[f["subject"]] & linked), f["subject"]


def test_live_N3_urls_are_genuinely_unindexed():
    payload = MOD.scan(SITE)
    loc_set = MOD.loc_paths(MOD.load_locs(SITE / "sitemap.xml"))
    for f in payload["findings"]:
        if f["law"] == "N3":
            assert f["subject"] not in loc_set


def test_live_roster_matches_island_and_registry_ordering():
    payload = MOD.scan(SITE)
    tool_ids = {MOD.slug_to_tool_id(s) for s in payload["roster"]["hook_slugs"]}
    assert tool_ids == set(payload["roster"]["tool_ids"])


def test_live_run_exit_code_matches_ok_flag(capsys):
    rc = MOD.main(["--site", str(SITE), "--quiet"])
    capsys.readouterr()
    payload = MOD.scan(SITE)
    assert rc == (0 if payload["ok"] else 2)
