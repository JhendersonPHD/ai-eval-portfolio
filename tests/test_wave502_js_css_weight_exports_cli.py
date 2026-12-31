"""Wave 502 offline tests for scripts/js_css_weight_exports_cli.py.

tmp_path fixtures only; no network, no clock. Laws pinned: E1 window-export
deadness (dot/bracket/globalThis forms, read-only refs, same-file
multi-decl, consumption from inline HTML script), E2 ESM deadness (named,
bare-specifier conservatism, rename, default, path-resolves-elsewhere),
W1 opt-in ceiling on js AND css, A1 advisory triad (dead / consumed /
ambiguous / ESM-exempt), CSS weight-only ledger, rc matrix 0/1/2/3,
determinism, census arithmetic, node_modules pruning.
"""

import json
import subprocess
import sys
from pathlib import Path


CLI = Path(__file__).resolve().parents[1] / "scripts" / "js_css_weight_exports_cli.py"


def run_cli(args, cwd=None):
    return subprocess.run([sys.executable, str(CLI)] + args,
                          capture_output=True, text=True, cwd=cwd)


def mk(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def load_json(root: Path, extra=()) -> dict:
    out = root.parent / "rep.json"
    r = run_cli(["--root", str(root), "--json-out", str(out)] + list(extra))
    assert r.returncode in (0, 1), r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- E1

def test_e1_dead_window_export_and_healthy_join(tmp_path):
    site = tmp_path / "site"
    mk(site, "dead.js",
       "window.__GARBAGE__ = Object.freeze({\"rows\": [1,2,3]});\n")
    mk(site, "island.js",
       "window.__LIVE__ = {init: 1};\n")
    mk(site, "page.html",
       "<script src='island.js'></script>\n"
       "<script>if (window.__LIVE__) window.__LIVE__.init();</script>\n")
    rep = load_json(site)
    e1 = [f for f in rep["findings"] if f["law"] == "E1"]
    assert [f["name"] for f in e1] == ["__GARBAGE__"]
    assert e1[0]["file"] == "dead.js"
    assert e1[0]["line"] == 1
    assert "raw_bytes=" in e1[0]["detail"]


def test_e1_bracket_and_globalthis_forms_single_row_per_name(tmp_path):
    site = tmp_path / "site"
    mk(site, "a.js",
       'window["__BR__"] = {x:1};\n'
       'window["__BR__"] = {x:2};\n'
       "globalThis.__GT__ = [1];\n"
       "var v = window.__READONLY__ === undefined;\n")  # read, not assign
    rep = load_json(site)
    names = sorted(f["name"] for f in rep["findings"] if f["law"] == "E1")
    assert names == ["__BR__", "__GT__"]  # deduped; readonly never E1


def test_e1_consumption_from_other_js_counts(tmp_path):
    site = tmp_path / "site"
    mk(site, "data.js", "window.__DATA__ = {rows: []};\n")
    mk(site, "view.js", "var d = window.__DATA__.rows;\n")
    rep = load_json(site)
    assert [f for f in rep["findings"] if f["law"] == "E1"] == []


# ---------------------------------------------------------------- E2

def test_e2_named_export_consumed_vs_dead(tmp_path):
    site = tmp_path / "site"
    mk(site, "lib.js",
       "export const used = 1;\nexport const dead = 2;\n")
    mk(site, "app.js", "import { used } from './lib.js';\n")
    rep = load_json(site)
    e2 = [f for f in rep["findings"] if f["law"] == "E2"]
    assert [f["name"] for f in e2] == ["dead"]


def test_e2_extensionless_and_bare_specifier(tmp_path):
    site = tmp_path / "site"
    mk(site, "lib.js", "export function helper() {}\nexport const pkg = 1;\n")
    mk(site, "app.js", "import { helper } from './lib';\n")   # rel resolves
    mk(site, "other.js", "import { pkg } from 'lodash';\n")   # bare: conservative
    rep = load_json(site)
    assert [f for f in rep["findings"] if f["law"] == "E2"] == []


def test_e2_rename_and_default(tmp_path):
    site = tmp_path / "site"
    mk(site, "mod.js",
       "const internal = 1;\nexport { internal as publicName };\n"
       "export default function main() {}\n")
    mk(site, "use.js", "import main from './mod.js';\n")  # default consumed
    rep = load_json(site)
    e2 = [f for f in rep["findings"] if f["law"] == "E2"]
    assert [f["name"] for f in e2] == ["publicName"]


def test_e2_path_resolves_elsewhere_stays_dead(tmp_path):
    site = tmp_path / "site"
    mk(site, "a.js", "export const thing = 1;\n")
    mk(site, "b.js", "export const other = 2;\n")
    mk(site, "c.js", "import { thing } from './b.js';\n")  # wrong file
    rep = load_json(site)
    e2 = {f["name"] for f in rep["findings"] if f["law"] == "E2"}
    assert "thing" in e2 and "other" in e2


# ---------------------------------------------------------------- W1

def test_w1_opt_in_ceiling_covers_js_and_css(tmp_path):
    site = tmp_path / "site"
    mk(site, "big.js", "window.__X__ = " + json.dumps({"p": "q" * 3000}) + ";\n")
    mk(site, "big.css", "/* " + "y" * 3000 + " */\n")
    rep = load_json(site)  # default: W1 off
    assert [f for f in rep["findings"] if f["law"] == "W1"] == []
    rep = load_json(site, extra=("--max-raw-kb", "2"))
    w1 = sorted(f["file"] for f in rep["findings"] if f["law"] == "W1")
    assert w1 == ["big.css", "big.js"]


def test_css_never_gets_export_laws(tmp_path):
    site = tmp_path / "site"
    mk(site, "s.css", ".a { color: red; }\n")  # tokens that look like decls
    rep = load_json(site)
    assert [f for f in rep["findings"] if f["file"] == "s.css"] == []
    assert [f for f in rep["advisories"] if f["file"] == "s.css"] == []
    css_rows = [r for r in rep["ledger"] if r["kind"] == "css"]
    assert len(css_rows) == 1


# ---------------------------------------------------------------- A1

def test_a1_dead_classic_binding_and_consumed_sibling(tmp_path):
    site = tmp_path / "site"
    mk(site, "lab.js",
       "function orphanHelper() { return 1; }\n"
       "function shared() { return 2; }\n"
       "window.__USE__ = 1;\n")
    mk(site, "page.html",
       "<script src='lab.js'></script><script>shared();</script>")
    rep = load_json(site)
    a1 = [f for f in rep["advisories"] if f["law"] == "A1"]
    assert [f["name"] for f in a1] == ["orphanHelper"]


def test_a1_ambiguous_shared_name_skipped(tmp_path):
    site = tmp_path / "site"
    mk(site, "x.js", "function helper() { return 1; }\nwindow.__X__ = 1;\n")
    mk(site, "y.js", "function helper() { return 2; }\nwindow.__Y__ = 1;\n")
    rep = load_json(site)
    assert [f for f in rep["advisories"] if f["name"] == "helper"] == []
    assert rep["census"]["ambiguous_shared_names"] == 1


def test_a1_esm_file_exempt_from_classic_advisory(tmp_path):
    site = tmp_path / "site"
    mk(site, "m.js", "export const a = 1;\nfunction unusedLocal() {}\n")
    rep = load_json(site)
    assert [f for f in rep["advisories"] if f["file"] == "m.js"] == []


# ---------------------------------------------------------------- rc / cli

def test_rc_matrix(tmp_path):
    good = tmp_path / "good"
    mk(good, "app.js", "var ok = 1; window.__OK__ = 1;\n")
    mk(good, "page.html", "<script>window.__OK__ = 2; ok();</script>\n")
    assert run_cli(["--root", str(good)]).returncode == 0

    bad = tmp_path / "bad"
    mk(bad, "d.js", "window.__DEAD__ = 1;\n")
    assert run_cli(["--root", str(bad)]).returncode == 1

    adv = tmp_path / "adv"
    mk(adv, "d.js", "function unusedThing() {}\n")
    assert run_cli(["--root", str(adv)]).returncode == 0
    assert run_cli(["--root", str(adv), "--strict-advisories"]).returncode == 1

    assert run_cli(["--root", str(tmp_path / "nope")]).returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run_cli(["--root", str(empty)]).returncode == 2
    assert run_cli(["--root", str(good), "--max-raw-kb", "-5"]).returncode == 2
    assert run_cli(["--root", str(good), "--md-out",
                    str(good / "out.md")]).returncode == 2

    banned = tmp_path / "ZWork" / "site"
    mk(banned, "a.js", "window.__Q__ = 1;\n")
    assert run_cli(["--root", str(banned)]).returncode == 3


def test_read_only_and_determinism(tmp_path):
    site = tmp_path / "site"
    mk(site, "dead.js", "window.__D__ = {a: 1};\n")
    mk(site, "page.html", "<script src='dead.js'></script>\n")
    before = {p: (p.stat().st_mtime_ns, p.read_bytes())
              for p in site.rglob("*")}
    j1 = site.parent / "r1.json"
    j2 = site.parent / "r2.json"
    assert run_cli(["--root", str(site), "--json-out", str(j1)]).returncode == 1
    assert run_cli(["--root", str(site), "--json-out", str(j2)]).returncode == 1
    assert j1.read_bytes() == j2.read_bytes()
    for p in site.rglob("*"):
        assert (p.stat().st_mtime_ns, p.read_bytes()) == before[p]


def test_census_arithmetic_and_low_compressibility(tmp_path):
    site = tmp_path / "site"
    import base64
    import random
    rnd = random.Random(502)
    raw = bytes(rnd.randrange(256) for _ in range(20000))
    blob = base64.b64encode(raw).decode()  # measured deflate-9 ratio ~0.75
    mk(site, "blob.js", f'window.__BLOB__ = "{blob}";\n')
    mk(site, "dead.js", "window.__DEAD__ = 1;\n")
    rep = load_json(site)
    c = rep["census"]
    assert c["js_assets"] == 2 and c["css_assets"] == 0
    assert c["total_raw_bytes"] == sum(r["raw_bytes"] for r in rep["ledger"])
    assert c["reclaimable_raw_bytes"] == c["total_raw_bytes"]  # both dead
    assert c["dead_export_files"] == 2
    blob_row = next(r for r in rep["ledger"] if r["file"] == "blob.js")
    assert blob_row["low_compressibility"] is True
    assert c["low_compressibility_files"] == 1
    assert rep["top_by_raw"][0] == "blob.js"  # sorted by raw desc


def test_node_modules_pruned_and_schema(tmp_path):
    site = tmp_path / "site"
    mk(site, "node_modules/pkg/index.js", "window.__NM__ = 1;\n")
    mk(site, "app.js", "var a = 1;\n")
    rep = load_json(site)
    assert all(r["file"] != "node_modules/pkg/index.js" for r in rep["ledger"])
    assert rep["schema"] == "l3-portfolio/js-css-weight-exports/v1"
    files = {r["file"] for r in rep["ledger"]}
    assert files == {"app.js"}


def test_subprocess_md_out_renders(tmp_path):
    site = tmp_path / "site"
    mk(site, "dead.js", "window.__DEAD__ = 1;\n")
    md = tmp_path / "rep.md"
    r = run_cli(["--root", str(site), "--md-out", str(md)])
    assert r.returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "## ERROR findings (1)" in text
    assert "`__DEAD__`" in text
    assert "dead-export carrier" in text
