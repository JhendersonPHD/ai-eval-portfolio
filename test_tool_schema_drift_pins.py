"""Pins for the wave-212 tool-schema drift diff tool.

One law per test, fixture math hand-verified BEFORE pinning:
  example: 5 params (url UNCHANGED, frame REMOVED, timeout TYPE_CHANGED
            number->integer, viewport ADDED-required, wait ADDED-
            optional); counts removed 1 / type_changed 1 /
            added_required 1 / added_optional 1 / unchanged 1 /
            name_changed 0; n_params 5, breaking 3, non-breaking 2;
            summary "5 parameters compared (name browser_navigate ->
            browser_navigate): 3 breaking, 2 non-breaking."
  order fixture: union zeta,alpha,mid,beta,delta; breaking table
            zeta(TYPE_CHANGED) then delta(ADDED); non-breaking beta
            (ADDED) then alpha(REQUIRED_REMOVED).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "tool_schema_drift.py"
EXAMPLE = ROOT / "tools" / "tool_schema_drift_example.json"
TMP = Path("/tmp/tsd_pins_report.md")


def _load():
    spec = importlib.util.spec_from_file_location("tsd_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tsd = _load()
DOC = json.loads(EXAMPLE.read_text(encoding="utf-8"))


def run(doc, *extra):
    src = Path("/tmp/tsd_pins_in.json")
    src.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    p = subprocess.run(
        [sys.executable, str(TOOL), "--in", str(src), "--out", str(TMP),
         "--json", *extra],
        capture_output=True, text=True)
    return p


def run_env(doc, *extra):
    p = run(doc, *extra)
    return p, (json.loads(p.stdout) if p.stdout.strip() else None)


def base_doc():
    return json.loads(json.dumps(DOC))


def side(name, props, required=None):
    s = {"name": name, "properties": props}
    if required is not None:
        s["required"] = required
    return s


def doc_of(b, c, title="t"):
    return {"title": title, "baseline": b, "candidate": c}


# ---------------------------------------------------------------- laws

def test_01_schema_constant():
    assert tsd.SCHEMA == "l3-portfolio/tool-schema-drift/v1"


def test_02_validation_errors():
    d = base_doc()
    d["title"] = ""
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_schema" in p.stderr
    d = base_doc()
    d["baseline"] = "x"
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_schema" in p.stderr
    d = base_doc()
    d["baseline"]["name"] = ""
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_schema" in p.stderr
    d = base_doc()
    d["baseline"]["properties"] = {}
    p, _ = run_env(d)
    assert p.returncode == 3 and "no_properties" in p.stderr
    d = base_doc()
    d["baseline"]["properties"]["url"] = "string"
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_schema" in p.stderr
    d = base_doc()
    d["baseline"]["properties"]["url"]["type"] = ""
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_schema" in p.stderr
    d = base_doc()
    d["baseline"]["required"] = ["url", "url"]
    p, _ = run_env(d)
    assert p.returncode == 3 and "dup_required" in p.stderr
    d = base_doc()
    d["baseline"]["required"] = ["ghost"]
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_required_ref" in p.stderr
    d = base_doc()
    d["baseline"]["required"] = "url"
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_schema" in p.stderr


def test_03_removed_verdict_law():
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, ["a"]),
        side("t", {"b": {"type": "string"}}, [])))
    assert p.returncode == 0
    row = {r["name"]: r for r in env["rows"]}["a"]
    assert row["verdict"] == "REMOVED" and row["breaking"] is True
    assert row["detail"] == "gone from candidate"


def test_04_added_verdict_law():
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, []),
        side("t", {"a": {"type": "string"}, "n": {"type": "string"}},
             ["n"])))
    row = {r["name"]: r for r in env["rows"]}["n"]
    assert row["verdict"] == "ADDED" and row["breaking"] is True
    assert row["detail"] == "new param (required)"
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, []),
        side("t", {"a": {"type": "string"}, "n": {"type": "string"}}, [])))
    row = {r["name"]: r for r in env["rows"]}["n"]
    assert row["verdict"] == "ADDED" and row["breaking"] is False
    assert row["detail"] == "new param (optional)"


def test_05_type_changed_verdict_law():
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "number"}}, []),
        side("t", {"a": {"type": "integer"}}, [])))
    row = {r["name"]: r for r in env["rows"]}["a"]
    assert row["verdict"] == "TYPE_CHANGED" and row["breaking"] is True
    assert row["detail"] == "number -> integer"

def test_06_required_verdict_laws():
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, []),
        side("t", {"a": {"type": "string"}}, ["a"])))
    row = {r["name"]: r for r in env["rows"]}["a"]
    assert row["verdict"] == "REQUIRED_ADDED" and row["breaking"] is True
    assert row["detail"] == "optional -> required"
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, ["a"]),
        side("t", {"a": {"type": "string"}}, [])))
    row = {r["name"]: r for r in env["rows"]}["a"]
    assert row["verdict"] == "REQUIRED_REMOVED"
    assert row["breaking"] is False
    assert row["detail"] == "required -> optional"


def test_07_unchanged_verdict_law():
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, ["a"]),
        side("t", {"a": {"type": "string"}}, ["a"])))
    row = {r["name"]: r for r in env["rows"]}["a"]
    assert row["verdict"] == "UNCHANGED" and row["breaking"] is False
    assert row["detail"] == "(no drift)"
    md = TMP.read_text(encoding="utf-8")
    assert "_None — candidate is backward compatible._" in md
    assert "_None._" in md  # empty non-breaking table


def test_08_name_changed_law():
    p, env = run_env(doc_of(
        side("browser_navigate", {"a": {"type": "string"}}, []),
        side("navigate", {"a": {"type": "string"}}, [])))
    assert env["name_changed"] is True
    assert env["n_params"] == 2  # 1 UNCHANGED param row + name row
    assert env["name_a"] == "browser_navigate"
    assert env["name_b"] == "navigate"
    md = TMP.read_text(encoding="utf-8")
    assert "| _(tool name)_ | NAME_CHANGED | browser_navigate -> navigate |" \
        in md


def test_09_breaking_order_law():
    # NAME_CHANGED first, then REMOVED, TYPE_CHANGED, REQUIRED_ADDED, ADDED
    p, env = run_env(doc_of(
        side("old", {"z": {"type": "string"}}, []),
        side("new", {"z": {"type": "integer"}, "r": {"type": "string"},
                     "q": {"type": "string"}}, ["q"])))
    md = TMP.read_text(encoding="utf-8")
    brk = md.split("## Breaking changes")[1].split("## Non-breaking")[0]
    order = [ln.split("|")[2].strip() for ln in brk.splitlines()
             if ln.startswith("| ") and ln.split("|")[2].strip()
             and "Parameter" not in ln and "---" not in ln]
    # rows: _(tool name)_ NAME_CHANGED, z TYPE_CHANGED, q ADDED
    assert order == ["_(tool name)_", "z", "q"]


def test_10_param_order_law():
    p, env = run_env(doc_of(
        side("t", {"zeta": {"type": "string"}, "alpha": {"type": "number"}},
             []),
        side("t", {"alpha": {"type": "number"}, "zeta": {"type": "string"},
                     "mid": {"type": "string"}, "beta": {"type": "string"},
                     "delta": {"type": "number"}}, ["delta"])))
    names = [r["name"] for r in env["rows"]]
    assert names == ["zeta", "alpha", "mid", "beta", "delta"]
    verdicts = {r["name"]: r["verdict"] for r in env["rows"]}
    assert verdicts == {"zeta": "UNCHANGED", "alpha": "UNCHANGED",
                        "mid": "ADDED", "beta": "ADDED", "delta": "ADDED"}
    md = TMP.read_text(encoding="utf-8")
    nonbrk = md.split("## Non-breaking changes")[1].split("## All parameters")[0]
    order = [ln.split("|")[2].strip() for ln in nonbrk.splitlines()
             if ln.startswith("| ") and ln.split("|")[2].strip()
             and "Parameter" not in ln and "---" not in ln]
    # mid AND beta are ADDED-optional (non-breaking, name asc); delta is
    # ADDED-required -> breaking table, not here
    assert order == ["beta", "mid"]


def test_11_counts_law():
    p, env = run_env(base_doc())
    c = env["counts"]
    assert c == {"removed": 1, "type_changed": 1, "required_added": 0,
                 "added_required": 1, "added_optional": 1,
                 "required_removed": 0, "unchanged": 1, "name_changed": 0}
    assert env["n_params"] == 5


def test_12_census_invariants():
    for doc in (base_doc(),
                doc_of(side("o", {"a": {"type": "string"}}, ["a"]),
                       side("n", {"a": {"type": "integer"},
                                    "b": {"type": "string"}},
                              ["a", "b"]))):
        p, env = run_env(doc)
        assert p.returncode == 0
        c = env["counts"]
        per_verdict = (c["removed"] + c["type_changed"]
                       + c["required_added"] + c["added_required"]
                       + c["added_optional"] + c["required_removed"]
                       + c["unchanged"])
        assert per_verdict == env["n_params"] - c["name_changed"]
        n_break_rows = sum(1 for r in env["rows"] if r["breaking"])
        assert n_break_rows + c["name_changed"] \
            + (env["n_params"] - n_break_rows - c["name_changed"]) \
            == env["n_params"]


def test_13_md_escape_law():
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, []),
        side("t", {"a": {"type": "string"}, "b|c": {"type": "string"}}, []),
        title="drift | v2"))
    md = TMP.read_text(encoding="utf-8")
    assert "b\\|c" in md
    assert "drift \\| v2" in md
    names = [r["name"] for r in env["rows"]]
    assert "b|c" in names  # envelope keeps raw name


def test_14_summary_line_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert ("5 parameters compared (name browser_navigate -> "
            "browser_navigate): 3 breaking, 2 non-breaking.") in md


def test_15_full_table_mirror_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert "| 1 | url | UNCHANGED | no | (no drift) |" in md
    assert "| 2 | frame | REMOVED | yes | gone from candidate |" in md
    assert "| 3 | timeout | TYPE_CHANGED | yes | number -> integer |" in md
    assert "| 4 | viewport | ADDED | yes | new param (required) |" in md
    assert "| 5 | wait | ADDED | no | new param (optional) |" in md


def test_16_envelope_laws():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert env["md_bytes"] == len(md.encode("utf-8"))
    import hashlib
    assert env["md_sha256"] == hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert env["rows"] == [
        {"name": "url", "verdict": "UNCHANGED", "breaking": False,
         "detail": "(no drift)"},
        {"name": "frame", "verdict": "REMOVED", "breaking": True,
         "detail": "gone from candidate"},
        {"name": "timeout", "verdict": "TYPE_CHANGED", "breaking": True,
         "detail": "number -> integer"},
        {"name": "viewport", "verdict": "ADDED", "breaking": True,
         "detail": "new param (required)"},
        {"name": "wait", "verdict": "ADDED", "breaking": False,
         "detail": "new param (optional)"}]


def test_17_footer_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert md.rstrip().endswith(
        "tool-schema-drift v1 · deterministic · zero-CDN")


def test_18_cli_rc_and_prefix():
    p, _ = run_env(base_doc())
    assert p.returncode == 0 and p.stderr.startswith("tsd:")
    p2, _ = run_env({"title": 5, "baseline": {}, "candidate": {}})
    assert p2.returncode == 3 and p2.stderr.startswith("tsd:")


def test_19_cli_bad_json_and_io():
    bad = Path("/tmp/tsd_pins_bad.json")
    bad.write_text("{oops", encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--in", str(bad),
                        "--out", str(TMP)], capture_output=True, text=True)
    assert p.returncode == 2 and "json_error" in p.stderr
    p = subprocess.run([sys.executable, str(TOOL), "--in", "/nope.json",
                        "--out", str(TMP)], capture_output=True, text=True)
    assert p.returncode == 2 and "unreadable input" in p.stderr


def test_20_usage_prefix_law():
    p = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert p.returncode == 0
    assert p.stdout.startswith("usage: tool_schema_drift.py")
    assert "tool-schema-drift/v1" in p.stdout


def test_21_quiet_law():
    src = Path("/tmp/tsd_pins_in.json")
    src.write_text(json.dumps(base_doc()), encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--in", str(src),
                        "--out", str(TMP), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stderr == ""


def test_22_determinism_law():
    src = Path("/tmp/tsd_pins_in.json")
    src.write_text(json.dumps(base_doc()), encoding="utf-8")
    a, b = Path("/tmp/tsd_pins_a.md"), Path("/tmp/tsd_pins_b.md")
    for out in (a, b):
        p = subprocess.run([sys.executable, str(TOOL), "--in", str(src),
                            "--out", str(out), "--quiet"],
                           capture_output=True, text=True)
        assert p.returncode == 0
    assert a.read_bytes() == b.read_bytes()


def test_23_example_envelope_laws():
    p = subprocess.run([sys.executable, str(TOOL), "--in", str(EXAMPLE),
                        "--out", str(TMP), "--json"],
                       capture_output=True, text=True)
    env = json.loads(p.stdout)
    assert env["schema"] == tsd.SCHEMA
    assert env["title"] == "navigate tool drift — v2 | breaking"
    assert env["name_changed"] is False
    assert env["n_params"] == 5
    assert env["counts"]["name_changed"] == 0


def test_24_optional_required_absent_law():
    # side WITHOUT a required key at all -> treated as []
    p, env = run_env(doc_of(
        side("t", {"a": {"type": "string"}}, None),
        side("t", {"a": {"type": "string"}}, None)))
    assert p.returncode == 0
    row = env["rows"][0]
    assert row["verdict"] == "UNCHANGED" and row["breaking"] is False
    assert env["counts"]["unchanged"] == 1