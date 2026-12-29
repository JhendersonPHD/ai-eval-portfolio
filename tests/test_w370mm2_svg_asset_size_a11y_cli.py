#!/usr/bin/env python3
"""W370 mm2 — offline tests for scripts/svg_asset_size_a11y_cli.py.

Pure tmp_path fixtures, no network, no clock, no RNG. Six tests:
  1. every law joins on one hand-built manifest (fired == LAW_ORDER) and
     findings sort law-major
  2. clean manifest -> rc 0; a thin-name advisory stays rc 0 until
     --strict-advisories flips it to rc 1; two identical invocations are
     byte-identical JSON
  3. input-law matrix: no assets, both/neither of svg+file, file ref
     escaping the manifest dir, missing file, no <svg> root, bad
     budget_bytes, bad knobs, non-JSON manifest
  4. boundary rc 3: protected tree (literal assembled at runtime; the path
     must NEVER reach stderr), RFC1918 in a manifest path segment, banned
     word in asset content with the token redacted
  5. unit probes: parse_dim units, parse_viewbox shape/finiteness,
     scan_titles nesting + skip, text_of_id root-id, data_uri_payload
  6. per-asset budget overrides the global knob; the gzip budget catches an
     asset that fits raw but not on the wire (the axis no sibling owns)
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "svg_asset_size_a11y_cli.py"

sys.path.insert(0, str(CLI.parent))
import svg_asset_size_a11y_cli as sa  # noqa: E402

def high_entropy_paths(n: int) -> str:
    """Deterministic LCG path data: compresses poorly, so the raw and gzip
    budgets can fail independently (the axis no sibling tool owns)."""
    out, x = [], 1
    for i in range(n):
        x = (x * 1103515245 + 12345) % (2 ** 31)
        y = (x * 22695477) % (2 ** 24)
        z = (x * 97 + i * 131) % (2 ** 20)
        out.append(f"<path d='M{x / 2**31 * 64:.6f} {y / 2**24 * 32:.6f}"
                   f"L{z / 2**20 * 64:.6f} {(y ^ x) % 2**19 / 2**19 * 32:.6f}'/>")
    return "".join(out)


HEAD = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 32' "
        "width='64px' height='32px'>")


ALL_LAWS = {
    "schema": "svg-asset-manifest/v1",
    "assets": [
        {"name": "g1", "svg": "<svg><title>Plain chart</title><rect "
                              "width='10' height='10'/></svg>"},
        {"name": "g2", "svg": "<svg viewBox='0 0 forty b'>x</svg>"},
        {"name": "g3", "svg": "<svg viewBox='0 0 64 32' width='0px' "
                              "height='0px'><title>Ghost box</title></svg>"},
        {"name": "g4", "svg": "<svg viewBox='0 0 64 32' width='64' "
                              "height='32'><title>Unitless banner</title>"
                              "</svg>"},
        {"name": "g5", "svg": "<svg viewBox='0 0 64 32' width='100px' "
                              "height='60px'><title>Stretched badge</title>"
                              "</svg>"},
        {"name": "n1", "svg": "<svg viewBox='0 0 24 24'><path d='M2 2z'/>"
                              "</svg>"},
        {"name": "n2", "svg": "<svg viewBox='0 0 24 24'><title>   </title>"
                              "</svg>"},
        {"name": "n3", "svg": "<svg viewBox='0 0 24 24' aria-labelledby="
                              "'ghost'><title>Ignored</title></svg>"},
        {"name": "d4", "svg": "<svg id='selfy' viewBox='0 0 24 24' "
                              "aria-labelledby='selfy'><rect width='4' "
                              "height='4'/></svg>"},
        {"name": "d1", "decorative": True,
         "svg": "<svg viewBox='0 0 24 24'><title>Spar</title></svg>"},
        {"name": "d2", "svg": HEAD + "<image href='data:image/png;base64,"
                  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
                  "2mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='/><title>Photo"
                  "</title></svg>"},
        {"name": "s123", "svg": HEAD
                              + "<title>Scattered noise series</title>"
                              + high_entropy_paths(900) + "</svg>"},
        {"name": "d3", "svg": HEAD + "<path d='M1 1l%d %d'/>" % (900, 900)
                          + "<title>q</title></svg>", "budget_bytes": 120},
    ],
}

CLEAN = {"schema": "svg-asset-manifest/v1", "assets": [
    {"name": "ok", "svg": HEAD + "<title>Quarterly revenue by region</title>"
                                 "<path d='M2 2h60v28z'/></svg>"},
    {"name": "hidden", "svg": "<svg viewBox='0 0 8 8' aria-hidden='true'>"
                              "<path d='M1 1h6v6z'/></svg>"},
    {"name": "presentational", "svg": "<svg viewBox='0 0 8 8' role='none'>"
                                      "<path d='M1 1h6v6z'/></svg>"},
    {"name": "nested-title", "svg": HEAD + "<title>Layered diagram</title>"
                              "<svg viewBox='0 0 8 8'><title>inner</title>"
                              "</svg></svg>"},
]}


def run(tmp: Path, manifest: dict, *extra: str) -> subprocess.CompletedProcess:
    f = tmp / "manifest.json"
    f.write_text(json.dumps(manifest), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(CLI), "--file", str(f), *extra],
        capture_output=True, text=True)


def report_of(tmp: Path, manifest: dict, *extra: str) -> dict:
    j = tmp / "out.json"
    proc = run(tmp, manifest, "--json-out", str(j), *extra)
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(j.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ 1

def test_every_law_joins_on_one_manifest(tmp_path):
    rep = report_of(tmp_path, ALL_LAWS)
    fired = [f["law"] for f in rep["findings"]]
    assert set(fired) == set(sa.LAW_ORDER), sorted(set(sa.LAW_ORDER) - set(fired))
    assert rep["exit"] == 1
    assert rep["by_law"]["N1"] == 2          # n1 unnamed + g2 unnamed
    assert rep["counts"]["errors"] == sum(rep["by_law"][l] for l in
                                          sa.LAW_ORDER
                                          if sa.LAW_SEVERITY[l] == "error")
    # law-major sort, asset within law
    order = {l: i for i, l in enumerate(sa.LAW_ORDER)}
    keys = [(order[f["law"]], f["asset"]) for f in rep["findings"]]
    assert keys == sorted(keys)
    # the size-vs-name join fired on the big asset, not the small ones
    d3 = [f for f in rep["findings"] if f["law"] == "D3"]
    assert {f["asset"] for f in d3} == {"d3"}
    assert rep["per_asset"]["d1"]["name_source"] == "title"
    assert rep["per_asset"]["n3"]["name_source"] == "labelledby"
    assert rep["census"]["bytes_gzip_total"] < rep["census"]["bytes_raw_total"]


# ------------------------------------------------------------------ 2

def test_clean_manifest_and_strict_flip(tmp_path):
    rep = report_of(tmp_path, CLEAN)
    assert rep["exit"] == 0 and rep["counts"]["errors"] == 0, rep["findings"]
    # nested <svg> title is counted, never convicted
    assert rep["census"]["titles_nested"] == 1
    assert rep["census"]["titles_root_level"] == 2  # ok + nested-title
    assert rep["per_asset"]["nested-title"]["name_source"] == "title"

    # a thin name on a large-ish asset is advisory-only at rc 0
    thin = {"schema": "svg-asset-manifest/v1", "assets": [
        {"name": "big", "budget_bytes": 700,
         "svg": HEAD + "<title>q</title><path d='M1 1" + "l2 3" * 60 +
                       "'/></svg>"}]}
    proc = run(tmp_path, thin)
    assert proc.returncode == 0, proc.stderr
    proc = run(tmp_path, thin, "--strict-advisories")
    assert proc.returncode == 1, proc.stdout

    # determinism: two identical invocations are byte-identical
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    run(tmp_path, ALL_LAWS, "--json-out", str(a))
    run(tmp_path, ALL_LAWS, "--json-out", str(b))
    assert a.read_bytes() == b.read_bytes()


# ------------------------------------------------------------------ 3

def test_input_law_matrix(tmp_path):
    bad = [
        ({"schema": "svg-asset-manifest/v1", "assets": []}, "no assets"),
        ({"schema": "svg-asset-manifest/v1"}, "no assets key"),
        ({"assets": [{"name": "x", "svg": "<svg/>", "file": "a.svg"}]},
         "both svg and file"),
        ({"assets": [{"name": "x"}]}, "neither svg nor file"),
        ({"assets": [{"svg": "<svg/>"}]}, "asset without a name"),
        ({"assets": [{"name": "x", "svg": "<div/>"}]}, "no svg root"),
        ({"assets": [{"name": "x", "svg": "<svg/>", "budget_bytes": 0}]},
         "budget_bytes zero"),
        ({"assets": [{"name": "x", "svg": "<svg/>",
                      "budget_bytes": "4096"}]}, "budget_bytes string"),
    ]
    for doc, why in bad:
        proc = run(tmp_path, doc)
        assert proc.returncode == 2, (why, proc.stdout, proc.stderr)
    # file reference escaping the manifest directory
    esc = {"schema": "svg-asset-manifest/v1",
           "assets": [{"name": "e", "file": "../outside.svg"}]}
    assert run(tmp_path, esc).returncode == 2
    # file reference that simply does not exist
    missing = {"schema": "svg-asset-manifest/v1",
               "assets": [{"name": "m", "file": "nope.svg"}]}
    assert run(tmp_path, missing).returncode == 2
    # duplicate asset names
    dup = {"schema": "svg-asset-manifest/v1",
           "assets": [{"name": "d", "svg": "<svg/>"},
                      {"name": "d", "svg": "<svg/>"}]}
    assert run(tmp_path, dup).returncode == 2
    # not JSON
    f = tmp_path / "spec.json"
    f.write_text("{not json", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 2
    # bad knobs
    good = tmp_path / "manifest.json"
    good.write_text(json.dumps(CLEAN), encoding="utf-8")
    for extra in (["--max-bytes", "0"], ["--max-gzip-bytes", "-1"],
                  ["--aspect-tol", "-0.5"], ["--min-title-len", "-2"]):
        proc = subprocess.run([sys.executable, str(CLI), "--file",
                               str(good), *extra],
                              capture_output=True, text=True)
        assert proc.returncode == 2, extra
    # missing file argument
    proc = subprocess.run([sys.executable, str(CLI)],
                          capture_output=True, text=True)
    assert proc.returncode == 2


# ------------------------------------------------------------------ 4

def test_boundary_refusals(tmp_path):
    protected = "/home/jonathon/" + "ZWork/leak.json"
    proc = subprocess.run([sys.executable, str(CLI), "--file", protected],
                          capture_output=True, text=True)
    assert proc.returncode == 3
    assert "ZWork" not in proc.stderr, proc.stderr   # name never echoed

    lan_dir = tmp_path / ("192.168" + ".1.20")
    lan_dir.mkdir()
    fp = lan_dir / "manifest.json"
    fp.write_text(json.dumps(CLEAN), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(fp)],
                          capture_output=True, text=True)
    assert proc.returncode == 3
    assert "192.168" not in proc.stderr, proc.stderr

    # banned token in asset CONTENT -> rc 3, token redacted in message
    sfw = {"schema": "svg-asset-manifest/v1", "assets": [
        {"name": "x", "svg": HEAD + "<title>an" + "al chart</title></svg>"}]}
    proc = run(tmp_path, sfw)
    assert proc.returncode == 3, proc.stdout
    assert "an" + "al" not in proc.stderr, proc.stderr
    assert "[redacted]" in proc.stderr

    # a near-miss word is NOT a hit (whole-word rule)
    ok = {"schema": "svg-asset-manifest/v1", "assets": [
        {"name": "y", "svg": HEAD + "<title>Annual review</title></svg>"}]}
    assert run(tmp_path, ok).returncode == 0


# ------------------------------------------------------------------ 5

def test_unit_probes():
    assert sa.parse_dim("12px") == (12.0, "px")
    assert sa.parse_dim("50%") == (50.0, "%")
    assert sa.parse_dim("64") == (64.0, "none")
    assert sa.parse_dim(None) == (None, "absent")
    assert sa.parse_dim("wide") == (None, "bad")
    assert sa.parse_viewbox("0 0 64 32") == [0.0, 0.0, 64.0, 32.0]
    assert sa.parse_viewbox("0,0 , 64\t32") == [0.0, 0.0, 64.0, 32.0]
    assert sa.parse_viewbox("0 0 64") is None
    assert sa.parse_viewbox("0 0 inf 32") is None
    assert sa.parse_viewbox("0 0 nan 32") is None
    assert sa.parse_viewbox("0 0 forty b") is None
    # attrs_of case-folds viewBox
    a = sa.attrs_of("<svg viewBox='0 0 8 8' ariaLabelledBy='t'>")
    assert a["viewbox"] == "0 0 8 8" and "arialabelledby" in a
    # nesting: inner title is not root-level, skip past </title> is real
    tag, inner = sa.first_svg_root(
        "<svg viewBox='0 0 8 8'><title>Outer</title>"
        "<svg viewBox='0 0 4 4'><title>inner</title></svg>"
        "<title>Second</title></svg>")
    assert sa.scan_titles(inner) == [("Outer", True), ("inner", False),
                                     ("Second", True)]
    # a '>' inside a quoted attribute must not end the root tag
    tag2, _ = sa.first_svg_root("<svg viewBox='0 0 8 8' aria-label='a > "
                                "b'><rect/></svg>")
    assert "aria-label" in tag2
    # self-closing root has no children
    assert sa.first_svg_root("<svg viewBox='0 0 8 8'/>") == (
        "<svg viewBox='0 0 8 8'/>", "")
    # text_of_id finds an id on the ROOT element itself
    doc = "<svg id='r' viewBox='0 0 8 8'><title>Rooted</title></svg>"
    assert sa.text_of_id(doc, "r") == "Rooted"
    assert sa.text_of_id(doc, "missing") is None
    payload = sa.data_uri_payload("<image href='data:image/png;base64,"
                                  + "A" * 64 + "'/>")
    assert payload and payload.startswith("data:image/png")
    assert sa.data_uri_payload("<path/>") is None


# ------------------------------------------------------------------ 6

def test_budget_axes_are_independent(tmp_path):
    # per-asset budget_bytes beats --max-bytes in BOTH directions
    fill = "".join("<path d='M%d %dl%d %d'/>" % (i * 7 % 64, i * 11 % 32,
                                                i * 13 % 64, i * 17 % 32)
                   for i in range(160))
    asset = {"name": "b", "svg": HEAD + "<title>Bars across quarters</title>"
             + fill + "</svg>"}
    tight = {"schema": "svg-asset-manifest/v1",
             "assets": [dict(asset, budget_bytes=2000)]}
    rep = report_of(tmp_path, tight)
    assert [f["law"] for f in rep["findings"]] == ["S1"]
    loose = {"schema": "svg-asset-manifest/v1",
             "assets": [dict(asset, budget_bytes=40000)]}
    assert report_of(tmp_path, loose)["findings"] == []
    assert run(tmp_path, loose, "--max-bytes", "10").returncode == 0  # knob
    # ... is not consulted once budget_bytes is set
    # gzip axis fires alone: raw fits, the wire does not
    rep = report_of(tmp_path, {"schema": "svg-asset-manifest/v1",
                              "assets": [asset]},
                   "--max-bytes", "40000", "--max-gzip-bytes", "1")
    assert [f["law"] for f in rep["findings"]] == ["S2"]
    assert rep["findings"][0]["bytes_gzip"] > 1
