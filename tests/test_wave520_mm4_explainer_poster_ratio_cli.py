"""Wave 520 (mm4): explainer_poster_ratio_cli — 16:9 parity + text safe zones.

Offline, stdlib, tmp_path only. Run:
  TMPDIR=/home/jonathon/scratch/wave48-tmp /usr/bin/python3 -m pytest \
      --noconftest -q -p no:cacheprovider \
      tests/test_wave520_mm4_explainer_poster_ratio_cli.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import explainer_poster_ratio_cli as m  # noqa: E402

CLEAN = REPO / "tools" / "poster_text_safe_examples" / "clean.json"
DEFECTIVE = REPO / "tools" / "poster_text_safe_examples" / "defective.json"


def run(argv, capsys):
    rc = m.build([str(a) for a in argv])
    out = capsys.readouterr().out
    payload = None
    if out.strip().startswith("{"):
        payload = json.loads(out)
    return rc, payload


def manifest(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def laws(payload):
    return [f["law"] for f in payload["findings"]]


# ---------- bundled examples ---------------------------------------------

def test_bundled_clean_rc0(capsys):
    rc, p = run(["--files", CLEAN, "--json"], capsys)
    assert rc == 0
    assert p["errors"] == 0 and p["advisories"] == 0 and p["clean"]
    assert p["entries"][0]["ratio"] == 1.777778
    assert p["entries"][0]["elements"] == 3


def test_bundled_defective_laws(capsys):
    rc, p = run(["--files", DEFECTIVE, "--json"], capsys)
    assert rc == 1
    assert sorted(set(laws(p))) == ["A2", "A3", "G1", "T1", "T3"]


# ---------- G1 ratio parity ----------------------------------------------

def test_g1_four_by_three(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1200, "height": 800},
                  "text_blocks": [{"text": "t", "x": 100, "y": 100,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["G1"]


def test_g1_1920x1080_passes(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"frame": [1920, 1080],
                  "overlays": [{"text": "t", "x": 200, "y": 120,
                                "w": 800, "h": 90}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and not p["findings"]


def test_g1_tol_boundary_inclusive_pass(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1125, "height": 1000},
                  "text_blocks": []})
    rc, p = run(["--files", f, "--target-ratio", "1.0", "--tol", "0.125",
                 "--json"], capsys)
    assert rc == 0 and p["entries"][0]["dev"] == 0.125


def test_g1_tol_boundary_exceeded(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1110, "height": 1000},
                  "text_blocks": []})
    rc, p = run(["--files", f, "--target-ratio", "1.0", "--tol", "0.1",
                 "--json"], capsys)
    assert rc == 1 and laws(p) == ["G1"]


def test_target_ratio_override(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"dimensions": {"w": 1910, "h": 1000}})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["G1"]
    rc, p = run(["--files", f, "--target-ratio", "1.91", "--json"], capsys)
    assert rc == 0


def test_poster_and_video_pair_aliases(tmp_path, capsys):
    a = manifest(tmp_path, "a.json",
                 {"poster_width": 1280, "poster_height": 720})
    b = manifest(tmp_path, "b.json",
                 {"video_width": 1280, "video_height": 720})
    rc, p = run(["--files", a, b, "--json"], capsys)
    assert rc == 0 and p["audited"] == 2 and not p["findings"]


# ---------- G2 / A1 canvas availability ----------------------------------

def test_g2_mixed_cards(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {"cards": [
        {"slug": "ok", "canvas": {"width": 1280, "height": 720},
         "text_blocks": [{"text": "a", "x": 100, "y": 100,
                          "width": 100, "height": 40}]},
        {"slug": "lost", "text_blocks": [{"text": "b", "x": 100, "y": 100,
                                          "width": 100, "height": 40}]},
    ]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1
    assert [f["law"] for f in p["findings"]] == ["G2"]
    assert p["findings"][0]["index"] == 1


def test_g2_unusable_canvas_with_sibling(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {"cards": [
        {"canvas": {"width": 1280, "height": 720}},
        {"canvas": {"width": 0, "height": 720}},
    ]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "X1" in laws(p)


def test_a1_no_canvas_anywhere(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"overlays": [{"text": "b", "x": 100, "y": 100,
                                "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and laws(p) == ["A1"]


def test_a1_strict_advisories_flips_rc(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"overlays": [{"text": "b", "x": 100, "y": 100,
                                "width": 100, "height": 40}]})
    rc, _ = run(["--files", f, "--json", "--strict-advisories"], capsys)
    assert rc == 1


# ---------- T1 title-safe containment ------------------------------------

def _t1(tmp_path, capsys, x, y, w, h, extra=()):
    f = manifest(tmp_path, "t.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": [{"text": "b", "x": x, "y": y,
                                   "width": w, "height": h}]})
    return run(["--files", f, "--json", *extra], capsys)


def test_t1_all_four_edges(tmp_path, capsys):
    for x, y, w, h, edge in ((60, 100, 200, 40, "left"),
                             (100, 32, 200, 40, "top"),
                             (100, 100, 1150, 40, "right"),
                             (100, 100, 200, 610, "bottom")):
        rc, p = _t1(tmp_path, capsys, x, y, w, h)
        assert rc == 1 and laws(p) == ["T1"]
        assert edge in p["findings"][0]["detail"]


def test_t1_within_tol_px(tmp_path, capsys):
    rc, p = _t1(tmp_path, capsys, 63.0, 36, 1152, 648)
    assert rc == 1 and "left" in p["findings"][0]["detail"]
    rc, p = run(["--files", tmp_path / "t.json", "--tol-px", "1.5",
                 "--json"], capsys)
    assert rc == 0


def test_t1_bleed_wording(tmp_path, capsys):
    rc, p = _t1(tmp_path, capsys, 1200, 100, 200, 40)
    assert rc == 1
    detail = p["findings"][0]["detail"]
    assert "right" in detail and "bleeds off" in detail


def test_t1_safe_box_no_canvas_is_a1_only(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"text_blocks": [{"text": "b", "x": -50, "y": 10,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert laws(p) == ["A1"]  # containment undecidable without a canvas


def test_title_safe_pct_override(tmp_path, capsys):
    rc, p = _t1(tmp_path, capsys, 100, 100, 200, 40)
    assert rc == 0
    rc, p = _t1(tmp_path, capsys, 100, 100, 200, 40,
                extra=("--title-safe-pct", "50"))
    assert rc == 1 and laws(p) == ["T1"]


def test_solo_title_key_geometry(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "title": {"x": 400, "y": 300, "width": 200, "height": 40}})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["elements"] == 1
    f = manifest(tmp_path, "q.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "caption": {"x": 20, "y": 300, "width": 200, "height": 40}})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["T1"]


def test_box_and_alias_shapes(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {
        "size": [1280, 720],
        "layers": [
            {"text": "a", "box": [64, 36, 200, 40]},
            {"text": "b", "left": 64, "top": 100, "width": 200,
             "height": 40},
            {"text": "c", "rect": [64, 160, 200, 40]},
            {"text": "d", "x": 64, "y": 220, "w": 200, "h": 40},
        ]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["elements"] == 4


# ---------- T3 overlap -----------------------------------------------------

def test_t3_overlap(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": [
                      {"text": "a", "x": 100, "y": 100, "width": 200,
                       "height": 100},
                      {"text": "b", "x": 280, "y": 160, "width": 200,
                       "height": 100}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["T3"]
    assert p["findings"][0]["area"] == 20 * 40


def test_t3_touching_edges_pass(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": [
                      {"text": "a", "x": 100, "y": 100, "width": 200,
                       "height": 100},
                      {"text": "b", "x": 300, "y": 100, "width": 200,
                       "height": 100}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and not p["findings"]


def test_t3_overlap_within_tol_px(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": [
                      {"text": "a", "x": 100, "y": 100, "width": 200,
                       "height": 100},
                      {"text": "b", "x": 299.8, "y": 100, "width": 200,
                       "height": 100}]})
    rc, p = run(["--files", f, "--json", "--tol-px", "0.5"], capsys)
    assert rc == 0


def test_t3_one_axis_only_pass(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": [
                      {"text": "a", "x": 100, "y": 100, "width": 200,
                       "height": 40},
                      {"text": "b", "x": 150, "y": 300, "width": 200,
                       "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0


# ---------- A2 declared zones / A3 degenerate -----------------------------

def test_a2_custom_title_zone_honored(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720}, "title_safe": 95,
                  "text_blocks": [{"text": "b", "x": 40, "y": 60,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and laws(p) == ["A2"]


def test_a2_custom_zone_tighter_catches_more(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "graphics_safe_pct": 80,
                  "text_blocks": [{"text": "b", "x": 100, "y": 100,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and sorted(laws(p)) == ["A2", "T1"]


def test_a2_action_zone_flagged(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "action_safe": 97,
                  "text_blocks": [{"text": "b", "x": 100, "y": 100,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert laws(p) == ["A2"]
    assert "action" in p["findings"][0]["detail"]


def test_a2_non_numeric_zone_x1(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "title_safe": "cozy",
                  "text_blocks": [{"text": "b", "x": 100, "y": 100,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and "X1" in laws(p)


def test_a3_zero_and_negative_area(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": [
                      {"text": "flat", "x": 100, "y": 100, "width": 0,
                       "height": 40},
                      {"text": "neg", "x": 100, "y": 200, "width": 50,
                       "height": -10}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert laws(p) == ["A3", "A3"]
    assert p["entries"][0]["elements"] == 2


# ---------- X1 fail-closed -------------------------------------------------

def test_x1_non_object_card(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"cards": [42, {"canvas": {"width": 1280, "height": 720}}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]
    assert p["findings"][0]["index"] == 0


def test_x1_non_object_element(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "text_blocks": ["hello"]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]


def test_x1_geometry_present_but_unresolvable(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "overlays": [{"text": "b", "x": 100, "y": 100,
                                "width": "wide", "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]


def test_x1_partial_coordinate_keys(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "blocks": [{"text": "b", "x": 100, "y": 100}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]


def test_x1_bad_box_length(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "elements": [{"text": "b", "box": [10, 20, 30]}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]


def test_explicit_unshaped_is_x1_sweep_skips(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {"recipe": ["eggs"], "steps": 3})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"] and p["skipped"] == 0
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["audited"] == 0 and p["skipped"] == 1


def test_layer_without_geometry_not_judged(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "layers": [{"color": "#111"}, {"text": "b", "x": 100,
                                                 "y": 100, "width": 100,
                                                 "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["elements"] == 1


def test_pure_name_layer_list_is_not_a_placement_list(tmp_path, capsys):
    # live census 2026-12-29: attack_surface_heatmap_example.json declares
    # layers as a legend of NAMES; judging it fabricated five X1 errors.
    f = manifest(tmp_path, "p.json",
                 {"title": "matrix", "layers": ["grid", "axis"],
                  "cells": [{"category": "a", "count": 3}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"] and p["skipped"] == 0
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["audited"] == 0 and p["skipped"] == 1


def test_mixed_layer_list_still_judged(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": {"width": 1280, "height": 720},
                  "layers": ["grid", {"color": "#111"},
                             {"text": "b", "x": 100, "y": 100,
                              "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["X1"]
    assert p["entries"][0]["elements"] == 2  # stray name judged, fail-closed
    assert "not an object" in p["findings"][0]["detail"]


def test_string_canvas_colour_role_abstains(tmp_path, capsys):
    # live census: palette_contrast_repair_example.json has canvas:"bg".
    # A non-dimension string is an unshaped card (skip), not a typo X1.
    manifest(tmp_path, "p.json",
             {"canvas": "bg", "colors": [{"name": "bg", "hex": "#0d1b2a"}]})
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["audited"] == 0 and p["skipped"] == 1


def test_string_canvas_dimension_pair_parsed(tmp_path, capsys):
    f = manifest(tmp_path, "p.json",
                 {"canvas": "1280x720",
                  "text_blocks": [{"text": "b", "x": 100, "y": 100,
                                   "width": 100, "height": 40}]})
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 0 and p["entries"][0]["canvas"] == [1280.0, 720.0]
    rc, p = run(["--files", manifest(tmp_path, "q.json",
                                     {"canvas": "1200 X 800"}), "--json"],
                capsys)
    assert rc == 1 and laws(p) == ["G1"]


# ---------- sweep / sources / determinism ---------------------------------

def test_sweep_counts_and_rel_paths(tmp_path, capsys):
    sub = tmp_path / "posters"
    sub.mkdir()
    manifest(sub, "a.json", {"canvas": {"width": 1280, "height": 720},
                             "text_blocks": []})
    manifest(sub, "b.json", {"unrelated": True})
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 0 and p["sources"] == 2 and p["audited"] == 1
    assert p["skipped"] == 1
    assert p["entries"][0]["file"] == "posters/a.json"


def test_dotgit_trees_ignored(tmp_path, capsys):
    g = tmp_path / ".git" / "hooks"
    g.mkdir(parents=True)
    manifest(g, "x.json", {"canvas": {"width": 1200, "height": 800}})
    rc, p = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 2 and p is None  # zero sources after .git filter


def test_sweep_and_explicit_dedupe(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {"canvas": {"width": 1200,
                                                 "height": 800}})
    rc, p = run(["--root", tmp_path, "--files", f, "--json"], capsys)
    assert rc == 1 and p["sources"] == 1 and p["audited"] == 1


def test_list_root_multi_card(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", [
        {"canvas": {"width": 1280, "height": 720},
         "annotations": [{"text": "a", "x": 100, "y": 100, "width": 100,
                          "height": 40}]},
        {"canvas": {"width": 900, "height": 900},
         "annotations": [{"text": "b", "x": 100, "y": 100, "width": 100,
                          "height": 40}]},
    ])
    rc, p = run(["--files", f, "--json"], capsys)
    assert rc == 1 and laws(p) == ["G1"]
    assert p["findings"][0]["index"] == 1 and len(p["entries"]) == 2


def test_findings_sorted_by_law_order(tmp_path, capsys):
    f = manifest(tmp_path, "p.json", {"cards": [
        {"canvas": {"width": 1200, "height": 800},
         "text_blocks": [{"text": "b", "x": 10, "y": 10, "width": 200,
                          "height": 40},
                         "junk"]},
    ]})
    rc, p = run(["--files", f, "--json"], capsys)
    order = laws(p)
    assert order == sorted(order, key=m.LAW_ORDER.index)
    assert order == ["X1", "G1", "T1"]


# ---------- input law (rc 2) and protected law (rc 3) ---------------------

def test_rc2_no_sources(capsys):
    rc, _ = run(["--json"], capsys)
    assert rc == 2


def test_rc2_empty_root(tmp_path, capsys):
    rc, _ = run(["--root", tmp_path, "--json"], capsys)
    assert rc == 2


def test_rc2_unreadable_explicit(tmp_path, capsys):
    f = tmp_path / "bad.json"
    f.write_text("{not json", encoding="utf-8")
    rc, _ = run(["--files", f, "--json"], capsys)
    assert rc == 2


def test_rc2_negative_tol(tmp_path, capsys):
    rc, _ = run(["--files", CLEAN, "--tol", "-1", "--json"], capsys)
    assert rc == 2


def test_rc2_nonpositive_target(tmp_path, capsys):
    rc, _ = run(["--files", CLEAN, "--target-ratio", "0", "--json"],
                capsys)
    assert rc == 2


def test_rc2_inverted_zones(tmp_path, capsys):
    rc, _ = run(["--files", CLEAN, "--title-safe-pct", "95",
                 "--action-safe-pct", "90", "--json"], capsys)
    assert rc == 2


def test_rc2_out_inside_root(tmp_path, capsys):
    manifest(tmp_path, "p.json", {"canvas": {"width": 1280, "height": 720}})
    rc, _ = run(["--root", tmp_path, "--out", tmp_path / "report.md"],
                capsys)
    assert rc == 2


def test_rc3_protected_file(capsys):
    rc, _ = run(["--files", "/home/jonathon/ZWork/nope.json", "--json"],
                capsys)
    assert rc == 3


def test_rc3_protected_root(capsys):
    rc, _ = run(["--root", "/home/jonathon/ZWork", "--json"], capsys)
    assert rc == 3


def test_rc3_protected_output(capsys):
    rc, _ = run(["--files", CLEAN, "--out",
                 "/home/jonathon/Probate/report.md", "--json"], capsys)
    assert rc == 3


# ---------- outputs ---------------------------------------------------------

def test_out_files_written_deterministic(tmp_path, capsys):
    root = tmp_path / "src"
    root.mkdir()
    manifest(root, "p.json", {"canvas": {"width": 1200, "height": 800},
                              "text_blocks": [{"text": "b", "x": 10,
                                               "y": 10, "width": 200,
                                               "height": 40}]})
    md = tmp_path / "r.md"
    js = tmp_path / "r.json"
    rc = m.build(["--root", str(root), "--out", str(md),
                  "--json-out", str(js), "--quiet"])
    assert rc == 1
    first = (md.read_bytes(), js.read_bytes())
    rc = m.build(["--root", str(root), "--out", str(md),
                  "--json-out", str(js), "--quiet"])
    assert first == (md.read_bytes(), js.read_bytes())
    mdtext = md.read_text(encoding="utf-8")
    assert m.SCHEMA in mdtext and "G1" in mdtext and "T1" in mdtext
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["errors"] == 2 and payload["schema"] == m.SCHEMA


def test_stdout_json_without_out(capsys):
    rc, p = run(["--files", CLEAN], capsys)
    assert rc == 0 and p["schema"] == m.SCHEMA
