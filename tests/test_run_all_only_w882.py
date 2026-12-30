"""W882: --only comma lists, cs08/cs09 aliases, unknown ids, site snippet parity."""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "run_all_benchmarks.py"


def run_only(spec):
    return subprocess.run([sys.executable, str(RUNNER), "--only", spec, "--json"],
                          capture_output=True, text=True, cwd=ROOT, timeout=300)


def test_comma_list_runs_both_and_stub():
    r = run_only("cs05,cs08,cs09")
    assert r.returncode == 0, r.stderr
    rows = {row["id"]: row["status"] for row in json.loads(r.stdout)["benchmarks"]}
    assert rows == {"cs08_09": "reproduced", "cs05": "not-reproducible"}, rows


def test_cs08_alias_runs_cs08_09():
    r = run_only("cs08")
    assert r.returncode == 0, r.stderr
    assert [row["id"] for row in json.loads(r.stdout)["benchmarks"]] == ["cs08_09"]


def test_unknown_id_exits_2():
    r = run_only("cs99")
    assert r.returncode == 2 and "cs99" in r.stderr


def test_every_site_only_snippet_resolves():
    known = set()
    for m in re.finditer(r'--only\s+([a-z0-9_,]+)', (ROOT / "run_all_benchmarks.py").read_text()):
        pass  # ids come from --list instead
    listed = subprocess.run([sys.executable, str(RUNNER), "--list"], capture_output=True,
                            text=True, cwd=ROOT).stdout
    known = {line.split()[0] for line in listed.splitlines() if re.match(r"\s*cs\d", line)}
    assert "cs08_09" in known and "cs05" in known
    used = set()
    for html in (ROOT / "site").glob("*.html"):
        for m in re.finditer(r"--only\s+([a-z0-9_,]+)", html.read_text(encoding="utf-8", errors="ignore")):
            used.update(x for x in m.group(1).split(",") if x)
    for token in sorted(used):
        assert token in known or token in ("cs08", "cs09"), f"site snippet uses unknown id {token}"
