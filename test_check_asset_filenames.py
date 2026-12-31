"""Wave-300 behavior tests for check_asset_filenames.py (l3-portfolio/ai-eval-portfolio).

Convention per w294/w299: root-level test file, importlib unique-spec, tmp_path
fixtures only, no live-census pin (anti-busywork gate).
Laws pinned: per-segment space law (parents included; first offending segment;
ONE violation per file per kind); per-segment non-ASCII law (no NFC
normalization; detail counts codepoints); case-collision law (same directory,
basename equal under str.lower(), extension case included, ALL group members
flagged with sibling list); per-directory collision scope (same basename in
different dirs never collides); w290 hidden skip; w288 include/exclude;
rc 0/2/1; --json payload; deterministic sorted order.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_asset_filenames",
    HERE / "scripts" / "check_asset_filenames.py")
cp = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cp)


def _doc(root: Path, name: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x", encoding="utf-8")
    return p


def _scan(root: Path, **kw) -> dict:
    return cp.scan(root, list(kw.get("includes", [])),
                   list(kw.get("excludes", [])))


# ---- clean corpus -----------------------------------------------------------

def test_clean_corpus_rc0(tmp_path):
    _doc(tmp_path, "img/logo.png")
    _doc(tmp_path, "img/hero.jpg")
    _doc(tmp_path, "css/site.css")
    res = _scan(tmp_path)
    assert res["violations"] == []
    assert res["files"] == 3
    assert cp.main([str(tmp_path)]) == 0


def test_empty_dir(tmp_path):
    res = _scan(tmp_path)
    assert res["files"] == 0 and res["violations"] == []
    assert cp.main([str(tmp_path)]) == 0


# ---- space law (per-segment) -------------------------------------------------

def test_space_in_basename(tmp_path):
    _doc(tmp_path, "img/my logo.png")
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "space" and v["token"] == "img/my logo.png"
    assert "my logo.png" in v["detail"]


def test_space_in_parent_segment(tmp_path):
    _doc(tmp_path, "my dir/logo.png")
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "space" and "my dir" in v["detail"]


def test_one_violation_per_file_per_kind(tmp_path):
    _doc(tmp_path, "my dir/my logo.png")
    vs = _scan(tmp_path)["violations"]
    assert len(vs) == 1 and "my dir" in vs[0]["detail"]


# ---- non-ASCII law (per-segment, no NFC normalization) -----------------------

def test_non_ascii_basename(tmp_path):
    _doc(tmp_path, "img/café.png")
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "non_ascii"
    assert "é" in v["detail"] and "1" in v["detail"]


def test_non_ascii_parent_segment(tmp_path):
    _doc(tmp_path, "café/logo.png")
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "non_ascii" and "café" in v["detail"]


def test_non_ascii_counts_codepoints(tmp_path):
    _doc(tmp_path, "ñoño.txt")
    (v,) = _scan(tmp_path)["violations"]
    assert "2" in v["detail"]


def test_multi_kind_same_file(tmp_path):
    _doc(tmp_path, "café my logo.png")
    vs = _scan(tmp_path)["violations"]
    kinds = {v["kind"] for v in vs}
    assert kinds == {"space", "non_ascii"} and len(vs) == 2


# ---- case-collision law -------------------------------------------------------

def test_case_collision_pair(tmp_path):
    _doc(tmp_path, "img/Logo.png")
    _doc(tmp_path, "img/logo.png")
    vs = {v["file"]: v for v in _scan(tmp_path)["violations"]}
    assert set(vs) == {"img/Logo.png", "img/logo.png"}
    assert "img/logo.png" in vs["img/Logo.png"]["detail"]
    assert "img/Logo.png" in vs["img/logo.png"]["detail"]


def test_case_collision_trio(tmp_path):
    _doc(tmp_path, "A.png")
    _doc(tmp_path, "a.png")
    _doc(tmp_path, "a.PNG")
    vs = _scan(tmp_path)["violations"]
    assert len(vs) == 3 and all(v["kind"] == "case_collision" for v in vs)


def test_extension_case_collides(tmp_path):
    _doc(tmp_path, "Photo.JPG")
    _doc(tmp_path, "photo.jpg")
    vs = _scan(tmp_path)["violations"]
    assert len(vs) == 2 and all(v["kind"] == "case_collision" for v in vs)


def test_collision_per_directory(tmp_path):
    _doc(tmp_path, "x/Logo.png")
    _doc(tmp_path, "y/logo.png")
    assert _scan(tmp_path)["violations"] == []


def test_exact_same_name_diff_dirs(tmp_path):
    _doc(tmp_path, "x/a.png")
    _doc(tmp_path, "y/a.png")
    assert _scan(tmp_path)["violations"] == []


# ---- tree laws -----------------------------------------------------------------

def test_hidden_dir_skip(tmp_path):
    _doc(tmp_path, ".hidden/a b.png")
    _doc(tmp_path, "keep.png")
    res = _scan(tmp_path)
    assert res["files"] == 1 and res["violations"] == []


def test_include_exclude_and_echo(tmp_path):
    _doc(tmp_path, "a b.png")
    _doc(tmp_path, "sub/c.png")
    res = _scan(tmp_path, includes=["sub/*.png"])
    assert res["violations"] == [] and res["files"] == 1
    assert res["includes"] == ["sub/*.png"] and res["excludes"] == []


def test_nested_dirs_posix_rel(tmp_path):
    _doc(tmp_path, "x/y/z my w.png")
    (v,) = _scan(tmp_path)["violations"]
    assert v["file"] == "x/y/z my w.png"


def test_determinism_and_sorted(tmp_path):
    _doc(tmp_path, "z.png")
    _doc(tmp_path, "a b.png")
    _doc(tmp_path, "q.png")
    _doc(tmp_path, "q.png")  # same dir same name impossible — second wins
    r1 = _scan(tmp_path)
    r2 = _scan(tmp_path)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    keys = [(v["file"], v["kind"], v["token"]) for v in r1["violations"]]
    assert keys == sorted(keys)


def test_sort_order_law(tmp_path):
    _doc(tmp_path, "b/c d.png")
    _doc(tmp_path, "a/é.png")
    vs = _scan(tmp_path)["violations"]
    assert [(v["file"], v["kind"]) for v in vs] == [
        ("a/é.png", "non_ascii"), ("b/c d.png", "space")]


# ---- payload / CLI laws ---------------------------------------------------------

def test_payload_keys(tmp_path):
    _doc(tmp_path, "logo.png")
    res = _scan(tmp_path)
    assert set(res) == {"root", "includes", "excludes", "files",
                        "violations", "by_kind"}
    assert res["by_kind"] == {}
    _doc(tmp_path, "a b.png")
    res = _scan(tmp_path)
    assert res["by_kind"] == {"space": 1}


def test_violation_record_keys(tmp_path):
    _doc(tmp_path, "a b.png")
    (v,) = _scan(tmp_path)["violations"]
    assert set(v) == {"file", "kind", "token", "detail"}


def test_rc_laws(tmp_path):
    _doc(tmp_path, "a.png")
    assert cp.main([str(tmp_path)]) == 0
    _doc(tmp_path, "b c.png")
    assert cp.main([str(tmp_path)]) == 2
    assert cp.main([str(tmp_path / "nope")]) == 1


def test_human_output_shape(tmp_path, capsys):
    _doc(tmp_path, "a b.png")
    assert cp.main([str(tmp_path)]) == 2
    out = capsys.readouterr().out
    assert "a b.png: space:" in out
    assert "1 violation" in out and "space=1" in out


def test_json_flag_payload(tmp_path, capsys):
    _doc(tmp_path, "logo.png")
    assert cp.main([str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"] == 1 and payload["violations"] == []