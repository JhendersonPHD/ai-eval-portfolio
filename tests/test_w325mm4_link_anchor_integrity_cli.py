"""Pins for scripts/internal_link_anchor_integrity_cli.py (Wave 325).

Seven pins, each targeting a law the CLI claims. Every fixture is a tiny
``tmp_path`` site: no repo scan, no network, no writes outside tmp.

T1 ref authenticity: a ref-shaped pattern inside ``<script>`` rawtext or an
   HTML comment is a phantom advisory (A1), never a finding and never part
   of the true-ref count; the census reconciles
   ``regex_collector_refs - true_refs == phantom_refs`` exactly.
T2 directory laws: an ``href`` to a directory with no ``index.html`` is B4
   (W318-owned, reproduced), the same directory WITH an index is census-only
   ``dir_index_ok``, and a NON-href asset attr resolving to a directory is
   E1 — the row every incumbent misses because ``Path.exists()`` is True.
T3 resolution: a target present only under different case is E2 (never B1),
   and a percent-encoded ref resolves to the decoded file.
T4 fragment laws: a fragment whose target id exists ONLY as a rawtext
   literal is E3, a fragment with no such id at all is B3 (same-page and
   cross-page), and a fragment on a non-HTML asset is census-only.
T5 advisory filters: a JS url literal adjacent to ``+`` concatenation is
   skipped (counted in ``js_concat_skipped``), a real unresolved literal is
   A3; a ``data-*`` path that exists only at the repo root is A4, one that
   exists nowhere is A5, prose/command ``data-*`` payloads and the
   W100-pinned ``data-intro-src`` produce no row.
T6 exit-code ladder + determinism: rc 0 clean, rc 0 with advisories, rc 1
   with errors, rc 1 under ``--strict`` with advisories only, rc 2 usage
   (missing root, zero pages, output inside the scanned root), rc 3 banned
   tree with nothing read, and byte-identical md+json across runs.
T7 unclosed rawtext: a page whose ``<script>`` never closes still yields its
   phantom rows and the reconciliation still holds — the guard against
   CPython issue 86155 (``HTMLParser.close()`` dropping a cdata-mode buffer).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import internal_link_anchor_integrity_cli as cli  # noqa: E402


def _site(tmp_path: Path, pages: dict[str, str]) -> Path:
    root = tmp_path / "site"
    for name, body in pages.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


def _touch(root: Path, name: str, body: str = "x") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def _laws(rows: list[dict]) -> list[str]:
    return sorted(r["law"] for r in rows)


# --- T1 -------------------------------------------------------------------

def test_t1_phantom_refs_and_ids_are_advisories_not_refs(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<a href="real.html">r</a>\n'
            '<img src="img/ok.png" alt="a">\n'
            "<script>\n"
            "  var t = '<a href=\"oss-tools/\">x</a>';\n"
            "  var u = '<div id=\"ghost-id\"></div>';\n"
            "</script>\n"
            "<!-- <a href=\"commented.html\">c</a> -->\n"
            "</body></html>\n"
        ),
        "real.html": "<!doctype html><html><body><h1 id=\"here\">r</h1></body></html>\n",
    })
    _touch(root, "img/ok.png")

    payload = cli.audit_site(root)

    # The two real start-tag refs (index.html has no others); the script +
    # comment refs are phantoms.
    assert payload["true_refs"] == 2
    assert payload["phantom_refs"] == 2
    assert payload["regex_collector_refs"] - payload["true_refs"] == payload["phantom_refs"]
    assert payload["findings"] == []
    assert payload["law_counts"] == {law: 0 for law in cli.ERROR_LAWS}

    a1 = [a for a in payload["advisories"] if a["law"] == "A1"]
    assert sorted(a["value"] for a in a1) == ["commented.html", "oss-tools/"]
    assert sorted(a["kind"] for a in a1) == ["comment", "rawtext:script"]
    # A phantom id is counted, and it is NOT a resolvable anchor.
    assert [a["value"] for a in payload["advisories"] if a["law"] == "A2"] == ["ghost-id"]
    assert payload["true_ids"] == 1


# --- T2 -------------------------------------------------------------------

def test_t2_directory_targets(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<a href="no-index/">a</a>\n'
            '<a href="with-index/">b</a>\n'
            '<img src="no-index/" alt="dir as asset">\n'
            "</body></html>\n"
        ),
    })
    (root / "no-index").mkdir(parents=True)
    _touch(root, "no-index/README.md")
    (root / "with-index").mkdir(parents=True)
    _touch(root, "with-index/index.html")

    payload = cli.audit_site(root)

    rows = {(f["law"], f["attr"], f["value"]) for f in payload["findings"]}
    assert ("B4", "href", "no-index/") in rows
    assert ("E1", "src", "no-index/") in rows
    # A directory with an index is served: census, never a finding.
    assert ("B4", "href", "with-index/") not in rows
    assert payload["census"]["dir_index_ok"] == 1
    assert payload["law_counts"]["B4"] == 1
    assert payload["law_counts"]["E1"] == 1


# --- T3 -------------------------------------------------------------------

def test_t3_case_mismatch_and_percent_decoding(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<a href="ASSETS/Logo.PNG">case</a>\n'
            '<a href="docs/a%20b.html">encoded</a>\n'
            '<a href="docs/missing.html">gone</a>\n'
            "</body></html>\n"
        ),
        "docs/a b.html": "<!doctype html><html><body><h1>b</h1></body></html>\n",
    })
    _touch(root, "assets/logo.png")

    payload = cli.audit_site(root)

    by_value = {f["value"]: f for f in payload["findings"]}
    assert by_value["ASSETS/Logo.PNG"]["law"] == "E2"
    assert by_value["ASSETS/Logo.PNG"]["detail"] == "assets/logo.png"
    # Percent-encoded ref resolves after decoding: no row at all.
    assert "docs/a%20b.html" not in by_value
    # A genuinely absent target stays B1.
    assert by_value["docs/missing.html"]["law"] == "B1"
    assert _laws(payload["findings"]) == ["B1", "E2"]


# --- T4 -------------------------------------------------------------------

def test_t4_fragment_laws(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<h2 id="present">p</h2>\n'
            '<a href="#present">ok</a>\n'
            '<a href="#absent">same-page broken</a>\n'
            '<a href="target.html#ghost">phantom only</a>\n'
            '<a href="target.html#never">cross-page broken</a>\n'
            '<img src="img/ok.png#frag" alt="media fragment">\n'
            "</body></html>\n"
        ),
        "target.html": (
            "<!doctype html><html><body>\n"
            '<h2 id="real">r</h2>\n'
            "<script>var t = '<span id=\"ghost\"></span>';</script>\n"
            "</body></html>\n"
        ),
    })
    _touch(root, "img/ok.png")

    payload = cli.audit_site(root)

    by_value = {f["value"]: f for f in payload["findings"]}
    assert by_value["target.html#ghost"]["law"] == "E3"
    assert by_value["#absent"]["law"] == "B3"
    assert by_value["#absent"]["kind"] == "same-page-missing-id"
    assert by_value["target.html#never"]["law"] == "B3"
    assert by_value["target.html#never"]["kind"] == "cross-page-missing-id"
    assert "#present" not in by_value
    assert payload["census"]["ok_fragment"] == 1
    # A fragment on a png is ignored by browsers: census, never a finding.
    assert payload["census"]["non_html_fragment_target"] == 1
    assert "img/ok.png#frag" not in by_value
    assert _laws(payload["findings"]) == ["B3", "B3", "E3"]


# --- T5 -------------------------------------------------------------------

def test_t5_advisory_filters(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            "<script>\n"
            "  var cfg = {src: 'missing-page.html', url: 'real.html' + slug};\n"
            "</script>\n"
            '<div data-cs-source="runs/live/results.json"></div>\n'
            '<div data-cs-source="runs/gone/results.json"></div>\n'
            '<div data-intro-src="media/pinned.mp4"></div>\n'
            '<div data-demand="287 strong-tier + 1,459 postings"></div>\n'
            '<div data-copy-cmd="grep -F \'37.05\' case-studies/x.md"></div>\n'
            "</body></html>\n"
        ),
        "real.html": "<!doctype html><html><body><h1>r</h1></body></html>\n",
    })
    _touch(tmp_path, "runs/live/results.json", "{}")

    payload = cli.audit_site(root)

    adv = payload["advisories"]
    a3 = [a for a in adv if a["law"] == "A3"]
    assert [a["value"] for a in a3] == ["missing-page.html"]
    assert payload["census"]["js_concat_skipped"] == 1

    a4 = [a for a in adv if a["law"] == "A4"]
    assert [a["value"] for a in a4] == ["runs/live/results.json"]
    a5 = [a for a in adv if a["law"] == "A5"]
    assert [a["value"] for a in a5] == ["runs/gone/results.json"]

    # Prose, shell one-liners and the W100-pinned attr produce no row.
    assert payload["census"]["data_attr_excluded_w100"] == 1
    assert not [a for a in adv if a["attr"] in ("data-demand", "data-copy-cmd",
                                                "data-intro-src")]
    assert payload["findings"] == []


# --- T6 -------------------------------------------------------------------

def test_t6_exit_code_ladder_and_determinism(tmp_path: Path, capsys) -> None:
    clean = _site(tmp_path / "clean", {
        "index.html": '<!doctype html><html><body><a href="p.html">p</a></body></html>\n',
        "p.html": "<!doctype html><html><body><h1>p</h1></body></html>\n",
    })
    advisory = _site(tmp_path / "advisory", {
        "index.html": (
            "<!doctype html><html><body>\n"
            "<script>var t = '<a href=\"x.html\">x</a>';</script>\n"
            "</body></html>\n"
        ),
    })
    broken = _site(tmp_path / "broken", {
        "index.html": '<!doctype html><html><body><a href="gone.html">g</a></body></html>\n',
    })

    assert cli.main(["--root", str(clean), "--quiet"]) == 0
    assert cli.main(["--root", str(advisory), "--quiet"]) == 0
    assert cli.main(["--root", str(advisory), "--quiet", "--strict"]) == 1
    assert cli.main(["--root", str(broken), "--quiet"]) == 1

    # rc 2: usage/IO — missing root, zero pages, output inside the scanned root.
    assert cli.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    empty = _site(tmp_path / "empty", {"index.txt": "not html\n"})
    assert cli.main(["--root", str(empty), "--quiet"]) == 2
    inside = clean / "report.md"
    assert cli.main(["--root", str(clean), "--quiet", "--out", str(inside)]) == 2
    assert not inside.exists()

    # rc 3: banned tree, nothing read.
    assert cli.main(["--root", "/home/jonathon/ZWork", "--quiet"]) == 3
    capsys.readouterr()

    # Determinism: identical payload and report across runs.
    out_md = tmp_path / "r1.md"
    out_json = tmp_path / "r1.json"
    out_md2 = tmp_path / "r2.md"
    out_json2 = tmp_path / "r2.json"
    for md, js in ((out_md, out_json), (out_md2, out_json2)):
        rc = cli.main(["--root", str(advisory), "--quiet",
                       "--out", str(md), "--json-out", str(js)])
        assert rc == 0
    assert out_md.read_bytes() == out_md2.read_bytes()
    assert out_json.read_bytes() == out_json2.read_bytes()
    assert json.loads(out_json.read_text())["schema"] == cli.SCHEMA


# --- T7 -------------------------------------------------------------------

def test_t7_unclosed_rawtext_is_still_collected(tmp_path: Path) -> None:
    """CPython 86155: HTMLParser.close() does not flush an unclosed cdata body.

    A page whose ``<script>`` never closes must still yield its phantom rows,
    and the reconciliation ``regex - true == phantom`` must hold — otherwise
    the census silently undercounts and a later wave trusts a wrong number.
    """
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<a href="real.html">r</a>\n'
            "<script>\n"
            "  var t = '<a href=\"never-closed.html\">x</a>';\n"
            "  var u = '<div id=\"dangling-id\"></div>';\n"
        ),
        "real.html": "<!doctype html><html><body><h1>r</h1></body></html>\n",
    })

    payload = cli.audit_site(root)

    assert payload["true_refs"] == 1
    assert payload["phantom_refs"] == 1
    assert payload["regex_collector_refs"] - payload["true_refs"] == payload["phantom_refs"]
    assert [a["value"] for a in payload["advisories"] if a["law"] == "A1"] == \
        ["never-closed.html"]
    assert [a["value"] for a in payload["advisories"] if a["law"] == "A2"] == \
        ["dangling-id"]
    assert payload["findings"] == []
