"""Pin suite for tools/eval_failure_cluster_browser.py — Wave 200
(wt4_cua_grounding_v2). 24 laws, first-pass-green target."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "eval_failure_cluster_browser.py"
EXAMPLE = ROOT / "tools" / "eval_failure_cluster_browser_example.json"

_spec = importlib.util.spec_from_file_location("efcb_tool", TOOL)
efcb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(efcb)

PY = sys.executable or "/usr/bin/python3"


def doc(**over):
    d = json.loads(EXAMPLE.read_text())
    d.update(over)
    return d


def run(*args, stdin=None):
    return subprocess.run([PY, str(TOOL), *args], capture_output=True,
                          text=True, cwd=ROOT)


def html_of(d) -> str:
    mode, html, env = efcb.render(d)
    return html


def env_of(d) -> dict:
    return efcb.render(d)[2]


def rec(**over):
    r = {"id": "x-1", "task": "t", "model": "m", "failure_class": "c",
         "severity": "low", "detail": "d", "cue": "q"}
    r.update(over)
    return r


# 1 — schema gate
def test_pin01_bad_schema():
    r = run(str(_tmp(doc(schema="nope"))))
    assert r.returncode == 2 and "bad_schema" in r.stderr


# 2 — mode gate
def test_pin02_empty_records():
    p = _tmp({"schema": efcb.SCHEMA})
    r = run(str(p))
    assert r.returncode == 2 and "empty_records" in r.stderr


def test_pin03_synthetic_incomplete():
    p = _tmp({"schema": efcb.SCHEMA, "seed": 3})
    r = run(str(p))
    assert r.returncode == 2 and "synthetic_incomplete" in r.stderr


# 3 — synthetic determinism + ids
def test_pin04_synthetic_deterministic_and_distinct():
    d = {"schema": efcb.SCHEMA, "seed": 7, "n_records": 5}
    p = _tmp(d)
    a, b = run(str(p)).stdout, run(str(p)).stdout
    assert a == b and "ef_000" in a and "ef_004" in a and "ef_005" not in a
    d2 = dict(d, seed=8)
    assert run(str(_tmp(d2))).stdout != a


# 4 — validation kinds
def test_pin05_validation_kinds():
    cases = [
        ({"id": ""}, "bad_id"),
        ({"task": " "}, "bad_task"),
        ({"model": 5}, "bad_model"),
        ({"failure_class": ""}, "bad_class"),
        ({"severity": "HIGH"}, "bad_severity"),
        ({"detail": None}, "bad_detail"),
        ({"cue": 3}, "bad_cue"),
    ]
    for over, kind in cases:
        d = doc(records=[rec(), rec(**over)] if over.get("id") == "" else
                doc()["records"] + [rec(id="x-2", **{k: v for k, v in over.items()})])
        assert kind in run(str(_tmp(d))).stderr, (kind, over)
    d = doc(records=[rec(), rec(id="x-1")])
    assert "dup_id" in run(str(_tmp(d))).stderr


# 5 — cluster first-appearance order
def test_pin06_cluster_first_appearance_order():
    e = env_of(doc())
    assert [c["failure_class"] for c in e["clusters"]] == [
        "hallucinated_total", "missed_cue", "bbox_drift", "over_confident"]


# 6 — totals law
def test_pin07_totals():
    e = env_of(doc())
    n = e["n_records"]
    assert sum(c["count"] for c in e["clusters"]) == n
    assert sum(e["severity_census"].values()) == n
    assert sum(e["model_census"].values()) == n


# 7 — share law (1dp, disclosed rounding, never normalized)
def test_pin08_share_law():
    e = env_of(doc())
    n = e["n_records"]
    for c in e["clusters"]:
        assert c["share_pct"] == round(c["count"] / n * 100, 1)
    total = round(sum(c["share_pct"] for c in e["clusters"]), 1)
    assert total == 99.9  # rounding disclosed, not forced to 100


# 8 — severity column order fixed high>med>low
def test_pin09_severity_order():
    h = html_of(doc())
    i = [h.index(f'<th scope="col" class="num">{s}</th>')
         for s in ("High", "Med", "Low")]
    assert i == sorted(i)


# 9 — data-embed: no stray </script>, JSON round-trips
def test_pin10_data_embed():
    h = html_of(doc())
    assert h.count("</script>") == 2  # data element + JS element only
    start = h.index('id="efcb-data">') + len('id="efcb-data">')
    payload = h[start:h.index("</script>", start)].replace("<\\/", "</")
    data = json.loads(payload)
    assert data["records"][2]["detail"].startswith("Answers 'revenue grew'")
    assert "</script><b>&" in data["records"][2]["detail"]


# 10 — HTML escape exactly once (title bait)
def test_pin11_escape_once():
    h = html_of(doc())
    assert "<title>Grounding Failure Explorer &lt;demo &amp; drilldown&gt;</title>" in h
    assert h.count("&lt;demo") == 2 and "<demo" not in h  # title tag + h1


# 11 — zero CDN
def test_pin12_zero_cdn():
    h = html_of(doc())
    for bad in ("<link", "src=", "@import", "http"):
        assert bad not in h, bad


# 12 — status line law
def test_pin13_status_law():
    h = html_of(doc())
    assert '<p id="efcb-status" aria-live="polite">9 of 9 records shown</p>' in h


# 13 — facets: ids, legends, all checked, first-appearance order
def test_pin14_facets():
    h = html_of(doc())
    assert 'id="efcb-facet-model"><legend>Model</legend>' in h
    assert 'id="efcb-facet-failure_class"><legend>Failure class</legend>' in h
    assert 'id="efcb-facet-severity"><legend>Severity</legend>' in h
    assert h.count('type="checkbox"') == 3 + 4 + 3
    assert h.count('value="qwen3-vl-7b" checked') == 1
    assert h.count(" checked") == 10  # every facet checkbox default-checked
    mi = [h.index(f'value="{m}"') for m in
          ("qwen3-vl-7b", "glm-5.3-flash", "kimi-k3")]
    assert mi == sorted(mi)
    si = [h.index(f'value="{s}"') for s in ("high", "med", "low")]
    assert si == sorted(si)


# 14 — keyboard law
def test_pin15_keyboard_law():
    h = html_of(doc())
    assert 'tabIndex=(i===0)?0:-1' in h
    for key in ("ArrowDown", "ArrowUp", "Home", "End", '"Enter"', '" "'):
        assert key in h
    assert [h.index(f'data-i="{i}"') for i in range(9)] == \
        sorted(h.index(f'data-i="{i}"') for i in range(9))


# 15 — a11y: captions + scopes
def test_pin16_a11y_scopes():
    h = html_of(doc())
    assert h.count("<caption>") == 2
    assert h.count('scope="col"') == 12
    assert h.count('scope="row"') == 13  # 4 class cells + 9 id cells
    assert '<html lang="en">' in h and 'charset="utf-8"' in h


# 16 — preview truncation + hidden detail rows
def test_pin17_preview_and_detail():
    h = html_of(doc())
    assert "labels.&lt;/scri…" in h  # 60-char truncation of f-003 detail
    assert h.count('class="efcb-detail" hidden') == 9
    assert h.count('colspan="6"') == 9
    assert "cue: y-axis" in h and h.count("&middot; cue:") == 7  # f-002/f-008 empty cue


# 17 — --out law
def test_pin18_out_law(tmp_path):
    r = run(str(EXAMPLE), "--out", str(tmp_path))
    assert r.returncode == 0 and r.stdout == ""
    assert "wrote" in r.stderr and "explorer.html" in r.stderr
    f = tmp_path / "explorer.html"
    assert f.read_bytes() == run(str(EXAMPLE)).stdout.encode()
    assert not list(tmp_path.glob("*.tmp-efcb"))


# 18 — --json law (envelope only; pure JSON on stdout)
def test_pin19_json_law():
    r = run(str(EXAMPLE), "--json")
    e = json.loads(r.stdout)
    assert e["schema"] == efcb.SCHEMA and e["mode"] == "explicit"
    assert e["n_records"] == 9
    assert e["html_bytes"] == len(run(str(EXAMPLE)).stdout.encode())
    r2 = run(str(EXAMPLE), "--out", "/tmp/efcb_j", "--json", "--quiet")
    assert json.loads(r2.stdout)["n_records"] == 9
    assert r2.stderr == ""


# 19 — determinism + no /home leak
def test_pin20_determinism():
    a, b = run(str(EXAMPLE)).stdout, run(str(EXAMPLE)).stdout
    assert a == b and "/home" not in a
    assert "deterministic output" in a and efcb.SCHEMA in a


# 20 — rc2 kinds: bad_json + missing file
def test_pin21_rc2_kinds(tmp_path):
    junk = tmp_path / "junk.json"
    junk.write_text("{oops")
    assert run(str(junk)).returncode == 2
    r = run(str(tmp_path / "nope.json"))
    assert r.returncode == 2 and "no such file" in r.stderr


# 21 — synthetic envelope mode
def test_pin22_synthetic_envelope():
    p = _tmp({"schema": efcb.SCHEMA, "seed": 1, "n_records": 4})
    e = json.loads(run(str(p), "--json").stdout)
    assert e["mode"] == "synthetic" and e["n_records"] == 4
    assert sum(c["count"] for c in e["clusters"]) == 4


# 22 — bad_version / bad_title gates
def test_pin23_meta_gates():
    assert "bad_version" in run(str(_tmp(doc(version=" ")))).stderr
    assert "bad_title" in run(str(_tmp(doc(title=3)))).stderr


# 23 — search facet law present in JS
def test_pin24_search_law():
    h = html_of(doc())
    assert 'id="efcb-q"' in h and 'addEventListener("input",render)' in h
    assert "toLowerCase()" in h and "facetPass" in h


def _tmp(d) -> Path:
    import tempfile
    fd, name = tempfile.mkstemp(suffix=".json")
    with open(fd, "w") as fh:
        json.dump(d, fh)
    return Path(name)
