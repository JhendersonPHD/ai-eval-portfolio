"""Wave 464: --fixture parity for the 8 oss-tools PACKAGES + the W464 gate.

Pinned verdict rc, artifact-level determinism, per-package MIT licence law,
zero-leak output, and negative controls (missing dir, missing LICENSE,
non-determinism, stray artifacts). Stdlib-only, offline.
"""
# pyright: reportAttributeAccessIssue=false
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts/check_oss_tools_pkg_fixture_w464.py"

SPEC = importlib.util.spec_from_file_location("pkg464", GATE)
assert SPEC and SPEC.loader
pkg464 = importlib.util.module_from_spec(SPEC)
sys.modules["pkg464"] = pkg464
SPEC.loader.exec_module(pkg464)
ORIG_SITE = pkg464.SITE
ORIG_PKGS = dict(pkg464.PKGS)


def _restore():
    pkg464.SITE = ORIG_SITE
    pkg464.PKGS.clear()
    pkg464.PKGS.update(ORIG_PKGS)


def _fake_pkg(root: Path, name: str, body: str, *, license_text="MIT License\n",
              classifier=True, argv=("--fixture",)):
    """Minimal installable-looking package under root/<name>/ with src/."""
    mod = name.replace("-", "_")
    src = root / name / "src" / mod
    src.mkdir(parents=True)
    (src / "__init__.py").write_text(f"__version__ = '0.1.0'\nMARKER = '{name.upper()}/1.0'\n")
    (src / "cli.py").write_text(body)
    (root / name / "LICENSE").write_text(license_text)
    cls = ("classifiers = ['License :: OSI Approved :: MIT License']"
           if classifier else "classifiers = []")
    (root / name / "pyproject.toml").write_text(
        f"[project]\nname = '{name}'\nversion = '0.1.0'\n{cls}\n")
    return mod, list(argv)


OK_CLI = ("import sys\nprint('OK fake fixture')\nsys.exit(0)\n")


# ---------- coverage: the PKGS table matches the tree ----------

def test_pkgs_table_matches_package_dirs():
    """A new package dir under site/oss-tools must enter the gate."""
    have = {p.name for p in ORIG_SITE.iterdir()
            if p.is_dir() and (p / "pyproject.toml").is_file()}
    assert set(ORIG_PKGS) == have, (
        f"gate drift: PKGS={sorted(ORIG_PKGS)} tree={sorted(have)}")


# ---------- pinned verdicts (measured 2026-12-31) ----------

def test_verdict_rc_pins_are_verdicts_not_usage_errors():
    """rc 2 (kv-slo: verdict != OK) and rc 1 (rag: poisoned warn) are
    DEMO VERDICTS; usage errors would print argparse 'expected one argument'."""
    rc, out, err, _ = pkg464._run_pkg("kv-slo-bench")
    assert rc == 2 and "usage:" not in err and "Traceback" not in out + err
    rc, out, err, _ = pkg464._run_pkg("rag-injection-fuzz")
    assert rc == 1 and "usage:" not in err


def test_h3_demo_writes_declared_deterministic_artifacts():
    rc1, o1, e1, f1 = pkg464._run_pkg("h3-video-eval")
    rc2, o2, e2, f2 = pkg464._run_pkg("h3-video-eval")
    assert rc1 == 0 and (rc1, o1, e1, f1) == (rc2, o2, e2, f2)
    assert {"demo.wav", "filmstrip.html"} <= set(f1)
    frames = [r for r in f1 if r.startswith("frames/")]
    assert len(frames) == 24 and f1["frames/" + "frame_000.ppm"] == f2["frames/frame_000.ppm"]
    total = sum(size for _, size, _ in f1.values())
    assert 0 < total <= pkg464.ARTIFACT_BUDGET


def test_fixture_output_carries_no_internal_provenance():
    """The report footers ship publicly: no wave stamps (the W438 MARKER
    leak fixed this wave), no task ids, no /home paths."""
    for name in sorted(pkg464.PKGS):
        _rc, out, err, files = pkg464._run_pkg(name)
        blob = out + err + "".join(t for _, _, t in files.values())
        assert "w438" not in blob.lower()
        assert "/home/" not in blob
        assert "Traceback" not in blob


