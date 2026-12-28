#!/usr/bin/env python3
"""W462 — offline tests for ``font_preload_selected_src_cli``.

Exactly five tests, all ``tmp_path``, no network, no clock, nothing written
into the repo. Each one pins a behaviour the incumbent preload gates cannot
express, because they match a preload against the SET of declared ``src``
urls while a browser walks the list as a PRIORITY filtered by ``format()``:
``check_font_preload_parity.py`` (W203) takes the first ``url()`` member and
never reads the hint to decide selection, ``font_preload_coverage_cli.py``
(W266) tests set membership. A preload that points at a member this UA never
downloads is dead weight, and a preload whose URL STRING differs from the
selected ``url()`` is not reused — both read as clean to the incumbents.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import font_preload_selected_src_cli as cli  # noqa: E402

HEAD = ('<!doctype html><html lang="en"><head><title>t</title>'
        '<link rel="stylesheet" href="f.css">')
TAIL = "</head><body><p>x</p></body></html>"


def site(root: Path, css: str, *preloads: str) -> None:
    """Write one page with one stylesheet and the given preload tags."""
    (root / "f.css").write_text(css, encoding="utf-8")
    (root / "index.html").write_text(
        HEAD + "".join(preloads) + TAIL, encoding="utf-8")


def run_main(root: Path, *argv: str):
    """Run the CLI in-process, capture its JSON stdout, return (rc, payload)."""
    box: dict = {}

    class Cap:
        def write(self, text):
            box["raw"] = box.get("raw", "") + text

        def flush(self):
            pass

    real, sys.stdout = sys.stdout, Cap()
    try:
        rc = cli.main(["--root", str(root), "--json", *argv])
    finally:
        sys.stdout = real
    return rc, json.loads(box.get("raw") or "null")


def laws(payload: dict) -> list:
    return sorted(str(r["law"]) for r in payload["findings"])


def adv_laws(payload: dict) -> list:
    return sorted(str(r["law"]) for r in payload["advisories"])


def test_format_filter_selects_first_supported_member(tmp_path: Path) -> None:
    """A preload of a skipped member is dead; the downloaded one is unpreloaded.

    ``format()`` is a filter and the list is a priority (CSS Fonts 3 / MDN): with
    ``embedded-opentype`` outside the UA profile the browser downloads the WOFF2,
    so the EOT preload competes for bandwidth with the request that matters.
    """
    css = ('@font-face { font-family: "A"; '
           'src: url(a.eot) format("embedded-opentype"), '
           'url(a.woff2) format("woff2"); }\n')
    (tmp_path / "a.woff2").write_bytes(b"w2")
    site(tmp_path, css,
         '<link rel="preload" href="a.eot" as="font" crossorigin>')
    rc, payload = run_main(tmp_path)
    assert rc == 1
    assert laws(payload) == ["S1 preload_dead_source",
                             "S2 selected_src_unpreloaded"]
    dead = next(r for r in payload["findings"]
                if r["law"] == "S1 preload_dead_source")
    assert dead["rank"] == 0 and dead["selected"] == "a.woff2"
    assert "not in the UA profile" in " ".join(dead["walk"])
    face = payload["faces"][0]
    assert face["selected_rank"] == 1 and face["family"] == "A"

    # the correct preload is exact + as=font, so the tree is clean
    site(tmp_path, css,
         '<link rel="preload" href="a.woff2" as="font" type="font/woff2" '
         'crossorigin>')
    rc, payload = run_main(tmp_path)
    assert rc == 0 and laws(payload) == [] and payload["census"][
        "font_preloads"] == 1


def test_preload_url_string_must_match_exactly(tmp_path: Path) -> None:
    """Same file, different URL string: the preload is not reused.

    Chrome keys the preload cache on the request URL, so ``b.woff2?v=3`` never
    satisfies ``url(b.woff2)``; web.dev's example preload is byte-identical to
    the ``src`` url for exactly this reason.
    """
    css = '@font-face { font-family: "B"; src: url(b.woff2) format("woff2"); }\n'
    (tmp_path / "b.woff2").write_bytes(b"w2")
    site(tmp_path, css,
         '<link rel="preload" href="b.woff2?v=3" as="font" crossorigin>')
    rc, payload = run_main(tmp_path)
    assert rc == 1
    assert laws(payload) == ["S6 preload_href_not_exact"]
    row = payload["findings"][0]
    assert row["src_ref"] == "b.woff2" and "query string" in row["detail"]
    # S6 is a mismatch, not a dead preload: no S2 (the file IS preloaded-ish)
    assert "S2 selected_src_unpreloaded" not in laws(payload)
    # and the exact spelling silences it
    site(tmp_path, css,
         '<link rel="preload" href="b.woff2" as="font" crossorigin>')
    assert run_main(tmp_path)[0] == 0


def test_local_declaration_wins_and_shadows_the_preload(tmp_path: Path) -> None:
    """``local()`` ahead of ``url()`` is a real src entry: it gets selected.

    A preload of the file is then dead on any machine that has the font
    installed (S1 + A3). A local-selected face with NO preload is correct
    authoring, not a finding: the browser downloads nothing.
    """
    css = ('@font-face { font-family: "L"; src: local("Georgia"), '
           'url(l.woff2) format("woff2"); }\n')
    (tmp_path / "l.woff2").write_bytes(b"w2")
    site(tmp_path, css,
         '<link rel="preload" href="l.woff2" as="font" crossorigin>')
    rc, payload = run_main(tmp_path)
    assert rc == 1
    assert laws(payload) == ["S1 preload_dead_source"]
    assert adv_laws(payload) == ["A3 local_declaration_shadows"]
    assert payload["findings"][0]["selected"] == "Georgia"
    assert payload["census"]["faces_local_selected"] == 1

    site(tmp_path, css)
    rc, payload = run_main(tmp_path)
    assert rc == 0 and laws(payload) == []
    assert adv_laws(payload) == ["A3 local_declaration_shadows"]


def test_ua_profile_moves_the_selection_and_origin_split(tmp_path: Path) -> None:
    """The verdict is per-UA: drop woff2 from the profile and the finding flips.

    With only ``woff`` supported the WOFF2 preload becomes the dead one and the
    selected ``t.woff`` (absent on disk) raises S5 instead of a file-backed S2.
    A non-local selected origin is A6, never a build failure: preloading a
    third-party font is a judgement call.
    """
    css = ('@font-face { font-family: "T"; src: url(t.woff2) format("woff2"), '
           'url(t.woff) format("woff"); }\n'
           '@font-face { font-family: "C"; '
           'src: url(https://cdn.example/c.woff2) format("woff2"); }\n')
    (tmp_path / "t.woff2").write_bytes(b"w2")
    site(tmp_path, css,
         '<link rel="preload" href="t.woff2" as="font" type="font/woff2" '
         'crossorigin>')
    rc, payload = run_main(tmp_path, "--ua-formats", "woff2,woff")
    assert rc == 0 and laws(payload) == []
    assert payload["census"]["faces_total"] == 2
    # the third-party face IS selected here, so its missing preload is A6
    assert adv_laws(payload) == ["A6 external_src_unpreloaded"]

    # drop woff2 and the download flips to t.woff: the WOFF2 preload is now the
    # dead one, the selected file is absent (S5), and the cdn face has NO
    # surviving member at all so nothing is fetched and A6 disappears
    rc, payload = run_main(tmp_path, "--ua-formats", "woff")
    assert rc == 1
    assert laws(payload) == ["S1 preload_dead_source"]
    assert adv_laws(payload) == ["S5 selected_src_unresolved"]
    assert payload["census"]["faces_no_survivor"] == 1
    assert payload["findings"][0]["selected"] == "t.woff"


def test_exit_codes_page_filter_and_input_laws(tmp_path: Path) -> None:
    """0 clean, 1 findings, 1 advisories only under --strict-advisories, 2 input."""
    css = '@font-face { font-family: "U"; src: url(u.woff2) format("woff2"); }\n'
    (tmp_path / "u.woff2").write_bytes(b"w2")
    site(tmp_path, css,
         '<link rel="preload" href="u.woff2" as="font" crossorigin>')
    # the sub page links the SAME stylesheet through ../ (exercising relative
    # resolution) and preloads both the selected file and a ghost: the ghost is
    # A4 because the page has reachable faces, and it is still only an advisory.
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "other.html").write_text(
        '<!doctype html><html lang="en"><head><title>t</title>'
        '<link rel="stylesheet" href="../f.css">'
        '<link rel="preload" href="../u.woff2" as="font" crossorigin>'
        '<link rel="preload" href="ghost.woff2" as="font"></head>'
        "<body><p>x</p></body></html>", encoding="utf-8")
    rc, payload = run_main(tmp_path)
    assert rc == 0, payload["findings"]
    assert payload["schema"] == "l3-portfolio/font-preload-selected-src/v1"
    assert payload["census"]["pages"] == 2
    # the ghost preload is A4 (no face declares it), not a finding
    assert adv_laws(payload) == ["A4 preload_face_unreachable"]
    rc, _ = run_main(tmp_path, "--strict-advisories")
    assert rc == 1

    # --page scopes the audit (and its advisories) to the named pages
    rc, payload = run_main(tmp_path, "--page", "sub/other.html")
    assert rc == 0 and payload["census"]["pages"] == 1
    assert adv_laws(payload) == ["A4 preload_face_unreachable"]

    # input laws exit 2, never a traceback. "svg" is NOT one of them: SVG fonts
    # are a real (legacy) src format, so the profile accepts it.
    for argv in (("--page", "nope.html"), ("--ua-formats", ""),
                 ("--ua-formats", "woff2,imaginary-format")):
        assert run_main(tmp_path, *argv)[0] == 2, argv
    real, sys.stderr = sys.stderr, _Null()
    try:
        assert cli.main(["--root", str(tmp_path / "gone")]) == 2
    finally:
        sys.stderr = real


class _Null:
    def write(self, text):
        pass

    def flush(self):
        pass

