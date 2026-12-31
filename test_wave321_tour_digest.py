"""W321 — recruiter 60-second tour digest: 5 laws (L1 dogfood, L2 payload,
L3 findings on mutants, L4 coverage/parity, L5 render laws)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI_PATH = HERE / "scripts" / "tour_digest.py"
FIXTURE = HERE / "fixtures" / "tour-digest.json"

_spec = importlib.util.spec_from_file_location("tour_digest_cli_w321", CLI_PATH)
td = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(td)


def _load_spec():
    return json.loads(FIXTURE.read_text())


def _manifest(site=None):
    all_m = json.loads((td.REPO / (site or "site") / "media" / "videos" / "manifest.json").read_text())
    spec_slugs = {e["slug"] for e in _load_spec()["entries"]}
    return [m for m in all_m if m["slug"] in spec_slugs]


def _run(tmp_path, spec, out=None, monkeypatch=None):
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec))
    out = out or (tmp_path / "out")
    orig = td._load_manifest
    td._load_manifest = lambda site: _manifest()
    try:
        rc = td.main(["--spec", str(sp), "--out", str(out)])
    finally:
        td._load_manifest = orig
    md = (out / "tour-digest.md").read_text() if (out / "tour-digest.md").exists() else ""
    return rc, md


# ---- L1: dogfood — default fixture renders clean, recruiter-ready MD ----

def test_l1_dogfood_clean(tmp_path):
    spec = _load_spec()
    rc, md = _run(tmp_path, spec, tmp_path / "tour-digest")
    assert rc == 0
    assert "# 60-Second Portfolio Tour — Recruiter Digest" in md
    assert "How to use this sheet" in md
    assert md.count("## Stop ") == 14
    assert "▶ Watch (30s)" in md and "📊 Deep dive" in md
    assert "389,669 msgs" in md and "1,234.9 tok/s" in md
    assert "Videos: 14 x 30s = 420s" in md
    # every stop carries >=2 proof metric bullets
    sections = md.split("## Stop ")[1:]
    for sec in sections:
        assert sec.count("- **") >= 2


# ---- L2: --json machine payload ----

def test_l2_json_payload(tmp_path):
    spec = _load_spec()
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec))
    orig = td._load_manifest
    td._load_manifest = lambda site: _manifest()
    try:
        rc = td.main(["--spec", str(sp), "--out", str(tmp_path / "out"), "--json"])
        assert rc == 0
        # re-run capturing stdout
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = td.main(["--spec", str(sp), "--out", str(tmp_path / "out2"), "--json"])
    finally:
        td._load_manifest = orig
    payload = json.loads(buf.getvalue())
    assert payload["schema"] == "l3-portfolio/tour-digest/v1"
    assert payload["clean"] is True
    assert payload["counts"] == {"manifest_videos": 14, "spec_entries": 14,
                                 "metrics": 40, "tour_seconds": 420.0}
    assert Path(payload["md_path"]).exists()


# ---- L3: every finding kind fires on a mutant ----

def _mutant(tmp_path, mutate, kind):
    spec = _load_spec()
    mutate(spec)
    rc, _ = _run(tmp_path, spec)
    kinds = {f["kind"] for f in td.validate(spec, _manifest())}
    assert kind in kinds, f"expected {kind} in {kinds}"
    assert rc == 2


def test_l3_manifest_gap(tmp_path):
    def m(spec):
        spec["entries"] = spec["entries"][:-1]
    _mutant(tmp_path, m, "manifest_gap")


def test_l3_extra_slug(tmp_path):
    def m(spec):
        spec["entries"].append({"slug": "not-a-video-30s", "title": "X",
                                "deep_dive": "proof-matrix.html", "pitch": "p",
                                "metrics": [{"label": "a", "value": "b"}] * 2})
    _mutant(tmp_path, m, "extra_slug")


def test_l3_title_and_deep_dive_drift(tmp_path):
    def m(spec):
        spec["entries"][0]["title"] = "Wrong Title"
        spec["entries"][1]["deep_dive"] = "case-studies/nonexistent.html"
    _mutant(tmp_path, m, "title_drift")
    _mutant(tmp_path, m, "deep_dive_drift")


def test_l3_broken_deep_dive(tmp_path):
    def m(spec):
        spec["entries"][0]["deep_dive"] = "no-such-page.html"
    _mutant(tmp_path, m, "broken_deep_dive")


def test_l3_empty_pitch_and_missing_metric(tmp_path):
    def m(spec):
        spec["entries"][0]["pitch"] = "   "
        spec["entries"][1]["metrics"] = spec["entries"][1]["metrics"][:1]
    _mutant(tmp_path, m, "empty_pitch")
    _mutant(tmp_path, m, "missing_metric")


def test_l3_missing_field_and_air_gap(tmp_path):
    def m(spec):
        spec["schema"] = "wrong/v0"
        spec["entries"][0]["slug"] = ""
        spec["entries"][2]["pitch"] = "glassthorn and nsfw inside"
    _mutant(tmp_path, m, "missing_field")
    _mutant(tmp_path, m, "air_gap")


def test_l3_bad_duration_on_manifest_side(tmp_path):
    spec = _load_spec()
    man = _manifest()
    man[0]["duration_s"] = 20.0
    kinds = {f["kind"] for f in td.validate(spec, man)}
    assert "bad_duration" in kinds


# ---- L4: coverage/parity — all 14 manifest slugs present, hrefs resolve ----

def test_l4_coverage_parity(tmp_path):
    spec = _load_spec()
    man = _manifest()
    rc, md = _run(tmp_path, spec, tmp_path / "out")
    assert rc == 0
    slugs = {e["slug"] for e in spec["entries"]}
    assert slugs == {m["slug"] for m in man}, "spec entries != manifest slugs"
    for m in man:
        assert m["title"] in md, f"{m['slug']} title missing from MD"
        assert m["mp4"] in md, f"{m['slug']} mp4 missing from MD"
        assert m["deep_dive"] in md, f"{m['slug']} deep_dive missing from MD"
        # hrefs resolve on disk
        site = td.REPO / "site"
        assert (site / "media" / "videos" / m["mp4"]).exists()
        assert (site / m["deep_dive"]).exists()
    for e in spec["entries"]:
        assert len(e["metrics"]) >= 2
        for met in e["metrics"]:
            assert met["label"].strip() and met["value"].strip()


# ---- L5: render laws — rank order, determinism, manifest-derived ledger ----

def test_l5_render_laws(tmp_path):
    spec = _load_spec()
    man = _manifest()
    rc, md = _run(tmp_path, spec, tmp_path / "out")
    assert rc == 0
    # contiguous ranks in spec order
    import re
    ranks = [int(x) for x in re.findall(r"## Stop (\d+) — ", md)]
    assert ranks == list(range(1, 15))
    order = [md.index(t) for t in (e["title"] for e in spec["entries"])]
    assert order == sorted(order)
    # determinism
    _, md2 = _run(tmp_path, spec, tmp_path / "out2")
    assert md == md2
    # ledger counts are manifest-derived
    assert f"Videos: {len(man)} x 30s = 420s total tour time" in md
    assert f"Proof metrics cited: {sum(len(e['metrics']) for e in spec['entries'])}" in md
    # air-gap: tokens appear only in the ledger's disclaimer line
    body = md.split("## Proof ledger")[0].lower()
    for tok in td.AIR_GAP_TOKENS:
        assert tok not in body
