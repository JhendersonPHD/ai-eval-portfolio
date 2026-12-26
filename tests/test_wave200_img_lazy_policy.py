"""tests for scripts/check_img_lazy_policy.py (mm2 wave 200) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W199 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Pins: below fold=2, an eager 160 KB img fires E2 while
identical lazy markup stays out of the debt census, and the far-below
(ordinal >= fold+2) box-less img adds A1+A2 with measured KB; a page whose
four below-fold eager imgs sum past --max-eager-kb fires exactly one ranked
E1, and raising the budget clears the same corpus to rc 0; template/
noscript/data:/placeholder imgs never enter A3 while a remote and a
missing-local below-fold img both do — rc 0 normally, strict promotes the
pair to rc 1 with details; input laws rc=2 on a missing root and bad knobs;
a banned token (built from the shared list, never literal here) refuses with
rc 3 without echoing text, site/page.html is never read, and byte output is
deterministic.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import math
import struct
import sys
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_img_lazy_policy.py"


def _load():
    spec = _ilu.spec_from_file_location("w200_img_lazy_policy", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str]) -> Tuple[int, str, str]:
    mod = _load()
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv[1:])  # call sites mimic a shell line
    return rc, out.getvalue(), err.getvalue()


def _png(path: Path, kb: float) -> None:
    """Write a minimal valid PNG padded to >= kb KiB (deterministic)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    side = 8
    row = b"\x00" + b"\x10\x20\x30" * side
    raw = row * side

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    body = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR",
                    struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 1))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))
    pad = max(0, int(kb * 1024) - len(body))
    if pad:
        body += chunk(b"tEXt", b"pad=" + b"x" * (pad - 10))
    path.write_bytes(body)
    assert path.stat().st_size >= kb * 1024 - 12


def _site(root: Path, body: str, name: str = "p.html") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    p = root / name
    p.write_text(f"<!doctype html><html><body>{body}</body></html>",
                 encoding="utf-8")
    return p


def _report(json_out: Path) -> dict:
    return json.loads(json_out.read_text(encoding="utf-8"))


def _laws(rep: dict) -> List[str]:
    return [f["law"] for f in rep["findings"]]


def test_pin1_eager_fires_e2_a1_a2_lazy_is_clean(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _png(site / "a.png", 160)   # hero-zone file
    _png(site / "b.png", 160)   # 160 KB > 150 KB single-asset budget
    # ordinals: 0 a, 1 a (above fold=2), 2 b boxed eager, 3 b lazy, 4 b bare
    _site(site, "<img src='a.png'><img src='a.png'>"
                "<img src='b.png' width='640' height='480'>"
                "<img src='b.png' width='640' height='480' loading='lazy'>"
                "<img src='b.png'>")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--fold-imgs", "2", "--max-eager-kb", "10000",
                     "--max-single-eager-kb", "150",
                     "--strict-advisories", "--quiet"])
    rep = _report(j)
    assert rc == 1 and rep["rc"] == 1
    assert rep["law_counts"] == {"E2": 2, "A1": 1, "A2": 1}, \
        rep["law_counts"]
    assert rep["census"]["imgs_total"] == 5
    # the lazy twin is never debt: 2 eager below-fold imgs, not 3
    assert rep["census"]["eager_debt_imgs"] == 2
    assert rep["census"]["eager_debt_bytes"] >= 2 * 160 * 1024 - 24
    e2 = sorted((f for f in rep["findings"] if f["law"] == "E2"),
                key=lambda f: f["ordinal"])
    assert [f["ordinal"] for f in e2] == [2, 4]
    assert " KB" in e2[0]["detail"]  # measured bytes, never a guess
    a1 = [f for f in rep["findings"] if f["law"] == "A1"][0]
    assert a1["ordinal"] == 4  # only the box-less debt img
    a2 = [f for f in rep["findings"] if f["law"] == "A2"][0]
    assert a2["ordinal"] == 4  # fold+2 = 4: ordinal 2 is near, not far


def test_pin2_page_debt_e1_and_budget_knob(tmp_path: Path) -> None:
    site = tmp_path / "site"
    for i in range(5):
        _png(site / f"g{i}.png", 60)
    # 6 imgs, fold=2: ordinals 2..5 (g1..g4) are below-fold eager = 240 KB
    _site(site, "<img src='g0.png' width='8' height='8'>"
                + "".join(f"<img src='g{i}.png' width='8' height='8'>"
                          for i in range(5)))
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--fold-imgs", "2", "--max-eager-kb", "200",
                     "--max-single-eager-kb", "100000", "--quiet"])
    rep = _report(j)
    # non-strict ships only error laws in findings; A2 stays in law_counts
    assert rc == 1 and _laws(rep) == ["E1"]
    assert rep["law_counts"] == {"E1": 1, "A2": 2}, rep["law_counts"]
    assert rep["census"]["eager_debt_imgs"] == 4
    assert 230 * 1024 < rep["census"]["eager_debt_bytes"] < 260 * 1024
    e1 = [f for f in rep["findings"] if f["law"] == "E1"][0]
    assert "240.0 KB" in e1["detail"] and "budget 200 KB" in e1["detail"]
    assert " KB" in e1["detail"]
    assert rep["pages_ranked_by_debt"][0]["page"] == "p.html"
    # raising the budget clears the SAME corpus to rc 0, zero errors
    j2 = tmp_path / "r2.json"
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j2),
                      "--fold-imgs", "2", "--max-eager-kb", "1000",
                      "--max-single-eager-kb", "100000", "--quiet"])
    rep2 = _report(j2)
    assert rc2 == 0 and rep2["errors"] == 0 and "E1" not in rep2["law_counts"]


