#!/usr/bin/env python3
"""W359 (2026-12-26) — pins for tools/check_h3_archetype_diversity.py.

H3 visual archetype diversity: spec §6 gates 1 (adjacent archetypes),
2 (adjacent primary hex / declared palette_id) and 5 (no duplicate seed
across the batch), plus §2 palette ownership (an archetype owns its
palette family) and the §7 seed-block law 760000 + archetype_index*1000
+ clip_index. Synthetic fixtures only — tmp_path, NO site/ writes,
NO network.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "h3_archetype_diversity_w359",
    ROOT / "tools" / "check_h3_archetype_diversity.py")
MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["h3_archetype_diversity_w359"] = MOD
_SPEC.loader.exec_module(MOD)

SCHEMA = MOD.SCHEMA
FIXTURE = ROOT / "tools" / "check_h3_archetype_diversity_example.json"

# archetype -> (palette_id, primary, seed) consistent with §2/§7, so a
# clean test fires NOTHING unless the law under test is violated.
_CONSISTENT = {
    "A1": ("pal-daylight", "#f4f1ea", 761000),
    "A2": ("pal-noir", "#111417", 762000),
    "A4": ("pal-split", "#1b2430", 764000),
    "A5": ("pal-swiss", "#111111", 765000),
    "A6": ("pal-glass", "#eef2f4", 766000),
    "A7": ("pal-ink", "#101820", 767000),
}
_DEF = object()


def _clip(slug="c", arch="A1", pid=_DEF, primary=_DEF, seed=_DEF,
          backend="playwright-motion-graphics", palette=None, **extra):
    dpid, dprim, dseed = _CONSISTENT.get(arch, (None, None, None))
    c = {"slug": slug, "archetype": arch, "backend_used": backend}
    use_pid = dpid if pid is _DEF else pid
    if use_pid:
        c["palette_id"] = use_pid
    if palette:
        c["palette"] = palette
    else:
        use_primary = dprim if primary is _DEF else primary
        if use_primary:
            c["primary"] = use_primary
    use_seed = dseed if seed is _DEF else seed
    if use_seed is not None:
        c["seed"] = use_seed
    c.update(extra)
    return c


def _audit(*clips):
    return MOD.audit_json("t.json", json.dumps(list(clips)))


def _laws(*clips):
    return [f["law"] for f in _audit(*clips)["findings"]]


def _batch_laws(tmp_path, *clips):
    """Full batch audit (audit_paths) over one in-file clip list."""
    p = tmp_path / "batch.json"
    p.write_text(json.dumps(list(clips)), encoding="utf-8")
    return [f["law"] for f in MOD.audit_paths([str(p)])["findings"]]


# ---------------------------------------------------------------- clean

def test_clean_batch_no_findings():
    res = _audit(_clip(), _clip(slug="d", arch="A4"),
                 _clip(slug="e", arch="A5", seed=765002))
    assert res["findings"] == []
    assert res["advisories"] == []
    assert res["counts"]["clips_total"] == 3


# ---------------------------------------------------------------- archetype

def test_archetype_laws():
    assert _laws(_clip(arch=None, pid=None, primary=None,
                       seed=769123)) == ["A1", "P1"]
    assert _laws(_clip(arch="A9", seed=761000)) == ["A2", "P1"]
    # A1 twice adjacent: A3 + P2 (shared primary); seed family still A1
    assert _laws(_clip(), _clip(slug="d", seed=761001)) == ["A3", "P2"]


def test_a5_on_h3_backend_banned():
    assert _laws(_clip(arch="A5", seed=765000,
                       backend="minimax-h3-ref2v-turbo-4step")) == ["A4"]
    # A5 on motion graphics is legal
    assert _laws(_clip(arch="A5", seed=765000)) == []


# ---------------------------------------------------------------- palette

def test_palette_laws():
    # P1: archetype without palette_id or primary hex
    assert _laws(_clip(pid=None, primary=None)) == ["P1"]
    # P2: adjacent clips share primary hex despite different archetypes
    assert _laws(_clip(), _clip(slug="d", arch="A4",
                                primary="#f4f1ea")) == ["P2"]
    # hex comparison is case-insensitive
    assert _laws(_clip(primary="#F4F1EA"),
                 _clip(slug="d", arch="A4", primary="#f4f1ea")) == ["P2"]


def test_palette_id_cross_archetype_global(tmp_path):
    a = _clip(pid="shared")
    b = _clip(slug="d", arch="A4", pid="shared")
    assert _batch_laws(tmp_path, a, b) == ["P3"]
    # same archetype twice: adjacency + palette + seed laws, never P3
    assert _batch_laws(tmp_path, a, _clip(slug="d", pid="shared")) == \
        ["A3", "P2", "S2"]


def test_palette_triple_cross_archetype_global(tmp_path):
    pal = {"bg": "#fafaf7", "primary": "#111111", "accent": "#e2231a"}
    a = _clip(arch="A5", pid="pA", palette=pal, seed=765000)
    b = _clip(slug="d", arch="A7", pid="pB", palette=pal, seed=767001)
    assert _batch_laws(tmp_path, a, b) == ["P2", "P4"]


# ---------------------------------------------------------------- seeds

def test_seed_laws(tmp_path):
    assert _laws(_clip(seed=None)) == ["S1"]
    assert _laws(_clip(seed="761000")) == ["S1"]
    assert _laws(_clip(seed=True)) == ["S1"]
    # duplicate seed across archetypes: S2 (global) + S3 (family mismatch)
    assert _batch_laws(tmp_path, _clip(),
                       _clip(slug="d", arch="A2", seed=761000)) == \
        ["S2", "S3"]


def test_seed_family_archetype_mismatch():
    # seed 764xxx encodes A4 but the clip declares A1
    assert _laws(_clip(seed=764000)) == ["S3"]


def test_legacy_seed_is_advisory_only():
    res = _audit(_clip(seed=734001))
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["N1"]
    res = _audit(_clip(seed=999999))
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["N2"]


def test_noise_seed_alias():
    c = _clip(pid="p", primary="#ffffff")
    del c["seed"]
    c["noise_seed"] = 761000
    assert _laws(c) == []


# ---------------------------------------------------------------- shape

def test_sections_dict_and_per_file_scoping():
    doc = json.dumps({"videos": [_clip()],
                      "hooks": [_clip(slug="h", arch="A2")]})
    res = MOD.audit_json("t.json", doc)
    assert res["findings"] == []
    # per-file audit_json never runs BATCH laws (S2 duplicate seed)
    bad = json.dumps({"videos": [_clip(), _clip(slug="v2")],
                      "hooks": [_clip(slug="h", arch="A1", seed=761001,
                                       pid="px", primary="#000000")]})
    res = MOD.audit_json("t.json", bad)
    assert sorted({f["law"] for f in res["findings"]}) == ["A3", "P2"]


def test_sections_batch_seed_collision(tmp_path):
    # same payload through the BATCH path: A1/A1 duplicate seed 761000
    doc = json.dumps({"videos": [_clip(), _clip(slug="v2")],
                      "hooks": [_clip(slug="h", arch="A1", seed=761001,
                                       pid="px", primary="#000000")]})
    p = tmp_path / "secs.json"
    p.write_text(doc, encoding="utf-8")
    assert sorted({f["law"] for f in
                   MOD.audit_paths([str(p)])["findings"]}) == \
        ["A3", "P2", "S2"]


def test_parse_and_shape_errors():
    bad = MOD.audit_json("t.json", "{not json")
    assert [f["law"] for f in bad["findings"]] == ["J2"]
    bad2 = MOD.audit_json("t.json", json.dumps({"videos": "notalist"}))
    assert [f["law"] for f in bad2["findings"]] == ["J2"]
    bad3 = MOD.audit_json("t.json", json.dumps(["notanobject"]))
    assert [f["law"] for f in bad3["findings"]] == ["J2"]


# ---------------------------------------------------------------- CLI

def test_cli_exit_codes(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(json.dumps([_clip()]), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([_clip(), _clip(slug="d", seed=761001)]),
                   encoding="utf-8")
    assert MOD.main(["--quiet", str(good)]) == 0
    assert MOD.main(["--quiet", str(bad)]) == 1
    assert MOD.main(["--quiet", str(tmp_path / "missing.json")]) == 2
    capsys.readouterr()


def test_cli_global_law_across_files(tmp_path, capsys):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    a.write_text(json.dumps([_clip()]), encoding="utf-8")
    b.write_text(json.dumps([_clip(slug="z", seed=761000)]),
                 encoding="utf-8")
    # duplicate seed 761000 across two files = S2 (batch law)
    assert MOD.main(["--quiet", str(a), str(b)]) == 1


def test_cli_json_output(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(json.dumps([_clip()]), encoding="utf-8")
    assert MOD.main(["--json", str(good)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == SCHEMA
    assert out["clips_total"] == 1


def test_example_fixture_laws():
    """tools/..._example.json demonstrates the broken-neighbour cluster."""
    res = MOD.audit_paths([str(FIXTURE)])
    laws = sorted({f["law"] for f in res["findings"]})
    # broken neighbour repeats A5 + palette + seed, on an H3 backend
    assert laws == ["A3", "A4", "P2", "S2"]
    assert res["clips_total"] == 4
