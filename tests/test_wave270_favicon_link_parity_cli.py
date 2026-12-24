"""W270 — tests for scripts/favicon_link_parity_cli.py (l3-portfolio/favicon-link-parity/v1).

Five tests, one per behaviour the tool exists to add over
scripts/check_icon_manifest_parity.py (W106), which owns manifest parsing,
type/sizes syntax and site-level set agreement but reports 0 errors on the live
site because it never asks what an *undeclared* page falls back to:

1. F1 sub-reasons — missing, zero-byte, HTML-under-an-image-name and an empty
   href all fail, real PNG/SVG/ICO bytes pass, and ?query / #fragment suffixes
   still resolve to the file
2. F2 the undeclared-page axis — a bare page fails only when the served root
   has no *usable* favicon.ico; remote/inline declarations count as declared,
   and a zero-byte or HTML root .ico does NOT rescue (200-empty paints nothing)
3. F3 escapes the deploy root — ../ from a root page and ../../ from a subdir
   page are errors even though the bytes exist in a checkout, while the
   absolute /favicon.svg maps onto root and stays legal
4. F4/F5 advisories — a repeated rel+href pair is reported once, an unlinked
   root favicon.ico is F5 and clears once some page links it, both rc-neutral
   until --strict-advisories
5. the CLI end to end — rc matrix 0/1/2/3, out-inside-root refusal, .htm
   parity, --exclude, strict promotion, byte-identical reruns

Pure tmp_path fixtures; no network, no clock, no repo files read.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "favicon_link_parity_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("w270", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


W270 = load()

PNG = bytes.fromhex("89504e470d0a1a0a") + b"\x00" * 24
ICO = b"\x00\x00\x01\x00" + b"\x01\x00\x10\x10" + b"\x00" * 16
SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
       b'<rect width="16" height="16"/></svg>')
HTML_BYTES = b"<!doctype html><html><body>404 Not Found</body></html>"


def write(root: Path, files: dict) -> Path:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_text(body, encoding="utf-8")
    return root


def codes(rep):
    return sorted(f["code"] for f in rep["findings"])


def bare() -> str:
    return ('<!doctype html><html><head><title>t</title></head>'
            "<body><p>hi</p></body></html>")


def declare(href_attr: str, extra: str = "") -> str:
    return ('<!doctype html><html><head><title>t</title>'
            f"{extra}<link rel=\"icon\" href=\"{href_attr}\">"
            "</head><body><p>hi</p></body></html>")


def test_f1_local_reference_must_be_a_usable_image(tmp_path):
    """missing / empty / HTML-under-an-image-name / empty href all fail."""
    write(tmp_path, {
        "favicon.png": PNG,
        "good/glyph.svg": SVG,
        "broken.png": HTML_BYTES,
        "empty.png": b"",
        "a.html": declare("favicon.png?v=3#top"),
        "b.html": declare("missing.png"),
        "c.html": declare("empty.png"),
        "d.html": declare("broken.png"),
        "e.html": declare(""),
        "f.html": declare("good/glyph.svg"),
    })
    rep = W270.audit(tmp_path, [])
    assert codes(rep) == ["F1", "F1", "F1", "F1"]
    by_page = {f["page"]: f["detail"] for f in rep["findings"]}
    assert set(by_page) == {"b.html", "c.html", "d.html", "e.html"}
    assert "missing" in by_page["b.html"]
    assert "-> empty" in by_page["c.html"]
    assert "not_image" in by_page["d.html"]
    assert "empty href" in by_page["e.html"]
    # the survivors prove the gate is bytes, not "file exists": a.html carries
    # a query+fragment and f.html a subdirectory path, both resolve fine
    assert rep["icon_links_local"] == 5
    assert rep["icon_links_empty_href"] == 1
    assert rep["errors"] == 4 and W270._rc(rep, False) == 1


def test_f2_undeclared_pages_need_a_usable_root_fallback(tmp_path):
    """The axis W106 is silent on: bare page + no root .ico = 404 per page."""
    tree = write(tmp_path / "a", {"root.html": bare(), "sub/deep.html": bare()})
    rep = W270.audit(tree, [])
    assert codes(rep) == ["F2", "F2"]
    assert {f["page"] for f in rep["findings"]} == {"root.html", "sub/deep.html"}
    assert "404s" in rep["findings"][0]["detail"]

    # a usable root favicon.ico answers the automatic request: only F5 left
    write(tmp_path / "b", {"root.html": bare(), "favicon.ico": ICO})
    assert codes(W270.audit(tmp_path / "b", [])) == ["F5"]

    # remote / inline declarations count as declared even with no fallback
    write(tmp_path / "c", {
        "bare.html": bare(),
        "remote.html": bare().replace("</head>",
            '<link rel="icon" href="https://cdn.example/i.svg"></head>'),
        "inline.html": bare().replace("</head>",
            '<link rel="apple-touch-icon" href="data:image/svg+xml,%3Csvg/%3E"></head>'),
    })
    rep = W270.audit(tmp_path / "c", [])
    assert [f["page"] for f in rep["findings"] if f["code"] == "F2"] == ["bare.html"]

    # present-but-unusable root .ico must NOT rescue: it serves 200-empty
    write(tmp_path / "d", {"root.html": bare(), "favicon.ico": b""})
    rep = W270.audit(tmp_path / "d", [])
    f2 = [f for f in rep["findings"] if f["code"] == "F2"]
    assert len(f2) == 1 and "renders nothing" in f2[0]["detail"]
    assert rep["root_favicon_ico"].startswith("present but")

    # an HTML page saved as favicon.ico is the same silent failure
    write(tmp_path / "e", {"root.html": bare(), "favicon.ico": HTML_BYTES})
    rep = W270.audit(tmp_path / "e", [])
    assert codes(rep) == ["F2", "F5"]
    assert "not_image" in rep["findings"][0]["detail"]


def test_f3_local_reference_must_stay_inside_the_deploy_root(tmp_path):
    """Bytes that exist in a checkout are still wrong once site/ is deployed."""
    root = write(tmp_path / "site", {
        "a.html": declare("../outside.png"),
        "sub/b.html": declare("../../outside.png"),
        "c.html": declare("/favicon.svg"),          # absolute -> root, legal
        "d.html": declare("sub/glyph.svg"),
        "sub/glyph.svg": SVG,
        "favicon.svg": SVG,
        "outside.png": PNG,
    })
    rep = W270.audit(root, [])
    assert codes(rep) == ["F3", "F3"]
    assert {f["page"] for f in rep["findings"]} == {"a.html", "sub/b.html"}
    assert all("escapes site/" in f["detail"] for f in rep["findings"])
    assert rep["errors"] == 2
    # the two legal spellings resolved, so this is containment, not syntax
    assert rep["icon_links_local"] == 4


def test_f4_f5_advisories_and_strict_promotion(tmp_path):
    """Duplicate pair reported once; unlinked root .ico is F5 until linked."""
    dup = ('<!doctype html><html><head>'
           '<link rel="icon" href="favicon.svg">'
           '<link rel="icon" href="favicon.svg">'
           '<link rel="icon" href="favicon.svg">'
           "</head><body></body></html>")
    tree = write(tmp_path, {"dup.html": dup, "favicon.svg": SVG,
                            "favicon.ico": ICO})
    rep = W270.audit(tree, [])
    assert codes(rep) == ["F4", "F5"]
    f4 = [f for f in rep["findings"] if f["code"] == "F4"]
    assert len(f4) == 1 and "more than once" in f4[0]["detail"]
    f5 = next(f for f in rep["findings"] if f["code"] == "F5")
    assert f5["page"] == "<site>" and "only the automatic request" in f5["detail"]
    assert rep["errors"] == 0 and rep["advisories"] == 2
    assert W270._rc(rep, False) == 0 and W270._rc(rep, True) == 1

    # once some page links the root .ico, F5 clears and only the duplicate stays
    write(tree, {"linked.html": declare("favicon.ico")})
    rep = W270.audit(tree, [])
    assert codes(rep) == ["F4"]


def test_cli_exit_code_matrix_and_determinism(tmp_path):
    """rc 0/1/2/3, out-inside-root refusal, .htm parity, --exclude, stable reruns."""
    write(tmp_path, {
        "site/ok.html": declare("favicon.png"),
        "site/legacy.htm": bare(),
        "site/vendor/bad.html": declare("nope.png"),
        "site/vendor/ignored.html": declare("nope.png"),
        "site/favicon.png": PNG,
        "clean/a.html": declare("favicon.svg"),
        "clean/favicon.svg": SVG,
        "clean/favicon.ico": ICO,
    })
    md, js = tmp_path / "out.md", tmp_path / "out.json"

    def run(*args):
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              capture_output=True, text=True, cwd=tmp_path)

    p = run("--root", "site", "--json")
    assert p.returncode == 1, p.stderr
    rep = json.loads(p.stdout)
    assert rep["schema"] == W270.SCHEMA and rep["rc"] == 1
    assert sorted(f["page"] for f in rep["findings"] if f["code"] == "F1") == \
        ["vendor/bad.html", "vendor/ignored.html"]
    # .htm is scanned like .html, and the bare page has no root .ico to catch it
    assert [f["page"] for f in rep["findings"] if f["code"] == "F2"] == ["legacy.htm"]
    assert rep["pages_scanned"] == 4 and rep["root_favicon_ico"] == "absent"

    p = run("--root", "site", "--exclude", "vendor/*",
            "--md-out", str(md), "--json-out", str(js))
    assert p.returncode == 1, p.stderr
    text = md.read_text()
    assert text.startswith("# Favicon link parity report")
    assert "## Errors" in text and "`F2`" in text
    assert json.loads(js.read_text())["pages_scanned"] == 2
    assert "vendor/" not in js.read_text()
    assert run("--root", "site", "--exclude", "vendor/*", "--json").stdout \
        == js.read_text()                       # byte-identical rerun

    assert run("--root", "nope").returncode == 2
    assert run("--root", str(tmp_path / "site" / "nope")).returncode == 2
    assert run("--root", "site", "--md-out", "site/x.md").returncode == 2
    assert not (tmp_path / "site" / "x.md").exists()

    p = run("--root", "clean")                   # F5 only -> rc 0
    assert p.returncode == 0, p.stdout
    assert "advisory finding(s)" in p.stdout
    p = run("--root", "clean", "--strict-advisories")
    assert p.returncode == 1                     # F5 promoted
    assert "promoted" in p.stdout

    write(tmp_path / "clean", {"porn.html": declare("favicon.svg")})
    p = run("--root", "clean", "--md-out", str(tmp_path / "never.md"))
    assert p.returncode == 3 and "SFW" in p.stderr
    assert not (tmp_path / "never.md").exists()  # fail-closed, nothing written
