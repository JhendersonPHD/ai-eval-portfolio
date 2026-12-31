"""W346 pins for scripts/check_social_card_completeness.py (W248).

W248 owned the og:title / og:description / og:image / twitter:card / canonical
presence axis since 2026-12-24 but carried ZERO direct behavioural pins — the
only reference in tests/ was a file-existence roster line in
tests/test_wave79_og_cue_sheet_js_budget_lab.py. These are its first.

Coverage: S0 public scope (incl. the ``/`` -> ``index.html`` rule and
off-host/stale loc handling), C1-C5 presence/emptiness laws, the
twitter_card_invalid and canonical_relative value laws, X1/X2 card identity,
and the W346 X3 carded-page-off-sitemap join.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import check_social_card_completeness as cli  # noqa: E402

BASE = "https://example.test/"

FULL_CARD = (
    '<!doctype html><html><head>\n'
    '<meta property="og:title" content="T">\n'
    '<meta property="og:description" content="D">\n'
    '<meta property="og:image" content="https://example.test/a.png">\n'
    '<meta name="twitter:card" content="summary_large_image">\n'
    '<link rel="canonical" href="https://example.test/p.html">\n'
    '</head><body>x</body></html>\n'
)


def _site(tmp_path: Path, pages: dict[str, str], locs: list[str]) -> tuple[Path, Path]:
    site = tmp_path / "site"
    site.mkdir()
    for name, text in pages.items():
        (site / name).write_text(text, encoding="utf-8")
    sitemap = site / "sitemap.xml"
    sitemap.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{loc}</loc></url>\n" for loc in locs)
        + "</urlset>\n",
        encoding="utf-8",
    )
    return site, sitemap


def _card(title: str = "T", image: str = "https://example.test/a.png") -> str:
    return FULL_CARD.replace('content="T"', f'content="{title}"').replace(
        "https://example.test/a.png", image
    )


# --- S0 public scope ------------------------------------------------------

def test_s0_scope_is_sitemap_driven_not_filesystem(tmp_path: Path) -> None:
    """A file with a complete card is non-public until a <loc> names it."""
    site, sitemap = _site(tmp_path, {"p.html": FULL_CARD}, [])
    payload = cli.audit_site(site, sitemap)

    assert payload["public_pages"] == []
    assert payload["non_public_pages"] == ["p.html"]
    assert payload["findings"] == []
    assert payload["coverage"]["og_title"] == {"present": 0, "missing": 0}


def test_s0_root_loc_maps_to_index_html(tmp_path: Path) -> None:
    site, sitemap = _site(tmp_path, {"index.html": FULL_CARD}, [BASE])
    payload = cli.audit_site(site, sitemap)

    assert payload["public_pages"] == ["index.html"]
    assert payload["unmapped_locs"] == 0
    assert payload["clean"] is True


def test_s0_off_host_and_stale_locs_count_unmapped_not_pages(tmp_path: Path) -> None:
    """W175 owns stale-sitemap staleness; S0 only counts and ignores."""
    site, sitemap = _site(
        tmp_path,
        {"p.html": FULL_CARD},
        [BASE + "p.html", "https://other.test/q.html", BASE + "gone.html"],
    )
    payload = cli.audit_site(site, sitemap)

    assert payload["public_pages"] == ["p.html"]
    assert payload["unmapped_locs"] == 2


# --- C1-C5 presence laws --------------------------------------------------

def _drop_surface(page: str, surface: str) -> str:
    """Remove exactly the one line declaring ``surface`` (not the first tag
    of that element name, which is what a naive regex would remove)."""
    _, key, value, _ = cli._SURFACE_TAG[surface]
    needle = f'{key}="{value}"'
    return "".join(
        line for line in page.splitlines(keepends=True) if needle not in line
    )


@pytest.mark.parametrize(
    "surface,law",
    [("og_title", "C1"), ("og_description", "C2"), ("og_image", "C3"),
     ("twitter_card", "C4"), ("canonical", "C5")],
)
def test_c_law_missing_tag(tmp_path: Path, surface: str, law: str) -> None:
    site, sitemap = _site(
        tmp_path, {"p.html": _drop_surface(FULL_CARD, surface)}, [BASE + "p.html"]
    )
    payload = cli.audit_site(site, sitemap)

    kinds = [f["kind"] for f in payload["findings"]]
    assert kinds == [f"{surface}_missing"]
    assert payload["by_law"][law] == 1
    assert payload["coverage"][surface]["missing"] == 1
    assert payload["clean"] is False


def test_c_law_whitespace_only_is_empty_not_missing(tmp_path: Path) -> None:
    """W293 law: a present-but-blank value is ``_empty`` at the tag line."""
    page = FULL_CARD.replace('content="T"', 'content="   "')
    site, sitemap = _site(tmp_path, {"p.html": page}, [BASE + "p.html"])
    payload = cli.audit_site(site, sitemap)

    hit = [f for f in payload["findings"] if f["kind"] == "og_title_empty"]
    assert len(hit) == 1
    assert hit[0]["law"] == "C1"
    assert hit[0]["line"] > 0  # tag line, unlike _missing which is 0


def test_c_law_attribute_order_agnostic(tmp_path: Path) -> None:
    """The generator may emit content-before-property; both must parse."""
    page = (
        '<!doctype html><html><head>\n'
        '<meta content="T" property="og:title">\n'
        '<meta content="D" property="og:description">\n'
        '<meta content="https://example.test/a.png" property="og:image">\n'
        '<meta content="summary" name="twitter:card">\n'
        '<link href="https://example.test/p.html" rel="canonical">\n'
        '</head><body>x</body></html>\n'
    )
    site, sitemap = _site(tmp_path, {"p.html": page}, [BASE + "p.html"])
    payload = cli.audit_site(site, sitemap)

    assert payload["findings"] == []
    assert all(v["present"] == 1 for v in payload["coverage"].values())


# --- value laws -----------------------------------------------------------

def test_twitter_card_invalid_value(tmp_path: Path) -> None:
    page = FULL_CARD.replace("summary_large_image", "big_image")
    site, sitemap = _site(tmp_path, {"p.html": page}, [BASE + "p.html"])
    payload = cli.audit_site(site, sitemap)

    hit = [f for f in payload["findings"] if f["kind"] == "twitter_card_invalid"]
    assert len(hit) == 1
    assert hit[0]["law"] == "C4"
    assert hit[0]["detail"] == "big_image"
    # The surface IS present, so coverage counts it present despite the value law.
    assert payload["coverage"]["twitter_card"]["present"] == 1


def test_canonical_relative_value(tmp_path: Path) -> None:
    page = FULL_CARD.replace('href="https://example.test/p.html"', 'href="/p.html"')
    site, sitemap = _site(tmp_path, {"p.html": page}, [BASE + "p.html"])
    payload = cli.audit_site(site, sitemap)

    hit = [f for f in payload["findings"] if f["kind"] == "canonical_relative"]
    assert len(hit) == 1
    assert hit[0]["law"] == "C5"


# --- X1/X2 card identity --------------------------------------------------

def test_x1_x2_shared_values_are_advisories_not_findings(tmp_path: Path) -> None:
    """A hub and its detail page legitimately share a hero (W262 split)."""
    site, sitemap = _site(
        tmp_path,
        {"a.html": _card(title="Same"), "b.html": _card(title="Same")},
        [BASE + "a.html", BASE + "b.html"],
    )
    payload = cli.audit_site(site, sitemap)

    assert payload["findings"] == []
    assert payload["clean"] is True
    laws = {(a["law"], a["kind"]) for a in payload["advisories"]}
    assert ("X1", "og_image_shared") in laws
    assert ("X2", "og_title_shared") in laws
    x2 = next(a for a in payload["advisories"] if a["law"] == "X2")
    assert x2["pages"] == ["a.html", "b.html"]
    assert x2["count"] == 2


def test_x2_absent_when_titles_differ(tmp_path: Path) -> None:
    site, sitemap = _site(
        tmp_path,
        {"a.html": _card(title="A"), "b.html": _card(title="B")},
        [BASE + "a.html", BASE + "b.html"],
    )
    payload = cli.audit_site(site, sitemap)

    assert not [a for a in payload["advisories"] if a["law"] == "X2"]


# --- X3 carded page off sitemap (W346) ------------------------------------

def test_x3_flags_carded_page_absent_from_sitemap(tmp_path: Path) -> None:
    """The join no incumbent performs: complete card, no crawler entry."""
    site, sitemap = _site(
        tmp_path,
        {"listed.html": FULL_CARD, "deep-dive.html": _card(title="Deep")},
        [BASE + "listed.html"],
    )
    payload = cli.audit_site(site, sitemap)

    x3 = [a for a in payload["advisories"] if a["law"] == "X3"]
    assert len(x3) == 1
    assert x3[0]["kind"] == "carded_page_off_sitemap"
    assert x3[0]["pages"] == ["deep-dive.html"]
    assert x3[0]["count"] == 1
    # Advisory only: rc must not move.
    assert payload["findings"] == []
    assert payload["clean"] is True


def test_x3_skips_incomplete_and_fragment_pages(tmp_path: Path) -> None:
    """A page must carry ALL five surfaces; a fragment is not a page."""
    partial = FULL_CARD.replace('<meta property="og:image" content="https://example.test/a.png">\n', "")
    fragment = "<style>a{b:c}</style>\n"
    site, sitemap = _site(
        tmp_path,
        {"partial.html": partial, "frag.html": fragment, "ok.html": FULL_CARD},
        [BASE + "ok.html"],
    )
    payload = cli.audit_site(site, sitemap)

    assert not [a for a in payload["advisories"] if a["law"] == "X3"]
    assert sorted(payload["non_public_pages"]) == ["frag.html", "partial.html"]


def test_x3_absent_when_every_carded_page_is_listed(tmp_path: Path) -> None:
    site, sitemap = _site(
        tmp_path, {"a.html": FULL_CARD}, [BASE + "a.html"]
    )
    payload = cli.audit_site(site, sitemap)

    assert not [a for a in payload["advisories"] if a["law"] == "X3"]


# --- contract: determinism, rc, payload shape -----------------------------

def test_payload_is_deterministic_and_json_serialisable(tmp_path: Path) -> None:
    site, sitemap = _site(
        tmp_path,
        {"a.html": FULL_CARD, "b.html": _card(title="B"), "c.html": "<p>frag</p>"},
        [BASE + "a.html", BASE + "b.html"],
    )
    first = json.dumps(cli.audit_site(site, sitemap), sort_keys=True)
    second = json.dumps(cli.audit_site(site, sitemap), sort_keys=True)

    assert first == second
    payload = cli.audit_site(site, sitemap)
    assert set(payload) >= {
        "schema", "site", "sitemap", "sitemap_locs", "unmapped_locs",
        "public_pages", "public_page_count", "non_public_pages", "coverage",
        "findings", "by_law", "by_kind", "advisories", "clean",
    }
    assert payload["schema"] == "l3-portfolio/social-card-completeness/v1"


def test_main_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """0 clean · 1 C1-C5 findings · 2 usage/IO (fail-closed)."""
    site, sitemap = _site(tmp_path, {"p.html": FULL_CARD}, [BASE + "p.html"])
    assert cli.main(["--site", str(site), "--sitemap", str(sitemap), "--json"]) == 0

    broken = _drop_surface(FULL_CARD, "og_title")
    (tmp_path / "b").mkdir(exist_ok=True)
    site2, sitemap2 = _site(tmp_path / "b", {"p.html": broken}, [BASE + "p.html"])
    assert cli.main(["--site", str(site2), "--sitemap", str(sitemap2), "--json"]) == 1

    assert cli.main(["--site", str(tmp_path / "nope"), "--json"]) == 2
    assert "bad --site/--sitemap" in capsys.readouterr().err


def test_render_md_reports_x3_section(tmp_path: Path) -> None:
    site, sitemap = _site(
        tmp_path, {"listed.html": FULL_CARD, "deep-dive.html": _card(title="D")},
        [BASE + "listed.html"],
    )
    md = cli.render_md(cli.audit_site(site, sitemap))

    assert "X3 carded pages absent from the sitemap" in md
    assert "`deep-dive.html`" in md
    assert "Non-public pages (census)" in md
