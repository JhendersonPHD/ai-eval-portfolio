#!/usr/bin/env python3
"""Offline tests for port_og_effective_decl_cli.py (W465).

All tmp_path fixtures, zero network/clock. Run:
  PYTHONDONTWRITEBYTECODE=1 TMPDIR=~/scratch/wave465-tmp \
    /usr/bin/python3 -m pytest --noconftest -q -p no:cacheprovider \
    scripts/test_port_og_effective_decl_cli.py
"""

import json
import subprocess
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parent))
import port_og_effective_decl_cli as cli  # noqa: E402

BASE = "https://jonathonhendersonphd.com"


def _page(body: str, head: str = "") -> str:
    return ("<!doctype html><html><head><title>Fixture</title>"
            + head + "</head><body>" + body + "</body></html>")


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _run_cli(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(Path(__file__).parent / "port_og_effective_decl_cli.py"),
         "--root", str(root), *extra],
        capture_output=True, text=True)


CLEAN_HEAD = f"""<meta property="og:title" content="A Real Case Study">
<meta property="og:description" content="A real, measured case study.">
<meta property="og:image" content="{BASE}/media/og/card.png">
<meta property="og:url" content="{BASE}/case-studies/real.html">
<link rel="canonical" href="{BASE}/case-studies/real.html">"""


def test_all_laws_fire_precisely(tmp_path: Path) -> None:
    """One page per mechanism; assert the exact finding/advisory sets."""
    # E1: og:image only inside an HTML comment.
    _write(tmp_path, "phantom.html", _page("", f"""
        <meta property="og:title" content="Phantom Page">
        <meta property="og:description" content="Real description.">
        <meta property="og:url" content="{BASE}/phantom.html">
        <link rel="canonical" href="{BASE}/phantom.html">
        <!-- <meta property="og:image" content="{BASE}/media/og/phantom.png"> -->
    """))
    # E2: stale commented og:title above the live one, different value.
    _write(tmp_path, "stale.html", _page("", f"""
        <!-- <meta property="og:title" content="Old Title From Before"> -->
        <meta property="og:title" content="New Title After Refactor">
        <meta property="og:description" content="Real description.">
        <meta property="og:image" content="{BASE}/media/og/stale.png">
        <meta property="og:url" content="{BASE}/stale.html">
        <link rel="canonical" href="{BASE}/stale.html">
    """))
    # E3: live placeholder og:description (fixture name must not itself
    # match the PLACEHOLDER token pattern on the other surfaces).
    _write(tmp_path, "template.html", _page("", f"""
        <meta property="og:title" content="Template Page">
        <meta property="og:description" content="{{{{PAGE_DESCRIPTION}}}}">
        <meta property="og:image" content="{BASE}/media/og/template.png">
        <meta property="og:url" content="{BASE}/template.html">
        <link rel="canonical" href="{BASE}/template.html">
    """))
    # E4: live canonical disagrees with live og:url.
    _write(tmp_path, "mismatch.html", _page("", f"""
        <meta property="og:title" content="Mismatch Page">
        <meta property="og:description" content="Real description.">
        <meta property="og:image" content="{BASE}/media/og/mismatch.png">
        <meta property="og:url" content="{BASE}/mismatch.html">
        <link rel="canonical" href="{BASE}/other-page.html">
    """))
    # A1 identical leftover + A2 body canonical (no head twin) + A3 double-encoded.
    _write(tmp_path, "advisory.html", _page(
        f'<link rel="canonical" href="{BASE}/advisory.html">', f"""
        <meta property="og:title" content="Advisory Page">
        <meta property="og:description" content="Real description.">
        <meta property="og:image" content="{BASE}/media/og/advisory.png?a=1&amp;amp;b=2">
        <meta property="og:url" content="{BASE}/advisory.html">
        <!-- <meta property="og:title" content="Advisory Page"> -->
    """))

    result, err = cli.run(tmp_path, [])
    assert err is None
    by_page = {}
    for f in result["findings"]:
        by_page.setdefault(f["page"], []).append((f["law"], f["kind"]))
    assert by_page["phantom.html"] == [("E1", "surface_phantom_only")]
    assert by_page["stale.html"] == [("E2", "stale_shadow")]
    assert by_page["template.html"] == [("E3", "placeholder_value")]
    assert by_page["mismatch.html"] == [("E4", "canonical_ogurl_effective_mismatch")]
    assert "advisory.html" not in by_page  # advisories only

    adv = {(a["page"], a["law"]) for a in result["advisories"]}
    assert ("advisory.html", "A1") in adv
    assert ("advisory.html", "A2") in adv
    assert ("advisory.html", "A3") in adv
    assert result["census"]["required_phantom_only"] == 1
    assert result["census"]["phantom_declarations"] == 3


def test_clean_page_rc0_and_deterministic(tmp_path: Path) -> None:
    _write(tmp_path, "clean.html", _page("", CLEAN_HEAD))
    r1 = _run_cli(tmp_path)
    r2 = _run_cli(tmp_path)
    assert r1.returncode == 0 and r2.returncode == 0
    assert r1.stdout == r2.stdout  # byte-identical reruns
    payload = json.loads(r1.stdout)
    assert payload["findings"] == [] and payload["advisories"] == []
    assert payload["pages_scanned"] == 1


