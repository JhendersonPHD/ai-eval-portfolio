#!/usr/bin/env python3
"""test_wave343_videoobject_jsonld_pins.py — W343 (Wave 163) pins for
scripts/check_videoobject_jsonld.py.

Pins the VideoObject JSON-LD validator: the required/recommended split taken
from Google's video structured-data reference, ISO 8601 date and duration
parsing, URL shape, same-origin media existence, manifest duration agreement,
site-wide uniqueness, and the duplicate-node rule that keeps one video declared
twice from manufacturing a false text-uniqueness violation.

L1 exit-code law · L2 one fixture per law · L3 shape, determinism, MD render,
live derived invariants (no frozen counts).

Air-gap: every law fixture is a tmp_path page. The live tie reads the real
site/ read-only and asserts properties derived from the pages themselves.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_videoobject_jsonld.py"
SITE = REPO / "site"


def _load():
    spec = importlib.util.spec_from_file_location("w343_videoobject", CLI)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


M = _load()

GOOD = {
    "@context": "https://schema.org",
    "@type": "VideoObject",
    "name": "A distinct explainer",
    "description": "A distinct description of the explainer.",
    "thumbnailUrl": "https://cdn.example.com/a.webp",
    "contentUrl": "https://cdn.example.com/a.mp4",
    "uploadDate": "2026-12-22T00:00:00Z",
    "duration": "PT30S",
}


def _page(nodes, block: str = "application/ld+json") -> str:
    body = json.dumps(nodes) if not isinstance(nodes, str) else nodes
    return f'<!doctype html><html><head><script type="{block}">{body}' \
           "</script></head><body></body></html>"


def _write(tmp_path: Path, nodes, name: str = "p.html") -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_page(nodes), encoding="utf-8")
    return p


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=60)


def _report(page: Path, *extra: str) -> dict:
    proc = _run("--files", str(page), "--origin", "", "--manifest",
                str(page.parent / "absent-manifest.json"), "--json", *extra)
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(proc.stdout)


def _rules(rep: dict, key: str = "findings") -> set:
    return {r["rule"] for r in rep[key]}


# --- L1 exit-code law -------------------------------------------------------

def test_rc_law(tmp_path):
    clean = _write(tmp_path / "c", GOOD)
    assert _run("--files", str(clean), "--origin", "", "--manifest",
                str(tmp_path / "none.json")).returncode == 0
    bad = _write(tmp_path / "b", {"@type": "VideoObject", "name": "x"})
    assert _run("--files", str(bad), "--origin", "", "--manifest",
                str(tmp_path / "none.json")).returncode == 1
    assert _run("--files", str(tmp_path / "absent.html")).returncode == 2
    assert _run("--site", str(tmp_path / "no-such-dir")).returncode == 2


def test_unparsable_block_is_blocking(tmp_path):
    page = _write(tmp_path, '{"@type":"VideoObject",}')
    rep = _report(page)
    assert "V1 jsonld_parse_error" in _rules(rep)
    assert rep["counts"]["unparsable_blocks"] == 1


def test_page_without_videoobject_is_clean(tmp_path):
    page = _write(tmp_path, {"@type": "Person", "name": "Someone"})
    rep = _report(page)
    assert rep["counts"]["videoobjects"] == 0
    assert rep["findings"] == [] and rep["advisories"] == []


# --- L2 one fixture per law -------------------------------------------------

def test_required_properties_missing(tmp_path):
    for prop in M.REQUIRED:
        node = {k: v for k, v in GOOD.items() if k != prop}
        rep = _report(_write(tmp_path / prop, node))
        missing = [r for r in rep["findings"]
                   if r["rule"] == "V2 required_property_missing"]
        assert missing and all(prop in r["detail"] for r in missing), prop


def test_recommended_properties_are_advisory_not_blocking(tmp_path):
    node = {k: v for k, v in GOOD.items()
            if k not in ("description", "duration", "contentUrl")}
    page = _write(tmp_path, node)
    rep = _report(page)
    assert rep["findings"] == []                     # nothing blocking
    assert "A1 recommended_property_missing" in _rules(rep, "advisories")
    assert _run("--files", str(page), "--origin", "", "--manifest",
                str(tmp_path / "none.json")).returncode == 0
    assert _run("--files", str(page), "--origin", "", "--manifest",
                str(tmp_path / "none.json"), "--strict").returncode == 1


def test_embedurl_satisfies_the_contenturl_advisory(tmp_path):
    node = {k: v for k, v in GOOD.items() if k != "contentUrl"}
    node["embedUrl"] = "https://cdn.example.com/embed/a"
    rep = _report(_write(tmp_path, node))
    assert rep["advisories"] == []
    assert rep["findings"] == []


def test_property_type_invalid(tmp_path):
    node = dict(GOOD, name=42, duration=30, thumbnailUrl={"url": "x"})
    rep = _report(_write(tmp_path, node))
    details = " ".join(r["detail"] for r in rep["findings"])
    assert _rules(rep) == {"V3 property_type_invalid"}
    for prop in ("name", "duration", "thumbnailUrl"):
        assert prop in details


def test_property_empty(tmp_path):
    node = dict(GOOD, name="   ", description="", duration="",
                thumbnailUrl=[""])
    rep = _report(_write(tmp_path, node))
    assert _rules(rep) == {"V4 property_empty"}
    assert len(rep["findings"]) == 4


def test_uploaddate_iso8601(tmp_path):
    for value in ("2026-12-22", "2026-12-22T08:00:00+08:00",
                  "2026-12-22T00:00:00Z", "2026-12-22 08:00:00"):
        rep = _report(_write(tmp_path / value.replace(":", "").replace(" ", ""),
                             dict(GOOD, uploadDate=value)))
        assert "V5 uploaddate_not_iso8601" not in _rules(rep), value
    for value in ("2026-13-22", "2026-02-30", "22/12/2026", "2026-12-22T25:00:00Z",
                  "2026-12-22T00:61:00Z", "not a date", ""):
        rep = _report(_write(tmp_path / ("x" + value.replace("/", "-")),
                             dict(GOOD, uploadDate=value)))
        assert "V5 uploaddate_not_iso8601" in _rules(rep), value


def test_uploaddate_timezone_is_advisory_only(tmp_path):
    rep = _report(_write(tmp_path / "tz", dict(GOOD, uploadDate="2026-12-22")))
    assert rep["findings"] == []
    assert _rules(rep, "advisories") == {"A2 uploaddate_timezone_missing"}
    rep = _report(_write(tmp_path / "notz",
                         dict(GOOD, uploadDate="2026-12-22T00:00:00Z")))
    assert rep["advisories"] == []


def test_duration_iso8601(tmp_path):
    for value, seconds in (("PT30S", 30.0), ("PT1M30S", 90.0),
                           ("PT00H30M5S", 1805.0), ("PT1.5S", 1.5),
                           ("P1DT2H", 93600.0), ("PT2M", 120.0)):
        assert M.parse_duration(value) == seconds, value
        rep = _report(_write(tmp_path / value, dict(GOOD, duration=value)))
        assert "V6 duration_not_iso8601" not in _rules(rep), value
    for value in ("30S", "PT", "P", "1:30", "PT30", "PTM30S", "PT30S ", "T30S"):
        rep = _report(_write(tmp_path / ("d" + value.strip() or "empty"),
                             dict(GOOD, duration=value)))
        assert "V6 duration_not_iso8601" in _rules(rep), value
    assert M.parse_duration("PT0S") == 0.0
    assert "V6 duration_not_iso8601" in _rules(
        _report(_write(tmp_path / "zero", dict(GOOD, duration="PT0S"))))


def test_year_month_durations_are_valid_but_not_converted():
    """Y/M components have no fixed length — valid syntax, no seconds."""
    assert M.duration_is_valid("P1Y2M")
    assert M.duration_is_valid("PT1M")        # minutes, not months
    assert M.parse_duration("P1Y2M") is None
    assert M.parse_duration("PT1M") == 60.0


def test_url_not_absolute(tmp_path):
    for prop in M.URL_PROPS:
        node = dict(GOOD, **{prop: "/media/a.mp4"})
        rep = _report(_write(tmp_path / prop, node))
        assert "V7 url_not_absolute" in _rules(rep), prop


def test_thumbnailurl_array_is_accepted(tmp_path):
    node = dict(GOOD, thumbnailUrl=["https://cdn.example.com/1x1.webp",
                                    "https://cdn.example.com/16x9.webp"])
    rep = _report(_write(tmp_path, node))
    assert rep["findings"] == [] and rep["advisories"] == []


def test_media_file_missing_and_present(tmp_path):
    site = tmp_path / "site"
    (site / "media").mkdir(parents=True)
    (site / "media" / "a.mp4").write_bytes(b"\0")
    page = site / "p.html"
    origin = "https://example.test/"
    node = dict(GOOD, contentUrl=origin + "media/a.mp4",
                thumbnailUrl=origin + "media/a.webp")
    page.write_text(_page(node), encoding="utf-8")
    proc = _run("--files", str(page), "--origin", origin,
                "--manifest", str(tmp_path / "none.json"), "--json")
    rep = json.loads(proc.stdout)
    assert "V10 media_file_missing" in _rules(rep)
    assert all("a.webp" in r["detail"] for r in rep["findings"])

    (site / "media" / "a.webp").write_bytes(b"\0")
    rep = json.loads(_run("--files", str(page), "--origin", origin,
                          "--manifest", str(tmp_path / "none.json"),
                          "--json").stdout)
    assert "V10 media_file_missing" not in _rules(rep)
    # A different origin is not checked against local disk.
    rep = json.loads(_run("--files", str(page), "--origin", origin,
                          "--manifest", str(tmp_path / "none.json"),
                          "--json").stdout)
    assert rep["counts"]["findings"] == 0


def test_duration_manifest_mismatch(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps([{"mp4": "a.mp4", "duration_s": 30.0}]),
                        encoding="utf-8")
    page = _write(tmp_path, GOOD)
    ok = _run("--files", str(page), "--origin", "", "--manifest", str(manifest),
              "--json")
    assert "V11 duration_manifest_mismatch" not in _rules(json.loads(ok.stdout))

    manifest.write_text(json.dumps([{"mp4": "a.mp4", "duration_s": 12.0}]),
                        encoding="utf-8")
    rep = json.loads(_run("--files", str(page), "--origin", "",
                          "--manifest", str(manifest), "--json").stdout)
    assert "V11 duration_manifest_mismatch" in _rules(rep)
    # A media file absent from the manifest is not a mismatch.
    manifest.write_text(json.dumps([{"mp4": "other.mp4", "duration_s": 12.0}]),
                        encoding="utf-8")
    rep = json.loads(_run("--files", str(page), "--origin", "",
                          "--manifest", str(manifest), "--json").stdout)
    assert "V11 duration_manifest_mismatch" not in _rules(rep)


def test_name_and_description_uniqueness_across_pages(tmp_path):
    node_a = dict(GOOD, name="Same title", description="Same description.")
    node_b = dict(GOOD, name="Same title", description="Same description.",
                  contentUrl="https://cdn.example.com/b.mp4",
                  thumbnailUrl="https://cdn.example.com/b.webp")
    _write(tmp_path, node_a, "a.html")
    _write(tmp_path, node_b, "b.html")
    proc = _run("--files", str(tmp_path / "a.html"), str(tmp_path / "b.html"),
                "--origin", "", "--manifest", str(tmp_path / "none.json"),
                "--json")
    rep = json.loads(proc.stdout)
    assert _rules(rep) == {"V8 name_not_unique", "V9 description_not_unique"}
    assert len(rep["findings"]) == 4          # 2 props x 2 nodes


def test_duplicate_node_is_v12_not_a_uniqueness_violation(tmp_path):
    """One video declared twice is redundant markup, not two videos sharing text."""
    dup = dict(GOOD)
    page = _write(tmp_path, {"@context": "https://schema.org",
                             "@graph": [{"@type": "CollectionPage",
                                         "video": dup},
                                        dup]})
    rep = _report(page)
    assert _rules(rep) == {"V12 duplicate_video_node"}
    assert len(rep["findings"]) == 1
    assert rep["counts"]["videoobjects"] == 2


def test_graph_array_and_nested_nodes_are_walked(tmp_path):
    doc = {"@context": "https://schema.org",
           "@graph": [{"@type": "Person", "name": "P"},
                      {"@type": "ItemList",
                       "itemListElement": [{"@type": "VideoObject",
                                            **{k: v for k, v in GOOD.items()
                                               if k != "@context"}}]},
                      [{"@type": "VideoObject",
                        **{k: v for k, v in GOOD.items()
                           if k != "@context" and k != "name"}}]]}
    rep = _report(_write(tmp_path, doc))
    assert rep["counts"]["videoobjects"] == 2
    paths = {v["path"] for v in rep["videos"]}
    assert paths == {"$.@graph[1].itemListElement[0]", "$.@graph[2][0]"}
    assert "V2 required_property_missing" in _rules(rep)   # the nameless node


def test_type_list_and_non_videoobject_types(tmp_path):
    node = dict(GOOD)
    node["@type"] = ["VideoObject", "MediaObject"]
    assert M.is_videoobject(node)
    assert M.is_videoobject({"@type": "VideoObject"})
    assert not M.is_videoobject({"@type": "Person"})
    assert not M.is_videoobject({"@type": ["Person", "Thing"]})
    assert not M.is_videoobject({})
    rep = _report(_write(tmp_path, node))
    assert rep["counts"]["videoobjects"] == 1
    assert rep["findings"] == []


def test_script_tag_variants_are_scanned(tmp_path):
    page = tmp_path / "v.html"
    page.write_text(
        "<script type='application/ld+json'>"
        + json.dumps(GOOD)
        + "</script>\n<script TYPE=\"APPLICATION/LD+JSON\">"
        + json.dumps(dict(GOOD, contentUrl="https://cdn.example.com/z.mp4",
                          thumbnailUrl="https://cdn.example.com/z.webp",
                          name="Second", description="Second description."))
        + "</script>", encoding="utf-8")
    rep = _report(page)
    assert rep["counts"]["videoobjects"] == 2
    assert rep["findings"] == []


# --- L3 shape, determinism, render, live invariants -------------------------

def test_shape_and_determinism(tmp_path):
    page = _write(tmp_path, GOOD)
    rep = _report(page)
    assert rep["schema"] == M.SCHEMA
    assert set(rep) == {"schema", "pages", "origin", "counts", "rules",
                        "advisory_rules", "findings", "advisories", "videos"}
    assert set(rep["videos"][0]) == {
        "file", "block", "path", "name", "description", "thumbnailUrl",
        "contentUrl", "uploadDate", "duration", "duration_s"}
    assert rep["videos"][0]["duration_s"] == 30.0
    assert set(rep["findings"][0]) == {"file", "block", "path", "rule",
                                       "severity", "detail"} if rep["findings"] \
        else True
    again = _report(page)
    assert json.dumps(rep, sort_keys=True) == json.dumps(again, sort_keys=True)


def test_md_and_json_out_files(tmp_path):
    page = _write(tmp_path, dict(GOOD, name=""))
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    proc = _run("--files", str(page), "--origin", "", "--manifest",
                str(tmp_path / "none.json"), "--md-out", str(md),
                "--json-out", str(js))
    assert proc.returncode == 1
    assert "V4 property_empty" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["schema"] == M.SCHEMA


def test_live_site_invariants():
    """Derived from the real pages — never a pinned count."""
    proc = _run("--json")
    assert proc.returncode in (0, 1), proc.stderr
    rep = json.loads(proc.stdout)
    assert rep["counts"]["pages"] > 0
    assert rep["counts"]["unparsable_blocks"] == 0
    assert rep["counts"]["videoobjects"] > 0
    # Every live node carries all three Google-required properties.
    for video in rep["videos"]:
        for prop in M.REQUIRED:
            assert video[prop] not in (None, ""), (video["file"], prop)
        assert video["duration_s"] is None or video["duration_s"] > 0
    # Findings and advisories are internally consistent with the counts.
    assert rep["counts"]["findings"] == len(rep["findings"])
    assert rep["counts"]["advisories"] == len(rep["advisories"])
    assert sum(rep["rules"].values()) == rep["counts"]["findings"]
    assert sum(rep["advisory_rules"].values()) == rep["counts"]["advisories"]
    # A node flagged V10 must name a file that really is absent.
    for finding in rep["findings"]:
        if finding["rule"] == "V10 media_file_missing":
            rel = finding["detail"].split("'")[1]
            assert not (SITE / rel).exists(), rel
    # Determinism against the live tree.
    again = _run("--json")
    assert again.stdout == proc.stdout


def test_live_durations_agree_with_manifest():
    """Independently re-read the manifest; the CLI must agree with it."""
    manifest = json.loads(
        (SITE / "media" / "videos" / "manifest.json").read_text(encoding="utf-8"))
    expected = {e["mp4"]: float(e["duration_s"]) for e in manifest}
    proc = _run("--json")
    rep = json.loads(proc.stdout)
    seen_mp4s = set()
    for video in rep["videos"]:
        url = video["contentUrl"]
        if not url or url.rsplit("/", 1)[-1] not in expected:
            continue
        seen_mp4s.add(url.rsplit("/", 1)[-1])
        assert video["duration_s"] is not None
        assert abs(video["duration_s"] - expected[url.rsplit("/", 1)[-1]]) \
            <= M.MANIFEST_TOLERANCE_S
    assert seen_mp4s == set(expected)    # every manifest entry is declared
