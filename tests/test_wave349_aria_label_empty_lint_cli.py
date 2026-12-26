"""W349 — targeted tests for html_aria_label_empty_lint_cli.py.

Synthetic fixtures only (tmp_path); no network, no repo-state reads. Covers
E1 qualifiers + hidden-target legality, E2 dangling ids + the E5 JS-injected
id downgrade (inline script and sibling <script src>), E3 blank/bare
idref lists, E4 resolved-but-textless targets, A1 label shadowing + the
strict-advisory rc flip, and the rc-0 / rc-2 output contract with
determinism, --exclude, banned roots, and tree immutability. Outputs go in
tmp_path OUTSIDE the scanned site/ directory — the CLI refuses an output
path inside an audited root, and that refusal is itself asserted.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import html_aria_label_empty_lint_cli as lint  # noqa: E402


def _site(tmp_path: Path, name: str, html: str) -> Path:
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    (site / name).write_text(html, encoding="utf-8")
    return site


def test_label_empty_qualifiers_and_hidden_target_still_resolves(tmp_path):
    """The four ways an empty aria-label is written are each named; a
    hidden reference target is NOT a defect (accname references hidden
    nodes on purpose — disclosure widgets rely on it)."""
    site = _site(tmp_path, "a.html", """<!doctype html><html lang="en"><body>
      <div id="secret" hidden><span>toggle me</span></div>
      <button aria-label="">reset</button>
      <button aria-label="   ">clear</button>
      <button aria-label="&#8203;">zap</button>
      <button aria-label>x-plain</button>
      <button id="toggler" aria-labelledby="secret">&#65291;</button>
    </body></html>""")
    out = tmp_path / "report.json"

    rc = lint.main(["--root", str(site), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))

    assert rc == 1
    assert payload["schema"] == "l3-portfolio/html-aria-label-empty-lint/v1"
    assert payload["summary"]["clean"] is False
    assert payload["summary"]["errors"] == 4
    assert payload["summary"]["advisories"] == 0
    assert [f["code"] for f in payload["findings"]] == ["E1"] * 4
    assert [f["tag"] for f in payload["findings"]] == ["button"] * 4
    details = " ".join(f["detail"] for f in payload["findings"])
    for qual in ("bare-attribute", "invisible-unicode", "whitespace",
                 "zero-length"):
        assert qual in details, qual
    # the hidden-target reference resolves and renders text: no E2, no E4
    assert payload["summary"]["by_law"] == {"E1": 4}
    assert payload["findings"][0]["page"] == "a.html"


def test_labelledby_dangling_is_error_js_id_is_advisory(tmp_path):
    """A labelledby id that exists nowhere — statically or in the page's JS —
    is an error, not the silent name-from-content fallback axe-core
    historically missed (axe-core#2620); W326 only resolves refs on
    video/a/button, and this <div role=dialog> sits outside that scope.
    But a token the page's own scripts DO write as id= (inline or sibling
    .js) is the runtime drawer pattern, not a bug: E5 advisory, visible
    without reddening the flagship build."""
    site = _site(tmp_path, "b.html", """<html><body>
      <span id="real">present</span>
      <div role="dialog" id="d" aria-labelledby="title-missing Title-Missing drawer-title card-h">
        <p>hi</p>
      </div>
      <script>d.innerHTML = '<h2 id="drawer-title">Ask</h2>'</script>
      <script src="app.js"></script>
    </body></html>""")
    (site / "app.js").write_text(
        "x.innerHTML = '<h3 id=\\'card-h\\'>Deep dive</h3>';\n",
        encoding="utf-8")
    out = tmp_path / "report.json"

    rc = lint.main(["--root", str(site), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))

    assert rc == 1
    assert len(payload["findings"]) == 2
    e2 = payload["findings"][0]
    assert (e2["code"], e2["law"], e2["severity"]) == (
        "E2", "labelledby_dangling", "error")
    assert e2["tag"] == "div" and e2["line"] == 3
    # ids are case-sensitive: `real` does not rescue `Title-Missing`
    assert "title-missing" in e2["detail"]
    assert "Title-Missing" in e2["detail"]
    e5 = payload["findings"][1]
    assert (e5["code"], e5["law"], e5["severity"]) == (
        "E5", "labelledby_js_dynamic", "advisory")
    # drawer-title comes from the inline script, card-h from sibling app.js
    assert '"drawer-title"' in e5["detail"] and '"card-h"' in e5["detail"]
    assert "drawer-title" not in e2["detail"]
    assert payload["summary"]["errors"] == 1
    assert payload["summary"]["advisories"] == 1
    assert payload["summary"]["runtime_script_ids"] == 2
    assert payload["summary"]["by_tag"] == {"div": 2}
    assert payload["summary"]["aria_labelledby_attrs"] == 1
    assert payload["summary"]["aria_label_attrs"] == 0


def test_resolved_but_textless_target_is_error(tmp_path):
    """E4: the id EXISTS (existence-only checkers pass) but the subtree
    renders nothing — zero chars, invisible-only chars, or script body
    only. E3 covers empty and bare idref lists. The memo must report once
    per (element, token), never collapse repeats across elements."""
    site = _site(tmp_path, "c.html", """<html><body>
      <span id="t1"></span>
      <span id="t2">   &#8203; </span>
      <span id="t3"><script>var x="visible-looking text"</script></span>
      <span id="ok">Labelled</span>
      <button id="b1" aria-labelledby="t1">x</button>
      <button id="b2" aria-labelledby="t1 t2">y</button>
      <button id="b3" aria-labelledby="t2">z</button>
      <button id="b4" aria-labelledby="t3">w</button>
      <button id="b5" aria-labelledby="   ">v</button>
      <button id="b6" aria-labelledby>u</button>
      <button id="b7" aria-labelledby="ok t1">k</button>
    </body></html>""")
    out = tmp_path / "report.json"

    rc = lint.main(["--root", str(site), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))
    by_law = payload["summary"]["by_law"]
    e4 = [(f["line"], f["detail"].split('"')[1])
          for f in payload["findings"] if f["code"] == "E4"]
    e3 = [f for f in payload["findings"] if f["code"] == "E3"]

    assert rc == 1
    # t1 referenced by b1/b2/b7, t2 by b2/b3, t3 (script-only) by b4
    assert sorted(e4) == [(6, "t1"), (7, "t1"), (7, "t2"), (8, "t2"),
                          (9, "t3"), (12, "t1")]
    assert by_law["E4"] == 6 and by_law["E3"] == 2
    assert by_law.get("E1") is None and by_law.get("E2") is None
    assert all(f["severity"] == "advisory" for f in e3)
    assert payload["summary"]["errors"] == 6
    assert payload["summary"]["advisories"] == 2
    assert payload["summary"]["aria_labelledby_attrs"] == 7


def test_shadowed_label_is_advisory_only_by_default(tmp_path):
    """A1: accname step 2C prefers aria-labelledby, so a populated
    aria-label beside a resolving reference is inert — and its text is
    quoted so label/label drift becomes visible. Advisory by default
    (rc 0); --strict-advisories moves rc to 1."""
    site = _site(tmp_path, "d.html", """<html><body>
      <h2 id="sec-title">Ingestion pipelines</h2>
      <section aria-label="Pipelines" aria-labelledby="sec-title">
        <button id="ok" aria-label="Download dataset">dl</button>
      </section>
    </body></html>""")
    out = tmp_path / "report.json"

    rc_default = lint.main(["--root", str(site), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))
    strict_rc = lint.main(["--root", str(site), "--strict-advisories",
                           "--json-out", str(out)])
    strict_payload = json.loads(out.read_text(encoding="utf-8"))

    assert rc_default == 0
    assert strict_rc == 1
    assert len(payload["findings"]) == 1
    f = payload["findings"][0]
    assert (f["code"], f["law"], f["severity"]) == (
        "A1", "label_shadowed", "advisory")
    assert f["tag"] == "section"
    assert "Pipelines" in f["detail"]
    assert payload["summary"]["clean"] is False
    assert payload["summary"]["errors"] == 0
    assert payload["summary"]["advisories"] == 1
    assert strict_payload["summary"]["by_law"] == {"A1": 1}
    assert strict_payload["findings"] == payload["findings"]


def test_rc_and_output_contract(tmp_path):
    """rc 0 on a clean page (json+md both written, md names every law);
    rc 2 for no --root, nonexistent root, non-HTML file root, zero-page
    root set, roots inside the historical trees, an output path inside the
    audited root, and ceilings below 1. Two runs are deterministic modulo
    the top-level clock fields; --exclude drops a page; a single .html
    --root works; the audited tree is never written to."""
    site = _site(tmp_path, "index.html", """<html><body>
      <h1 id="t">Title</h1>
      <button aria-label="Save">s</button>
      <button aria-labelledby="t">o</button>
      <img src="x.png" alt="a photo">
    </body></html>""")
    (site / "old.html").write_text(
        '<html><body><button aria-label="">bad</button></body></html>',
        encoding="utf-8")
    (site / "notes.txt").write_text("not markup", encoding="utf-8")
    before = {p.name: (p.stat().st_size, p.stat().st_mtime_ns)
              for p in site.iterdir()}

    j, m = tmp_path / "run.json", tmp_path / "run.md"
    assert lint.main(["--root", str(site), "--exclude", r"old\.html",
                      "--json-out", str(j), "--md-out", str(m)]) == 0
    payload = json.loads(j.read_text(encoding="utf-8"))
    assert payload["summary"]["pages_scanned"] == 1
    assert payload["summary"]["clean"] is True
    assert payload["findings"] == []
    md = m.read_text(encoding="utf-8")
    assert "# HTML aria-label / aria-labelledby lint (W349)" in md
    for law, (name, sev) in lint.LAWS.items():
        assert f"**{law}** {name} ({sev})" in md
    assert "- none" in md
    assert "generated_at_utc" in payload and "runtime_s" in payload

    emptydir = tmp_path / "emptydir"
    emptydir.mkdir()
    rc2_cases = [
        [],                                                        # no root
        ["--root", str(tmp_path / "nowhere")],                     # missing
        ["--root", str(site / "notes.txt")],                       # not html
        ["--root", str(emptydir)],                                 # 0 pages
        ["--root", "/home/jonathon/ZWork"],                        # historical
        ["--root", "/home/jonathon/Probate/x"],                    # historical
        ["--root", str(site), "--json-out", str(site / "in.json")],  # in root
        ["--root", str(site), "--md-out", str(site / "in.md")],      # in root
        ["--root", str(site), "--max-files", "0"],                # bad ceiling
        ["--root", str(site), "--max-file-kib", "-2"],            # bad ceiling
    ]
    for argv in rc2_cases:
        assert lint.main(argv) == 2, argv

    # determinism: same tree, two runs, byte-equal modulo clock fields
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert lint.main(["--root", str(site), "--json-out", str(a)]) == 1
    assert lint.main(["--root", str(site), "--json-out", str(b)]) == 1
    pa, pb = json.loads(a.read_text()), json.loads(b.read_text())
    assert set(pa) - set(pb) == set() and list(pa)[:2] == \
        ["generated_at_utc", "runtime_s"]
    for key in ("generated_at_utc", "runtime_s"):
        pa.pop(key), pb.pop(key)
    assert pa == pb
    assert pa["summary"]["by_law"] == {"E1": 1}

    # a single .html --root is audited by filename
    c = tmp_path / "c.json"
    assert lint.main(["--root", str(site / "old.html"), "--json-out",
                      str(c)]) == 1
    assert json.loads(c.read_text())["findings"][0]["page"] == "old.html"

    after = {p.name: (p.stat().st_size, p.stat().st_mtime_ns)
             for p in site.iterdir()}
    assert before == after
    assert not (site / "in.json").exists() and not (site / "in.md").exists()
