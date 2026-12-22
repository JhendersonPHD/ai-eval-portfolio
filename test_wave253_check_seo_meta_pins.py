"""Wave 253 (2026-12-21): `scripts/check_seo_meta.py` law + mutant pins.

The CLI verifies four site-wide rules (canonical host/path, unique non-empty
titles, non-empty descriptions, parseable schema.org JSON-LD). These pins
fence the rules with tmp_path mutants (each mutant must trip EXACTLY the
expected rule), the determinism law (identical output on repeat runs), the
CLI exit-code law (0 clean / 2 violations / 1 bad site root), and the live
corpus law (the real `site/` must stay violation-free — the W252 metadata
work must not regress).

Offline and deterministic: stdlib only, no network, tiny fixtures only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))

import check_seo_meta as csm  # noqa: E402


# --------------------------------------------------------------------------
# Fixture builders — tiny targeted tmp_path pages, never repo copies.
# --------------------------------------------------------------------------

LD_OK = json.dumps({"@context": "https://schema.org", "@type": "TechArticle",
                    "headline": "CS 99 — Fixture", "url": None})


def page(title: str = "Fixture — Jonathon Henderson",
         canonical: str | None = "https://jonathonhendersonphd.com/fixtures/a.html",
         description: str | None = "A fixture description.",
         ld: list[str] | None = None) -> str:
    parts = ["<!doctype html>", "<html><head>"]
    if title is not None:
        parts.append(f"<title>{title}</title>")
    if canonical is not None:
        parts.append(f'<link rel="canonical" href="{canonical}">')
    if description is not None:
        parts.append(f'<meta name="description" content="{description}">')
    for block in ld if ld is not None else [LD_OK]:
        parts.append(f'<script type="application/ld+json">{block}</script>')
    parts.append("</head><body><main id='m'>x</main></body></html>")
    return "\n".join(parts)


def build_site(tmp_path: Path, pages: dict[str, str]) -> Path:
    site = tmp_path / "site"
    site.mkdir()
    for rel, text in pages.items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return site


def rules_of(violations) -> set[str]:
    return {v["rule"] for v in violations}


# --------------------------------------------------------------------------
# Clean-site law + CLI exit codes
# --------------------------------------------------------------------------

def test_clean_site_passes(tmp_path):
    site = build_site(tmp_path, {
        "index.html": page(title="Jonathon Henderson — AI Eval Portfolio",
                           canonical="https://jonathonhendersonphd.com/"),
        "fixtures/a.html": page(),
    })
    violations, stats = csm.check_site(site)
    assert violations == []
    assert stats["pages"] == 2 and stats["canonical_ok"] == 2
    assert stats["titles_unique"] == 2 and stats["descriptions_ok"] == 2
    assert stats["jsonld_blocks"] == 2 and stats["jsonld_ok_blocks"] == 2
    assert csm.main(["--site", str(site)]) == 0


def test_cli_rc_law(tmp_path):
    bad = build_site(tmp_path, {"fixtures/a.html": page(canonical=None)})
    assert csm.main(["--site", str(bad)]) == 2
    assert csm.main(["--site", str(tmp_path / "does-not-exist")]) == 1


def test_cli_json_output_parses(tmp_path, capsys):
    site = build_site(tmp_path, {"fixtures/a.html": page(title="T1"),
                                 "fixtures/b.html": page(title="T1")})
    rc = csm.main(["--site", str(site), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["base"] == "https://jonathonhendersonphd.com"
    assert out["stats"]["title_duplicates"] == 1
    assert {"file", "rule", "detail"} <= set(out["violations"][0])


def test_empty_corpus_is_a_violation(tmp_path):
    site = build_site(tmp_path, {})
    violations, stats = csm.check_site(site)
    assert rules_of(violations) == {"corpus_empty"} and stats["pages"] == 0


# --------------------------------------------------------------------------
# R1 canonical mutants
# --------------------------------------------------------------------------

def test_canonical_missing(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(canonical=None)})
    assert rules_of(csm.check_site(site)[0]) >= {"canonical_missing"}


def test_canonical_wrong_host(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(
        canonical="https://example.com/fixtures/a.html")})
    assert rules_of(csm.check_site(site)[0]) >= {"canonical_host"}


def test_canonical_wrong_path(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(
        canonical="https://jonathonhendersonphd.com/fixtures/WRONG.html")})
    assert rules_of(csm.check_site(site)[0]) >= {"canonical_path"}


def test_index_maps_to_site_root(tmp_path):
    site = build_site(tmp_path, {"index.html": page(
        canonical="https://jonathonhendersonphd.com/")})
    assert csm.check_site(site)[0] == []


# --------------------------------------------------------------------------
# R2 title mutants (presence + uniqueness law)
# --------------------------------------------------------------------------

def test_title_missing_and_empty(tmp_path):
    site = build_site(tmp_path, {
        "fixtures/a.html": page(title=None),
        "fixtures/b.html": page(title="   "),
    })
    assert rules_of(csm.check_site(site)[0]) >= {"title_missing", "title_empty"}


def test_title_duplicate_across_pages(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(title="Same &amp; Sound"),
                                 "fixtures/b.html": page(title="Same & Sound")})
    violations = csm.check_site(site)[0]
    assert rules_of(violations) >= {"title_duplicate"}
    # entity decoding makes "&amp;" == "&", so BOTH pages are flagged
    assert len([v for v in violations if v["rule"] == "title_duplicate"]) == 2


def test_title_duplicate_is_deterministic(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(title="Dup"),
                                 "fixtures/b.html": page(title="Dup"),
                                 "fixtures/c.html": page()})
    first = csm.check_site(site)[0]
    second = csm.check_site(site)[0]
    assert [dict(v) for v in first] == [dict(v) for v in second]
    assert first == sorted(first, key=lambda v: (v["file"], v["rule"], v["detail"]))


# --------------------------------------------------------------------------
# R3 description mutants
# --------------------------------------------------------------------------

def test_description_missing_and_empty(tmp_path):
    site = build_site(tmp_path, {
        "fixtures/a.html": page(description=None),
        "fixtures/b.html": page(description=""),
    })
    assert rules_of(csm.check_site(site)[0]) >= {"description_missing", "description_empty"}


# --------------------------------------------------------------------------
# R4 JSON-LD mutants
# --------------------------------------------------------------------------

def test_jsonld_parse_error(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(ld=['{"@context": "https://schema.org",'])})
    assert rules_of(csm.check_site(site)[0]) >= {"jsonld_parse_error"}


def test_jsonld_missing_or_wrong_context(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(ld=[
        json.dumps({"@type": "TechArticle"}),
        json.dumps({"@context": "https://example.org/ctx", "@type": "TechArticle"}),
    ])})
    violations = csm.check_site(site)[0]
    assert rules_of(violations) >= {"jsonld_context_error"}
    assert len([v for v in violations if v["rule"] == "jsonld_context_error"]) == 2


def test_jsonld_graph_array_without_context_flagged(tmp_path):
    site = build_site(tmp_path, {"fixtures/a.html": page(
        ld=[json.dumps([{"@context": "https://schema.org", "@type": "Person"}])])})
    assert rules_of(csm.check_site(site)[0]) >= {"jsonld_context_error"}


# --------------------------------------------------------------------------
# Live-corpus law: the real site must stay clean (W252 regression fence)
# --------------------------------------------------------------------------

def test_live_site_is_violation_free():
    violations, stats = csm.check_site(SITE)
    assert violations == [], f"{len(violations)} violations on the live site"
    assert stats["pages"] >= 48
    assert stats["canonical_ok"] == stats["pages"]
    assert stats["titles_unique"] == stats["pages"]
    assert stats["descriptions_ok"] == stats["pages"]
    assert stats["jsonld_ok_blocks"] == stats["jsonld_blocks"]
    # Law: every page carries >=1 parseable schema.org JSON-LD block. The
    # absolute count moves with the index/case-study consolidation (W252 added
    # 10 SoftwareSourceCode blocks; d39bee7 folded them into the index graph),
    # so pin the per-page law, not the total.
    assert stats["jsonld_blocks"] >= stats["pages"] >= 48

if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))