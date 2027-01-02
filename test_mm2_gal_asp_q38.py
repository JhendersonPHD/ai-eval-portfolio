"""test_mm2_gal_asp_q38.py — Wave 574 (mm2) unit tests.

Targeted run only:
    pytest --noconftest -q test_mm2_gal_asp_q38.py

Behaviour pinned per law: unreadable cards (AG01), cover crop budget
(AG02), fill distortion (AG03), contain letterbox budget (AG04),
uneven-survival spread (AG05), out-of-range box (AG06) — plus the exact
rational crop/blank/distortion tables, the provable geometric-mean
best-box recommendation, manifest parsing rc 2 paths, air-gap
rejections, CLI rc table, JSON schema and determinism.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from fractions import Fraction

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mm2_gal_asp_q38 as M

REPO = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(REPO, "mm2_gal_asp_q38.py")


def codes(report):
    return [f.code for f in report.findings]


def png_bytes(w, h):
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h) + b"\x00" * 13)


def write_png(dirpath, name, w, h):
    p = os.path.join(str(dirpath), name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as fh:
        fh.write(png_bytes(w, h))
    return name


def make_manifest(dirpath, payload, name="gallery.json"):
    p = os.path.join(str(dirpath), name)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return p


def audit(dirpath, payload, **kw):
    path = make_manifest(dirpath, payload)
    return M.audit_manifest(path, **kw)


def run(*args):
    return subprocess.run([sys.executable, MODULE, *args],
                          capture_output=True, text=True)


# ----------------------------------------------------------- pure geometry ---
def test_cover_crops_wider_image_clips_x():
    # 16:9 image into 1:1 box: width cropped by 1 - (1/(16/9)) = 7/16
    cx, cy = M.cover_crops((100, 100), (160, 90))
    assert cx == Fraction(7, 16)
    assert cy == 0


def test_cover_crops_taller_image_clips_y():
    # 1:2 image into 1:1 box: height cropped 1/2
    cx, cy = M.cover_crops((100, 100), (50, 100))
    assert cx == 0
    assert cy == Fraction(1, 2)


def test_cover_crops_matching_aspect_no_crop():
    assert M.cover_crops((160, 90), (320, 180)) == (0, 0)


def test_cover_crops_are_exact_rationals():
    cx, cy = M.cover_crops((320, 180), (1200, 630))
    # img aspect 40/21 > box 16/9 -> crop_x = 1 - (16/9)*(21/40) = 1 - 14/15
    assert cx == Fraction(1, 15)
    assert cy == 0


def test_contain_blank_mirrors_cover():
    # wider image -> vertical padding of the box
    bx, by = M.contain_blank((100, 100), (200, 100))
    assert bx == 0 and by == Fraction(1, 2)
    bx, by = M.contain_blank((100, 100), (100, 200))
    assert bx == Fraction(1, 2) and by == 0
    assert M.contain_blank((160, 90), (320, 180)) == (0, 0)


def test_fill_distortion_exact():
    # box 200x100 into img 100x100: sx=2, sy=1 -> factor 2, distortion 1
    assert M.fill_distortion((200, 100), (100, 100)) == 1
    # near-match stays tiny
    d = M.fill_distortion((101, 100), (100, 100))
    assert d == Fraction(1, 100)


def test_worst_crop_picks_max_axis():
    assert M.worst_crop((100, 100), (160, 90)) == Fraction(7, 16)
    assert M.worst_crop((160, 90), (160, 90)) == 0


def test_best_box_aspect_geometric_mean():
    # aspects 1/1 and 4/1 -> B* = 2, worst = 1 - sqrt(1/4) = 0.5
    pair = M.best_box_aspect([(100, 100), (400, 100)])
    assert pair is not None
    b_star, worst = pair
    assert abs(float(b_star) - 2.0) < 1e-6
    assert abs(worst - 0.5) < 1e-9


def test_best_box_aspect_beats_neighbours():
    imgs = [(100, 100), (400, 100)]
    b_star, _worst = M.best_box_aspect(imgs)
    bw = (b_star.numerator, b_star.denominator)
    # the recommendation really minimises the worst crop over a grid of boxes
    def worst_at(num, den):
        return max(M.worst_crop((num, den), im) for im in imgs)
    best_here = worst_at(bw[0], bw[1])
    for cand in ((100, 100), (300, 100), (400, 100), (150, 100), (250, 100)):
        # b_star is within 1e-6 of the true optimum 2:1 -> compare bound
        assert best_here <= worst_at(*cand) + Fraction(1, 1000)


def test_best_box_aspect_uniform_set_is_exact():
    pair = M.best_box_aspect([(160, 90), (320, 180)])
    b_star, worst = pair
    assert float(b_star) == pytest.approx(16 / 9, abs=1e-6)
    assert worst == 0.0


def test_best_box_aspect_empty_none():
    assert M.best_box_aspect([]) is None


def test_int_sqrt_known_values():
    assert M._int_sqrt(0) == 0
    assert M._int_sqrt(1) == 1
    assert M._int_sqrt(2) == 1
    assert M._int_sqrt(4) == 2
    assert M._int_sqrt(10**12) == 10**6
    assert M._int_sqrt(10**12 - 1) == 10**6 - 1


# ------------------------------------------------------------ parse_pair ---
def test_parse_pair_forms():
    assert M.parse_pair("320x180", "box") == (320, 180)
    assert M.parse_pair("320,180", "box") == (320, 180)
    assert M.parse_pair([320, 180], "box") == (320, 180)
    assert M.parse_pair((320, 180), "box") == (320, 180)


@pytest.mark.parametrize("bad", ["0x10", "10x0", "-4x4", "wide", "", None,
                                 3, [1], [1, 2, 3], [0, 5], "320X0"])
def test_parse_pair_rejects(bad):
    with pytest.raises(M.GalError):
        M.parse_pair(bad, "box")


# ------------------------------------------------------------------ laws ---
def test_ag01_unreadable_src_no_fallback(tmp_path):
    r = audit(tmp_path, {"box": [320, 180],
                         "cards": [{"id": "ghost", "src": "nope.png"}]})
    assert "AG01_asset_unreadable" in codes(r)
    assert r.errors == 1 and not r.ok


def test_ag01_absent_src_and_dims(tmp_path):
    r = audit(tmp_path, {"box": [320, 180], "cards": [{"id": "void"}]})
    assert codes(r) == ["AG01_asset_unreadable"]


def test_declared_dims_used_when_header_unreadable(tmp_path):
    (tmp_path / "junk.png").write_bytes(b"not an image at all")
    r = audit(tmp_path, {"box": [320, 180],
                         "cards": [{"id": "a", "src": "junk.png",
                                    "w": 160, "h": 90}]})
    card = r.cards[0]
    assert card.source == "declared" and card.dims == (160, 90)
    assert r.errors == 0


def test_header_wins_over_declared(tmp_path):
    write_png(tmp_path, "m.png", 160, 90)
    r = audit(tmp_path, {"box": [320, 180],
                         "cards": [{"id": "a", "src": "m.png",
                                    "w": 999, "h": 999}]})
    assert r.cards[0].dims == (160, 90)
    assert r.cards[0].source == "header"


def test_ag02_cover_crop_over_budget(tmp_path):
    # square image into 16x9 box: crop_y = 1 - (1 / (16/9)) = 7/16 > 1/4
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "sq", "w": 100, "h": 100}]})
    f = [f for f in r.findings if f.code == "AG02_cover_crop_over"]
    assert len(f) == 1 and f[0].severity == "error"
    assert f[0].detail["crop"] == "0.4375"


def test_ag02_inside_budget_quiet(tmp_path):
    # 16:9 box vs 3:2 image: crop_x = 1 - (16/9)/(3/2) = 1/27 < 1/4
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 300, "h": 200}]},
              max_spread=Fraction(1))
    assert "AG02_cover_crop_over" not in codes(r)


def test_ag02_budget_override(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 100, "h": 100}]},
              max_crop="1/2")
    assert "AG02_cover_crop_over" not in codes(r)


def test_ag03_fill_distortion(tmp_path):
    # fill: 100x100 into 160x90 -> sx/sy = (160/100)/(90/100) = 16/9 -> d=7/9
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 100, "h": 100,
                                    "fit": "fill"}]})
    f = [f for f in r.findings if f.code == "AG03_fill_distortion"]
    assert len(f) == 1 and f[0].severity == "error"
    assert f[0].detail["distortion"] == "0.777778"


def test_ag03_fill_within_tol(tmp_path):
    r = audit(tmp_path, {"box": [100, 100],
                         "cards": [{"id": "a", "w": 100, "h": 100,
                                    "fit": "fill"}]})
    assert "AG03_fill_distortion" not in codes(r)


def test_ag04_contain_letterbox(tmp_path):
    # contain 100x100 into 160x90: blank_x = 1 - (1)/(16/9) = 7/16 > 1/4
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 100, "h": 100,
                                    "fit": "contain"}]})
    f = [f for f in r.findings if f.code == "AG04_letterbox_over"]
    assert len(f) == 1 and f[0].severity == "warning"
    assert f[0].detail["blank"] == "0.4375"


def test_ag05_spread_between_cards(tmp_path):
    # one perfect 16:9 card (crop 0) + one square card (crop 7/16)
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "even", "w": 320, "h": 180},
                                   {"id": "odd", "w": 100, "h": 100}]},
              max_crop="1")  # keep AG02 out; spread alone must fire
    f = [f for f in r.findings if f.code == "AG05_crop_spread_over"]
    assert len(f) == 1 and f[0].severity == "warning"
    assert f[0].detail["spread"] == "0.4375"


def test_ag05_even_grid_quiet(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 320, "h": 180},
                                   {"id": "b", "w": 160, "h": 90}]})
    assert "AG05_crop_spread_over" not in codes(r)


def test_ag06_box_outside_aspect_range(tmp_path):
    # all cards 16:9, box 1:1 -> box aspect 1 outside [16/9, 16/9]
    r = audit(tmp_path, {"box": [100, 100],
                         "cards": [{"id": "a", "w": 320, "h": 180}]},
              max_crop="1")
    assert "AG06_box_out_of_range" in codes(r)


def test_ag06_inside_range_quiet(tmp_path):
    r = audit(tmp_path, {"box": [300, 180],  # aspect 5/3 between 1 and 2
                         "cards": [{"id": "a", "w": 100, "h": 100},
                                   {"id": "b", "w": 200, "h": 100}]},
              max_crop="1", max_spread="1")
    assert "AG06_box_out_of_range" not in codes(r)


# ------------------------------------------------------- recommendation ---
def test_recommendation_in_report(tmp_path):
    r = audit(tmp_path, {"box": [100, 100],
                         "cards": [{"id": "a", "w": 100, "h": 100},
                                   {"id": "b", "w": 400, "h": 100}]},
              max_crop="1")
    assert r.recommendation is not None
    assert float(r.recommendation["box_aspect"]) == pytest.approx(2.0,
                                                                  abs=1e-6)
    assert r.recommendation["worst_crop"] == "0.5000"


def test_no_recommend_flag(tmp_path):
    path = make_manifest(tmp_path, {"box": [100, 100],
                                    "cards": [{"id": "a", "w": 100,
                                               "h": 100}]})
    r = M.audit_manifest(path, recommend=False)
    assert r.recommendation is None


def test_recommendation_none_when_nothing_readable(tmp_path):
    r = audit(tmp_path, {"box": [100, 100], "cards": [{"id": "a"}]})
    assert r.recommendation is None


# ------------------------------------------------------------ manifest ---
def test_plain_list_manifest(tmp_path):
    p = make_manifest(tmp_path, [{"id": "a", "w": 160, "h": 90}])
    r = M.audit_manifest(p, box="160x90")
    assert r.cards[0].dims == (160, 90)


def test_cli_box_overrides_manifest(tmp_path):
    p = make_manifest(tmp_path, {"box": [100, 100],
                                 "cards": [{"id": "a", "w": 160,
                                            "h": 90}]})
    r = M.audit_manifest(p, box=[320, 180])
    assert r.box == (320, 180)


def test_dims_string_form(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "dims": "1200x630"}]})
    assert r.cards[0].dims == (1200, 630)


def test_defaults_fit_applies_per_card(tmp_path):
    r = audit(tmp_path, {"box": [160, 90], "defaults": {"fit": "fill"},
                         "cards": [{"id": "a", "w": 100, "h": 100}]})
    assert r.cards[0].fit == "fill"
    assert "AG03_fill_distortion" in codes(r)


def test_cli_fit_overrides_defaults(tmp_path):
    r = audit(tmp_path, {"box": [160, 90], "defaults": {"fit": "fill"},
                         "cards": [{"id": "a", "w": 100, "h": 100}]},
              fit="cover")
    assert r.cards[0].fit == "cover"
    assert "AG03_fill_distortion" not in codes(r)


@pytest.mark.parametrize("payload", [
    {"no_cards": 1},                      # dict without cards
    "just a string",
    42,
])
def test_manifest_shape_errors(tmp_path, payload):
    with pytest.raises(M.GalError):
        audit(tmp_path, payload, box=[1, 1])


def test_manifest_missing_file():
    with pytest.raises(M.GalError):
        M.audit_manifest("/nonexistent/gallery.json", box=[1, 1])


def test_manifest_invalid_json(tmp_path):
    p = tmp_path / "broken.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(M.GalError):
        M.audit_manifest(str(p), box=[1, 1])


def test_no_box_anywhere(tmp_path):
    with pytest.raises(M.GalError, match="box"):
        audit(tmp_path, {"cards": [{"id": "a", "w": 10, "h": 10}]})


def test_card_not_object(tmp_path):
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": [1, 1], "cards": ["string-card"]})


def test_card_fit_invalid(tmp_path):
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": [1, 1],
                         "cards": [{"id": "a", "w": 2, "h": 1,
                                    "fit": "stretch"}]})


def test_card_half_declared(tmp_path):
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": [1, 1], "cards": [{"id": "a", "w": 5}]})


def test_bad_box_via_manifest(tmp_path):
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": "huge", "cards": []})


def test_threshold_out_of_range(tmp_path):
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": [1, 1], "cards": []}, max_crop="5")
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": [1, 1], "cards": []}, tol="-1")
    with pytest.raises(M.GalError):
        audit(tmp_path, {"box": [1, 1], "cards": []}, max_spread="nope")


def test_label_alias_and_generated_id(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"label": "hero", "w": 160, "h": 90},
                                   {"w": 160, "h": 90}]},
              max_crop="1")
    assert r.cards[0].card_id == "hero"
    assert r.cards[1].card_id == "card-1"


# ------------------------------------------------------------- air-gap ---
def test_src_absolute_rejected(tmp_path):
    with pytest.raises(M.GalError, match="relative"):
        audit(tmp_path, {"box": [1, 1],
                         "cards": [{"id": "a", "src": "/etc/passwd"}]})


def test_src_escape_rejected(tmp_path):
    with pytest.raises(M.GalError, match="escapes"):
        audit(tmp_path, {"box": [1, 1],
                         "cards": [{"id": "a", "src": "../../etc/passwd"}]})


def test_src_banned_root_rejected(tmp_path):
    path = make_manifest(tmp_path, {"box": [1, 1],
                                    "cards": [{"id": "a",
                                               "src": "ZWork/x.png"}]})
    with pytest.raises(M.GalError, match="protected"):
        M.audit_manifest(path, root="/home/jonathon")


# ---------------------------------------------------------------- json ---
def test_to_json_schema(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 100, "h": 100}]})
    payload = json.loads(M.to_json(r))
    assert payload["schema"] == "l3-portfolio/mm2-gal-asp/v1"
    assert payload["tool"] == "mm2_gal_asp_q38"
    assert payload["box"] == [160, 90]
    assert set(payload["summary"]) == {"errors", "warnings", "strict_errors"}
    assert payload["summary"]["strict_errors"] >= payload["summary"]["errors"]


def test_to_json_strict_counts(tmp_path):
    r = audit(tmp_path, {"box": [100, 100],
                         "cards": [{"id": "a", "w": 320, "h": 180}]},
              max_crop="1")
    assert r.warnings >= 1 and r.errors == 0
    j = json.loads(M.to_json(r, strict=True))
    assert j["summary"]["strict_errors"] == r.errors + r.warnings


def test_findings_sorted_by_code(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "b", "w": 100, "h": 100},
                                   {"id": "a"}]})
    payload = json.loads(M.to_json(r))
    seq = [f["code"] for f in payload["findings"]]
    assert seq == sorted(seq)


def test_counts_helper(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 100, "h": 100}]})
    assert r.counts()["AG02_cover_crop_over"] == 1


# ---------------------------------------------------------------- text ---
def test_format_report_has_recommendation_line(tmp_path):
    r = audit(tmp_path, {"box": [100, 100],
                         "cards": [{"id": "a", "w": 100, "h": 100},
                                   {"id": "b", "w": 400, "h": 100}]},
              max_crop="1")
    text = M.format_report(r)
    assert "best box aspect" in text
    assert M.SCHEMA in text


def test_format_report_quiet(tmp_path):
    r = audit(tmp_path, {"box": [160, 90],
                         "cards": [{"id": "a", "w": 100, "h": 100}]})
    text = M.format_report(r, quiet=True)
    assert "mm2_gal_asp_q38 v" not in text
    assert "AG02_cover_crop_over" in text


def test_dec_display():
    assert M._dec(Fraction(7, 16)) == "0.4375"
    assert M._dec(Fraction(1, 3)) == "0.333333"
    assert M._dec(0) == "0"
    assert M._dec(None) is None


# ----------------------------------------------------------------- cli ---
def test_cli_clean_exit_zero(tmp_path):
    p = make_manifest(tmp_path, {"box": [160, 90],
                                 "cards": [{"id": "a", "w": 320,
                                            "h": 180}]})
    proc = run(p)
    assert proc.returncode == 0
    assert "0 error(s)" in proc.stdout


def test_cli_error_exit_one(tmp_path):
    p = make_manifest(tmp_path, {"box": [160, 90],
                                 "cards": [{"id": "a", "w": 100,
                                            "h": 100}]})
    proc = run(p)
    assert proc.returncode == 1
    assert "AG02_cover_crop_over" in proc.stdout


def test_cli_strict_warning_fails(tmp_path):
    p = make_manifest(tmp_path, {"box": [160, 90],
                                 "cards": [{"id": "a", "w": 160, "h": 90},
                                           {"id": "b", "w": 160,
                                            "h": 160, "fit": "contain"}]})
    loose = run(p, "--max-crop", "1", "--max-spread", "1")
    assert loose.returncode == 0  # AG04 warning only
    assert "AG04_letterbox_over" in loose.stdout
    strict = run(p, "--max-crop", "1", "--max-spread", "1", "--strict")
    assert strict.returncode == 1


def test_cli_bad_manifest_exit_two(tmp_path):
    proc = run(str(tmp_path / "ghost.json"))
    assert proc.returncode == 2
    assert "mm2_gal_asp_q38:" in proc.stderr


def test_cli_bad_box_exit_two(tmp_path):
    p = make_manifest(tmp_path, {"cards": []})
    proc = run(p, "--box", "wat")
    assert proc.returncode == 2


def test_cli_json_output(tmp_path):
    p = make_manifest(tmp_path, {"box": [160, 90],
                                 "cards": [{"id": "a", "w": 320,
                                            "h": 180}]})
    proc = run(p, "--json")
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["schema"] == M.SCHEMA


def test_cli_root_flag_uses_headers(tmp_path):
    assets = tmp_path / "assets"
    write_png(assets, "hero.png", 160, 90)
    p = make_manifest(tmp_path, {"box": [160, 90],
                                 "cards": [{"id": "a",
                                            "src": "hero.png"}]})
    proc = run(p, "--root", str(assets))
    assert proc.returncode == 0
    assert "1 readable" in proc.stdout


def test_cli_deterministic(tmp_path):
    p = make_manifest(tmp_path, {"box": [160, 90],
                                 "cards": [{"id": "a", "w": 100,
                                            "h": 100},
                                           {"id": "b", "w": 400,
                                            "h": 100}]})
    first = run(p, "--json").stdout
    second = run(p, "--json").stdout
    assert first == second
