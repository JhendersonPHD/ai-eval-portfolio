"""Wave 179 pins - check_video_poster_caption_parity.py (video/poster 16:9
aspect parity & captions coverage, schema
l3-portfolio/video-poster-caption-parity/v1).

Targeted pins only (no full-repo pytest). Fixtures are tiny synthetic
manifests written under tmp_path - the CLI audits DECLARED metadata and
never decodes media, so no real assets are touched.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "scripts" / "check_video_poster_caption_parity.py"


def _load():
    spec = importlib.util.spec_from_file_location("cvpcp", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cvpcp = _load()

VTT_OK = (
    "WEBVTT\n\n"
    "00:00.000 --> 00:03.000\n"
    "Measured evidence over vibes.\n\n"
    "00:03.000 --> 00:06.000\n"
    "Every number is reproducible.\n"
)


def _run(manifest: Path, extra=()):
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "--manifest", str(manifest),
         "--json", "--quiet", *extra],
        capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None)


def _manifest(tmp_path: Path, entries: list, vtt: dict[str, str] | None = None) -> Path:
    (tmp_path / "media").mkdir(exist_ok=True)
    for name, body in (vtt or {}).items():
        (tmp_path / "media" / name).write_text(body, encoding="utf-8")
    path = tmp_path / "media" / "manifest.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    return path


def _clean(slug="ok-card", **over):
    entry = {
        "slug": slug,
        "width": 1280,
        "height": 720,
        "poster_width": 1280,
        "poster_height": 720,
        "captions": "ok.vtt",
        "captions_kind": "captions",
    }
    entry.update(over)
    return entry


def _rules(report, bucket="findings"):
    return sorted({r["rule"] for r in report[bucket]})


# 1. all-clean synthetic manifest
def test_clean_manifest_rc0(tmp_path):
    m = _manifest(tmp_path, [_clean(), _clean("second-card")],
                  {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 0
    assert rep["findings"] == [] and rep["advisories"] == []
    assert rep["entries"] == 2
    assert rep["schema"] == "l3-portfolio/video-poster-caption-parity/v1"
    assert all(v == 0 for v in rep["counts"].values())
    assert [r["captions_state"] for r in rep["rows"]] == ["ok", "ok"]


# 2. V1 video aspect off 16:9 - a 16:9 poster on a 5:4 encode also trips V3
#    (the ratios disagree); pin 4 isolates V1+V2 without V3.
def test_video_aspect_off(tmp_path):
    m = _manifest(tmp_path, [_clean(width=1280, height=1024)],
                  {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 2
    assert _rules(rep) == ["poster_video_aspect_mismatch",
                           "video_aspect_off_16x9"]
    assert rep["counts"]["video_aspect_off_16x9"] == 1
    assert rep["counts"]["poster_aspect_off_16x9"] == 0


# 3. V2 + V3: a 16:10 poster on a 16:9 encode is off-16:9 AND mismatched
def test_poster_aspect_and_mismatch(tmp_path):
    m = _manifest(tmp_path, [_clean(poster_width=1280, poster_height=800)],
                  {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 2
    assert _rules(rep) == ["poster_aspect_off_16x9",
                           "poster_video_aspect_mismatch"]
    row = rep["rows"][0]
    assert row["video"] == "1280x720" and row["poster"] == "1280x800"


# 4. V3 alone: both sides off 16:9 but mutually equal is NOT a mismatch
def test_matching_off_16x9_pair_has_no_mismatch(tmp_path):
    m = _manifest(tmp_path, [_clean(width=1024, height=768,
                                    poster_width=1024, poster_height=768)],
                  {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 2
    assert _rules(rep) == ["poster_aspect_off_16x9", "video_aspect_off_16x9"]
    assert rep["counts"]["poster_video_aspect_mismatch"] == 0


# 5. V4 unverifiable dims: absent, non-int, zero, bool
def test_dims_missing_variants(tmp_path):
    m = _manifest(tmp_path, [
        {"slug": "no-dims", "captions": "ok.vtt"},
        _clean("bool-dims", width=True),
        _clean("zero-dims", poster_height=0),
        _clean("float-dims", height=720.0),
    ], {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 2
    # no-dims loses BOTH sides; the other three each break one side only
    assert rep["counts"]["dims_missing"] == 5
    broken = {r["slug"]: (r["video"], r["poster"]) for r in rep["rows"]}
    assert broken["no-dims"] == (None, None)
    assert broken["bool-dims"][0] is None and broken["bool-dims"][1] == "1280x720"
    assert broken["zero-dims"][0] == "1280x720" and broken["zero-dims"][1] is None
    assert broken["float-dims"][0] is None and broken["float-dims"][1] == "1280x720"
    assert rep["counts"]["video_aspect_off_16x9"] == 0
    # rows are slug-sorted, so no-dims is third - look it up by name, not index
    assert [r["slug"] for r in rep["rows"]] == ["bool-dims", "float-dims",
                                               "no-dims", "zero-dims"]


# 6. C1 captions field missing (absent, empty, wrong type)
def test_captions_field_missing(tmp_path):
    m = _manifest(tmp_path, [
        {"slug": "absent", "width": 1280, "height": 720,
         "poster_width": 1280, "poster_height": 720},
        _clean("blank", captions="   "),
        _clean("typed", captions=["ok.vtt"]),
    ], {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 2
    assert rep["counts"]["captions_field_missing"] == 3
    assert all(r["captions_state"] == "absent" for r in rep["rows"])


# 7. C2 referenced VTT absent -> spec's "zero 404s" law
def test_captions_file_missing(tmp_path):
    m = _manifest(tmp_path, [_clean(captions="gone.vtt")], {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 2
    assert _rules(rep) == ["captions_file_missing"]
    assert rep["rows"][0]["captions_state"] == "missing_file"


# 8. C3 present in name only: no WEBVTT header / header with zero cues
def test_captions_unusable(tmp_path):
    m = _manifest(tmp_path, [
        _clean("no-header", captions="plain.vtt"),
        _clean("no-cues", captions="empty.vtt"),
    ], {"plain.vtt": "just some text\nnot a caption file\n",
        "empty.vtt": "WEBVTT\n\nNOTE nothing timed here\n"})
    rc, rep = _run(m)
    assert rc == 2
    assert rep["counts"]["captions_unusable"] == 2
    assert {r["captions_state"] for r in rep["rows"]} == {"unusable"}


# 9. advisory never moves rc: kind=subtitles is not kind=captions
def test_captions_kind_advisory_is_rc_independent(tmp_path):
    m = _manifest(tmp_path, [_clean(captions_kind="subtitles")],
                  {"ok.vtt": VTT_OK})
    rc, rep = _run(m)
    assert rc == 0
    assert rep["findings"] == []
    assert _rules(rep, "advisories") == ["captions_kind_not_captions"]
    assert rep["counts"]["captions_kind_not_captions"] == 1


# 10. fail-closed shapes: rc=2 and NO report on stdout
def test_fail_closed_shapes(tmp_path):
    for name, payload in (
        ("object", {"entries": []}),
        ("entry-not-object", ["nope"]),
        ("entry-no-slug", [{"width": 1280}]),
        ("empty-list", []),
    ):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        rc, rep = _run(path)
        assert rc == 2 and rep is None, name
    rc, rep = _run(tmp_path / "does-not-exist.json")
    assert rc == 2 and rep is None
    bad = tmp_path / "broken.json"
    bad.write_text("{not json", encoding="utf-8")
    rc, rep = _run(bad)
    assert rc == 2 and rep is None


# 11. tolerance is a knob, not a constant; exact 16:9 is always clean
def test_tolerance_override(tmp_path):
    m = _manifest(tmp_path, [_clean(width=1024, height=768,
                                    poster_width=1024, poster_height=768)],
                  {"ok.vtt": VTT_OK})
    rc_strict, rep_strict = _run(m)
    assert rc_strict == 2
    rc_loose, rep_loose = _run(m, ["--aspect-rel-tol", "0.5"])
    assert rc_loose == 0 and rep_loose["findings"] == []
    assert rep_loose["aspect_rel_tol"] == 0.5
    exact = _manifest(tmp_path, [_clean()], {"ok.vtt": VTT_OK})
    assert _run(exact)[0] == 0


# 12. determinism: byte-identical JSON across runs, sorted rows
def test_deterministic_and_sorted(tmp_path):
    m = _manifest(tmp_path, [
        _clean("zebra", width=640, height=480),
        _clean("alpha", captions="gone.vtt"),
        _clean("mid", poster_width=100, poster_height=100),
    ], {"ok.vtt": VTT_OK})
    a = subprocess.run([sys.executable, str(SCRIPT), "--manifest", str(m),
                        "--json", "--quiet"], capture_output=True, text=True)
    b = subprocess.run([sys.executable, str(SCRIPT), "--manifest", str(m),
                        "--json", "--quiet"], capture_output=True, text=True)
    assert a.stdout == b.stdout and a.returncode == b.returncode == 2
    rep = json.loads(a.stdout)
    assert [r["slug"] for r in rep["rows"]] == ["alpha", "mid", "zebra"]
    keys = [(f["slug"], f["rule"]) for f in rep["findings"]]
    assert keys == sorted(keys)


# 13. primitives + render_md shape
def test_primitives_and_render_md():
    assert cvpcp.vtt_cue_count(VTT_OK) == 2
    assert cvpcp.vtt_cue_count("WEBVTT\n\n") == 0
    assert cvpcp.has_webvtt_header("\ufeffWEBVTT\n") is True
    assert cvpcp.has_webvtt_header("WEBVTTX") is False
    assert cvpcp._is_int(True) is False
    report = {
        "schema": cvpcp.SCHEMA, "manifest": "m.json", "entries": 1,
        "aspect_rel_tol": 0.01,
        "counts": {k: 0 for k in cvpcp.RULE_KEYS},
        "findings": [{"slug": "s", "rule": "dims_missing", "detail": "d"}],
        "advisories": [],
        "rows": [{"slug": "s", "video": None, "poster": None,
                  "captions": None, "captions_state": "absent"}],
    }
    md = cvpcp.render_md(report)
    assert "| `s` | - | - | - | absent |" in md
    assert "**dims_missing**" in md
    assert "## Advisories" not in md


# 14. live census: real manifest is readable, counted, deterministic
def test_live_manifest_census():
    manifest = HERE / "site" / "media" / "videos" / "manifest.json"
    if not manifest.is_file():
        return
    rc, rep = _run(manifest)
    assert rc in (0, 2)
    assert rep["entries"] == len(json.loads(manifest.read_text()))
    rc2, rep2 = _run(manifest)
    assert (rc, rep) == (rc2, rep2)
