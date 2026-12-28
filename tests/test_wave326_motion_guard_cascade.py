"""W326 — motion_guard_cascade_cli.py offline tests (stdlib + pytest only).

Five tests, tmp_path fixtures only, no network, no shared-tree writes:
P1/P2/P3 law firing, the layer-order inversion that makes a guard lose,
vacuous/input/boundary exit codes, and advisory gating + determinism.
"""
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "motion_guard_cascade_cli.py"
sys.path.insert(0, str(SCRIPT.parent))
import motion_guard_cascade_cli as tool  # noqa: E402


def run(tmp_path: Path, *files, extra=()):
    for name, body in files:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    out = tmp_path / "report.json"
    argv = ["--root", str(tmp_path), "--json-out", str(out), "--quiet", *extra]
    rc = tool.main(argv)
    payload = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    return rc, payload


def test_p1_no_guard_and_p2_important_base(tmp_path):
    rc, d = run(tmp_path,
                ("raw.css", ".card{transition:transform 1s}\n.modal{animation:pop .5s}\n"),
                ("imp.css", ".fade{transition:opacity 1s !important}\n"
                            "@media (prefers-reduced-motion: reduce){.fade{transition:none}}\n"))
    assert rc == 1
    laws = {(f["law"], Path(f["file"]).name) for f in d["findings"]}
    assert ("P1", "raw.css") in laws                      # zero reduce scopes
    assert ("P2", "imp.css") in laws                      # !important base beats plain stop
    # P1 is one row per file, not per declaration
    assert sum(1 for f in d["findings"] if f["law"] == "P1") == 1
    assert d["census"]["motion_starts"] == 2 + 1
    assert d["census"]["reduce_scope_decls"] == 1


def test_p3_layer_order_inversion(tmp_path):
    # base in the LATER-declared layer outranks the earlier guard -> stop loses
    bad = "@layer guard, content;\n@layer content{.card{transition:transform 1s}}\n" \
          "@layer guard{@media (prefers-reduced-motion: reduce){.card{transition:none}}}\n"
    # flipped declaration order: guard is the later layer -> guard wins
    good = "@layer content, guard;\n@layer content{.card{transition:transform 1s}}\n" \
           "@layer guard{@media (prefers-reduced-motion: reduce){.card{transition:none}}}\n"
    rc, d = run(tmp_path, ("bad.css", bad))
    assert rc == 1
    p3 = [f for f in d["findings"] if f["law"] == "P3"]
    assert len(p3) == 1 and p3[0]["reason"] == "layer_order"
    assert p3[0]["stop_line"] == 3
    rc2, d2 = run(tmp_path / "g", ("good.css", good))
    assert rc2 == 0 and d2["counts"]["P3"] == 0           # flipped order wins


def test_layerless_beats_layered_and_specificity(tmp_path):
    # a layerless normal base = the LAST layer: no in-layer guard can beat it
    rc, d = run(tmp_path,
                ("l.css", ".a.b{transition:opacity 1s}\n@layer guard{"
                          "@media (prefers-reduced-motion: reduce){.a.b{transition:none}}}\n"))
    assert rc == 1
    p3 = [f for f in d["findings"] if f["law"] == "P3"]
    assert len(p3) == 1 and p3[0]["reason"] == "layer_order"
    # higher-specificity layerless stop wins the same-layer contest
    rc2, d2 = run(tmp_path / "s",
                  ("s.css", ".x{animation:spin 2s}\n"
                            "@media (prefers-reduced-motion: reduce){.x.y{animation:none}}\n"))
    assert rc2 == 0 and d2["counts"]["P3"] == 0


def test_exit_codes_and_boundary(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    rc, _ = run(empty)
    assert rc == 2                                          # vacuous run never green
    good = tmp_path / "g"
    rc, _ = run(good, ("a.css", ".c{transition:all 1s}\n"
                                 "@media (prefers-reduced-motion: reduce){.c{transition:none}}\n"),
                extra=["--top", "0"])
    assert rc == 2                                          # bad knob
    import subprocess
    p = subprocess.run([sys.executable, str(SCRIPT), "--root",
                        "/home/jonathon/Z" + "Work"],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert "Z" + "Work" not in p.stderr                     # path never echoed
    p2 = subprocess.run([sys.executable, str(SCRIPT), "--root", str(tmp_path),
                         "--file", str(tmp_path / "nope.css")],
                        capture_output=True, text=True)
    assert p2.returncode == 2


def test_advisory_only_rc0_then_strict_rc1_and_determinism(tmp_path):
    html = ("<html><head><style>.c{transition:opacity 1s}\n"
            "@media (prefers-reduced-motion: reduce){.c{transition:none}}</style>"
            "</head><body><div style=\"animation:spin 2s\">x</div></body></html>\n")
    rc, d = run(tmp_path, ("page.html", html))
    assert rc == 0 and d["counts"]["A1"] == 1 and d["counts"]["P1"] == 0
    assert d["census"]["inline_motion"] == 1
    rc2, d2 = run(tmp_path, ("page.html", html), extra=["--strict-advisories"])
    assert rc2 == 1 and d2["counts"]["A1"] == 1
    a = run(tmp_path / "z", ("page.html", html))
    b = run(tmp_path / "z", ("page.html", html))
    assert json.dumps(a[1], sort_keys=True) == json.dumps(b[1], sort_keys=True)
