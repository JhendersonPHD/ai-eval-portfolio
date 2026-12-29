#!/usr/bin/env python3
"""W364 mm2: zindex_temporal_tier_cli — temporal (keyframe/transition) tier laws.

Offline, tmp_path-only. No network, no clock.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import zindex_temporal_tier_cli as cli  # noqa: E402

CLI = str(ROOT / "scripts" / "zindex_temporal_tier_cli.py")


def run(args):
    return subprocess.run([sys.executable, CLI, *args], capture_output=True,
                          text=True)


def write(tmp_path: Path, name: str, css: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(css, encoding="utf-8")
    return p


def codes(out: str) -> set:
    return {f["code"] for f in json.loads(out)["findings"]}


# --------------------------------------------------------------- K1 / K2
def test_k1_sweep_crosses_static_tier(tmp_path):
    write(tmp_path, "a.css",
          ".toast { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n")
    write(tmp_path, "b.css", ".modal { z-index: 20; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    assert codes(r.stdout) >= {"K1"}
    payload = json.loads(r.stdout)
    k1 = [f for f in payload["findings"] if f["code"] == "K1"]
    assert k1[0]["tier"] == 20 and k1[0]["lo"] == 10 and k1[0]["hi"] == 30


def test_k1_does_not_fire_on_single_tier_keyframes(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: flat 1s linear; }\n"
          "@keyframes flat { from { z-index: 20; } to { z-index: 20; } }\n"
          ".modal { z-index: 20; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" not in codes(r.stdout)


def test_k1_ignores_the_animated_selectors_own_declaration(tmp_path):
    write(tmp_path, "a.css",
          ".x { z-index: 20; animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" not in codes(r.stdout)


def test_k1_tier_outside_range_is_not_a_crossing(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n"
          ".modal { z-index: 40; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" not in codes(r.stdout)


def test_k2_base_tier_outside_keyframe_range(tmp_path):
    write(tmp_path, "a.css",
          ".x { z-index: 99; animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    k2 = [f for f in json.loads(r.stdout)["findings"] if f["code"] == "K2"]
    assert k2 and k2[0]["value"] == 99


def test_k2_silent_when_base_tier_inside_range(tmp_path):
    write(tmp_path, "a.css",
          ".x { z-index: 20; animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K2" not in codes(r.stdout)


# --------------------------------------------------------------- K3 / K4
def test_k3_unresolvable_step_value_makes_no_crossing_claim(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: var(--nope); } to { z-index: 30; } }\n"
          ".modal { z-index: 20; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    got = codes(r.stdout)
    assert "K3" in got
    # the only resolved value is 30 -> single tier -> no sweep claim
    assert "K1" not in got


def test_k3_resolved_via_custom_property_registry(tmp_path):
    write(tmp_path, "a.css",
          ":root { --z-hi: 30; }\n"
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: var(--z-hi); } }\n"
          ".modal { z-index: 20; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" in codes(r.stdout)


def test_k4_keyframes_never_applied(tmp_path):
    write(tmp_path, "a.css",
          "@keyframes orphan { from { z-index: 1; } to { z-index: 2; } }\n"
          ".modal { z-index: 1; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K4" in codes(r.stdout)


def test_k4_not_fired_when_animation_name_declared(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation-name: used; }\n"
          "@keyframes used { from { z-index: 1; } to { z-index: 2; } }\n"
          ".modal { z-index: 9; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K4" not in codes(r.stdout)


# --------------------------------------------------------------- K5
def test_k5_step_creates_stacking_context(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: fade 1s linear; }\n"
          "@keyframes fade { from { z-index: 5; opacity: 0; }\n"
          "                  to   { z-index: 6; opacity: 1; } }\n")
    r = run(["--root", str(tmp_path), "--json"])
    k5 = [f for f in json.loads(r.stdout)["findings"] if f["code"] == "K5"]
    assert len(k5) == 1 and "opacity:0" in k5[0]["contexts"]


def test_k5_not_fired_for_opacity_one_or_absent(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: fade 1s linear; }\n"
          "@keyframes fade { from { z-index: 5; opacity: 1; }\n"
          "                  to   { z-index: 6; } }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K5" not in codes(r.stdout)


@pytest.mark.parametrize("decl,expect", [
    ("transform: scale(1)", True),
    ("filter: blur(2px)", True),
    ("isolation: isolate", True),
    ("will-change: transform", True),
    ("contain: paint", True),
    ("mix-blend-mode: multiply", True),
    ("transform: none", False),
    ("will-change: auto", False),
    ("contain: none", False),
    ("isolation: auto", False),
])
def test_step_contexts(tmp_path, decl, expect):
    write(tmp_path, "a.css",
          ".x { animation: k 1s linear; }\n"
          f"@keyframes k {{ from {{ z-index: 1; {decl}; }} to {{ z-index: 2; }} }}\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert ("K5" in codes(r.stdout)) is expect


# --------------------------------------------------------------- T1 / T2 / T3
def test_t1_transition_crosses_partner_tier(tmp_path):
    write(tmp_path, "a.css",
          ".drawer { z-index: 10; transition: z-index .3s; }\n"
          ".drawer.open { z-index: 50; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    t1 = [f for f in json.loads(r.stdout)["findings"] if f["code"] == "T1"]
    assert t1 and {t1[0]["value"], t1[0]["partner_value"]} == {10, 50}


def test_t2_lonely_transition_is_advisory_only(tmp_path):
    write(tmp_path, "a.css", ".drawer { z-index: 10; transition: z-index .3s; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0
    assert codes(r.stdout) == {"T2"}


def test_t2_upgraded_to_error_under_strict(tmp_path):
    write(tmp_path, "a.css", ".drawer { z-index: 10; transition: z-index .3s; }\n")
    r = run(["--root", str(tmp_path), "--json", "--strict-advisories"])
    assert r.returncode == 1


def test_t3_transition_all_is_implicit(tmp_path):
    write(tmp_path, "a.css", ".drawer { z-index: 10; transition: all .2s; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    got = codes(r.stdout)
    assert got == {"T3"} and "T2" not in got


def test_transition_property_without_zindex_is_silent(tmp_path):
    write(tmp_path, "a.css", ".drawer { transition: opacity .2s; }\n"
                               ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0 and codes(r.stdout) == set()


def test_transition_on_rule_without_zindex_is_silent(tmp_path):
    write(tmp_path, "a.css", ".drawer { transition: z-index .2s; }\n"
                               ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert codes(r.stdout) == set()


# --------------------------------------------------------------- parser
def test_html_style_block_is_scanned(tmp_path):
    write(tmp_path, "p.html",
          "<style>.x{animation:rise 1s linear}"
          "@keyframes rise{from{z-index:1}to{z-index:9}}</style>"
          "<div class=modal style=\"z-index:5\"></div>\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" in codes(r.stdout)


def test_comments_are_blanked_not_parsed(tmp_path):
    write(tmp_path, "a.css",
          "/* @keyframes ghost { from { z-index: 1 } to { z-index: 9 } } */\n"
          ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    payload = json.loads(r.stdout)
    assert payload["census"]["keyframes_blocks"] == 0
    assert payload["findings"] == []


def test_keyframes_without_zindex_are_censused_not_fired(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: slide 1s linear; }\n"
          "@keyframes slide { from { opacity: 0; } to { opacity: 1; } }\n"
          ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    payload = json.loads(r.stdout)
    assert payload["census"]["keyframes_blocks"] == 1
    assert payload["census"]["keyframes_with_zindex"] == 0
    assert payload["findings"] == []


def test_nested_at_media_keyframes_are_found(tmp_path):
    write(tmp_path, "a.css",
          "@media (min-width: 900px) {"
          "@keyframes rise { from { z-index: 1; } to { z-index: 9; } } }"
          ".x { animation: rise 1s linear; }"
          ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" in codes(r.stdout)


def test_vendor_prefixed_keyframes(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@-webkit-keyframes rise { from { z-index: 1; } to { z-index: 9; } }\n"
          ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "K1" in codes(r.stdout)


def test_css_nesting_joins_as_implicit_descendant(tmp_path):
    write(tmp_path, "a.css",
          ".drawer { z-index: 10; transition: z-index .3s;"
          "  &.open { z-index: 50; } }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "T1" in codes(r.stdout)


def test_animation_name_parsing_skips_keywords_and_times():
    assert cli.animation_names("rise 1s linear infinite") == ["rise"]
    assert cli.animation_names("rise, fall") == ["rise", "fall"]
    assert cli.animation_names("cubic-bezier(.1,.2,.3,.4) 2s") == []
    assert cli.animation_names("1s steps(4) forwards") == []


# --------------------------------------------------------------- rc ladder
def test_clean_run_rc0(tmp_path):
    write(tmp_path, "a.css", ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0
    assert json.loads(r.stdout)["findings"] == []


def test_vacuous_run_is_rc2_never_green(tmp_path):
    write(tmp_path, "a.css", ".modal { color: red; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_empty_root_is_rc2(tmp_path):
    (tmp_path / "empty").mkdir()
    r = run(["--root", str(tmp_path / "empty"), "--json"])
    assert r.returncode == 2


def test_missing_root_is_rc2(tmp_path):
    r = run(["--root", str(tmp_path / "nope")])
    assert r.returncode == 2


def test_no_root_flag_is_rc2():
    assert run([]).returncode == 2


def test_bad_knob_is_rc2(tmp_path):
    write(tmp_path, "a.css", ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--top", "-1"])
    assert r.returncode == 2


def test_protected_tree_is_rc3_and_path_not_echoed(tmp_path):
    protected = "/" + "home/jonathon/" + "Z" + "Work"
    r = run(["--root", protected])
    assert r.returncode == 3
    assert "Z" + "Work" not in r.stderr and protected not in r.stderr


def test_lan_literal_in_argument_is_rc3(tmp_path):
    quad = "192.168" + ".1.5"
    write(tmp_path, "a.css", ".modal { z-index: 5; }\n")
    r = run(["--root", str(tmp_path), "--exclude", quad])
    assert r.returncode == 3 and quad not in r.stderr


def test_lan_literal_in_scanned_text_is_rc3(tmp_path):
    quad = "10" + ".1.2.3"
    write(tmp_path, "a.css", f".modal {{ z-index: 5; content: \"{quad}\"; }}\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 3 and quad not in r.stderr


def test_banned_vocabulary_in_scanned_text_is_rc3(tmp_path):
    word = "por" + "n"
    write(tmp_path, "a.css", f".modal {{ z-index: 5; }} .x {{ content: \"{word}\"; }}\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 3 and word not in r.stderr.lower()


def test_banned_vocabulary_inside_comment_is_blanked_first(tmp_path):
    word = "por" + "n"
    write(tmp_path, "a.css", f".modal {{ z-index: 5; }} /* {word} */\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0


# --------------------------------------------------------------- output
def test_json_out_is_byte_deterministic(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n"
          ".modal { z-index: 20; }\n"
          ".other { z-index: 15; }\n")
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert run(["--root", str(tmp_path), "--json-out", str(a)]).returncode == 1
    assert run(["--root", str(tmp_path), "--json-out", str(b)]).returncode == 1
    assert a.read_bytes() == b.read_bytes()


def test_md_out_agrees_with_json(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n"
          ".modal { z-index: 20; }\n")
    j, m = tmp_path / "o.json", tmp_path / "o.md"
    run(["--root", str(tmp_path), "--json-out", str(j), "--md-out", str(m)])
    payload = json.loads(j.read_text())
    md = m.read_text()
    assert payload["schema"] in md
    for f in payload["findings"]:
        assert f["code"] in md and f["file"] in md


def test_finding_order_is_independent_of_declaration_order(tmp_path):
    css = (".x { animation: rise 1s linear; }\n"
           "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n"
           ".a { z-index: 20; }\n.b { z-index: 25; }\n")
    write(tmp_path, "one/a.css", css)
    write(tmp_path, "two/a.css", css)
    r = run(["--root", str(tmp_path / "one"), "--json"])
    tiers = sorted(f["tier"] for f in json.loads(r.stdout)["findings"]
                   if f["code"] == "K1")
    assert tiers == [20, 25]


def test_max_findings_truncates_output(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n"
          ".a { z-index: 20; }\n.b { z-index: 25; }\n")
    r = run(["--root", str(tmp_path), "--json", "--max-findings", "1"])
    assert len(json.loads(r.stdout)["findings"]) == 1


def test_census_counts_files_and_tiers(tmp_path):
    write(tmp_path, "a.css", ".a { z-index: 5; }\n")
    write(tmp_path, "b.css", ".b { z-index: 5; }\n.c { z-index: 7; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    c = json.loads(r.stdout)["census"]
    assert c["files_scanned"] == 2
    assert c["static_zindex_decls"] == 3
    assert c["static_tiers"] == [5, 7]


def test_exclude_glob_skips_files(tmp_path):
    write(tmp_path, "a.css",
          ".x { animation: rise 1s linear; }\n"
          "@keyframes rise { from { z-index: 10; } to { z-index: 30; } }\n")
    write(tmp_path, "b.css", ".modal { z-index: 20; }\n")
    r = run(["--root", str(tmp_path), "--exclude", "b.css", "--json"])
    assert "K1" not in codes(r.stdout)
