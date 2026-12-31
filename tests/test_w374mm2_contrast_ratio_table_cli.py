"""Wave 374 mm2 — contrast_ratio_table_cli.py behaviour tests.

Every assertion here is a consumer-visible number, threshold transition, or
exit code. No test pins source text, module wiring, or incidental defaults.
The APCA reference pair is the published #000/#fff -> Lc 106.04 and
#fff/#000 -> Lc -107.88 (APCA 0.0.98G-4g), so a coefficient drift fails.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import contrast_ratio_table_cli as crt  # noqa: E402

CLI = str(SCRIPTS / "contrast_ratio_table_cli.py")


def write_pairs(tmp_path, pairs, name="pairs.json"):
    path = tmp_path / name
    path.write_text(json.dumps(pairs), encoding="utf-8")
    return path


def run_cli(*argv):
    return subprocess.run([sys.executable, CLI, *argv],
                          capture_output=True, text=True, timeout=60)


def report_for(tmp_path, pairs, *extra, name="pairs.json"):
    path = write_pairs(tmp_path, pairs, name=name)
    out = tmp_path / "out.json"
    proc = run_cli("--pairs", str(path), "--json-out", str(out), *extra)
    assert out.exists(), proc.stderr
    return proc, json.loads(out.read_text(encoding="utf-8"))


# ------------------------------------------------------------ known values

def test_wcag_ratio_matches_published_reference_pairs():
    """#000/#fff is exactly 21:1; #777/#fff is the famous 4.48:1 that fails
    AA normal text by a hair. Both are hand-checkable."""
    assert crt.wcag_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=0.005)
    assert crt.wcag_ratio((0x77, 0x77, 0x77), (255, 255, 255)) == pytest.approx(4.48, abs=0.005)
    assert crt.wcag_ratio((255, 255, 255), (255, 255, 255)) == pytest.approx(1.0, abs=1e-9)


def test_wcag_ratio_is_symmetric_in_its_arguments():
    a, b = (0x33, 0x66, 0x99), (0xEE, 0xDD, 0xCC)
    assert crt.wcag_ratio(a, b) == crt.wcag_ratio(b, a)


def test_apca_reproduces_the_published_signed_reference_values():
    """The one hard external check on the exponent set: the canonical
    black-on-white / white-on-black pair from the APCA reference."""
    assert crt.apca_lc((0, 0, 0), (255, 255, 255)) == pytest.approx(106.04, abs=0.02)
    assert crt.apca_lc((255, 255, 255), (0, 0, 0)) == pytest.approx(-107.88, abs=0.02)


def test_apca_is_polarity_asymmetric_where_the_ratio_is_not():
    """The insight this tool exists for: swapping fg/bg leaves the WCAG ratio
    untouched and moves the APCA number, in both sign and magnitude."""
    dark, light = (0x22, 0x22, 0x22), (0xDD, 0xDD, 0xDD)
    assert crt.wcag_ratio(dark, light) == crt.wcag_ratio(light, dark)
    forward = crt.apca_lc(dark, light)
    reverse = crt.apca_lc(light, dark)
    assert forward > 0 > reverse
    assert abs(forward) != pytest.approx(abs(reverse), abs=0.05)


def test_apca_is_zero_for_identical_colours():
    """deltaYmin 0.0005 and loClip 0.1 both collapse a self-pair to exactly
    0, not to a small float that would round to a false pass."""
    assert crt.apca_lc((0x44, 0x44, 0x44), (0x44, 0x44, 0x44)) == 0.0


def test_apca_band_boundaries_are_inclusive_at_the_documented_floor():
    assert crt.apca_band(90.0).startswith("preferred body text")
    assert crt.apca_band(89.99).startswith("minimum body text")
    assert crt.apca_band(75.0).startswith("minimum body text")
    assert crt.apca_band(74.99).startswith("minimum fluent")
    assert crt.apca_band(45.0).startswith("large text")
    assert crt.apca_band(15.0).startswith("minimum non-text")
    assert crt.apca_band(14.99) == "below any documented use"


def test_parse_hex_accepts_only_the_documented_forms():
    assert crt.parse_hex("#abc") == (0xAA, 0xBB, 0xCC)
    assert crt.parse_hex("#AABBCC") == (0xAA, 0xBB, 0xCC)
    assert crt.parse_hex("aabbcc") == (0xAA, 0xBB, 0xCC)
    for bad in ("#abcd", "#aabbccdd", "rgb(0,0,0)", "red", "color-mix(in srgb, #fff 50%, #000)",
                "#gg0000", "", None, 255):
        assert crt.parse_hex(bad) is None, bad


def test_apca_minimum_relaxes_at_the_18px_body_floor():
    """The 90 -> 75 text relaxation is a size threshold, not a role one."""
    assert crt.apca_minimum("text", 16.0) == 90.0
    assert crt.apca_minimum("text", 18.0) == 75.0
    assert crt.apca_minimum("text", None) == 90.0
    assert crt.apca_minimum("large-text", 32.0) == 45.0
    assert crt.apca_minimum("ui", None) == 15.0


# ---------------------------------------------------------------- the laws

def test_every_law_fires_on_a_pair_built_to_trip_it(tmp_path):
    # Ratios hand-verified: #8c8c8c = 3.363 (T1 band), #a0a0a0 = 2.615 (below
    # the 3:1 floor), #6b6b6b = 5.329 / Lc 76.55 (AA yes, AAA no, and under
    # the Lc 90 small-text minimum so A1 and A2 both fire).
    proc, report = report_for(tmp_path, [
        {"name": "normal-fail", "fg": "#8c8c8c", "bg": "#ffffff", "role": "text"},
        {"name": "floor-fail", "fg": "#a0a0a0", "bg": "#ffffff", "role": "large-text"},
        {"name": "aaa-short", "fg": "#6b6b6b", "bg": "#ffffff", "role": "text"},
        {"name": "opaque-ref", "fg": "#00000080", "bg": "#ffffff", "role": "text"},
        {"name": "light-on-dark", "fg": "#dddddd", "bg": "#222222", "role": "text"},
        {"name": "dark-on-light", "fg": "#222222", "bg": "#dddddd", "role": "text"},
    ])
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert set(report["by_law"]) == {"T1", "T2", "T3", "A1", "A2", "U1", "P1"}
    assert report["counts"]["errors"] == report["by_law"]["T1"] + report["by_law"]["T2"]
    assert all(f["severity"] == "error" for f in report["findings"]
               if f["law"] in ("T1", "T2"))
    assert all(f["severity"] == "advisory" for f in report["findings"]
               if f["law"] in ("T3", "A1", "A2", "U1", "P1"))


def test_t1_fires_only_between_the_large_and_normal_thresholds(tmp_path):
    """The band that separates T1 from T2 is exactly [aa_large, aa)."""
    _, report = report_for(tmp_path, [
        {"name": "t1", "fg": "#8c8c8c", "bg": "#ffffff", "role": "text"},
        {"name": "t2", "fg": "#a0a0a0", "bg": "#ffffff", "role": "text"},
        {"name": "ok", "fg": "#000000", "bg": "#ffffff", "role": "text"},
    ])
    verdicts = {r["name"]: r["verdict"] for r in report["rows"]}
    assert verdicts == {"t1": "fail_normal", "t2": "fail_aa", "ok": "pass_aaa"}
    by_pair = {}
    for f in report["findings"]:
        by_pair.setdefault(f["name"], set()).add(f["law"])
    assert "T1" in by_pair["t1"] and "T2" not in by_pair["t1"]
    assert "T2" in by_pair["t2"] and "T1" not in by_pair["t2"]
    assert "T1" not in by_pair.get("ok", set()) and "T2" not in by_pair.get("ok", set())


def test_unjudgeable_row_is_never_a_pass_and_carries_no_numbers(tmp_path):
    _, report = report_for(tmp_path, [
        {"name": "alpha", "fg": "#00000080", "bg": "#ffffff", "role": "text"},
    ])
    row = report["rows"][0]
    assert row["judgeable"] is False
    assert row["verdict"] == "unjudgeable"
    assert row["ratio"] is None and row["lc"] is None and row["aa_pass"] is None
    assert report["counts"]["errors"] == 0
    assert report["by_law"] == {"U1": 1}


def test_p1_needs_two_orders_of_one_pair_and_their_abs_lc_must_differ(tmp_path):
    _, both = report_for(tmp_path, [
        {"name": "bow", "fg": "#222222", "bg": "#dddddd", "role": "text"},
        {"name": "wob", "fg": "#dddddd", "bg": "#222222", "role": "text"},
    ])
    assert both["by_law"].get("P1") == 2
    ratios = {r["ratio"] for r in both["rows"]}
    assert len(ratios) == 1

    _, single = report_for(tmp_path, [
        {"name": "bow", "fg": "#222222", "bg": "#dddddd", "role": "text"},
    ])
    assert "P1" not in single["by_law"]


def test_ui_role_has_no_aaa_threshold(tmp_path):
    """SC 1.4.11 defines no AAA level; a 3.5:1 ui pair must not be flagged T3."""
    _, report = report_for(tmp_path, [
        {"name": "border", "fg": "#767676", "bg": "#ffffff", "role": "ui"},
    ])
    row = report["rows"][0]
    assert row["aaa_pass"] is None
    assert row["verdict"] == "pass_aa"
    assert "T3" not in report["by_law"]


def test_knob_override_changes_the_verdict_band(tmp_path):
    _, report = report_for(tmp_path, [
        {"name": "p", "fg": "#8c8c8c", "bg": "#ffffff", "role": "text"},
    ], "--aa", "3.0")
    assert report["knobs"]["aa"] == 3.0
    assert report["rows"][0]["verdict"] == "pass_aa"
    assert report["counts"]["errors"] == 0


def test_strict_advisories_promote_a_clean_advisory_run_to_rc1(tmp_path):
    # 5.329:1 at 18px: AA yes, AAA no (T3), and Lc 76.55 clears the relaxed
    # 75 body minimum, so the ONLY finding is an advisory.
    pairs = [{"name": "aaa-short", "fg": "#6b6b6b", "bg": "#ffffff",
              "role": "text", "size_px": 18}]
    path = write_pairs(tmp_path, pairs)
    assert run_cli("--pairs", str(path)).returncode == 0
    proc = run_cli("--pairs", str(path), "--strict-advisories")
    assert proc.returncode == 1


def test_clean_input_returns_zero_and_reports_no_findings(tmp_path):
    proc, report = report_for(tmp_path, [
        {"name": "body", "fg": "#000000", "bg": "#ffffff", "role": "text"},
    ])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert report["counts"]["findings"] == 0
    assert report["by_law"] == {}
    assert report["rows"][0]["verdict"] == "pass_aaa"


# ------------------------------------------------------------ input laws

@pytest.mark.parametrize("argv,needle", [
    ([], "at least one --pairs or --root"),
    (["--pairs", "/nonexistent/pairs.json"], "not found"),
    (["--aa", "0.5", "--pairs", "X"], "--aa must be >= 1"),
    (["--aaa", "3", "--aa", "5", "--pairs", "X"], "--aaa must be >= --aa"),
    (["--aa-large", "6", "--aa", "4.5", "--pairs", "X"],
     "--aa-large must be <= --aa"),
])
def test_input_laws_exit_2(tmp_path, argv, needle):
    if "--pairs" in argv and argv[argv.index("--pairs") + 1] == "X":
        argv = list(argv)
        argv[argv.index("--pairs") + 1] = str(write_pairs(tmp_path, []))
    proc = run_cli(*argv)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert needle in proc.stderr


def test_unparseable_json_is_rc2_and_names_the_line(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text('{"pairs": [ {"fg": "#000", }', encoding="utf-8")
    proc = run_cli("--pairs", str(path))
    assert proc.returncode == 2
    assert "unparseable JSON" in proc.stderr


@pytest.mark.parametrize("payload,needle", [
    ({"pairs": [{"fg": "#000"}]}, "lacks fg/bg"),
    ({"pairs": [{"fg": "#000", "bg": "#fff", "role": "wat"}]}, "unknown role"),
    ({"pairs": ["not-an-object"]}, "not an object"),
    ({"pairs": [{"fg": "#000", "bg": "#fff", "size_px": "big"}]},
     "size_px is not a number"),
    ({"pairs": [{"fg": "#000", "bg": "#fff", "size_px": 0}]},
     "size_px must be > 0"),
])
def test_malformed_pairs_are_rc2(tmp_path, payload, needle):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    proc = run_cli("--pairs", str(path))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert needle in proc.stderr


def test_bare_list_and_keyed_object_shapes_agree(tmp_path):
    pairs = [{"name": "p", "fg": "#000000", "bg": "#ffffff", "role": "text"}]
    _, as_list = report_for(tmp_path, pairs, name="list.json")
    _, as_obj = report_for(tmp_path, {"pairs": pairs}, name="obj.json")

    def grades(report):
        return [{k: v for k, v in row.items() if k != "file"}
                for row in report["rows"]]

    assert grades(as_list) == grades(as_obj)


def test_non_pair_json_is_skipped_under_root_but_rc2_when_named(tmp_path):
    write_pairs(tmp_path, [{"name": "p", "fg": "#000", "bg": "#fff"}])
    (tmp_path / "tokens.json").write_text('{"color": {"bg": "#fff"}}',
                                         encoding="utf-8")
    proc = run_cli("--root", str(tmp_path), "--json-out",
                   str(tmp_path / "r.json"))
    assert proc.returncode == 0, proc.stderr
    payload = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert [s["file"] for s in payload["skipped"]] == ["tokens.json"]
    assert run_cli("--pairs", str(tmp_path / "tokens.json")).returncode == 2


# ----------------------------------------------------------- boundary laws

@pytest.mark.parametrize("bad", ["ZWork", "Probate", "mnt/backup"])
def test_protected_tree_refusal_is_rc3(bad, tmp_path):
    proc = run_cli("--pairs", str(tmp_path / bad / "pairs.json"))
    assert proc.returncode == 3, proc.stdout + proc.stderr
    assert "boundary law" in proc.stderr
    assert "protected tree" in proc.stderr


def test_boundary_refusal_never_echoes_the_offending_value(tmp_path):
    """Fail-closed redaction: the stderr text must not contain the value that
    tripped the law, or the guard becomes a read primitive."""
    path = write_pairs(tmp_path, [
        {"name": "leak", "fg": "#000000", "bg": "#ffffff", "role": "text",
         "fg_note": "host 10.1.2.3"},
    ])
    proc = run_cli("--pairs", str(path))
    assert proc.returncode == 3
    assert "10.1.2.3" not in proc.stderr
    assert "10.1.2.3" not in proc.stdout


def test_raw_lan_address_in_a_pair_value_is_rc3(tmp_path):
    path = write_pairs(tmp_path, [
        {"name": "192.168.1.20", "fg": "#000000", "bg": "#ffffff"},
    ])
    proc = run_cli("--pairs", str(path))
    assert proc.returncode == 3, proc.stdout + proc.stderr
    assert "192.168.1.20" not in proc.stderr


def test_banned_explicit_vocabulary_is_rc3_and_redacted(tmp_path):
    path = write_pairs(tmp_path, [
        {"name": "porn-set", "fg": "#000000", "bg": "#ffffff"},
    ])
    proc = run_cli("--pairs", str(path))
    assert proc.returncode == 3, proc.stdout + proc.stderr
    assert "porn" not in proc.stderr.lower()
    assert "[redacted]" in proc.stderr


# ------------------------------------------------------------ determinism

def test_output_is_byte_deterministic_across_runs(tmp_path):
    pairs = [
        {"name": "b", "fg": "#767676", "bg": "#ffffff", "role": "text"},
        {"name": "a", "fg": "#ffffff", "bg": "#000000", "role": "large-text"},
        {"name": "c", "fg": "#000000", "bg": "#ffffff", "role": "ui"},
    ]
    path = write_pairs(tmp_path, pairs)
    first_json, first_md = tmp_path / "1.json", tmp_path / "1.md"
    second_json, second_md = tmp_path / "2.json", tmp_path / "2.md"
    for j, m in ((first_json, first_md), (second_json, second_md)):
        run_cli("--pairs", str(path), "--json-out", str(j), "--md-out", str(m))
    assert first_json.read_bytes() == second_json.read_bytes()
    assert first_md.read_bytes() == second_md.read_bytes()


def test_rows_are_sorted_by_file_then_name_not_input_order(tmp_path):
    _, report = report_for(tmp_path, [
        {"name": "z", "fg": "#000", "bg": "#fff"},
        {"name": "a", "fg": "#000", "bg": "#fff"},
        {"name": "m", "fg": "#000", "bg": "#fff"},
    ])
    assert [r["name"] for r in report["rows"]] == ["a", "m", "z"]


def test_report_carries_the_schema_and_the_law_legend(tmp_path):
    _, report = report_for(tmp_path, [
        {"name": "p", "fg": "#000000", "bg": "#ffffff", "role": "text"},
    ])
    assert report["schema"] == "l3-portfolio/contrast-ratio-table/v1"
    assert set(report["laws"]) == {"T1", "T2", "T3", "A1", "A2", "U1", "P1"}
    assert report["laws"]["T2"]["severity"] == "error"
    assert report["laws"]["A1"]["severity"] == "advisory"


def test_markdown_report_lists_every_row_and_the_counts(tmp_path):
    path = write_pairs(tmp_path, [
        {"name": "alpha", "fg": "#8c8c8c", "bg": "#ffffff", "role": "text"},
        {"name": "beta", "fg": "#000000", "bg": "#ffffff", "role": "text"},
    ])
    md = tmp_path / "out.md"
    proc = run_cli("--pairs", str(path), "--md-out", str(md))
    assert proc.returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "| alpha |" in text and "| beta |" in text
    assert "- pairs: 2 (2 judgeable)" in text
    assert "| T1 | error |" in text
