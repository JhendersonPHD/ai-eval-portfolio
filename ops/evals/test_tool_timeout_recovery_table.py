"""Targeted unit tests for tool_timeout_recovery_table.py (wave 231).

17 pins over the recovery-table laws: census/aggregation re-derivation,
closed policy taxonomy, canonical category order + row-order irrelevance,
case/findings ordering, attempts bound, verdict + rc gate laws, Markdown
table structure, MIRROR + sha256 determinism, envelope roundtrip, CLI
stdout laws, title law, stdlib-only import scan.
"""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import tool_timeout_recovery_table as ttrec  # noqa: E402

CLI = HERE / "tool_timeout_recovery_table.py"
EXAMPLE = HERE / "tool_timeout_recovery_example.csv"
HEADER = ("tool_category,case_id,timeout_policy,retry_budget,"
          "attempts_used,recovered")


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _code(text):
    try:
        ttrec.run(text)
    except ttrec.TtrecError as e:
        return e.code
    return None


def _recompute(text):
    """Independent per-category re-derivation (no ttrec code involved)."""
    out = {}
    for line in text.strip().splitlines()[1:]:
        cat, cid, _pol, _b, att, rec = line.split(",")
        g = out.setdefault(cat, {"n": 0, "rec": 0, "att": 0, "ids": []})
        g["n"] += 1
        g["att"] += int(att)
        g["ids"].append(cid)
        if rec == "yes":
            g["rec"] += 1
    return {
        cat: (g["rec"], g["n"], round(g["rec"] / g["n"], 3),
              round(g["att"] / g["n"], 3), sorted(g["ids"]))
        for cat, g in out.items()
    }


# ------------------------------------------------------------ census laws


def test_example_census_and_recovery_laws():
    env, _ = ttrec.run(load_example())
    assert env["census"] == {"cases": 15, "categories": 5, "recovered": 12,
                             "unrecovered": 3, "policies": 5}
    by = {c["tool_category"]: c for c in env["categories"]}
    # t03 (browser), t09 (file_io), t11 (network) are the unrecovered cases.
    assert by["browser"]["recovery_rate"] == 0.667
    assert by["shell"]["recovery_rate"] == 1.0
    assert by["file_io"]["recovery_rate"] == 0.667
    assert by["network"]["recovery_rate"] == 0.667
    assert by["vision"]["recovery_rate"] == 1.0
    assert [f["case_id"] for f in env["findings"]] == ["t03", "t09", "t11"]


def test_rate_and_mean_attempts_recompute_law():
    text = load_example()
    env, _ = ttrec.run(text)
    truth = _recompute(text)
    for c in env["categories"]:
        rec, n, rate, mean_att, ids = truth[c["tool_category"]]
        assert (c["recovered"], c["cases"], c["recovery_rate"],
                c["mean_attempts"], c["case_ids"]) == (rec, n, rate,
                                                       mean_att, ids)


# ------------------------------------------------------------ taxonomy laws


def test_policy_taxonomy_law():
    assert _code(_csv("browser,x1,tenacity,2,2,yes")) == "bad_policy_line_2"
    env, _ = ttrec.run(load_example())
    assert env["policy_census"] == {"fixed": 3, "linear": 3,
                                    "exponential": 3,
                                    "exponential_jitter": 4,
                                    "decorrelated": 2}
    by = {c["tool_category"]: c for c in env["categories"]}
    assert by["browser"]["policies"] == ["exponential", "exponential_jitter",
                                         "fixed"]
    assert env["census"]["policies"] == len(env["policy_census"])


def test_category_order_law():
    env, _ = ttrec.run(load_example())
    order = [c["tool_category"] for c in env["categories"]]
    assert order == ["browser", "shell", "file_io", "network", "vision"]
    # shuffled row order -> identical category order and identical markdown
    shuffled = "\n".join(
        [HEADER] + load_example().strip().splitlines()[1:][::-1]) + "\n"
    env2, md2 = ttrec.run(shuffled)
    assert [c["tool_category"] for c in env2["categories"]] == order
    assert md2 == ttrec.run(load_example())[1]


def test_case_order_within_category_law():
    env, _ = ttrec.run(load_example())
    by = {c["tool_category"]: c for c in env["categories"]}
    for c in env["categories"]:
        assert c["case_ids"] == sorted(c["case_ids"])
    assert by["network"]["case_ids"] == ["t10", "t11", "t12"]


def test_findings_content_law():
    env, _ = ttrec.run(load_example())
    by = {f["case_id"]: f for f in env["findings"]}
    assert by["t03"]["headroom"] == 0  # budget 1 + first attempt, both spent
    assert by["t09"]["headroom"] == 0
    assert by["t11"]["headroom"] == 0
    assert by["t03"] == {"case_id": "t03", "tool_category": "browser",
                         "timeout_policy": "fixed", "attempts_used": 2,
                         "retry_budget": 1, "headroom": 0}

def test_verdict_pass_law():
    env, _ = ttrec.run(_csv("browser,x1,exponential,3,1,yes",
                            "browser,x2,fixed,1,2,yes"))
    assert env["verdict"] == "PASS"
    assert env["census"] == {"cases": 2, "categories": 1, "recovered": 2,
                             "unrecovered": 0, "policies": 2}
    env2, _ = ttrec.run(load_example())
    assert (env2["verdict"] == "PASS") == (env2["census"]["unrecovered"] == 0)


