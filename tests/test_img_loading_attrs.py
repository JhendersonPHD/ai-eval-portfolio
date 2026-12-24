"""tests for scripts/check_img_loading_attrs.py (mm2 wave 113) — 6 pins.

The CLI is loaded in-process with an importlib spec (the same idiom the W112
test uses) so main(argv) runs against tmp_path fixtures only: no repo tree is
copied, no network, no browser, no writes outside tmp_path.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import struct
import sys
from contextlib import redirect_stderr
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_img_loading_attrs.py"


def _load():
    spec = _ilu.spec_from_file_location("w113_ila", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ila = _load()

PAGE = "<!doctype html><html><head><title>t</title></head><body>{}</body></html>"


def run_cli(args: List[str]) -> Tuple[int, str, str]:
    buf, err = io.StringIO(), io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        with redirect_stderr(err):
            rc = ila.main(args)
    finally:
        sys.stdout = old
    return rc, buf.getvalue(), err.getvalue()


def site(parent: Path, body: str, name: str = "index.html") -> Path:
    root = parent / "site"
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(PAGE.format(body), encoding="utf-8")
    return root


def laws(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for f in rows:
        out[f["law"]] = out.get(f["law"], 0) + 1
    return out


def png(path: Path, w: int, h: int) -> None:
    """Minimal file whose IHDR header check_og_image_dims.png_dims parses."""
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0d" + b"IHDR"
                     + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00")


def audit(parent: Path, body: str, *extra: str) -> Dict[str, Any]:
    root = site(parent, body)
    rc, out, _ = run_cli(["--root", str(root), "--json", *extra])
    assert rc in (0, 1), f"unexpected rc {rc}: {out[:400]}"
    return json.loads(out)


# --------------------------------------------------------------- pin 1
def test_attribute_value_legality_and_box_presence(tmp_path: Path) -> None:
    """Empty loading -> spec auto state is an ERROR; an unknown decoding token
    is an ERROR; duplicate loading is an ERROR; case/trailing-space is NOT;
    the missing-dimension finding is counted ONCE per img naming both attrs."""
    body = (
        '<img src="hero.png" loading="LAZY  " decoding="Async" '
        'width="400" height="200">'
        '<img src="one.png" loading="" width="400" height="200">'
        '<img src="two.png" loading="eager" decoding="fast" width="400" '
        'height="200">'
        '<img src="three.png" loading="lazy" decoding="sync" width="400" '
        'height="200">'
        '<img src="four.png">'
        '<img data-src="five.png" loading="lazy" width="400" height="200">'
        '<img src="six.png" loading="lazy" loading="eager" width="400" '
        'height="200">'
    )
    p = audit(tmp_path, body)
    assert p["schema"] == "l3-portfolio/img-loading-attrs/v1"
    assert p["pages"] == 1 and p["imgs"] == 7
    assert laws(p["error_list"]) == {"L1": 2, "L2": 1, "L3": 1, "L4": 1}
    assert p["errors"] == 5 and p["clean"] is False
    # loading="" is reported as the auto/eager default, never as lazy
    l1 = [f for f in p["error_list"] if f["law"] == "L1"]
    empty = [f for f in l1 if "loading=''" in f["detail"]]
    assert len(empty) == 1 and '"auto"' in empty[0]["detail"]
    assert len([f for f in l1 if "duplicate loading" in f["detail"]]) == 1
    # decoding="sync" is a LEGAL keyword: exactly one L2 and it names two.png
    l2 = [f for f in p["error_list"] if f["law"] == "L2"]
    assert len(l2) == 1 and "two.png" in l2[0]["detail"], l2
    # sync below the fold is the A3 advisory instead
    assert "A3" in laws(p["advisory_list"])
    l4 = [f for f in p["error_list"] if f["law"] == "L4"]
    assert len(l4) == 1 and "width and height" in l4[0]["detail"]
    assert "four.png" in l4[0]["detail"]
    # placeholder (data-src, no src) is never a below-fold lazy candidate
    assert not [f for f in p["error_list"] if "five.png" in f["detail"]]


# --------------------------------------------------------------- pin 2
def test_reserved_box_truth_against_intrinsic_size(tmp_path: Path) -> None:
    """L5 fires only when the on-disk file PROVES the reserved aspect ratio
    wrong; an absent/unreadable local file yields A5 (no verdict), never a
    guessed error. --aspect-tol moves the line."""
    root = tmp_path / "site"
    root.mkdir()
    png(root / "good.png", 80, 40)     # 2.000 == 100x50 -> no finding
    png(root / "bad.png", 200, 50)     # 4.000 vs 100x100 -> dev 0.75 -> L5
    (root / "index.html").write_text(PAGE.format(
        '<img src="good.png" loading="eager" width="100" height="50">'
        '<img src="bad.png" loading="eager" width="100" height="100">'
        '<img src="missing.png" loading="eager" width="100" height="100">'
    ), encoding="utf-8")
    rc, out, _ = run_cli(["--root", str(root), "--json", "--fold-imgs", "2"])
    assert rc == 1
    p = json.loads(out)
    assert laws(p["error_list"]) == {"L5": 1}
    assert "bad.png" in p["error_list"][0]["detail"]
    assert "dev 75.0%" in p["error_list"][0]["detail"]
    assert laws(p["advisory_list"]) == {"A5": 1}
    assert "missing.png" in p["advisory_list"][0]["detail"]
    # wide tolerance absorbs the mismatch -> clean
    rc2, out2, _ = run_cli(["--root", str(root), "--json", "--fold-imgs", "2",
                            "--aspect-tol", "0.9"])
    assert rc2 == 0 and json.loads(out2)["errors"] == 0


# --------------------------------------------------------------- pin 3
def test_hero_and_suppression_exemptions(tmp_path: Path) -> None:
    """The first img is exempt from the below-fold lazy law (lazy on it is the
    A1 LCP advisory); data:/blob: bytes and self-hidden imgs are exempt from
    L3; noscript/template/display:none subtrees are never counted; srcset
    turns the box-truth axis into A6, never L5."""
    body = (
        '<img src="h.png" loading="lazy" width="10" height="10">'
        '<img src="data:image/png;base64,AAAA" width="10" height="10">'
        '<img src="blob:https://x/y" width="10" height="10">'
        '<img src="hidden.png" hidden width="10" height="10">'
        '<img src="arialabel.png" aria-hidden="true" width="10" height="10">'
        '<noscript><img src="nojs.png"></noscript>'
        '<template><img src="tpl.png"></template>'
        '<div style="display:none"><img src="disp.png"></div>'
        '<img src="real.png" width="10" height="10">'
    )
    p = audit(tmp_path, body, "--fold-imgs", "1")
    assert p["imgs"] == 6, p["imgs"]          # nojs/tpl/disp suppressed
    assert [f["law"] for f in p["error_list"]] == ["L3"]
    assert "real.png" in p["error_list"][0]["detail"]
    assert "A1" in laws(p["advisory_list"])    # h.png only, never L3
    assert "h.png" not in json.dumps(p["error_list"])
    for exempt in ("data:", "blob:", "hidden.png", "arialabel.png"):
        assert exempt not in json.dumps(p["error_list"]), exempt
    p2 = audit(tmp_path, '<img src="a.png" srcset="a.png 2x" loading="lazy" '
                         'width="10" height="10">', "--fold-imgs", "0")
    assert p2["errors"] == 0 and "A6" in laws(p2["advisory_list"])


# --------------------------------------------------------------- pin 4
def test_deterministic_bytes_and_markdown(tmp_path: Path) -> None:
    """Two runs on identical input are byte-identical for both artifacts; JSON
    keys are sorted; findings are page/line ordered; no timestamp leaks."""
    body = ('<img src="a.png" loading="quick" width="10">'
            '<img src="b.png" decoding="fast">'
            '<img src="c.png"><img src="d.png">')
    root = site(tmp_path, body)
    out = tmp_path / "run"
    out.mkdir(exist_ok=True)
    md1, js1 = out / "a.md", out / "a.json"
    md2, js2 = out / "b.md", out / "b.json"
    rc1, _, _ = run_cli(["--root", str(root), "--md-out", str(md1),
                         "--json-out", str(js1)])
    rc2, _, _ = run_cli(["--root", str(root), "--md-out", str(md2),
                         "--json-out", str(js2)])
    assert (rc1, rc2) == (1, 1)
    assert md1.read_bytes() == md2.read_bytes()
    assert js1.read_bytes() == js2.read_bytes()
    text = md1.read_text(encoding="utf-8")
    assert "l3-portfolio/img-loading-attrs/v1" in text
    payload = json.loads(js1.read_text(encoding="utf-8"))
    assert laws(payload["error_list"]) == {"L1": 1, "L2": 1, "L3": 1, "L4": 4}
    assert all(f"| {law} |" in text
               for law in ("L1", "L2", "L3", "L4"))
    assert list(payload) == sorted(payload)
    ordered = [(f["page"], f["line"], f["law"]) for f in payload["error_list"]]
    assert ordered == sorted(ordered)
    joined = (text + js1.read_text(encoding="utf-8")).lower()
    for frag in ("generated", "utc", "elapsed", "duration"):
        assert frag not in joined


# --------------------------------------------------------------- pin 5
def test_sfw_gate_is_fail_closed_and_never_echoes(tmp_path: Path) -> None:
    """Banned vocabulary in alt/src trips rc 3 BEFORE any artifact is written,
    and the offending token never reaches stdout, stderr or a file."""
    root = tmp_path / "site"
    root.mkdir()
    token = "erotic"
    (root / "index.html").write_text(PAGE.format(
        f'<img src="x.png" alt="{token} portrait" width="10" height="10">'),
        encoding="utf-8")
    md, js = tmp_path / "out.md", tmp_path / "out.json"
    rc, out, err = run_cli(["--root", str(root), "--md-out", str(md),
                           "--json-out", str(js), "--json"])
    assert rc == 3
    assert not md.exists() and not js.exists()
    assert token not in out and token not in err
    assert "SFW LAW VIOLATION" in err
    assert token not in md.read_text() if md.exists() else True
    # the same word OUTSIDE img alt/src is not a violation
    (root / "index.html").write_text(PAGE.format(
        f'<p>{token}</p><img src="x.png" alt="chart" width="10" '
        f'height="10">'), encoding="utf-8")
    rc2, out2, _ = run_cli(["--root", str(root), "--json"])
    assert rc2 == 0, out2[:300]


# --------------------------------------------------------------- pin 6
def test_exit_code_taxonomy(tmp_path: Path) -> None:
    """0 clean, 1 errors, 2 usage/IO faults; --strict-advisories promotes an
    advisory-only site to rc 1; malformed HTML never raises; fragments without
    <html> are skipped and counted."""
    clean = site(tmp_path / "c", '<img src="a.png" loading="eager" '
                 'width="10" height="10">')
    rc, out, _ = run_cli(["--root", str(clean), "--json"])
    assert rc == 0 and json.loads(out)["errors"] == 0

    adv_only = site(tmp_path / "a", '<img src="h.png" loading="lazy" '
                    'width="10" height="10">')
    rc, out, _ = run_cli(["--root", str(adv_only), "--json"])
    assert rc == 0 and json.loads(out)["advisories"] >= 1
    rc_strict, _, _ = run_cli(["--root", str(adv_only), "--json",
                               "--strict-advisories"])
    assert rc_strict == 1

    rc, _, err = run_cli(["--root", str(tmp_path / "nope")])
    assert rc == 2 and "root not found" in err

    bad = tmp_path / "file"
    bad.write_text("not a dir", encoding="utf-8")
    assert run_cli(["--root", str(bad)])[0] == 2

    assert run_cli(["--root", str(clean), "--fold-imgs", "-1"])[0] == 2
    for tol in ("0", "1.5", "-0.2"):
        assert run_cli(["--root", str(clean), "--aspect-tol", tol])[0] == 2
    assert run_cli(["--root", str(clean), "--page", "ghost.html"])[0] == 2
    assert run_cli(["--root", str(clean), "--aspect-tol", "0.05",
                    "--page", "index.html", "--json"])[0] == 0

    junk = tmp_path / "junk"
    junk.mkdir()
    (junk / "broken.html").write_text(
        "<html><body><img src='a.png' loading=<div><p></body>",
        encoding="utf-8")
    (junk / "fragment.html").write_text(
        "<div><img src=\"f.png\"></div>", encoding="utf-8")
    rc, out, _ = run_cli(["--root", str(junk), "--json"])
    assert rc in (0, 1)
    assert json.loads(out)["fragments_skipped"] == 1
