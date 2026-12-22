"""Pins for occlusion_impact_table.py — CSV->MD occlusion impact table.

Law families: POOLED (sum/sum, never mean-of-means), DELTA SIGNS (pooled
delta = occluded minus visible; element delta = visible minus mean occluded,
signed '+N.N' / '-N.N' / '0.0'), CANONICAL ORDER (states fixed, elements
first-appearance), MISSING-STATE DASH, VALIDATION CODES, ROUNDING (1 decimal),
DETERMINISM, CLI envelope.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import occlusion_impact_table as oit  # noqa: E402

EXAMPLE = HERE / "occlusion_impact_example.csv"
HEADER = oit.HEADER


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _rc(text: str) -> str:
    try:
        oit.parse(text)
    except SystemExit as exc:
        return str(exc.code)
    return "ok"


def _code(text: str) -> str:
    """Return the oit: code from a parse failure (via run, catching stderr)."""
    import io
    from contextlib import redirect_stderr

    err = io.StringIO()
    with redirect_stderr(err):
        try:
            oit.run(text)
        except SystemExit:
            pass
    return err.getvalue().strip().removeprefix("oit: ")


def test_example_census_and_summary_line():
    env, md = oit.run(load_example(), "Day-14 widget audit")
    assert env["elements"] == ["search_button", "nav_menu", "cookie_banner", "chat_widget"]
    assert env["readings"] == 12
    assert (
        "4 elements · 12 readings · visible pooled accuracy 86.2% · "
        "behind_modal delta -27.5 pp vs visible"
    ) in md
    assert "# UI-Element Occlusion Impact Table — Day-14 widget audit" in md


def test_pooled_accuracies_and_deltas():
    env, _ = oit.run(load_example())
    states = {s["state"]: s for s in env["states"]}
    # 69/80, 58/80, 47/80 — pooled sums, exact floats before display.
    assert states["visible"]["accuracy"] == pytest.approx(86.25)
    assert states["visible"]["delta_vs_visible"] == 0.0
    assert states["partially_occluded"]["accuracy"] == pytest.approx(72.5)
    assert states["partially_occluded"]["delta_vs_visible"] == pytest.approx(-13.75)
    assert states["behind_modal"]["accuracy"] == pytest.approx(58.75)
    assert states["behind_modal"]["delta_vs_visible"] == pytest.approx(-27.5)
    assert [s["grounded"] for s in env["states"]] == [69, 58, 47]
    assert [s["attempts"] for s in env["states"]] == [80, 80, 80]


def test_pooled_is_not_mean_of_means():
    text = (
        f"{HEADER}\n"
        "a,visible,10,10\n"  # 100%
        "b,visible,20,0\n"  # 0% -> pooled 10/30 = 33.3, mean-of-means 50
    )
    env, md = oit.run(text)
    assert env["states"][0]["accuracy"] == pytest.approx(100.0 / 3.0)
    assert "33.3%" in md
    assert "50.0%" not in md


def test_element_occlusion_delta_law():
    env, _ = oit.run(load_example())
    deltas = {e["element"]: e["occlusion_delta"] for e in env["element_rows"]}
    # search_button: 95 - (80+65)/2 = 22.5 ; chat_widget: 100 - (90+85)/2 = 12.5
    assert deltas["search_button"] == pytest.approx(22.5)
    assert deltas["nav_menu"] == pytest.approx(25.0)
    assert deltas["cookie_banner"] == pytest.approx(22.5)
    assert deltas["chat_widget"] == pytest.approx(12.5)


def test_missing_state_renders_em_dash():
    text = (
        f"{HEADER}\n"
        "only_vis,visible,10,9\n"
        "both,visible,10,5\n"
        "both,behind_modal,10,2\n"
    )
    env, md = oit.run(text)
    e = next(x for x in env["element_rows"] if x["element"] == "only_vis")
    assert e["states"]["partially_occluded"] is None
    assert e["occlusion_delta"] is None
    assert "| only_vis | 90.0 | — | — | — |" in md


def test_no_visible_state_gives_dash_baseline():
    text = (
        f"{HEADER}\n"
        "x,partially_occluded,10,4\n"
        "x,behind_modal,10,1\n"
    )
    env, md = oit.run(text)
    assert env["states"][0]["accuracy"] is None
    assert all(s["delta_vs_visible"] is None for s in env["states"])
    row = next(x for x in env["element_rows"] if x["element"] == "x")
    assert row["occlusion_delta"] is None
    assert "visible pooled accuracy —%" in md
    assert "| x | — | 40.0 | 10.0 | — |" in md


def test_canonical_state_order_regardless_of_input_order():
    text = (
        f"{HEADER}\n"
        "e,behind_modal,10,1\n"
        "e,visible,10,9\n"
        "e,partially_occluded,10,5\n"
    )
    env, md = oit.run(text)
    assert [s["state"] for s in env["states"]] == list(oit.STATES)
    body = md.split("## Pooled accuracy by occlusion state", 1)[1]
    assert body.index("visible") < body.index("partially_occluded") < body.index("behind_modal")


def test_element_order_is_first_appearance():
    text = (
        f"{HEADER}\n"
        "zeta,visible,10,9\n"
        "alpha,visible,10,8\n"
        "zeta,behind_modal,10,1\n"
    )
    env, _ = oit.run(text)
    assert env["elements"] == ["zeta", "alpha"]


def test_validation_codes():
    assert _code("element,occlusion,attempts,grounded\nx,visible,10") == "bad_header"
    assert _code("") == "bad_header"
    assert _code(f"{HEADER}\nx,visible,10") == "bad_field_count_line_2"
    assert _code(f"{HEADER}\n,visible,10,5") == "bad_row_line_2"
    assert _code(f"{HEADER}\nx,overlay,10,5") == "bad_state_line_2"
    assert _code(f"{HEADER}\nx,visible,-1,5") == "bad_count_line_2"
    assert _code(f"{HEADER}\nx,visible,1.5,1") == "bad_count_line_2"
    assert _code(f"{HEADER}\nx,visible,10,11") == "bad_count_line_2"  # grounded > attempts
    assert _code(f"{HEADER}\nx,visible,10,5\nx,visible,10,4") == "dup_row_line_3"
    assert _code(HEADER) == "empty"


def test_rounding_one_decimal():
    text = f"{HEADER}\nx,visible,3,2\n"  # 66.666... -> 66.7
    _, md = oit.run(text)
    assert "| x | 66.7 | — | — | — |" in md


def test_delta_sign_formatting():
    text = (
        f"{HEADER}\n"
        "a,visible,10,9\n"  # 90
        "a,partially_occluded,10,8\n"  # 80 -> delta -10.0
        "b,visible,10,5\n"  # 50
        "b,partially_occluded,10,8\n"  # 80 -> delta +30.0
    )
    env, md = oit.run(text)
    assert env["states"][1]["delta_vs_visible"] == pytest.approx(10.0)
    assert "+10.0" in md  # pooled AND element a (90-80)
    assert "-30.0" in md  # element b: visible 50 minus occluded 80
    assert "+0.0" not in md


def test_envelope_and_determinism():
    env1, md1 = oit.run(load_example(), "T")
    env2, md2 = oit.run(load_example(), "T")
    assert md1 == md2
    assert env1["md_sha256"] == env2["md_sha256"] == hashlib.sha256(md1.encode()).hexdigest()
    assert env1["schema"] == "l3-portfolio/occlusion-impact-table/v1"
    assert set(env1) >= {"title", "elements", "readings", "states", "element_rows", "md_sha256"}


def test_cli_out_json_quiet(tmp_path):
    tool = HERE / "occlusion_impact_table.py"
    out = tmp_path / "impact.md"
    proc = subprocess.run(
        [
            sys.executable, str(tool), str(EXAMPLE),
            "--title", "CLI pin", "--out", str(out), "--json",
        ],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0
    assert out.read_text(encoding="utf-8").startswith("# UI-Element Occlusion Impact Table — CLI pin")
    env = json.loads(proc.stdout)
    assert env["title"] == "CLI pin"
    assert env["readings"] == 12
    assert proc.stderr.startswith("oit: wrote")

    proc_q = subprocess.run(
        [sys.executable, str(tool), str(EXAMPLE), "--out", str(tmp_path / "q.md"), "--quiet"],
        capture_output=True, text=True,
    )
    assert proc_q.stdout == "" and proc_q.stderr == ""

    proc_bad = subprocess.run(
        [sys.executable, str(tool), str(tmp_path / "nope.csv")],
        capture_output=True, text=True,
    )
    assert proc_bad.returncode != 0

    bad = tmp_path / "bad.csv"
    bad.write_text(f"{HEADER}\nx,visible,10\n", encoding="utf-8")
    proc_b = subprocess.run(
        [sys.executable, str(tool), str(bad)], capture_output=True, text=True
    )
    assert proc_b.returncode == 3
    assert proc_b.stderr.startswith("oit:")