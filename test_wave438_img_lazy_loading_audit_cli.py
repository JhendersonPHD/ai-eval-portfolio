#!/usr/bin/env python3
"""test_wave438_img_lazy_loading_audit_cli.py — W438 pins for
img_lazy_loading_audit_cli.py.

Five targeted tests: InputLaw rc-2 family (missing root / file root / zero
pages / negative fold-imgs), clean page (above-fold exempt, below-fold
lazy+async ok, data:/blob: exempt, eager+fetchpriority=high exempt,
hidden/noscript exempt), exact laws R1 below_fold_missing_lazy + R2
below_fold_missing_async_decode (per-law findings, exemptions, document
order), A1 hero_lcp_lazy_risk advisory rc-neutral + determinism + rc law,
and output writes + schema + totals parity + fold-boundary law.
"""
from __future__ import annotations

import json
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "img_lazy_loading_audit_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("img_lazy_loading_audit_cli", CLI)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = _load_cli()


def _page(root: Path, name: str, *inner: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><body>" + "".join(inner) + "</body></html>",
                 encoding="utf-8")
    return p


def test_t1_inputlaw_rc2(tmp_path: Path):
    missing = tmp_path / "nope"
    assert cli.main(["--root", str(missing)]) == 2
    f = _page(tmp_path, "a.html", "<img src='x.png'>")
    assert cli.main(["--root", str(f)]) == 2  # file, not dir
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2  # zero pages
    _page(tmp_path, "b.html", "<img src='y.png'>")
    assert cli.main(["--root", str(tmp_path), "--fold-imgs", "-1"]) == 2


def test_t2_clean_page_rc0(tmp_path: Path):
    root = tmp_path / "site"
    # 3 above-fold imgs (no attrs needed) + below-fold clean/exempt cases
    _page(root, "p.html",
          "<img src='hero.png' alt='hero'>",
          "<img src='two.png' alt='two'>",
          "<img src='three.png' alt='three'>",
          "<img src='four.png' alt='four' loading='lazy' decoding='async'>",
          "<img src='data:image/png;base64,AAA' alt='inline'>",
          "<img src='five.png' alt='five' loading='eager'"
          " fetchpriority='high'>",
          "<img src='hidden.png' alt='h' hidden>",
          "<noscript><img src='ns.png' alt='ns'></noscript>")
    payload = cli.summarize(root)
    assert payload["summary"]["findings"] == 0
    assert payload["summary"]["clean"] is True
    s = payload["summary"]
    # 8 imgs total; hidden + noscript exempt from rendered count
    assert s["imgs_checked"] == 8
    assert s["rendered_imgs"] == 6
    assert s["below_fold_imgs"] == 3  # four, data:, eager+high
    page = payload["pages"][0]
    recs = {r["src"]: r for r in page["imgs"]}
    assert recs["hero.png"]["verdict"] == "ok_above_fold"
    assert recs["four.png"]["verdict"] == "ok"
    assert recs["data:image/png;base64,AAA"]["verdict"] == "exempt_inline_src"
    assert recs["five.png"]["verdict"] == "ok_lcp_priority"
    assert recs["hidden.png"]["verdict"] == "exempt"
    assert recs["ns.png"]["verdict"] == "exempt"
    assert cli.main(["--root", str(root)]) == 0


