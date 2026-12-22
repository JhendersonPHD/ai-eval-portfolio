"""test_check_cli_flag_parity.py — 45 pins for check_cli_flag_parity.py.

Wave 335 et6_l7_repo_hygiene_and_tests. Every law pinned: rc classes;
flag-token law (long/short, ``=VALUE``, usage brackets, case sensitivity,
prose non-matches, bare ``--``); README row law (first-flag-cell, separator +
header skip, pipe-row requirement, bold/backtick wrappers, metavar cells,
comma cells); set laws (undocumented / stale); duplicate laws (same-line help
vs structural cross-line repetition; cross-row + same-cell readme); P3
description law (blank cell, single-cell row, decorative-only cell); ordering
+ EXACT mixed-fixture finding list and counts; markdown pins (header +
separator, summary line, both CLEAN variants, pipe escape, 7-pipe detail
rows); determinism; JSON payload shape; --out byte parity.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "ops" / "qa" / "check_cli_flag_parity.py"
FIXTURE = REPO / "ops" / "qa" / "flag_parity_fixture"

_modspec = importlib.util.spec_from_file_location(
    "check_cli_flag_parity_w335", TOOL)
mod = importlib.util.module_from_spec(_modspec)
_modspec.loader.exec_module(mod)


def _run(tmp_path, spec, *extra):
    """spec: dict (json-serialized) or raw str (written verbatim)."""
    path = tmp_path / "spec.json"
    path.write_text(spec if isinstance(spec, str) else json.dumps(spec),
                    encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(TOOL), "--spec", str(path), *extra],
        capture_output=True, text=True)


def _run_file(path, *extra):
    return subprocess.run(
        [sys.executable, str(TOOL), "--spec", str(path), *extra],
        capture_output=True, text=True)


def _spec(help_text="", readme_md="", cli="demo-cli"):
    return {"cli": cli, "help_text": help_text, "readme_md": readme_md}


def _findings(r):
    return [(f["flag"], f["kind"]) for f in json.loads(r.stdout)["findings"]]



def _json_of(tmp_path, spec):
    r = _run(tmp_path, spec, "--json")
    return json.loads(r.stdout), r


# --------------------------------------------------------------------------
# rc classes
# --------------------------------------------------------------------------

def test_clean_fixture_rc0(tmp_path):
    r = _run_file(FIXTURE / "clean.json")
    assert r.returncode == 0
    assert "CLEAN" in r.stdout


def test_mixed_fixture_rc2(tmp_path):
    r = _run_file(FIXTURE / "mixed.json")
    assert r.returncode == 2


def test_missing_spec_rc1(tmp_path):
    r = subprocess.run(
        [sys.executable, str(TOOL), "--spec", str(tmp_path / "nope.json")],
        capture_output=True, text=True)
    assert r.returncode == 1
    assert r.stderr.startswith("ERROR:")


def test_invalid_json_spec_rc1(tmp_path):
    r = _run(tmp_path, "{not json")
    assert r.returncode == 1
    assert "not valid JSON" in r.stderr


def test_nondict_spec_rc1(tmp_path):
    r = _run(tmp_path, "[1, 2]")
    assert r.returncode == 1
    assert "JSON object" in r.stderr


def test_missing_help_text_rc1(tmp_path):
    r = _run(tmp_path, {"readme_md": ""})
    assert r.returncode == 1
    assert "help_text" in r.stderr


def test_nondict_readme_md_rc1(tmp_path):
    r = _run(tmp_path, {"help_text": "", "readme_md": 5})
    assert r.returncode == 1
    assert "readme_md" in r.stderr


# --------------------------------------------------------------------------
# set laws: undocumented / stale
# --------------------------------------------------------------------------

def test_undocumented_flag(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --alpha  x\n",
                                    readme_md="# t\n"))
    assert r.returncode == 2
    assert ("--alpha", "undocumented_flag") in _findings(r)
    f = p["findings"][0]
    assert f["side"] == "help"
    assert f["priority"] == "P1"


def test_stale_flag(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="",
                                    readme_md="| --beta | b |\n"))
    assert ("--beta", "stale_flag") in _findings(r)
    f = [x for x in p["findings"] if x["kind"] == "stale_flag"][0]
    assert f["side"] == "readme"
    assert f["priority"] == "P1"


def test_documented_flag_clean(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --gamma  x\n",
                                    readme_md="| --gamma | g |\n"))
    assert r.returncode == 0
    assert p["findings"] == []


def test_usage_line_flags_count(tmp_path):
    p, r = _json_of(tmp_path, _spec(
        help_text="usage: x [-h] [--root DIR]\n\n"
                  "options:\n  -h, --help  h\n  --root DIR  r\n",
        readme_md="| Flag | Description |\n|---|---|\n"
                  "| -h, --help | h |\n| --root | r |\n"))
    assert r.returncode == 0
    assert p["findings"] == []


def test_case_sensitivity(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --JSON  x\n",
                                    readme_md="| --json | j |\n"))
    kinds = _findings(r)
    assert ("--JSON", "undocumented_flag") in kinds
    assert ("--json", "stale_flag") in kinds
    assert len(p["findings"]) == 2


def test_short_flag_as_written(tmp_path):
    p, r = _json_of(tmp_path, _spec(
        help_text="  -f, --file FILE\n", readme_md="| --file | f |\n"))
    assert ("-f", "undocumented_flag") in _findings(r)
    assert ("--file", "undocumented_flag") not in _findings(r)


def test_metavar_in_readme_cell(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --root DIR\n",
                                    readme_md="| --root DIR | r |\n"))
    assert r.returncode == 0


def test_eq_value_help(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --root=DIR  r\n",
                                    readme_md="| --root | r |\n"))
    assert r.returncode == 0
    assert p["help_flags"] == ["--root"]


def test_prose_non_matches_both_empty(tmp_path):
    spec = _spec(help_text="self-evident e-mail n=2\n",
                 readme_md="prose --nope? no pipes\n")
    p, _ = _json_of(tmp_path, spec)
    assert p["help_flags"] == [] and p["readme_flags"] == []
    rm = _run(tmp_path, spec)
    assert rm.returncode == 0
    assert "no flags on either side" in rm.stdout

def test_double_dash_alone_no_match(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="  --  x\n"))
    assert p["help_flags"] == []


# --------------------------------------------------------------------------
# duplicate laws
# --------------------------------------------------------------------------

def test_help_same_line_duplicate(tmp_path):
    p, r = _json_of(tmp_path, _spec(
        help_text="  --root DIR  root (--root override)\n",
        readme_md="| --root | r |\n"))
    f = [x for x in p["findings"] if x["kind"] == "help_duplicate_flag"]
    assert len(f) == 1
    assert f[0]["flag"] == "--root"
    assert f[0]["found"] == "2 occurrences"
    assert f[0]["side"] == "help"


def test_help_cross_line_repetition_not_duplicate(tmp_path):
    p, r = _json_of(tmp_path, _spec(
        help_text="usage: x [--root DIR]\n\noptions:\n  --root DIR  r\n",
        readme_md="| --root | r |\n"))
    assert r.returncode == 0


def test_readme_cross_row_duplicate(tmp_path):
    p, r = _json_of(tmp_path, _spec(
        help_text="  --json  j\n",
        readme_md="| --json | a |\n| --json | b |\n"))
    f = [x for x in p["findings"] if x["kind"] == "readme_duplicate_flag"]
    assert len(f) == 1
    assert f[0]["found"] == "2 occurrences"
    assert ("--json", "undocumented_flag") not in _findings(r)


def test_readme_same_cell_duplicate(tmp_path):
    p, _ = _json_of(tmp_path, _spec(
        help_text="  --json  j\n",
        readme_md="| --json, --json | a |\n"))
    assert [x for x in p["findings"]
            if x["kind"] == "readme_duplicate_flag"]


def test_duplicate_does_not_block_documented(tmp_path):
    p, r = _json_of(tmp_path, _spec(
        help_text="  --json  j\n",
        readme_md="| --json | a |\n| --json | b |\n"))
    kinds = {x["kind"] for x in p["findings"]}
    assert kinds == {"readme_duplicate_flag"}


# --------------------------------------------------------------------------
# P3 description law
# --------------------------------------------------------------------------

def test_blank_desc_p3(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="  --x  x\n",
                                    readme_md="| --x |  |\n"))
    f = [x for x in p["findings"]
         if x["kind"] == "readme_flag_no_description"]
    assert len(f) == 1
    assert f[0]["flag"] == "--x"
    assert f[0]["priority"] == "P3"


def test_single_cell_row_p3(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="", readme_md="| --x |\n"))
    f = [x for x in p["findings"]
         if x["kind"] == "readme_flag_no_description"]
    assert len(f) == 1
    assert f[0]["found"] == "row flags: --x"


def test_desc_present_no_p3(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="  --x  x\n",
                                    readme_md="| --x | real |\n"))
    assert p["findings"] == []


def test_p3_first_flag_of_row(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="",
                                    readme_md="| --a, --b | |\n"))
    f = [x for x in p["findings"]
         if x["kind"] == "readme_flag_no_description"]
    assert len(f) == 1
    assert f[0]["flag"] == "--a"
    assert f[0]["found"] == "row flags: --a, --b"


def test_decorative_only_desc_p3(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="", readme_md="| --x | `**` |\n"))
    assert [x for x in p["findings"]
            if x["kind"] == "readme_flag_no_description"]


# --------------------------------------------------------------------------
# extraction units
# --------------------------------------------------------------------------

def test_extract_help_flags_order():
    assert mod.extract_help_flags("-f, --file X --root D") == [
        "-f", "--file", "--root"]


def test_extract_readme_rows_structure():
    rows = mod.extract_readme_rows(
        "# t\n\n| Flag | Description |\n|---|---|\n"
        "| --x | d |\nprose --y\n| a | b |\n")
    assert len(rows) == 1
    assert rows[0]["flags"] == ["--x"]
    assert rows[0]["desc"] == "d"
    assert rows[0]["line"].startswith("| --x")


def test_bold_wrapped_flag(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --json  j\n",
                                    readme_md="| **--json** | a |\n"))
    assert r.returncode == 0


def test_backtick_flag(tmp_path):
    p, r = _json_of(tmp_path, _spec(help_text="  --json  j\n",
                                    readme_md="| `--json` | a |\n"))
    assert r.returncode == 0


def test_first_flag_cell_law(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="  --json  j\n",
                                    readme_md="| Example | --json | d |\n"))
    assert p["readme_flags"] == ["--json"]
    assert p["findings"] == []


def test_row_requires_both_pipes(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="",
                                    readme_md="a | --x | b\n"))
    assert p["readme_flags"] == []


# --------------------------------------------------------------------------
# markdown + ordering + determinism + payload + parity
# --------------------------------------------------------------------------

def test_header_separator_pinned(tmp_path):
    r = _run_file(FIXTURE / "mixed.json")
    assert mod.HEADER in r.stdout


def test_summary_line_mixed(tmp_path):
    r = _run_file(FIXTURE / "mixed.json")
    assert ("Summary: help_duplicate_flag x1, readme_duplicate_flag x1, "
            "readme_flag_no_description x2, stale_flag x2, "
            "undocumented_flag x5") in r.stdout


def test_clean_notice_standard_variant(tmp_path):
    r = _run_file(FIXTURE / "clean.json")
    assert ("CLEAN — every --help flag is documented and every README flag "
            "exists in --help.") in r.stdout


def test_pipe_escape(tmp_path):
    r = _run(tmp_path, _spec(help_text="  --x  a | b\n", readme_md=""))
    assert r.returncode == 2
    assert "--x  a \\| b" in r.stdout


def test_detail_rows_seven_pipes(tmp_path):
    r = _run_file(FIXTURE / "mixed.json")
    rows = [ln for ln in r.stdout.splitlines()
            if ln.startswith(("| P1 |", "| P2 |", "| P3 |"))]
    assert len(rows) == 11
    assert all(ln.replace("\\|", "").count("|") == 7 for ln in rows)


def test_found_snippet_help_line(tmp_path):
    p, _ = _json_of(tmp_path, _spec(
        help_text="usage: x\n\noptions:\n  -f, --file FILE\n",
        readme_md=""))
    f = [x for x in p["findings"]
         if x["kind"] == "undocumented_flag" and x["flag"] == "--file"]
    assert f[0]["found"] == "-f, --file FILE"


def test_found_snippet_readme_row(tmp_path):
    p, _ = _json_of(tmp_path, _spec(help_text="",
                                    readme_md="| --legacy | removed |\n"))
    f = [x for x in p["findings"] if x["kind"] == "stale_flag"]
    assert f[0]["found"] == "| --legacy | removed |"


def test_mixed_exact_order(tmp_path):
    p, _ = _json_of(tmp_path, _spec(
        cli="demo-cli",
        help_text=(
            "usage: demo-cli [-h] [-f FILE] [--root DIR] [--json] "
            "[--out FILE] [--verbose]\n\noptions:\n"
            "  -h, --help     show this help message and exit\n"
            "  -f, --file FILE\n                 input file\n"
            "  --root DIR     corpus root (--root override)\n"
            "  --json         emit JSON\n"
            "  --out FILE     write to FILE\n"
            "  --verbose      verbose logging\n"),
        readme_md=(
            "# demo-cli\n\n## Usage\n\n| Flag | Description |\n"
            "|------|-------------|\n| `--json` | emit JSON |\n"
            "| --json | duplicate row |\n| `--root` | corpus root |\n"
            "| --out |  |\n| --legacy | removed flag |\n| --no-desc |\n")))
    assert _findings_from_payload(p) == [
        ("--file", "undocumented_flag"),
        ("--help", "undocumented_flag"),
        ("--legacy", "stale_flag"),
        ("--no-desc", "stale_flag"),
        ("--verbose", "undocumented_flag"),
        ("-f", "undocumented_flag"),
        ("-h", "undocumented_flag"),
        ("--json", "readme_duplicate_flag"),
        ("--root", "help_duplicate_flag"),
        ("--no-desc", "readme_flag_no_description"),
        ("--out", "readme_flag_no_description"),
    ]


def _findings_from_payload(p):
    return [(f["flag"], f["kind"]) for f in p["findings"]]


def test_mixed_fixture_exact_counts(tmp_path):
    p, r = _json_of(tmp_path, json.loads(
        (FIXTURE / "mixed.json").read_text(encoding="utf-8")))
    assert r.returncode == 2
    assert p["counts_by_kind"] == {
        "help_duplicate_flag": 1, "readme_duplicate_flag": 1,
        "readme_flag_no_description": 2, "stale_flag": 2,
        "undocumented_flag": 5}
    assert p["counts_by_priority"] == {"P1": 7, "P2": 2, "P3": 2}
    assert p["help_flags"] == ["-h", "-f", "--root", "--json", "--out",
                               "--verbose", "--help", "--file"]
    assert p["readme_flags"] == ["--json", "--root", "--out", "--legacy",
                                 "--no-desc"]


def test_determinism(tmp_path):
    a = _run_file(FIXTURE / "mixed.json")
    b = _run_file(FIXTURE / "mixed.json")
    assert a.stdout == b.stdout
    ja = _run_file(FIXTURE / "mixed.json", "--json")
    jb = _run_file(FIXTURE / "mixed.json", "--json")
    assert ja.stdout == jb.stdout


def test_json_payload_shape(tmp_path):
    p, _ = _json_of(tmp_path, json.loads(
        (FIXTURE / "mixed.json").read_text(encoding="utf-8")))
    assert p["schema"] == "l3-portfolio/check-cli-flag-parity/v1"
    assert p["cli"] == "demo-cli"
    assert len(p["findings"]) == sum(p["counts_by_kind"].values())
    assert len(p["findings"]) == sum(p["counts_by_priority"].values())
    assert len(p["help_flags"]) == len(set(p["help_flags"]))
    assert len(p["readme_flags"]) == len(set(p["readme_flags"]))


def test_out_parity(tmp_path):
    out = tmp_path / "table.md"
    r = _run_file(FIXTURE / "mixed.json", "--out", str(out))
    assert out.read_text(encoding="utf-8") == r.stdout[:-1]
