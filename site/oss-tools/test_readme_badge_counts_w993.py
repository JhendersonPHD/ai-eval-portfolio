"""Wave 993: README test-count badges + fixture samples match live runs.

Counts verified 2026-12-31 by running each suite (TMPDIR=/dev/shm):
agent-zombie-trace 93, cua-ruler-bench 51, h3-video-eval 85,
jepa-occlusion-probe 79, judge-drift-check 91, kv-slo-bench 59,
mcp-firewall-scan 23, rag-injection-fuzz 83. Three badges were stale
(kv-slo 75, mcp-firewall 66, rag 98) and are pinned here.
"""
import os
import subprocess
import sys
from pathlib import Path

OSS_DIR = Path(__file__).resolve().parent

EXPECTED_BADGES = {
    "agent-zombie-trace": 93,
    "cua-ruler-bench": 51,
    "h3-video-eval": 85,
    "jepa-occlusion-probe": 79,
    "judge-drift-check": 91,
    "kv-slo-bench": 59,
    "mcp-firewall-scan": 23,
    "rag-injection-fuzz": 83,
}


def test_readme_badges_match_verified_counts():
    for tool, count in EXPECTED_BADGES.items():
        readme = (OSS_DIR / tool / "README.md").read_text(encoding="utf-8")
        assert f"tests-{count}%20passing" in readme, f"{tool}: badge != {count}"
        assert f"Tests: {count} passing" in readme, f"{tool}: alt text != {count}"


def _run_cli(pkg_dir, mod, args, tmp_path):
    env = dict(os.environ)
    env["PYTHONPATH"] = str((pkg_dir / "src").resolve())
    env["TMPDIR"] = "/dev/shm"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, "-m", mod, *args], cwd=str(pkg_dir),
                          env=env, capture_output=True, text=True, check=False)


def test_rag_fixture_sample_matches_readme(tmp_path):
    pkg = OSS_DIR / "rag-injection-fuzz"
    readme = (pkg / "README.md").read_text(encoding="utf-8")
    out = tmp_path / "report.html"
    res = _run_cli(pkg, "rag_injection_fuzz.cli", ["--fixture", "--out", str(out)], tmp_path)
    assert res.returncode == 1 and out.is_file()  # rc=1: stages flagged, report written
    for line in res.stderr.splitlines():
        if line.startswith(("Summary:", "Stage ", "Pareto frontier:")):
            assert line in readme, f"README sample drift: {line!r}"


def test_kv_slo_fixture_verdict(tmp_path):
    pkg = OSS_DIR / "kv-slo-bench"
    res = _run_cli(pkg, "kv_slo_bench.cli",
                   ["--fixture", "--json", str(tmp_path / "r.json"),
                    "--html", str(tmp_path / "r.html")], tmp_path)
    assert res.returncode == 2
    assert "verdict=VIOLATED requests=14 rejected=4" in res.stdout
    assert (tmp_path / "r.json").is_file()