def test_t3_exact_laws_r1_r2(tmp_path: Path):
    root = tmp_path / "site"
    _page(root, "p.html",
          "<img src='h.png' alt='h'>",  # fold 1-3: exempt from R1/R2
          "<img src='i.png' alt='i'>",
          "<img src='j.png' alt='j'>",
          # idx 4: bare eager, no decoding -> R1 + R2 (2 findings)
          "<img src='k.png' alt='k' loading='eager'>",
          # idx 5: lazy but decoding missing -> R2 only
          "<img src='l.png' alt='l' loading='lazy'>",
          # idx 6: lazy + sync -> R2 only (sync != async)
          "<img src='m.png' alt='m' loading='lazy' decoding='sync'>",
          # idx 7: LAZY + ASYNC uppercase -> ok (case-insensitive)
          "<img src='n.png' alt='n' loading='LAZY' decoding='ASYNC'>",
          # idx 8: hidden -> exempt (never flagged)
          "<img src='o.png' alt='o' aria-hidden='true'>")
    payload = cli.summarize(root)
    assert payload["summary"]["findings"] == 4
    laws = [(f["src"], f["law"]) for f in payload["findings"]]
    assert laws == [("k.png", "below_fold_missing_lazy"),
                    ("k.png", "below_fold_missing_async_decode"),
                    ("l.png", "below_fold_missing_async_decode"),
                    ("m.png", "below_fold_missing_async_decode")]
    assert payload["summary"]["by_law"] == {
        "below_fold_missing_async_decode": 3,
        "below_fold_missing_lazy": 1}
    recs = {r["src"]: r for r in payload["pages"][0]["imgs"]}
    assert recs["n.png"]["verdict"] == "ok"
    assert recs["o.png"]["verdict"] == "exempt"
    # findings keep document order + line evidence
    assert all(f["line"] >= 1 for f in payload["findings"])
    assert cli.main(["--root", str(root)]) == 1  # findings -> rc 1


def test_t4_advisory_determinism_rc(tmp_path: Path):
    root = tmp_path / "site"
    _page(root, "a.html",
          "<img src='hero.png' alt='h' loading='lazy'>")  # A1 fires
    _page(root, "b.html",
          "<img src='hero.png' alt='h' loading='lazy'"
          " fetchpriority='high'>")  # A1 silent
    payload = cli.summarize(root)
    s = payload["summary"]
    assert s["findings"] == 0 and s["advisories"] == 1
    assert s["advisories"] and payload["advisories"][0]["page"] == "a.html"
    assert payload["advisories"][0]["verdict"] == "hero_lcp_lazy_risk"
    assert s["clean"] is True  # advisory is rc-neutral
    assert cli.main(["--root", str(root)]) == 0
    # determinism: payload + md byte-identical across runs
    p2 = cli.summarize(root)
    assert json.dumps(payload, sort_keys=True) == json.dumps(p2, sort_keys=True)
    md1 = cli.render_md(payload, "t")
    md2 = cli.render_md(p2, "t")
    assert md1 == md2
    # pages sorted
    assert [p["page"] for p in payload["pages"]] == ["a.html", "b.html"]


def test_t5_outputs_schema_parity_fold(tmp_path: Path):
    root = tmp_path / "site"
    _page(root, "p.html",
          "<img src='a.png' alt='a'>", "<img src='b.png' alt='b'>",
          "<img src='c.png' alt='c'>",
          "<img src='d.png' alt='d'>")  # idx 4 below fold, no attrs
    md_out = tmp_path / "r.md"
    json_out = tmp_path / "r.json"
    rc = cli.main(["--root", str(root), "--md-out", str(md_out),
                   "--json-out", str(json_out)])
    assert rc == 1
    md = md_out.read_text(encoding="utf-8")
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/img-lazy-audit/v1"
    assert payload["fold_imgs"] == 3
    s = payload["summary"]
    # totals parity
    assert s["imgs_checked"] == sum(len(p["imgs"]) for p in payload["pages"])
    assert s["rendered_imgs"] == sum(
        sum(1 for r in p["imgs"] if "ordinal" in r) for p in payload["pages"])
    assert s["below_fold_imgs"] == sum(p["below_fold_imgs"]
                                       for p in payload["pages"])
    assert s["findings"] == 2  # R1 + R2 on d.png
    assert "|d.png|" in md and "below_fold_missing_lazy" in md
    # fold-boundary law: fold=0 pushes every rendered img below the fold
    p0 = cli.summarize(root, fold_imgs=0)
    assert p0["summary"]["below_fold_imgs"] == 4
    assert p0["summary"]["findings"] == 8  # 4 imgs x (R1 + R2)
    p10 = cli.summarize(root, fold_imgs=10)
    assert p10["summary"]["below_fold_imgs"] == 0
    assert p10["summary"]["findings"] == 0
    assert p10["summary"]["clean"] is True
