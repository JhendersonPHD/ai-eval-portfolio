"""Wave 461: --demo parity for the four gap oss-tools CLIs + the W461
determinism/zero-leak gate. Pinned fixtures, negative controls, stdlib-only.
"""
import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OSS = ROOT / "site" / "oss-tools"
GATE = ROOT / "scripts/check_oss_tools_demo_fixture_w461.py"

SPEC = importlib.util.spec_from_file_location("demo461", GATE)
assert SPEC and SPEC.loader
demo461 = importlib.util.module_from_spec(SPEC)
sys.modules["demo461"] = demo461
SPEC.loader.exec_module(demo461)
ORIG = (dict(demo461.PINNED), demo461.OSS, dict(demo461.JSON_FLAG))


def _patch_gate(pinned, oss, json_flag=()):
    demo461.PINNED.clear(); demo461.PINNED.update(pinned)
    demo461.OSS = oss
    demo461.JSON_FLAG.clear(); demo461.JSON_FLAG.update(json_flag)


def _restore_gate():
    _patch_gate(ORIG[0], ORIG[1], ORIG[2])


def _cli(name, *args):
    return subprocess.run([sys.executable, str(OSS / name), *args],
                          capture_output=True, text=True, cwd=OSS, timeout=90)


# ---------- the four new demos: content + rc pinned ----------

def test_exec_demo_pass_and_json():
    r = _cli("exec_summary_gate.py", "--demo")
    assert r.returncode == 0 and r.stdout.strip() == "PASS demo-case-study.html"
    j = _cli("exec_summary_gate.py", "--demo", "--as-json")
    d = json.loads(j.stdout)
    assert d["passes"] is True and list(d["files"]) == ["demo-case-study.html"]


def test_heading_demo_pass_and_json():
    r = _cli("heading_outline_gate.py", "--demo")
    assert r.returncode == 0 and r.stdout.strip() == "PASS demo-outline.html"
    d = json.loads(_cli("heading_outline_gate.py", "--demo", "--as-json").stdout)
    assert d["passes"] is True


def test_scrub_demo_clean_and_json():
    r = _cli("pre_push_scrub_gate.py", "--demo")
    assert r.returncode == 0 and r.stdout.strip() == "SCRUB CLEAN"
    d = json.loads(_cli("pre_push_scrub_gate.py", "--demo", "--json").stdout)
    assert d == {"clean": True, "findings": []}


def test_collect_demo_shows_both_verdicts():
    r = _cli("collect_drift.py", "--demo")
    assert r.returncode == 1  # showcase: fixture DELIBERATELY contains drift
    assert "(OK)" in r.stdout and "(DRIFT)" in r.stdout
    d = json.loads(_cli("collect_drift.py", "--demo", "--json").stdout)
    assert d["live"] == 42 and d["checked"] == 2
    assert [row["drift"] for row in d["rows"]] == [False, True]


def test_new_demos_mutually_exclusive_and_usage_rc2():
    assert _cli("exec_summary_gate.py", "--demo", "--file", "x.html").returncode == 2
    assert _cli("heading_outline_gate.py", "--demo", "--dir", "y").returncode == 2
    assert _cli("pre_push_scrub_gate.py", "--demo", "--site", "/tmp").returncode == 2
    r = _cli("collect_drift.py", "--demo", "--collect-cmd", "echo")
    assert r.returncode == 2 and "mutually exclusive" in r.stderr
    # no args at all still rc 2 with the (or use --demo) hint
    r = _cli("collect_drift.py")
    assert r.returncode == 2 and "required (or use --demo)" in r.stderr


def test_old_paths_unchanged_missing_dir_rc2():
    for name in ("exec_summary_gate.py", "heading_outline_gate.py"):
        r = _cli(name, "--dir", "no-such-dir-461")
        assert r.returncode == 2
    r = _cli("pre_push_scrub_gate.py", "--site", str(OSS / "no-such-dir-461"))
    assert r.returncode == 2
    # unreadable file -> clean rc 2, no traceback (W594 contract kept)
    r = _cli("exec_summary_gate.py", "--file", str(OSS / "nope-461.html"))
    assert r.returncode == 2 and "Traceback" not in r.stderr


# ---------- the gate ----------

def test_gate_green_on_real_tree():
    assert demo461.main() == 0


def test_gate_cli_rc_and_summary():
    r = subprocess.run([sys.executable, str(GATE)], capture_output=True,
                       text=True, timeout=300)
    assert r.returncode == 0 and "DEMO-FIXTURE CLEAN (21 CLIs)" in r.stdout
    assert "Traceback" not in r.stderr


def test_gate_pins_all_single_clis_with_demo():
    advertised = {p.stem for p in OSS.glob("*.py")
                  if not p.name.startswith(("test_", "check_"))
                  and '"--demo"' in p.read_text(encoding="utf-8")}
    assert advertised == set(demo461.PINNED)


def test_gate_negative_leaky_demo(tmp_path, capsys):
    src = (OSS / "exec_summary_gate.py").read_text(encoding="utf-8")
    # leak must reach the echoed verdict line (file label), not page internals
    tampered = src.replace('"demo-case-study.html"',
                           '"GlassThorn-consulting-192.168.1.7.html"')
    oss = tmp_path / "site" / "oss-tools"
    oss.mkdir(parents=True)
    (oss / "exec_summary_gate.py").write_text(tampered, encoding="utf-8")
    _patch_gate({"exec_summary_gate": 0}, oss)
    try:
        rc = demo461.main()
    finally:
        _restore_gate()
    out = capsys.readouterr().out
    assert rc == 1 and "leak pattern" in out


def test_gate_negative_nondeterministic_demo(tmp_path, capsys):
    src = (OSS / "pre_push_scrub_gate.py").read_text(encoding="utf-8")
    tampered = src.replace("import argparse", "import argparse\nimport random")
    tampered = tampered.replace(
        "    return 0 if not issues else 1",
        "    print(random.randint(1, 1 << 60))\n"
        "    return 0 if not issues else 1")
    oss = tmp_path / "site" / "oss-tools"
    oss.mkdir(parents=True)
    (oss / "pre_push_scrub_gate.py").write_text(tampered, encoding="utf-8")
    _patch_gate({"pre_push_scrub_gate": 0}, oss)
    try:
        rc = demo461.main()
    finally:
        _restore_gate()
    assert rc == 1 and "not byte-deterministic" in capsys.readouterr().out


def test_gate_missing_cli_is_config_error(tmp_path, capsys):
    _patch_gate({"ghost_cli_461": 0}, tmp_path)
    try:
        rc = demo461.main()
    finally:
        _restore_gate()
    assert rc == 2 and "MISSING" in capsys.readouterr().err


def test_gate_stdlib_only():
    tree = ast.parse(GATE.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "json", "re", "subprocess", "sys", "pathlib"}
