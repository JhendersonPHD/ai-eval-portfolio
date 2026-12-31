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


# --- T8 -------------------------------------------------------------------

def test_t8_same_origin_axis_is_opt_in_and_resolves(tmp_path: Path) -> None:
    """Absolute same-origin refs resolve only when an origin is passed.

    Without ``origin`` every absolute ref is skipped, so a renamed or deleted
    page behind a full URL is invisible; with it, the same ref becomes a real
    ref subject to B1/B3 while a foreign host stays skipped. ``true_refs``
    counts start-tag refs regardless of scheme, so the phantom reconciliation
    must hold in both modes.
    """
    host = "https://example.test"
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            f'<a href="{host}/real.html">ok</a>\n'
            f'<a href="{host}/gone.html">missing</a>\n'
            f'<a href="{host}/real.html#no-such-id">frag</a>\n'
            '<a href="https://other.test/elsewhere.html">foreign</a>\n'
            "</body></html>\n"
        ),
        "real.html": "<!doctype html><html><body><h1 id=\"here\">r</h1></body></html>\n",
    })

    off = cli.audit_site(root)
    assert off["findings"] == []
    assert off["skips"]["skip:https"] == 4
    assert "same_origin_refs" not in off["census"]

    on = cli.audit_site(root, origin=host)
    assert on["census"]["same_origin_refs"] == 3
    assert on["skips"] == {"skip:https": 1}
    assert on["true_refs"] == off["true_refs"]
    assert on["regex_collector_refs"] - on["true_refs"] == on["phantom_refs"]
    # The raw absolute URL is what the report shows, never the rewritten path.
    rows = {(f["law"], f["kind"]): f for f in on["findings"]}
    assert _laws(on["findings"]) == ["B1", "B3"]
    assert rows[("B1", "target-missing")]["value"] == f"{host}/gone.html"
    assert rows[("B1", "target-missing")]["detail"] == "/gone.html"
    assert rows[("B3", "cross-page-missing-id")]["detail"] == "real.html#no-such-id"


# --- T9 -------------------------------------------------------------------

def test_t9_origin_matching_boundaries(tmp_path: Path) -> None:
    """Host+port decide same-origin; scheme, case and a trailing slash do not.

    A ``www.`` host or a non-default port is a different site and must stay
    skipped, while ``http://``, ``//host`` and an upper-cased origin argument
    all mean the same site. Path laws apply unchanged through the absolute
    form: E2 for a case-only mismatch, E1 for a non-href attr on a directory,
    B4 for an href directory with no index, and census ``dir_index_ok`` for
    the origin root ``/``.
    """
    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<a href="https://example.test/real.html">ok</a>\n'
            '<a href="http://example.test/real.html">scheme</a>\n'
            '<a href="//example.test/real.html">proto-rel</a>\n'
            '<a href="https://EXAMPLE.TEST/real.html">host-case</a>\n'
            '<a href="https://example.test/Real.html">path-case</a>\n'
            '<a href="https://www.example.test/real.html">www</a>\n'
            '<a href="https://example.test:8443/real.html">port</a>\n'
            '<a href="https://example.test/">root</a>\n'
            '<a href="https://example.test/dir/">no-index</a>\n'
            '<img src="https://example.test/dir/" alt="a">\n'
            '<a href="https://example.test/real.html?q=1#here">query+frag</a>\n'
            "</body></html>\n"
        ),
        "real.html": "<!doctype html><html><body><h1 id=\"here\">r</h1></body></html>\n",
    })
    (root / "dir").mkdir()

    payload = cli.audit_site(root, origin="  HTTPS://Example.Test/  ")

    # 10 refs on the origin; the www and :8443 hosts are foreign.
    assert payload["census"]["same_origin_refs"] == 9
    assert payload["skips"] == {"skip:https": 2}
    assert payload["census"]["dir_index_ok"] == 1
    assert payload["census"]["ok_fragment"] == 1
    assert _laws(payload["findings"]) == ["B4", "E1", "E2"]
    by_law = {f["law"]: f for f in payload["findings"]}
    assert by_law["E2"]["detail"] == "real.html"
    assert by_law["E2"]["value"] == "https://example.test/Real.html"
    assert by_law["B4"]["detail"] == "dir/index.html"
    assert by_law["E1"]["attr"] == "src"


def test_t9b_origin_flag_defaults_off_and_accepts_bare_host(tmp_path: Path) -> None:
    """``--origin`` without a value uses DEFAULT_ORIGIN; omitting it changes nothing."""
    root = _site(tmp_path, {
        "index.html": '<!doctype html><html><body><a href="real.html">r</a>'
                      "</body></html>\n",
        "real.html": "<!doctype html><html><body><h1>r</h1></body></html>\n",
    })
    _touch(root, "img/ok.png")

    plain = cli.main(["--root", str(root), "--json", "--quiet"])
    assert plain == 0
    bare = cli.main(["--root", str(root), "--json", "--quiet", "--origin",
                     "example.test"])
    assert bare == 0
    assert cli._origin_of("example.test") == "example.test"
    assert cli._origin_of("https://EXAMPLE.test/") == "example.test"
    assert cli._origin_of("https://example.test:8443") == "example.test:8443"


# --- T10 ------------------------------------------------------------------

def test_t10_default_ports_are_not_foreign_hosts(tmp_path: Path) -> None:
    """An explicit default port is the same origin; a non-default one is not.

    RFC 6454 §4 and the WHATWG URL parser elide a scheme's default port, so
    ``https://h:443/x`` and ``https://h/x`` are one origin — treating the
    explicit form as foreign would silently undercount same-origin refs.
    A scheme-relative ref carries no scheme, so its ``:443`` cannot be called
    default and must stay foreign. A malformed port is never our site.
    """
    assert cli._origin_of("https://example.test:443/") == "example.test"
    assert cli._origin_of("http://example.test:80/") == "example.test"
    assert cli._origin_of("https://example.test:8443/") == "example.test:8443"
    assert cli._origin_of("example.test:443") == "example.test:443"

    origin = cli._origin_of("https://example.test")
    assert cli._same_origin_path("https://example.test:443/a.html", origin) == "/a.html"
    assert cli._same_origin_path("http://example.test:80/a.html", origin) == "/a.html"
    assert cli._same_origin_path("https://example.test:8443/a.html", origin) is None
    assert cli._same_origin_path("//example.test:443/a.html", origin) is None
    assert cli._same_origin_path("https://example.test:99999/a.html", origin) is None

    root = _site(tmp_path, {
        "index.html": (
            "<!doctype html><html><body>\n"
            '<a href="https://example.test:443/real.html">default-port</a>\n'
            '<a href="https://example.test:8443/real.html">other-port</a>\n'
            "</body></html>\n"
        ),
        "real.html": "<!doctype html><html><body><h1>r</h1></body></html>\n",
    })

    payload = cli.audit_site(root, origin="https://example.test")

    assert payload["census"]["same_origin_refs"] == 1
    assert payload["skips"] == {"skip:https": 1}
    assert payload["findings"] == []