def test_pin3_exemptions_and_uncounted_a3(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _png(site / "ok.png", 40)
    _site(site, "<img src='ok.png'><img src='ok.png'>"
                "<template><img src='gone.png'></template>"
                "<noscript><img src='gone.png'></noscript>"
                "<img src='data:image/png;base64,AAAA'>"
                "<img data-src='gone.png'>"
                "<img src='gone.png'>"
                "<img src='https://cdn.example/x.webp'>")
    # collected imgs: ok0, ok1, data2, placeholder3, gone4, cdn5 (fold=2)
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--fold-imgs", "2", "--max-eager-kb", "100000",
                     "--max-single-eager-kb", "100000", "--quiet"])
    rep = _report(j)
    assert rc == 0, rep["law_counts"]
    assert rep["law_counts"].get("A3", 0) == 2, rep["law_counts"]
    assert rep["census"]["eager_debt_imgs"] == 0
    # template/noscript/data:/placeholder imgs never reach A3; only the
    # missing-local and the remote do — details ship in strict mode
    j2 = tmp_path / "r2.json"
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j2),
                      "--fold-imgs", "2", "--max-eager-kb", "100000",
                      "--max-single-eager-kb", "100000",
                      "--strict-advisories", "--quiet"])
    assert rc2 == 1
    rep2 = _report(j2)
    assert len(rep2["findings"]) == 2
    a3 = [f["detail"] for f in rep2["findings"] if f["law"] == "A3"]
    assert any("missing local file" in d for d in a3)
    assert any("remote source" in d for d in a3)


def test_pin4_input_laws(tmp_path: Path) -> None:
    rc, _, err = _run([str(SCRIPT), "--root", str(tmp_path / "nope")])
    assert rc == 2 and "not a directory" in err
    site = tmp_path / "site"
    _png(site / "ok.png", 10)
    _site(site, "<img src='ok.png'>")
    rc2, _, e2 = _run([str(SCRIPT), "--root", str(site), "--fold-imgs", "0"])
    assert rc2 == 2 and "--fold-imgs" in e2
    rc3, _, e3 = _run([str(SCRIPT), "--root", str(site),
                       "--max-eager-kb", "0"])
    assert rc3 == 2 and "budgets" in e3
    rc4, _, _ = _run([str(SCRIPT), "--root", str(site), "--fold-imgs", "1",
                      "--max-eager-kb", "999999",
                      "--max-single-eager-kb", "999999", "--quiet"])
    assert rc4 == 0


def test_pin5_sfw_pagehtml_and_determinism(tmp_path: Path) -> None:
    mod = _load()
    site = tmp_path / "site"
    _png(site / "ok.png", 10)
    _site(site, "<img src='ok.png'>")
    # banned token built from the shared list, never literal in this file
    tok = sorted(mod.BANNED_SFW_TOKENS)[math.floor(
        len(mod.BANNED_SFW_TOKENS) / 2)]
    _site(site, f"<p>text with {tok.upper()} inside</p>", name="dirty.html")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 3 and rep["sfw_pages"] == ["dirty.html"]
    assert tok not in json.dumps(rep)  # refusal never echoes the text
    # site/page.html is never READ: page.html debt is invisible, real.html
    # carries it
    site2 = tmp_path / "site2"
    _png(site2 / "fat.png", 400)
    _site(site2, "<img src='fat.png'>" * 5, name="page.html")
    _site(site2, "<img src='fat.png'>" * 5, name="real.html")
    j2 = tmp_path / "r2.json"
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site2), "--json", str(j2),
                      "--fold-imgs", "2", "--max-eager-kb", "200",
                      "--max-single-eager-kb", "100000", "--quiet"])
    rep2 = _report(j2)
    assert rc2 == 1 and rep2["census"]["files_scanned"] == 1
    assert all(f["page"] != "page.html" for f in rep2["findings"])
    assert rep2["law_counts"].get("E1") == 1
    # determinism: byte-identical JSON across two runs
    j3 = tmp_path / "r3.json"
    _run([str(SCRIPT), "--root", str(site2), "--json", str(j3),
          "--fold-imgs", "2", "--max-eager-kb", "200",
          "--max-single-eager-kb", "100000", "--quiet"])
    assert j2.read_bytes() == j3.read_bytes()