# ---------- licence law ----------

def test_all_packages_are_mit_honest():
    for name in sorted(pkg464.PKGS):
        assert pkg464.check_license(name) == [], name


def test_license_missing_and_bad_classifier_flagged(tmp_path, capsys):
    mod, argv = _fake_pkg(tmp_path, "fake-x", OK_CLI, license_text="Proprietary.\n",
                          classifier=False)
    pkg464.SITE = tmp_path
    pkg464.PKGS.clear()
    pkg464.PKGS["fake-x"] = (mod, tuple(argv), 0, frozenset())
    try:
        rc = pkg464.main()
    finally:
        _restore()
    out = capsys.readouterr().out
    assert rc == 1
    assert "fake-x: LICENSE lacks the MIT License header" in out
    assert "fake-x: pyproject lacks the OSI MIT classifier" in out


# ---------- negative controls on the fixture loop ----------

def test_missing_src_dir_is_gate_misconfig_rc2(tmp_path, capsys):
    tmp_path.joinpath("ghost-pkg").mkdir()
    tmp_path.joinpath("ghost-pkg", "pyproject.toml").write_text("[project]\n")
    pkg464.SITE = tmp_path
    pkg464.PKGS.clear()
    pkg464.PKGS["ghost-pkg"] = ("ghost_pkg", ("--fixture",), 0, frozenset())
    try:
        rc = pkg464.main()
    finally:
        _restore()
    err = capsys.readouterr().err
    assert rc == 2 and "MISSING package ghost-pkg/src" in err


def test_nondeterministic_fixture_flagged(tmp_path, capsys):
    body = ("import random, sys\nprint(random.random())\nsys.exit(0)\n")
    mod, argv = _fake_pkg(tmp_path, "flaky-pkg", body)
    pkg464.SITE = tmp_path
    pkg464.PKGS.clear()
    pkg464.PKGS["flaky-pkg"] = (mod, tuple(argv), 0, frozenset())
    try:
        rc = pkg464.main()
    finally:
        _restore()
    out = capsys.readouterr().out
    assert rc == 1 and "flaky-pkg: fixture not byte-deterministic" in out


def test_stray_artifact_and_leak_flagged(tmp_path, capsys):
    body = (
        "import sys\n"
        "open('sneaky.bin','w').write('x')\n"
        "open('notes.txt','w').write('see /home/deploy/GlassThorn run w1234')\n"
        "sys.exit(0)\n")
    mod, argv = _fake_pkg(tmp_path, "sneaky-pkg", body)
    pkg464.SITE = tmp_path
    pkg464.PKGS.clear()
    pkg464.PKGS["sneaky-pkg"] = (mod, tuple(argv), 0, frozenset())
    try:
        rc = pkg464.main()
    finally:
        _restore()
    out = capsys.readouterr().out
    assert rc == 1
    assert "undeclared artifacts" in out
    assert "leak pattern" in out


def test_wrong_rc_flagged(tmp_path, capsys):
    mod, argv = _fake_pkg(tmp_path, "rc-pkg", OK_CLI)
    pkg464.SITE = tmp_path
    pkg464.PKGS.clear()
    pkg464.PKGS["rc-pkg"] = (mod, tuple(argv), 2, frozenset())
    try:
        rc = pkg464.main()
    finally:
        _restore()
    out = capsys.readouterr().out
    assert rc == 1 and "rc-pkg: fixture rc 0 != pinned 2" in out


# ---------- the gate itself on the real tree ----------

def test_gate_green_on_real_tree(capsys):
    assert pkg464.main() == 0
    assert "PKG-FIXTURE CLEAN (8 packages)" in capsys.readouterr().out


def test_gate_cli_rc_and_summary():
    r = subprocess.run([sys.executable, str(GATE)], capture_output=True,
                       text=True, timeout=300)
    assert r.returncode == 0
    assert "PKG-FIXTURE CLEAN (8 packages)" in r.stdout


def test_gate_tmp_files_are_bounded():
    """_run_pkg must not leave anything behind and must declare its budget."""
    before = set(Path("/tmp").glob("w464_*"))
    pkg464._run_pkg("h3-video-eval")
    assert set(Path("/tmp").glob("w464_*")) == before
