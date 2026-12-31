#!/usr/bin/env python3
"""test_wave440_video_duration_meta_cli.py — W440 pins for
scripts/video_duration_meta_cli.py (ISO-8601 VideoObject duration field
validator; laws R1 duration_missing, R2 duration_not_iso8601,
R3 duration_out_of_range, A1 duration_noninteger_seconds advisory).

Five pins: T1 InputLaw rc2; T2 clean rc0 + @graph discovery; T3 R2 exact
match + missing; T4 R3 range band edges; T5 outputs schema parity +
A1 advisory + determinism.
"""
from __future__ import annotations

import json
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "video_duration_meta_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("video_duration_meta_cli", CLI)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = _load_cli()


def _page(duration_json: str | None, name: str = "V") -> str:
    """HTML page with one JSON-LD VideoObject. duration_json is embedded
    verbatim (or omitted when None)."""
    node = {"@type": "VideoObject", "name": name}
    if duration_json is not None:
        node["duration"] = json.loads(duration_json)
    return ('<!doctype html><html><head><script type="application/ld+json">'
            + json.dumps(node) + "</script></head><body></body></html>")


def _site(root: Path, pages: dict[str, str]) -> Path:
    site = root / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, body in pages.items():
        (site / name).write_text(body, encoding="utf-8")
    return site


def _run(site: Path, *extra: str):
    return cli.main(["--root", str(site), *extra])


def test_t1_inputlaw_rc2(tmp_path: Path):
    assert _run(tmp_path / "nope") == 2          # missing root
    nopages = tmp_path / "empty"
    nopages.mkdir()
    assert _run(nopages) == 2                    # zero HTML pages


def test_t2_clean_rc0_and_graph_discovery(tmp_path: Path):
    site = _site(tmp_path, {"index.html": _page('"PT30S"')})
    assert _run(site) == 0
    payload = cli.summarize(site)
    s = payload["summary"]
    assert s["videoobjects_checked"] == 1 and s["clean"]
    assert payload["schema"] == "l3-portfolio/video-duration-meta/v1"
    # @graph + nested array discovery
    graph_page = ('<script type="application/ld+json">'
                  + json.dumps({"@context": "https://schema.org",
                                "@graph": [[{"@type": "VideoObject",
                                             "name": "G",
                                             "duration": "PT30S"}]]})
                  + "</script>")
    gsite = _site(tmp_path / "g", {"g.html": "<html><body>" + graph_page
                                   + "</body></html>"})
    gp = cli.summarize(gsite)
    assert gp["summary"]["videoobjects_checked"] == 1
    assert gp["summary"]["clean"]


def test_t3_r2_exact_and_r1_missing(tmp_path: Path):
    site = _site(tmp_path, {
        "bare.html": _page('"30"'),          # bare seconds -> not ISO
        "num.html": _page("30"),             # JSON number -> not ISO
        "empty.html": _page('""'),           # empty string -> missing
        "none.html": _page(None),            # absent field -> missing
        "ok.html": _page('"pt30s"'),         # lowercase ISO -> valid
        "clock.html": _page('"0:30"'),       # clock form -> not ISO
    })
    assert _run(site) == 1
    laws = {(f["page"], f["law"]) for f in cli.summarize(site)["findings"]}
    assert ("bare.html", "duration_not_iso8601") in laws
    assert ("num.html", "duration_not_iso8601") in laws
    assert ("clock.html", "duration_not_iso8601") in laws
    assert ("empty.html", "duration_missing") in laws
    assert ("none.html", "duration_missing") in laws
    assert ("ok.html", "duration_not_iso8601") not in laws


def test_t4_r3_range_edges(tmp_path: Path):
    site = _site(tmp_path, {
        "zero.html": _page('"PT0S"'),        # <= 0 -> out of range
        "huge.html": _page('"PT30000S"'),    # > 28800 -> out of range
        "max.html": _page('"PT28800S"'),     # boundary -> valid
        "min.html": _page('"PT1S"'),         # boundary -> valid
        "mixed.html": _page('"PT1M30S"'),    # 90 s multi-unit -> valid
    })
    assert _run(site) == 1
    recs = {p["page"]: r for p in cli.summarize(site)["pages"]
            for r in p["videoobjects"]}
    assert recs["zero.html"]["law"] == "duration_out_of_range"
    assert recs["huge.html"]["law"] == "duration_out_of_range"
    assert recs["max.html"]["law"] is None and recs["max.html"]["seconds"] == 28800.0
    assert recs["min.html"]["law"] is None
    assert recs["mixed.html"]["law"] is None and recs["mixed.html"]["seconds"] == 90.0


def test_t5_a1_advisory_schema_parity_determinism(tmp_path: Path):
    site = _site(tmp_path, {"frac.html": _page('"PT12.25S"'),
                            "int.html": _page('"PT30S"')})
    md_out = tmp_path / "out.md"
    json_out = tmp_path / "out.json"
    assert _run(site, "--md-out", str(md_out), "--json-out", str(json_out)) == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["summary"]["advisories"] == 1
    assert payload["advisories"][0]["law"] == "duration_noninteger_seconds"
    assert payload["advisories"][0]["page"] == "frac.html"
    assert payload["summary"]["findings"] == 0
    md = md_out.read_text(encoding="utf-8")
    assert "VideoObject duration meta audit" in md
    assert "duration_noninteger_seconds" in md
    assert md.count("|") >= 4  # real tables rendered
    # determinism: two summarizes are byte-identical
    a = json.dumps(cli.summarize(site), sort_keys=True)
    b = json.dumps(cli.summarize(site), sort_keys=True)
    assert a == b


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
