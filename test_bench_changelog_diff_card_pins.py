"""24 pins for tools/bench_changelog_diff_card.py (Wave 202).

House laws: importlib unique-spec load (no sys.path binding); every
validation case merges SCHEMA (w201 pin04 lesson); re-read before PUT.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "bench_changelog_diff_card.py"
EXAMPLE = ROOT / "tools" / "bench_changelog_diff_card_example.json"

_spec = importlib.util.spec_from_file_location("bcd_w202", TOOL)
bcd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bcd)


def run(*a) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *[str(x) for x in a]],
                          capture_output=True, text=True)


def doc() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _tmp(d) -> Path:
    if isinstance(d, dict) and "schema" not in d:
        d = {"schema": bcd.SCHEMA, **d}
    p = Path(tempfile.mkdtemp()) / "d.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


def env_of(d: dict) -> dict:
    return json.loads(run(_tmp(d), "--json").stdout)


def html_of(d: dict, snippet: bool = False) -> str:
    return run(_tmp(d), *([ "--snippet"] if snippet else [])).stdout


# 1 — hand-computed envelope
def test_pin01_envelope_totals():
    e = env_of(doc())
    assert (e["n_versions"], e["n_tasks"], e["n_pairs"]) == (3, 3, 2)
    p0, p1 = e["pairs"]
    assert (p0["from"], p0["to"], p0["mean_delta"], p0["verdict"]) \
        == ("v0.1.0", "v0.2.0", 0.0167, "IMPROVED")
    assert (p0["n_improved"], p0["n_worsened"], p0["n_unchanged"],
            p0["n_missing"]) == (1, 1, 1, 0)
    assert (p1["mean_delta"], p1["verdict"]) == (0.0, "NEUTRAL")
    assert (p1["n_improved"], p1["n_worsened"], p1["n_unchanged"],
            p1["n_missing"]) == (0, 0, 2, 1)
    assert e["totals"] == {"improved_pairs": 1, "regressed_pairs": 0,
                           "neutral_pairs": 1, "no_data_pairs": 0}


# 2 — schema gates
def test_pin02_schema_gates():
    assert "bad_schema" in run(str(_tmp({"schema": "x",
                                          "versions": [1, 2]}))).stderr
    assert "not_object" in run(str(_tmp([1, 2]))).stderr
    assert "empty_versions" in run(str(_tmp({"schema": bcd.SCHEMA}))).stderr
    assert "synthetic_incomplete" in run(str(_tmp({"schema": bcd.SCHEMA,
                                                   "seed": 1}))).stderr


# 3 — rc2 named kinds (schema-merged; w201 lesson)
def test_pin03_rc2_kinds():
    two = [{"version": "v1", "scores": {"a": 0.5}},
           {"version": "v2", "scores": {"a": 0.6}}]
    cases = [
        ({"versions": [two[0], dict(two[0], version="v1")]}, "dup_version"),
        ({"versions": [dict(two[0], version=" ")] + [two[1]]}, "bad_version"),
        ({"versions": [dict(two[0], scores=[]), two[1]]}, "bad_scores"),
        ({"versions": [dict(two[0], scores={"a": "x"}), two[1]]}, "bad_score"),
        ({"versions": [dict(two[0], scores={"a": True}), two[1]]},
         "bad_score"),
        ({"versions": [dict(two[0], scores={"a": 1.5}), two[1]]},
         "bad_score"),
        ({"tasks": ["a", "a"], "versions": two}, "bad_tasks"),
        ({"tasks": 3, "versions": two}, "bad_tasks"),
        ({"seed": -1, "n_versions": 2, "n_tasks": 1}, "bad_seed"),
        ({"seed": 1, "n_versions": 1, "n_tasks": 1}, "bad_n_versions"),
        ({"seed": 1, "n_versions": 2, "n_tasks": 0}, "bad_n_tasks"),
        ({"versions": [two[0]]}, "single_version"),
        ({"title": 3, "versions": two}, "bad_title"),
    ]
    for d, kind in cases:
        r = run(str(_tmp({"schema": bcd.SCHEMA, **d})))
        assert kind in r.stderr, (kind, d, r.stderr)
        assert r.returncode == 2


# 4 — synthetic laws + determinism
def test_pin04_synthetic():
    d = {"schema": bcd.SCHEMA, "seed": 5, "n_versions": 3, "n_tasks": 4}
    e = env_of(d)
    assert e["mode"] == "synthetic" and e["n_versions"] == 3
    assert [(p["from"], p["to"]) for p in e["pairs"]] \
        == [("v0.0", "v1.0"), ("v1.0", "v2.0")]
    h = html_of(d)
    assert re.findall(r'class="bcd-(?:up|down|flat)">([+-]\d\.\d{4})<', h)
    for m in re.findall(r'class="bcd-(?:up|down|flat)">([+-][\d.]+)<', h):
        assert len(m.split(".")[1]) == 4, m  # every delta round4-rendered
    assert html_of(d) == h  # deterministic
    assert html_of(dict(d, seed=6)) != h


# 5 — delta formatting law (hand-computed fixture)
def test_pin05_delta_format():
    h = html_of(doc())
    assert "+0.1500" in h and "-0.1000" in h and "+0.0000" in h
    assert "+0.0167" in h  # mean delta in card sub
    assert '<td class="num">0.5000</td>' in h  # before score 4dp


# 6 — verdict boundary EXACT + NO_DATA
def test_pin06_verdict_boundary():
    down = {"tasks": ["a"], "versions": [
        {"version": "v1", "scores": {"a": 0.9}},
        {"version": "v2", "scores": {"a": 0.5}}]}
    e = env_of(down)
    assert (e["pairs"][0]["mean_delta"], e["pairs"][0]["verdict"]) \
        == (-0.4, "REGRESSED")
    nodata = {"tasks": ["a"], "versions": [
        {"version": "v1", "scores": {"a": 0.5}},
        {"version": "v2", "scores": {"b": 0.5}}]}
    e2 = env_of(nodata)
    assert e2["pairs"][0]["verdict"] == "NO_DATA"
    assert e2["pairs"][0]["mean_delta"] is None
    assert e2["totals"]["no_data_pairs"] == 1
    # exact zero -> NEUTRAL (fixture pair 2, w201 boundary style)
    assert env_of(doc())["pairs"][1]["verdict"] == "NEUTRAL"


# 7 — per-pair counts sum law
def test_pin07_counts_sum():
    for p in env_of(doc())["pairs"]:
        assert p["n_improved"] + p["n_worsened"] + p["n_unchanged"] \
            + p["n_missing"] == 3


# 8 — missing-score rendering
def test_pin08_missing_cells():
    h = html_of(doc())
    assert ('<th scope="row">weird &lt;task&gt;&amp;</th>'
            '<td class="num">0.3000</td><td class="num">—</td>'
            '<td class="num">&mdash;</td>') in h


# 9 — a11y laws
def test_pin09_a11y():
    h = html_of(doc())
    assert h.count('aria-labelledby="bcd-h-') == 2
    for i in (0, 1):
        assert f'<h2 id="bcd-h-{i}">' in h
    assert h.count("<caption>") == 2
    assert h.count('scope="col"') == 8   # 4 per pair table
    assert h.count('scope="row"') == 6   # 3 tasks x 2 pairs


# 10 — zero CDN (strict: no http at all)
def test_pin10_zero_cdn():
    h = html_of(doc())
    for bad in ("<link", "src=", "@import", "http"):
        assert bad not in h, bad


# 11 — dark theme
def test_pin11_dark_theme():
    h = html_of(doc())
    assert ":root{color-scheme:dark}" in h and "#0d1117" in h
    assert "prefers-color-scheme:light" in h


# 12 — verdict never color-only
def test_pin12_verdict_text():
    h = html_of(doc())
    assert '<span class="bcd-up">IMPROVED</span>' in h
    assert '<span class="bcd-flat">NEUTRAL</span>' in h
    assert "never color-only" in h


# 13 — escape exactly once
def test_pin13_escape():
    h = html_of(doc())
    assert h.count("Changelog &lt;b&gt;&amp; diff&lt;/b&gt;") == 2
    assert h.count("weird &lt;task&gt;&amp;") == 2
    assert "weird <task>&" not in h


# 14 — snippet law
def test_pin14_snippet():
    s = html_of(doc(), snippet=True)
    assert s.startswith("<style>") and "<!doctype" not in s
    assert "<h1>" not in s and "<footer>" not in s
    assert s.count("<section") == 2 and "bcd-legend" in s
    assert "<!doctype html>" in html_of(doc())


# 15 — --out law
def test_pin15_out_law(tmp_path):
    r = run(EXAMPLE, "--out", tmp_path)
    assert r.returncode == 0 and r.stdout == ""
    assert "wrote" in r.stderr and "card.html" in r.stderr
    f = tmp_path / "card.html"
    assert f.read_bytes() == run(EXAMPLE).stdout.encode()
    assert not list(tmp_path.glob("*.tmp-bcd"))


# 16 — determinism + no leak
def test_pin16_determinism():
    a, b = run(EXAMPLE).stdout, run(EXAMPLE).stdout
    assert a == b and "/home" not in a
    assert "deterministic output" in a and bcd.SCHEMA in a


# 17 — --json laws
def test_pin17_json_law(tmp_path):
    full = run(EXAMPLE).stdout.encode()
    e = json.loads(run(EXAMPLE, "--json").stdout)
    assert e["html_bytes"] == len(full)
    r2 = run(EXAMPLE, "--out", tmp_path / "j2", "--json", "--quiet")
    assert json.loads(r2.stdout)["mode"] == "explicit" and r2.stderr == ""


# 18 — task axis extension law
def test_pin18_axis_extension():
    d = {"tasks": ["alpha"], "versions": [
        {"version": "v1", "scores": {"alpha": 0.5, "gamma": 0.4}},
        {"version": "v2", "scores": {"alpha": 0.6, "gamma": 0.4}}]}
    e = env_of(d)
    assert e["n_tasks"] == 2  # gamma appended first-appearance
    h = html_of(d)
    assert h.count('scope="row"') == 2  # one pair, 2 axis rows


# 19 — axis first-appearance default (no tasks key)
def test_pin19_axis_default():
    d = {"versions": [
        {"version": "v1", "scores": {"b": 0.5, "a": 0.4}},
        {"version": "v2", "scores": {"a": 0.6, "b": 0.5}}]}
    e = env_of(d)
    assert e["n_tasks"] == 2
    h = html_of(d)
    assert h.index('scope="row">b<') < h.index('scope="row">a<')


# 20 — score bounds inclusive
def test_pin20_score_bounds():
    d = {"tasks": ["a"], "versions": [
        {"version": "v1", "scores": {"a": 0.0}},
        {"version": "v2", "scores": {"a": 1.0}}]}
    r = run(str(_tmp({"schema": bcd.SCHEMA, **d})))
    assert r.returncode == 0
    assert env_of(d)["pairs"][0]["mean_delta"] == 1.0


# 21 — empty versions + not object
def test_pin21_empty_and_not_object():
    assert "empty_versions" in run(str(_tmp({"schema": bcd.SCHEMA,
                                             "versions": []}))).stderr
    r = run(str(_tmp([1, 2])))
    assert "not_object" in r.stderr and r.returncode == 2


# 22 — rc2 io kinds
def test_pin22_rc2_io(tmp_path):
    junk = tmp_path / "j.json"
    junk.write_text("{oops")
    assert run(junk).returncode == 2
    r = run(tmp_path / "nope.json")
    assert r.returncode == 2 and "no such file" in r.stderr


# 23 — --out + --json combinable
def test_pin23_combinable(tmp_path):
    r = run(EXAMPLE, "--out", tmp_path / "c", "--json", "--quiet")
    assert json.loads(r.stdout)["n_pairs"] == 2 and r.stderr == ""
    assert (tmp_path / "c" / "card.html").exists()


# 24 — footer law
def test_pin24_footer():
    h = html_of(doc())
    assert f"<footer>schema {bcd.SCHEMA}" in h
    assert "no clock" in h and "zero-CDN single file" in h
