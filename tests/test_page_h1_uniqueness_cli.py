"""Pins for scripts/page_h1_uniqueness_cli.py (Wave 121).

Five pins, each targeting a claim the CLI makes: exactly-one-non-empty-h1
pages judge clean with zero findings, the E1/E2 boundary holds for
missing/whitespace-only/multiple h1 (nested markup counts as one, an empty
h1 beside a real one is A4 not E1), the A1-A4 advisories fire exactly where
the docstring says (hidden, template-inert, svg-foreign, whitespace-only),
fragments are skipped and counted instead of judged, and the exit-code +
SFW fail-closed + determinism contract holds end to end.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import page_h1_uniqueness_cli as h1  # noqa: E402


def _doc(body: str) -> str:
    return ('<!doctype html>\n<html lang="en">\n'
            "<head><title>t</title></head>\n"
            f"<body>\n{body}\n</body>\n</html>\n")


def _mk(root: Path, name: str, body: str) -> Path:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(_doc(body), encoding="utf-8")
    return root / name


def _run(root: Path, tmp_path: Path, *extra: str) -> dict:
    tmp_path.mkdir(parents=True, exist_ok=True)
    jout = tmp_path / "p.json"
    mout = tmp_path / "p.md"
    rc = h1.main(["--root", str(root), "--quiet", "--json-out", str(jout),
                  "--md-out", str(mout), *extra])
    return {"rc": rc,
            "json": json.loads(jout.read_text()) if jout.exists() else None,
            "md": mout.read_text() if mout.exists() else "",
            "written": jout.exists()}


def test_exactly_one_h1_pages_judge_clean(tmp_path: Path) -> None:
    root = tmp_path / "good"
    _mk(root, "plain.html", "<h1>Title</h1>")
    _mk(root, "attributed.html",
        '<header><nav aria-label="x">nav</nav></header>'
        '<h1 class="t" data-x="1">Title</h1>')
    _mk(root, "nested.html", "<h1><span>Nested &amp; rich</span> title</h1>")
    _mk(root, "after-nav.html", "<nav>a</nav><main><h1>Real</h1></main>")
    out = _run(root, tmp_path / "good")
    c = out["json"]["census"]
    assert out["rc"] == 0
    assert out["json"]["errors"] == [] and out["json"]["advisories"] == []
    assert c["pages_judged"] == 4 and c["pages_with_one_h1"] == 4
    assert c["pages_missing_h1"] == 0 and c["pages_multiple_h1"] == 0
    assert c["h1_total"] == 4 and c["empty_h1_total"] == 0


def test_e1_e2_boundary_nonempty_contract(tmp_path: Path) -> None:
    root = tmp_path / "mis"
    _mk(root, "missing.html", "<h2>only an h2</h2>")
    _mk(root, "blank.html", "<h1>   </h1>")
    _mk(root, "empty-with-real.html", "<h1></h1><h1>Real title</h1>")
    _mk(root, "double.html", "<h1>First</h1><h1>Second</h1>")
    _mk(root, "triple.html", "<h1>A</h1><h1>B</h1><h1>C</h1>")
    out = _run(root, tmp_path / "mis")
    c = out["json"]["census"]
    laws = {(e["law"], e["path"]) for e in out["json"]["errors"]}
    assert out["rc"] == 1
    assert ("E1", "missing.html") in laws
    assert ("E1", "blank.html") in laws  # whitespace-only declares nothing
    assert ("E2", "double.html") in laws
    assert ("E2", "triple.html") in laws
    assert ("E1", "empty-with-real.html") not in laws  # one remains
    adv = {(a["law"], a["path"]) for a in out["json"]["advisories"]}
    assert ("A4", "empty-with-real.html") in adv
    assert c["pages_missing_h1"] == 2 and c["pages_multiple_h1"] == 2
    assert c["empty_h1_total"] == 2  # blank.html + empty-with-real.html
    det = {e["path"]: e["detail"] for e in out["json"]["errors"]}
    assert "First" in det["double.html"] and "Second" in det["double.html"]
    assert "3 non-empty" in det["triple.html"]


def test_advisories_hidden_template_svg_whitespace(tmp_path: Path) -> None:
    root = tmp_path / "adv"
    _mk(root, "hidden.html", "<h1 hidden>Quiet</h1>")
    _mk(root, "aria-hidden.html", '<h1 aria-hidden="true">Quiet</h1>')
    _mk(root, "aria-false.html", '<h1 aria-hidden="false">Loud</h1>')
    _mk(root, "tpl.html", "<template><h1>Inside</h1></template><h2>r</h2>")
    _mk(root, "svg.html", "<svg><h1>Inside</h1></svg><h2>r</h2>")
    _mk(root, "mixed.html", "<h1>  </h1><h1>Real</h1>")
    out = _run(root, tmp_path / "adv")
    adv = {(a["law"], a["path"]) for a in out["json"]["advisories"]}
    assert out["rc"] == 1  # tpl/svg pages also miss a rendered h1 (E1)
    assert ("A1", "hidden.html") in adv
    assert ("A1", "aria-hidden.html") in adv
    assert ("A1", "aria-false.html") not in adv
    assert ("A2", "tpl.html") in adv
    assert ("A3", "svg.html") in adv
    assert ("A4", "mixed.html") in adv
    c = out["json"]["census"]
    # template/svg h1 are inert: they do NOT count toward the contract
    assert c["pages_missing_h1"] == 2  # tpl.html + svg.html
    assert c["pages_with_one_h1"] == 4  # hidden, aria-hidden, aria-false,
    # mixed
    assert c["hidden_h1_total"] == 2
    assert c["template_h1_total"] == 1 and c["svg_h1_total"] == 1
    assert c["empty_h1_total"] == 1
    strict = _run(root, tmp_path / "adv-strict", "--strict-advisories")
    assert strict["rc"] == 1
    # advisories alone (no errors) do not gate the exit code
    ok = tmp_path / "advok"
    _mk(ok, "hidden.html", "<h1 hidden>Quiet</h1>")
    _mk(ok, "mixed.html", "<h1>  </h1><h1>Real</h1>")
    okr = _run(ok, tmp_path / "advok-out")
    assert okr["rc"] == 0 and okr["json"]["advisories"]


def test_fragment_skipped_and_exclude(tmp_path: Path) -> None:
    root = tmp_path / "frag"
    _mk(root, "doc.html", "<h1>Real</h1>")
    (root / "partial.html").write_text(
        "<style>i{a:b}</style><div>frag</div>\n", encoding="utf-8")
    out = _run(root, tmp_path / "frag")
    c = out["json"]["census"]
    assert out["rc"] == 0
    assert c["html_files"] == 2 and c["pages_judged"] == 1
    assert c["fragments_skipped"] == 1 and c["pages_with_one_h1"] == 1
    a5 = [a for a in out["json"]["advisories"] if a["law"] == "A5"]
    assert len(a5) == 1 and a5[0]["path"] == "partial.html"
    exc = _run(root, tmp_path / "frag2", "--exclude", "partial")
    c2 = exc["json"]["census"]
    assert c2["html_files"] == 1 and c2["fragments_skipped"] == 0
    assert exc["json"]["advisories"] == []


def test_cli_contract_codes_sfw_and_determinism(tmp_path: Path) -> None:
    root = tmp_path / "live"
    _mk(root, "a.html", "<h1>A</h1>")
    _mk(root, "b.html", "<h2>no h1</h2>")
    out = _run(root, tmp_path / "live")
    assert out["rc"] == 1 and out["written"]
    assert out["json"]["schema"] == h1.SCHEMA
    assert out["json"]["exit_code"] == 1
    assert h1.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    assert h1.main(["--root", str(root), "--limit", "-1", "--quiet"]) == 2
    # SFW: banned token in a path -> rc 3, nothing written
    sfwroot = tmp_path / "sfw"
    _mk(sfwroot, "nude_poster.html", "<h1>Nude poster</h1>")
    r = _run(sfwroot, tmp_path / "sfwout")
    assert r["rc"] == 3 and not r["written"] and r["json"] is None
    # determinism: two runs byte-identical
    a = _run(root, tmp_path / "d1")
    b = _run(root, tmp_path / "d2")
    assert a["md"] == b["md"]
    assert a["json"] == b["json"]
