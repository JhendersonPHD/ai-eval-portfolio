"""Wave 518 (MM4) — case_thumb_spec_cli unit tests.

Hermetic: tmp_path JSON fixtures only, no network, no clock, no repo
state. Covers K1-K5, the metric-row media gate, A1-A3, the precedence
chains, the rc matrix (0/1/2/3 + --strict-advisories), protected-path
refusal, and byte determinism.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "case_thumb_spec_cli.py"


def run_cli(args, cwd=None):
    return subprocess.run(
        [sys.executable, str(CLI), *args], capture_output=True, text=True,
        cwd=str(cwd or REPO), timeout=120)


def manifest(tmp_path, entries, name="cards.json"):
    p = tmp_path / name
    p.write_text(json.dumps(entries), encoding="utf-8")
    return p


def payload(tmp_path, entries, extra=(), name="cards.json"):
    p = manifest(tmp_path, entries, name)
    r = run_cli(["--files", str(p), "--json", "--quiet", *extra])
    return r, (json.loads(r.stdout) if r.stdout.strip() else None)


def laws(doc):
    return sorted((f["law"], f["entry"]) for f in doc["findings"])


# ------------------------------------------------------------- happy path
def test_clean_hooks_card_is_silent(tmp_path):
    doc = [{"slug": "agent-zombie-trace", "title": "Zombie trace audit",
            "mp4": "agent-zombie-trace-hook-12s.mp4",
            "poster": "agent-zombie-trace-hook-12s.webp",
            "width": 1280, "height": 720, "duration_s": 12.0}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0, r.stderr
    assert d["error_count"] == 0 and d["advisory_count"] == 0
    assert d["files_audited"] == 1 and d["files_skipped"] == 0


def test_og_ratio_target_clean(tmp_path):
    doc = [{"slug": "og", "title": "OG card caption",
            "image": "og.png", "image_width": 1200,
            "image_height": 630}]
    r0, _ = payload(tmp_path, doc)
    assert r0.returncode == 1  # 1200x630 is off 16:9 by 7.14%
    r, d = payload(tmp_path, doc, extra=["--target-ratio", "1.91:1"])
    assert r.returncode == 0, [f["detail"] for f in d["findings"]]
    assert d["cfg"]["target_ratio"] == "1.91:1"


# ------------------------------------------------------------------- K1
def test_k1_off_aspect_fires_with_pct(tmp_path):
    doc = [{"slug": "a", "title": "Cap A", "poster": "a.webp",
            "width": 1280, "height": 704}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1
    f = next(x for x in d["findings"] if x["law"] == "K1")
    assert f["metrics"]["dims"] == "1280x704"
    assert abs(f["metrics"]["deviation_pct"] - 2.27) < 0.02
    assert f["severity"] == "error"


def test_k1_tolerance_boundary(tmp_path):
    # 1280x733 -> 1.7462 vs 1.7778: 1.78% off -> outside tol 0.01
    doc = [{"slug": "a", "title": "Cap A", "poster": "a.webp",
            "width": 1280, "height": 733}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1 and laws(d) == [("K1", 0)]
    # widening tol to 0.03 silences it
    r2, d2 = payload(tmp_path, doc, extra=["--tol", "0.03"])
    assert r2.returncode == 0 and d2["error_count"] == 0


# ------------------------------------------------------------------- K2
def test_k2_null_dims_on_sibling_pair(tmp_path):
    doc = [{"slug": "ok", "title": "Cap ok", "poster": "ok.webp",
            "width": 1280, "height": 720},
           {"slug": "bad", "title": "Cap bad", "poster": "bad.webp",
            "width": None, "height": None}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1
    assert ("K2", 1) in laws(d)
    assert laws(d).count(("K1", 0)) == 0


def test_k2_zero_dims(tmp_path):
    doc = [{"slug": "z", "title": "Cap z", "poster": "z.webp",
            "width": 0, "height": 720},
           {"slug": "o", "title": "Cap o", "poster": "o.webp",
            "width": 1280, "height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1 and ("K2", 0) in laws(d)


def test_a1_file_level_when_no_pair_anywhere(tmp_path):
    doc = [{"slug": "a", "title": "Cap a", "poster": "a.webp"},
           {"slug": "b", "title": "Cap b", "poster": "b.webp"}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0
    assert laws(d) == [("A1", -1)]
    assert d["advisory_count"] == 1


# ------------------------------------------------------------------- K3
def test_k3_space_hash_nonascii(tmp_path):
    doc = [{"slug": "a", "title": "Cap a", "poster": "Poster Final.png",
            "width": 1280, "height": 720},
           {"slug": "b", "title": "Cap b", "poster": "clip#2.webp",
            "width": 1280, "height": 720},
           {"slug": "c", "title": "Cap c", "poster": "carátel.webp",
            "width": 1280, "height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1
    assert laws(d) == [("K3", 0), ("K3", 1), ("K3", 2)]


def test_a2_uppercase_extension(tmp_path):
    doc = [{"slug": "a", "title": "Cap a", "poster": "Clean.PNG",
            "width": 1280, "height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0
    assert laws(d) == [("A2", 0)]
    r2, _ = payload(tmp_path, doc, extra=["--strict-advisories"])
    assert r2.returncode == 1


# ------------------------------------------------------------------- K4
def test_k4_traversal_and_absolute(tmp_path):
    doc = [{"slug": "a", "title": "Cap a", "poster": "../shared/x.webp",
            "width": 1280, "height": 720},
           {"slug": "b", "title": "Cap b", "poster": "/etc/passwd.webp",
            "width": 1280, "height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1
    assert laws(d) == [("K4", 0), ("K4", 1)]


def test_k4_subdir_and_allow_subdirs(tmp_path):
    doc = [{"slug": "a", "title": "Cap a", "poster": "thumbs/a.webp"}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1 and ("K4", 0) in laws(d)
    r2, _ = payload(tmp_path, doc, extra=["--allow-subdirs"])
    assert r2.returncode == 0


def test_url_media_exempt_from_k4(tmp_path):
    doc = [{"slug": "og", "title": "OG caption",
            "image": "https://vexpivot.com/assets/og/eval.png",
            "image_width": 1280, "image_height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0, d
    assert [f["law"] for f in d["findings"]] == []


# ------------------------------------------------------------------- K5
def test_k5_empty_and_placeholder(tmp_path):
    doc = [{"slug": "a", "title": "   ", "poster": "a.webp",
            "width": 1280, "height": 720},
           {"slug": "b", "description": "TBD", "poster": "b.webp",
            "width": 1280, "height": 720},
           {"slug": "c", "poster": "c.webp", "width": 1280,
            "height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 1
    assert laws(d) == [("K5", 0), ("K5", 1), ("K5", 2)]


def test_k5_skips_metric_rows_without_media(tmp_path):
    doc = [{"id": "row-1", "duration_s": 90.0, "width": 1920,
            "height": 1080, "fps": 30.0, "bytes": 56250000}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0
    assert [f["law"] for f in d["findings"]] == []


def test_a3_caption_equals_slug(tmp_path):
    doc = [{"slug": "h3-video-eval", "title": "h3-video-eval",
            "poster": "h3.webp", "width": 1280, "height": 720}]
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0 and laws(d) == [("A3", 0)]


# -------------------------------------------------------------- shaping
def test_dict_wrapped_entries_shape(tmp_path):
    doc = {"schema": "x/v1", "entries": [
        {"slug": "a", "title": "Cap a", "poster": "a.webp",
         "width": 1280, "height": 720}]}
    r, d = payload(tmp_path, doc)
    assert r.returncode == 0 and d["files_audited"] == 1


def test_case_study_dict_shape(tmp_path):
    doc = {"schema": "l3-portfolio/case-study-og-card-html/v1",
           "case_study": {"slug": "og", "title": "OG caption",
                          "image": "og.png", "image_width": 1200,
                          "image_height": 630}}
    r, d = payload(tmp_path, doc)
    assert d is not None and d["files_audited"] == 1
    assert r.returncode == 1 and ("K1", 0) in laws(d)


def test_non_card_json_skipped(tmp_path):
    manifest(tmp_path, [], name="empty.json")
    (tmp_path / "pkg.json").write_text(
        json.dumps({"name": "x", "version": "1"}), encoding="utf-8")
    r = run_cli(["--root", str(tmp_path), "--json", "--quiet"])
    d = json.loads(r.stdout)
    assert r.returncode == 0
    assert d["files_audited"] == 0 and d["files_skipped"] == 2


# ------------------------------------------------------------- rc matrix
def test_rc2_bad_ratio_and_unreadable(tmp_path):
    doc = [{"slug": "a", "title": "Cap", "poster": "a.webp",
            "width": 1280, "height": 720}]
    p = manifest(tmp_path, doc)
    r = run_cli(["--files", str(p), "--target-ratio", "abc"])
    assert r.returncode == 2 and "bad_target_ratio" not in r.stdout
    r2 = run_cli(["--files", str(tmp_path / "ghost.json")])
    assert r2.returncode == 2
    r3 = run_cli([])
    assert r3.returncode == 2


def test_rc3_protected_paths(tmp_path):
    r = run_cli(["--root", "/home/jonathon/ZWork"])
    assert r.returncode == 3 and "protected" in r.stderr.lower()
    r2 = run_cli(["--files", "/home/jonathon/Probate/x.json"])
    assert r2.returncode == 3


def test_malformed_json_failclosed_note(tmp_path):
    p = tmp_path / "broken.json"
    p.write_text("{not json", encoding="utf-8")
    r = run_cli(["--files", str(p), "--json", "--quiet"])
    d = json.loads(r.stdout)
    assert r.returncode == 0
    assert d["files_skipped"] == 1
    assert any("not JSON" in n for n in d["notes"])


# ---------------------------------------------------------- determinism
def test_byte_determinism_double_run(tmp_path):
    doc = [{"slug": "a", "title": "Cap A", "poster": "Poster X.png",
            "width": 1280, "height": 704},
           {"slug": "b", "title": "  ", "poster": "b.webp"}]
    p = manifest(tmp_path, doc)
    o = tmp_path / "out.json"
    digests = []
    for _ in range(2):
        r = run_cli(["--files", str(p), "--quiet", "--json-out", str(o)])
        assert r.returncode == 1
        digests.append(
            hashlib.md5(o.read_bytes()).hexdigest())
    assert digests[0] == digests[1]


def test_hook_manifest_still_live_clean(tmp_path):
    # the shipped hooks.json registry must stay clean under default 16:9
    hooks = REPO / "site" / "media" / "hooks" / "hooks.json"
    if not hooks.exists():
        import pytest
        pytest.skip("hooks registry absent")
    r = run_cli(["--files", str(hooks), "--json", "--quiet"])
    d = json.loads(r.stdout)
    assert r.returncode == 0 and d["totals"]["entries"] == 8
