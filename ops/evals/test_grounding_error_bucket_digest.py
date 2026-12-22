"""Targeted unit tests for grounding_error_bucket_digest.py (wave 224).

Pins the laws: BUCKET / FIX-PRIORITY / MEAN / HINT / CENSUS / CSV / MIRROR /
DETERMINISM, MD structure, envelope round-trip, task_ids sorting, and CLI rc
laws. 14 pins, all offline + deterministic (0 network, 0 CAPTCHA).
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import grounding_error_bucket_digest as gbd  # noqa: E402

CLI = HERE / "grounding_error_bucket_digest.py"
EXAMPLE = HERE / "grounding_error_bucket_example.csv"
HEADER = "task_id,error_kind,viewport,retry_count"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _code(text):
    err = io.StringIO()
    old = sys.stderr
    sys.stderr = err
    try:
        gbd.run(text)
    except SystemExit as exc:
        assert exc.code == 3
        return err.getvalue().strip().removeprefix("gbd: ")
    finally:
        sys.stderr = old
    return None


def _rebucket(text):
    """Independent (error_kind, viewport) aggregation re-derivation."""
    agg: dict[tuple[str, str], tuple[int, int, list[str]]] = {}
    for raw in text.splitlines()[1:]:
        tid, ek, vp, rc = [f.strip() for f in raw.split(",")]
        t, r, ids = agg.get((ek, vp), (0, 0, []))
        agg[(ek, vp)] = (t + 1, r + int(rc), ids + [tid])
    return agg


# ------------------------------------------------------------ bucket + census laws


def test_example_rows_rederived():
    text = load_example()
    env, _ = gbd.run(text)
    assert env["schema"] == "l3-portfolio/grounding-error-bucket-digest/v1"
    assert env["census"] == {"buckets": 8, "tasks": 10, "total_retries": 23,
                             "error_kinds": 5, "viewports": 3}
    agg = _rebucket(text)
    by_key = {(r["error_kind"], r["viewport"]): r for r in env["rows"]}
    assert set(by_key) == set(agg)
    for key, (t, r, ids) in agg.items():
        row = by_key[key]
        assert row["tasks"] == t
        assert row["retries"] == r
        assert row["task_ids"] == sorted(ids)


def test_census_distinct_counts_law():
    env, _ = gbd.run(_csv("a,timeout,mobile,1", "b,timeout,desktop,2",
                          "c,miss,mobile,0"))
    assert env["census"] == {"buckets": 3, "tasks": 3, "total_retries": 3,
                             "error_kinds": 2, "viewports": 2}


# ------------------------------------------------------------ priority laws


def test_priority_order_law():
    env, _ = gbd.run(load_example())
    order = [(r["rank"], r["error_kind"], r["viewport"]) for r in env["rows"]]
    assert order == [
        (1, "off_target", "mobile"),    # priority 8  (3 tasks + 5 retries)
        (2, "timeout", "tablet"),       # priority 6
        (3, "guessed_vlm", "mobile"),   # priority 5
        (4, "timeout", "mobile"),       # priority 4
        (5, "timeout", "desktop"),      # priority 3, first appearance (line 6)
        (6, "ambiguous", "desktop"),    # priority 3, tie -> document order
        (7, "off_target", "desktop"),   # priority 2, first appearance (line 4)
        (8, "miss", "mobile"),          # priority 2, tie -> document order
    ]


def test_priority_formula_law():
    env, _ = gbd.run(load_example())
    for r in env["rows"]:
        assert r["priority"] == r["tasks"] + r["retries"]
        # equivalently tasks x (1 + mean_retry) within rounding of mean
        assert abs(r["priority"] - r["tasks"] * (1 + r["mean_retry"])) <= 0.05 * r["tasks"]


def test_tie_first_appearance_law():
    env, _ = gbd.run(_csv(
        "z1,timeout,desktop,2",    # priority 3, appears FIRST
        "z2,miss,mobile,0",        # priority 1
        "z3,ambiguous,desktop,2",  # priority 3, appears later
    ))
    order = [(r["error_kind"], r["viewport"]) for r in env["rows"]]
    assert order == [("timeout", "desktop"), ("ambiguous", "desktop"),
                     ("miss", "mobile")]
    assert [r["rank"] for r in env["rows"]] == [1, 2, 3]


# ------------------------------------------------------------ mean + hint laws


def test_mean_retry_law():
    env, _ = gbd.run(load_example())
    for r in env["rows"]:
        assert r["mean_retry"] == round(r["retries"] / r["tasks"], 1)
    by_key = {(r["error_kind"], r["viewport"]): r for r in env["rows"]}
    assert by_key[("off_target", "mobile")]["mean_retry"] == 1.7  # 5/3
    assert by_key[("timeout", "tablet")]["mean_retry"] == 5.0


def test_hint_law():
    env, _ = gbd.run(load_example())
    for r in env["rows"]:
        assert r["fix_hint"] == gbd.FIX_HINTS[r["error_kind"]]
    assert gbd.FIX_HINTS["off_target"].startswith("snap clicks")
    assert gbd.FIX_HINTS["guessed_vlm"].startswith("merge label+placeholder")
    assert gbd.FIX_HINTS["timeout"].startswith("raise the settle cap")
    assert gbd.FIX_HINTS["miss"].startswith("extend corpus targets")
    assert gbd.FIX_HINTS["ambiguous"].startswith("disambiguate")
    assert gbd.FIX_HINTS["stale"].startswith("re-inspect")
    env2, _ = gbd.run(_csv("q1,weird_kind,mobile,1"))
    assert env2["rows"][0]["fix_hint"] == gbd.GENERIC_HINT


# ------------------------------------------------------------ md structure + mirror


def test_md_structure_laws():
    text = load_example()
    env, md = gbd.run(text)
    assert md.startswith("# Grounding error-bucket fix digest — ")
    assert f"- buckets: {env['census']['buckets']} · tasks: {env['census']['tasks']} · " \
           f"total retries: {env['census']['total_retries']} · " \
           f"error kinds: {env['census']['error_kinds']} · viewports: {env['census']['viewports']}" in md
    assert "| rank | error_kind | viewport | tasks | retries | mean retry | priority | fix hint |" in md
    data_rows = [ln for ln in md.splitlines() if ln.startswith("| ") and not ln.startswith("| rank") and not ln.startswith("|---")]
    assert len(data_rows) == env["census"]["buckets"]
    assert md.endswith("|\n")


def test_mirror_law():
    env, md = gbd.run(load_example())
    for r in env["rows"]:
        row = (f"| {r['rank']} | {r['error_kind']} | {r['viewport']} | "
               f"{r['tasks']} | {r['retries']} | {r['mean_retry']} | "
               f"{r['priority']} | {r['fix_hint']} |")
        assert row in md


# ------------------------------------------------------------ csv error codes


def test_csv_error_codes():
    assert _code("foo\na,off_target,mobile,1\n") == "bad_header"
    assert _code("") == "bad_header"
    assert _code(HEADER + "\n") == "empty"
    assert _code(HEADER + "\n\na,off_target,mobile,1\n") == "empty"
    assert _code(HEADER + "\na,off_target,mobile\n") == "bad_field_count_line_2"
    assert _code(HEADER + "\n,off_target,mobile,1\n") == "bad_row_line_2"
    assert _code(HEADER + "\na,,mobile,1\n") == "bad_row_line_2"
    assert _code(HEADER + "\na,off_target,,1\n") == "bad_row_line_2"
    assert _code(HEADER + "\na,off_target,mobile,1\na,miss,desktop,2\n") == "dup_task_line_3"
    assert _code(HEADER + "\na,off_target,mobile,-1\n") == "bad_number_line_2"
    assert _code(HEADER + "\na,off_target,mobile,x\n") == "bad_number_line_2"


# ------------------------------------------------------------ determinism + envelope


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for name in ("a.json", "b.json"):
        p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        outs.append(p.stdout)
    assert outs[0] == outs[1]
    env = json.loads(outs[0])
    out_md = tmp_path / "fix.md"
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--out", str(out_md)],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert hashlib.sha256(out_md.read_bytes()).hexdigest() == env["markdown_sha256"]


def test_envelope_law():
    env, _ = gbd.run(load_example())
    assert json.loads(json.dumps(env, sort_keys=True)) == env
    assert env["markdown_sha256"]


def test_task_ids_sorted_law():
    env, _ = gbd.run(_csv("t9,off_target,mobile,1", "t1,off_target,mobile,1",
                          "t5,off_target,mobile,1"))
    assert env["rows"][0]["task_ids"] == ["t1", "t5", "t9"]


# ------------------------------------------------------------ CLI rc laws


def test_cli_rc_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0
    assert p.stdout.startswith("# Grounding error-bucket fix digest")

    bad = tmp_path / "bad.csv"
    bad.write_text("nope\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(CLI), str(bad)],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert p.stderr.startswith("gbd: bad_header")

    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json",
                        "--title", "T"], capture_output=True, text=True)
    assert p.returncode == 0
    assert json.loads(p.stdout)["title"] == "T"

    out = tmp_path / "fix.md"
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--out",
                        str(out), "--quiet"], capture_output=True, text=True)
    assert p.returncode == 0
    assert p.stdout == ""
    assert out.read_text(encoding="utf-8").endswith("|\n")

    p = subprocess.run([sys.executable, str(CLI), str(tmp_path / "missing.csv")],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert "gbd: bad_input" in p.stderr
