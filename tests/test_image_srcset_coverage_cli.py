"""tests for scripts/image_srcset_coverage_cli.py (mm2 wave 117) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W116 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "image_srcset_coverage_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w117_isc", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


isc = _load()


def _run(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = isc.main(argv)
    return rc, json.loads(out.getvalue())


def _site(tmp_path: Path, pages: Dict[str, str]) -> Path:
    root = tmp_path / "site"
    root.mkdir(parents=True)
    for name, html in pages.items():
        (root / name).write_text(html, encoding="utf-8")
    return root


def _laws(rep: Dict[str, Any]) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


# 1. the five <source>/<picture> legality errors, each on its own tag, rc 1.
def test_source_picture_legality_errors(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "a.html": (
            "<html><body>"
            "<video><source src='v.mp4' srcset='v.webp 800w' sizes='100vw'>"
            "</video>"
            "<picture><source src='big.webp' media='(width >= 800px)'>"
            "<img src='small.webp' srcset='small.webp 400w' sizes='400px' "
            "alt='a' width='400' height='300'></picture>"
            "<picture><source srcset='x.webp'></picture>"
            "<audio><source type='audio/mpeg'></audio>"
            "</body></html>"
        ),
    })
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 1, rep["summary"]
    assert rep["summary"]["errors"] == 5
    assert rep["summary"]["advisories"] == 0
    assert _laws(rep) == [
        "picture_source_missing_srcset",   # source under picture, no srcset
        "picture_source_src_not_allowed",  # same source also carries src
        "picture_without_img",             # <picture> with no <img> child
        "source_attr_not_allowed",         # srcset+sizes under <video>
        "source_no_resource",              # <audio><source> with no src
    ]
    assert rep["census"]["sources_under_media"] == 2
    assert rep["census"]["sources_under_picture"] == 2
    assert rep["census"]["pictures"] == 2
    # A legal <picture><source srcset> + sized <img> must raise nothing.
    legal = _site(tmp_path / "b", {
        "c.html": ("<html><body><picture>"
                   "<source srcset='w.webp 1600w' sizes='100vw'>"
                   "<img src='n.webp' srcset='n.webp 400w' sizes='400px' "
                   "alt='a' width='400' height='300'>"
                   "</picture></body></html>"),
    })
    rc2, rep2 = _run(["--root", str(legal), "--json"])
    assert rc2 == 0 and rep2["findings"] == []


# 2. A1 coverage axis: local raster at any width fires, svg/inline/remote do not.
def test_a1_raster_coverage_and_exemptions(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "a.html": (
            "<html><body>"
            "<img src='wide.png' alt='a' width='1952' height='1098'>"
            "<img src='narrow.png' alt='b' width='760' height='440'>"
            "<img src='unwidthed.png' alt='c'>"
            "<img src='chart.svg' alt='d' width='800' height='600'>"
            "<img src='data:image/svg+xml,%3Csvg xmlns='x'/%3E' alt='e' "
            "width='10' height='10'>"
            "<img src='https://cdn.example.com/x.png' alt='f' width='900' "
            "height='600'>"
            "<img src='ok.png' srcset='ok-400.png 400w, ok-800.png 800w' "
            "sizes='(max-width: 600px) 100vw, 50vw' alt='g' width='800' "
            "height='600'>"
            "</body></html>"
        ),
    })
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 0, rep["summary"]              # advisories only
    a1 = [f for f in rep["findings"] if f["code"] == "A1"]
    assert len(a1) == 3                         # 3 local rasters, no srcset
    details = " | ".join(f["detail"] for f in a1)
    assert "W104's 1200px Y3 gate" in details   # the 760px row is new
    assert "also reported by W104 Y3" in details
    assert "unwidthed raster" in details
    c = rep["census"]
    assert (c["imgs"], c["raster_imgs"], c["vector_imgs"]) == (7, 4, 1)
    assert (c["inline_imgs"], c["remote_imgs"], c["no_src_imgs"]) == (1, 1, 0)
    assert c["with_srcset"] == 1 and c["with_sizes"] == 1
    assert c["with_hints"] == 6                 # the unwidthed row reserves none
    assert c["raster_no_srcset"] == 3
    assert c["raster_no_srcset_under_gate"] == 2   # 760px + unwidthed
    assert (c["srcset_pct"], c["sizes_pct"]) == (14.3, 14.3)
    assert c["hints_pct"] == 85.7
    # --strict-advisories promotes advisories to a failure.
    rc_s, _ = _run(["--root", str(root), "--json", "--strict-advisories"])
    assert rc_s == 1


# 3. A2 separates an ABSENT hint from an INVALID one, and honours
#    inline aspect-ratio; it must not double-report a well-sized img.
def test_a2_absent_vs_invalid_hints(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "a.html": (
            "<html><body>"
            "<img src='a.png' alt='a'>"
            "<img src='b.png' alt='b' width='800'>"
            "<img src='c.png' alt='c' width='100%' height='auto'>"
            "<img src='d.png' alt='d' width='0' height='-3'>"
            "<img src='e.png' alt='e' style='aspect-ratio: 16/9'>"
            "<img src='f.png' alt='f' width='800' height='600'>"
            "</body></html>"
        ),
    })
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 0, rep["summary"]
    a2 = [f for f in rep["findings"] if f["code"] == "A2"]
    assert len(a2) == 4                        # a, b, c, d — not e, not f
    text = "\n".join(f["detail"] for f in a2)
    assert "absent width and height" in text
    assert "absent height" in text
    assert "invalid width='100%'" in text and "invalid height='auto'" in text
    assert "invalid width='0'" in text and "invalid height='-3'" in text
    assert rep["census"]["with_hints"] == 1        # only f.png reserves a box


# 4. the W113 blind spot: imgs inside <dialog>/<noscript>/hidden and on a
#    fragment page are still counted and still linted.
def test_suppressed_and_fragment_imgs_are_audited(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "a.html": (
            "<html><body>"
            "<dialog><img src='hero.png' alt='a'></dialog>"
            "<noscript><img src='ns.png' alt='b'></noscript>"
            "<div hidden><img src='hid.png' alt='c' width='100%'></div>"
            "<img src='after.png' alt='d' width='800' height='600'>"
            "</body></html>"
        ),
        "frag.html": "<figure><img src='f.png' alt='e'></figure>",
    })
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 0, rep["summary"]
    c = rep["census"]
    assert c["imgs"] == 5 and c["suppressed_imgs"] == 3
    assert rep["fragment_pages"] == 1
    assert rep["html_files"] == 2
    a2 = [f for f in rep["findings"] if f["code"] == "A2"]
    assert len(a2) == 4                        # 3 suppressed + the fragment img
    assert any(f["page"] == "frag.html" for f in a2)
    assert not any(f["where"].startswith("a.html:") and "after.png" in
                   f["detail"] for f in a2)


# 5. fail-closed SFW (rc 3, nothing written) + determinism + usage fault.
def test_sfw_fail_closed_and_determinism(tmp_path: Path) -> None:
    dirty = _site(tmp_path / "d", {
        "a.html": ("<html><body><img src='x.png' alt='a nude photo' "
                   "width='10' height='10'></body></html>"),
    })
    md_out = tmp_path / "out.md"
    json_out = tmp_path / "out.json"
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = isc.main(["--root", str(dirty), "--md-out", str(md_out),
                       "--json-out", str(json_out)])
    assert rc == 3
    assert out.getvalue() == ""
    assert "SFW LAW VIOLATION" in err.getvalue()
    assert not md_out.exists() and not json_out.exists()

    root = _site(tmp_path / "c", {
        "a.html": ("<html><body><img src='x.png' alt='a' width='900' "
                   "height='600'></body></html>"),
    })
    _, first = _run(["--root", str(root), "--json"])
    _, second = _run(["--root", str(root), "--json"])
    assert json.dumps(first, sort_keys=True) == json.dumps(second,
                                                            sort_keys=True)
    assert first["schema"] == "l3-portfolio/image-srcset-coverage/v1"
    assert first["fluid_gate"] == 1200

    # bad root and a non-dir path are usage faults, never a report.
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        assert isc.main(["--root", str(tmp_path / "nope"), "--json"]) == 2
    assert out.getvalue() == ""
