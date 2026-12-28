"""Wave 324 — portfolio_zindex_layer_map_cli: layer map, C1/C2 collisions, S1 clamp."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "portfolio_zindex_layer_map_cli.py"


def run_cli(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, check=False)


def css(tmp_path, name, text):
    (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_layer_map_and_cross_file_tier_collision(tmp_path):
    # Same literal tier 900 in two files on two selectors = C1; band census maps it.
    css(tmp_path, "a.css", ".nav { z-index: 900 } .foot { z-index: 10 }")
    css(tmp_path, "b.css", ".drawer { position: fixed; z-index: 900 }")
    out = tmp_path / "o.json"
    r = run_cli("--root", str(tmp_path), "--json-out", str(out))
    assert r.returncode == 1, r.stderr
    p = json.loads(out.read_text())
    assert p["schema"] == "l3-portfolio/portfolio-zindex-layer-map/v1"
    assert p["counts"]["C1"] == 1 and p["errors"] == 1
    f = [x for x in p["findings"] if x["law"] == "C1"][0]
    assert f["z"] == 900 and len(f["sites"]) == 3 - 1  # two literal decls (b has ctx)
    band900 = [b for b in p["bands"] if b["z"] == 900][0]
    assert band900["decls"] == 2 and band900["selectors"] == 2 and band900["files"] == 2


def test_selector_cascade_fork(tmp_path):
    # Same selector, base scope, two values: source order decides, not intent.
    css(tmp_path, "w.css", ".modal { z-index: 50 }\n@media (min-width: 900px) { .modal { z-index: 200 } }\n.modal { z-index: 40 }")
    r = run_cli("--root", str(tmp_path), "--json-out", str(tmp_path / "o.json"))
    p = json.loads((tmp_path / "o.json").read_text())
    assert r.returncode == 1
    assert p["counts"]["C2"] == 1
    f = [x for x in p["findings"] if x["law"] == "C2"][0]
    assert f["selector"] == ".modal" and f["z"] == 40  # min of {50, 40}; media scope excluded
    assert {s["line"] for s in f["sites"]} == {1, 3}


def test_context_clamp_high_tier(tmp_path):
    css(tmp_path, "s.css",
        ".hero { transform: translateY(0) }\n"
        ".hero .deco .pop > .badge { z-index: 2000 }\n"
        ".side { position: fixed; z-index: 1500 }")
    r = run_cli("--root", str(tmp_path), "--json-out", str(tmp_path / "o.json"))
    p = json.loads((tmp_path / "o.json").read_text())
    assert r.returncode == 1
    assert p["counts"]["S1"] == 1  # only .badge is clamped by .hero
    assert p["counts"]["A1"] == 1  # .hero has opacity/transform reason, z auto
    s1 = [x for x in p["findings"] if x["law"] == "S1"][0]
    assert s1["z"] == 2000 and s1["selector"] == ".hero .deco .pop > .badge"
    assert p["context_owners"] == 2  # .side (fixed) and .hero (transform)


def test_extreme_and_var_registry(tmp_path):
    # var token resolves; a 99999 value is extreme; token divergence is advisory.
    css(tmp_path, "v.css",
        ":root { --z-modal: 1200 }\n"
        ".card { z-index: var(--z-modal) }\n"
        ".war { z-index: 99999 }\n"
        "@media (min-width: 1px) { :root { --z-modal: 1300 } }")
    r = run_cli("--root", str(tmp_path), "--json-out", str(tmp_path / "o.json"))
    p = json.loads((tmp_path / "o.json").read_text())
    assert r.returncode == 1
    assert p["counts"]["X1"] == 1 and p["counts"]["A2"] == 1
    assert any(f["law"] == "X1" and f["z"] == 99999 for f in p["findings"])
    assert p["z_decls"] == 2 and p["resolved"] == 2 and p["files_scanned"] == 1
    a2 = [f for f in p["findings"] if f["law"] == "A2"][0]
    assert "--z-modal" in a2["detail"] and p["counts"]["C1"] == 0


def test_rc_boundaries(tmp_path):
    # no z-index -> 2; protected tree -> 3; clean tree -> 0; --json byte-stable.
    css(tmp_path, "plain.css", "body { color: red }")
    assert run_cli("--root", str(tmp_path)).returncode == 2
    assert run_cli("--root", "/home/jonathon/ZWork").returncode == 3
    assert run_cli("--root", str(tmp_path / "nope.css")).returncode == 2
    clean = css(tmp_path, "c.css", ".a { z-index: 1 }")
    assert run_cli("--root", str(clean / "c.css")).returncode == 0
    nested = css(tmp_path, "n.html", "<html><body><style>\n.x{opacity:.5}\n.x .y{z-index:5000}\n</style></body></html>")
    ra = run_cli("--root", str(nested), "--json-out", str(tmp_path / "a.json"))
    rb = run_cli("--root", str(nested), "--json-out", str(tmp_path / "b.json"))
    assert ra.returncode == rb.returncode == 1  # <style> parsed, S1 fires from html file
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()