def test_attempts_bound_law():
    assert _code(_csv("browser,x1,fixed,2,4,yes")) == "bad_attempts_line_2"
    assert _code(_csv("browser,x1,fixed,2,0,yes")) == "bad_attempts_line_2"
    assert _code(_csv("browser,x1,fixed,-1,1,yes")) == "bad_attempts_line_2"
    assert _code(_csv("browser,x1,fixed,0,1,yes")) is None  # budget 0 = no retries


# ------------------------------------------------------------ markdown laws


def test_md_table_structure_law():
    env, md = ttrec.run(load_example())
    assert md.count("## Recovery by tool category") == 1
    assert md.count("## Unrecovered cases") == 1
    assert md.count("## Policy census") == 1
    # category table has one row per present category (separator starts "|-")
    tbl = md.split("## Recovery by tool category")[1].split("## Unrecovered")[0]
    assert sum(1 for ln in tbl.splitlines() if ln.startswith("| ")
               ) == env["census"]["categories"] + 1  # header + data rows
    fnd = md.split("## Unrecovered cases")[1].split("## Policy census")[0]
    assert sum(1 for ln in fnd.splitlines() if ln.startswith("| ")
               ) == env["census"]["unrecovered"] + 1
    pol = md.split("## Policy census")[1]
    assert sum(1 for ln in pol.splitlines() if ln.startswith("| ")
               ) == env["census"]["policies"] + 1


def test_mirror_and_sha_law():
    env, md = ttrec.run(load_example())
    footer = [ln for ln in md.splitlines() if ln.startswith("schema ")][0]
    assert footer == "schema %s · 15 case rows" % ttrec.SCHEMA
    assert env["schema"] in footer
    assert env["markdown_sha256"] == hashlib.sha256(
        md.encode("utf-8")).hexdigest()
    assert md.startswith("# Synthetic tool-timeout recovery table\n")


def test_determinism_subprocess_and_sha(tmp_path):
    md_a = ttrec.run(load_example())[1]
    md_b = ttrec.run(load_example())[1]
    assert md_a == md_b
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                       capture_output=True, text=True, check=False)
    assert p.returncode == 3  # example verdict FAIL
    env = json.loads(p.stdout)
    assert env["markdown_sha256"] == hashlib.sha256(
        md_a.encode("utf-8")).hexdigest()
    out = tmp_path / "table.md"
    p2 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE),
                         "--out", str(out)],
                        capture_output=True, text=True, check=False)
    assert p2.returncode == 3
    assert out.read_text(encoding="utf-8") == md_a


def test_json_envelope_roundtrip():
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                       capture_output=True, text=True, check=False)
    env = json.loads(p.stdout)
    for key in ("schema", "title", "census", "categories", "findings",
                "policy_census", "verdict", "markdown_sha256"):
        assert key in env
    assert env["schema"] == "l3-portfolio/tool-timeout-recovery-table/v1"


# ------------------------------------------------------------ csv laws


def test_csv_error_codes():
    assert _code("foo\nbrowser,x1,fixed,1,1,yes\n") == "bad_header"
    assert _code("") == "empty"
    assert _code(HEADER + "\n") == "empty"
    assert _code(HEADER + "\nbrowser,x1,fixed,1,1\n") == "bad_field_count_line_2"
    assert _code(HEADER + "\nbrowser,x1,fixed,1,1,yes\n"
                        "browser,x1,fixed,1,1,yes\n") == "dup_row_line_3"
    assert _code(HEADER + "\nprint,x1,fixed,1,1,yes\n") == "bad_category_line_2"
    assert _code(HEADER + "\nbrowser,x1,fixed,1,1,maybe\n") == \
        "bad_recovered_line_2"
    assert _code(HEADER + "\nbrowser,x1,fixed,x,1,yes\n") == \
        "bad_attempts_line_2"


# ------------------------------------------------------------ CLI laws


def test_rc_and_verdict_gate_laws(tmp_path):
    good = tmp_path / "good.csv"
    good.write_text(_csv("browser,x1,exponential,3,1,yes"), encoding="utf-8")
    p = subprocess.run([sys.executable, str(CLI), str(good)],
                       capture_output=True, text=True, check=False)
    assert p.returncode == 0
    assert p.stdout.startswith("# Synthetic tool-timeout recovery table\n")
    p2 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                        capture_output=True, text=True, check=False)
    assert p2.returncode == 3
    p3 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE),
                         "--fail-on-verdict"],
                        capture_output=True, text=True, check=False)
    assert p3.returncode == 4
    p4 = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.csv")],
                        capture_output=True, text=True, check=False)
    assert p4.returncode == 2
    assert p4.stderr.startswith("ttrec: bad_input")


def test_title_law():
    env, md = ttrec.run(load_example(), title="Custom title")
    assert env["title"] == "Custom title"
    assert md.startswith("# Custom title\n")
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json",
                        "--title", "Custom title"],
                       capture_output=True, text=True, check=False)
    assert json.loads(p.stdout)["title"] == "Custom title"


def test_stdout_laws():
    # no --json: stdout is pure markdown (envelope never mixed in)
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True, check=False)
    assert p.stdout.startswith("# ")
    assert "markdown_sha256" not in p.stdout
    # --json: stdout is pure JSON (parses, no markdown noise)
    p2 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                        capture_output=True, text=True, check=False)
    env = json.loads(p2.stdout)
    assert env["verdict"] == "FAIL"


def test_stdlib_only_law():
    src = CLI.read_text(encoding="utf-8")
    tree = ast.parse(src)
    allowed = {"__future__", "argparse", "csv", "hashlib", "io", "json",
               "sys"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, alias.name
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] in allowed, node.module
