"""W335 — pins for scripts/check_heading_jump_report.py
(l3-portfolio/heading-jump-report/v1).

Five tests, each on behaviour the report exists to add over W177/W171/W118:

1. jump detection with rises and same-level steps legal, and the jump's
   line/text captured for the report row.
2. a page with NO <h1> has an unresolvable outline root: its jumps stay
   census-only and are never emitted, matching W177's deferral.
3. level census: which of h1..h6 a page uses, which it never uses, and the
   corpus-wide `levels_never_used` field.
4. PARITY with scripts/check_a11y_headings.py — the jump set this report
   publishes must equal W177's `heading_skip` findings (file, pair, line) on
   the real site corpus. Parity is asserted, not claimed.
5. the CLI end to end: rc ladder (0 clean / 2 jumps / 1 bad root), and
   byte-identical Markdown + JSON across consecutive runs.

Pure in-memory strings plus tiny tmp_path fixtures; no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_heading_jump_report.py"
W177 = REPO / "scripts" / "check_a11y_headings.py"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = load("w335", SCRIPT)


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *argv],
                          capture_output=True, text=True)


def test_jump_pair_rises_and_capture():
    rep = mod.page_report(mod.parse_headings(
        "<h1>Title</h1><h3>Skipped</h3><h3>Same</h3><h2>Rise</h2>"
        "<h4>Deep</h4>"))
    assert rep["no_h1"] is False
    assert [(j["from"], j["to"]) for j in rep["jumps"]] == [(1, 3), (2, 4)]
    assert rep["jumps"][0]["text"] == "Skipped"
    assert rep["jumps"][0]["line"] > 0
    assert rep["headings"] == 5


def test_no_h1_defers_jumps():
    rep = mod.page_report(mod.parse_headings("<h2>a</h2><h4>b</h4>"))
    assert rep["no_h1"] is True
    assert rep["jumps"] == []
    assert rep["levels_used"] == [2, 4]


def test_census_and_never_used(tmp_path):
    (tmp_path / "a.html").write_text(
        "<h1>x</h1><h2>y</h2><h1>dup</h1>", encoding="utf-8")
    (tmp_path / "b.html").write_text("<h1>only</h1>", encoding="utf-8")
    rep = mod.audit(tmp_path)
    assert rep["level_usage"] == {"h1": 2, "h2": 1, "h3": 0,
                                  "h4": 0, "h5": 0, "h6": 0}
    assert rep["meta"]["levels_never_used"] == [3, 4, 5, 6]
    assert rep["meta"]["jumps"] == 0
    assert rep["meta"]["no_h1_files"] == 0


def test_parity_with_w177_on_real_corpus():
    w177 = load("w177", W177)
    root = REPO / "site"
    _, findings = w177.run_audit(root)
    theirs = sorted((f["file"], f["detail"], f["line"])
                    for f in findings if f["kind"] == "heading_skip")
    rep = mod.audit(root)
    mine = sorted((p["file"], f"h{j['from']}->h{j['to']}", j["line"])
                  for p in rep["files"] for j in p["jumps"])
    assert mine == theirs
    assert rep["meta"]["files"] > 0
    no_h1 = sorted(f["file"] for f in findings if f["kind"] == "h1_missing")
    assert rep["no_h1"] == no_h1


def test_cli_rc_ladder_and_determinism(tmp_path):
    clean = tmp_path / "clean.html"
    clean.write_text("<h1>a</h1><h2>b</h2>", encoding="utf-8")
    jumpy = tmp_path / "jumpy.html"
    jumpy.write_text("<h1>a</h1><h3>c</h3>", encoding="utf-8")

    assert run("--root", str(tmp_path)).returncode == 2
    assert run("--files", str(clean)).returncode == 0
    assert run("--root", str(tmp_path / "nodir")).returncode == 1

    def args(stem: str) -> list[str]:
        return ["--root", str(tmp_path),
                "--out", str(tmp_path / f"{stem}.md"),
                "--json-out", str(tmp_path / f"{stem}.json")]

    assert run(*args("a")).returncode == 2
    assert run(*args("b")).returncode == 2
    assert (tmp_path / "a.md").read_bytes() == (tmp_path / "b.md").read_bytes()
    assert (tmp_path / "a.json").read_bytes() == \
        (tmp_path / "b.json").read_bytes()

    payload = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/heading-jump-report/v1"
    assert payload["jump_pairs"] == [
        {"pair": "h1->h3", "count": 1, "files": ["jumpy.html"]}]
    assert "h1->h3" in (tmp_path / "a.md").read_text(encoding="utf-8")