def test_parser_regions_and_phantom_text(tmp_path: Path) -> None:
    """Live vs phantom must follow real HTML structure, not regex order."""
    # og:title only inside a <script> string; og:description only in
    # <template>; og:image only in <style>; canonical only in <noscript>
    # (parsed as DOM by no-JS browsers -> live, must NOT fire E1).
    text = _page("", f"""
        <script>document.write('<meta property="og:title" content="Script Title">')</script>
        <style>/* <meta property="og:image" content="{BASE}/media/og/style.png"> */</style>
        <template><meta property="og:description" content="Template Desc"></template>
        <noscript><link rel="canonical" href="{BASE}/regions.html"></noscript>
    """)
    findings, advisories, census = cli.audit_text(text, "regions.html")
    laws = {f["law"]: f for f in findings}
    assert set(laws) == {"E1"}
    assert laws["E1"]["kind"] == "surface_phantom_only"
    assert laws["E1"]["value"] in ("Script Title", "Template Desc",
                                   f"{BASE}/media/og/style.png")
    assert census["phantom_declarations"] == 3
    assert census["live_declarations"] == 1  # only the noscript canonical
    assert advisories == []

    # Unterminated comment: phantom to EOF, no crash, still E1.
    broken = ("<!doctype html><html><head><title>x</title>"
              f"<meta property=\"og:title\" content=\"Live\">"
              f"<!-- <meta property=\"og:image\" content=\"{BASE}/x.png\">")
    f2, _, _ = cli.audit_text(broken, "broken.html")
    assert [x["law"] for x in f2] == ["E1"]

    # A live og:url in <body> is still a live declaration (not phantom).
    body_live = _page(f'<meta property="og:url" content="{BASE}/body.html">',
                      f'<meta property="og:title" content="Body Live">')
    f3, a3, _ = cli.audit_text(body_live, "body.html")
    assert f3 == []
    assert [x["law"] for x in a3] == ["A2"]  # outside-head advisory only


def test_norm_url_and_placeholder_tables() -> None:
    # norm_url: host case, trailing slash, index.html -> directory.
    assert cli.norm_url("HTTPS://JonathonHendersonPhD.COM/case-studies/x/")
    assert cli.norm_url("https://jonathonhendersonphd.com/case-studies/x") == \
        "https://jonathonhendersonphd.com/case-studies/x"
    assert cli.norm_url("https://jonathonhendersonphd.com/case-studies/x/index.html") == \
        "https://jonathonhendersonphd.com/case-studies/x"
    assert cli.norm_url("https://jonathonhendersonphd.com/") == \
        "https://jonathonhendersonphd.com/"
    assert cli.norm_url("https://jonathonhendersonphd.com") == \
        "https://jonathonhendersonphd.com/"
    assert cli.norm_url("https://jonathonhendersonphd.com/x?a=1") == \
        "https://jonathonhendersonphd.com/x?a=1"
    # index.html vs directory must NOT be an E4 mismatch.
    assert cli.norm_url("https://jonathonhendersonphd.com/x/index.html") == \
        cli.norm_url("https://jonathonhendersonphd.com/x/")
    # Placeholder table.
    for bad in ("{{PAGE_TITLE}}", "${title}", "%s", "%(title)s",
                "TODO", "TBD", "CHANGEME", "FIXME", "example.com",
                "your-domain", "lorem ipsum", "Untitled", "null", "undefined",
                "og:title", "og:image"):
        assert cli.is_placeholder(bad), bad
    for good in ("A Real Case Study", "36 case studies, measured.",
                 "https://jonathonhendersonphd.com/media/og/card.png",
                 "Jonathon Henderson, Ph.D."):
        assert not cli.is_placeholder(good), good


def test_input_laws_and_strict(tmp_path: Path) -> None:
    # Missing root -> rc 2.
    assert _run_cli(tmp_path / "nope").returncode == 2
    # Zero pages -> rc 2.
    assert _run_cli(tmp_path).returncode == 2
    # --page escape -> rc 2.
    _write(tmp_path, "clean.html", _page("", CLEAN_HEAD))
    assert _run_cli(tmp_path, "--page", "../clean.html").returncode == 2
    # --page audits exactly one page.
    _write(tmp_path, "dirty.html", _page("", f"""
        <meta property="og:title" content="Dirty">
        <meta property="og:description" content="Real description.">
        <meta property="og:image" content="{BASE}/media/og/dirty.png">
        <meta property="og:url" content="{BASE}/dirty.html">
        <link rel="canonical" href="{BASE}/dirty.html">
        <!-- <meta property="og:title" content="Dirty"> -->
    """))
    r = _run_cli(tmp_path, "--page", "clean.html")
    assert r.returncode == 0
    assert json.loads(r.stdout)["pages_scanned"] == 1
    # Advisory-only page: rc 0 normally, rc 1 with --strict.
    r = _run_cli(tmp_path, "--page", "dirty.html")
    assert r.returncode == 0
    r = _run_cli(tmp_path, "--page", "dirty.html", "--strict")
    assert r.returncode == 1
