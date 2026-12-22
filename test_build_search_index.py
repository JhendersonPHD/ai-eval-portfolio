#!/usr/bin/env python3
"""Pin the portfolio search-index JSON builder (tools/build_search_index.py).

Schema ``l3-portfolio/search-index/v1``. Pins cover: the dogfood build over
the six real case-study pages (count, schema law, per-entry laws), total-order
determinism (shuffled input -> byte-identical document), the extraction
priority laws (og:title/<title>/headline; meta description/og:description/
headline; keywords/about/slug-fallback tags; og:url/canonical/ld+json/derived
url), entity unescaping, the lenient malformed-ld+json law, the fail-closed
missing-title/summary law, the rc 0/2 law, the compact-vs-pretty output laws,
the --json payload sha/size law, and the committed dogfood drift law.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))

import build_search_index as bsi  # noqa: E402

CASE_STUDIES = ROOT / "site" / "case-studies"
DOGFOOD = ROOT / "runs" / "search-index" / "search_index.json"
CLI = [sys.executable, str(ROOT / "tools" / "build_search_index.py")]


def _real_paths():
    return sorted(CASE_STUDIES.glob("*.html"))


def _write_page(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(CLI + list(args), capture_output=True, text=True,
                          cwd=str(ROOT), timeout=60)


# --------------------------------------------------------------------------
# L1 — dogfood: the six real pages build a legal document.
# --------------------------------------------------------------------------

def test_dogfood_build_law():
    doc = bsi.build_index(_real_paths(), ROOT)
    assert doc["schema"] == "l3-portfolio/search-index/v1"
    assert doc["count"] == len(doc["entries"]) == 6
    for e in doc["entries"]:
        assert e["title"].strip()
        assert e["summary"].strip()
        assert e["url"].startswith("https://jonathonhendersonphd.com/case-studies/")
        assert e["tags"], e
        assert e["id"] == Path(e["path"]).stem
        assert e["path"].startswith("site/case-studies/")


def test_dogfood_ids_match_page_stems():
    doc = bsi.build_index(_real_paths(), ROOT)
    assert sorted(e["id"] for e in doc["entries"]) == sorted(p.stem for p in _real_paths())


# --------------------------------------------------------------------------
# L2 — determinism laws.
# --------------------------------------------------------------------------

def test_total_order_by_url_then_id():
    doc = bsi.build_index(_real_paths(), ROOT)
    keys = [(e["url"], e["id"]) for e in doc["entries"]]
    assert keys == sorted(keys)


def test_shuffled_input_is_byte_identical():
    paths = _real_paths()
    a = json.dumps(bsi.build_index(paths, ROOT), separators=(",", ":"), ensure_ascii=False)
    b = json.dumps(bsi.build_index(list(reversed(paths)), ROOT),
                   separators=(",", ":"), ensure_ascii=False)
    assert a == b


def test_no_timestamp_in_document():
    doc = bsi.build_index(_real_paths(), ROOT)
    assert set(doc) == {"schema", "count", "entries"}


# --------------------------------------------------------------------------
# L3 — extraction priority laws.
# --------------------------------------------------------------------------

def test_title_priority_og_over_title_tag(tmp_path):
    p = _write_page(tmp_path, "x.html", """
<html><head>
<title>CS 99 — Tag Title: sub — Jonathon Henderson</title>
<meta property="og:title" content="OG Wins">
<meta name="description" content="d">
</head><body></body></html>
""")
    e = bsi.extract_page(p, tmp_path)
    assert e["title"] == "OG Wins"


def test_title_falls_back_to_title_tag(tmp_path):
    p = _write_page(tmp_path, "x.html", """
<html><head><title>CS 99 — Plain Title</title>
<meta name="description" content="d"></head><body></body></html>
""")
    e = bsi.extract_page(p, tmp_path)
    assert e["title"] == "CS 99 — Plain Title"


def test_summary_priority_and_entity_unescaping(tmp_path):
    p = _write_page(tmp_path, "x.html", """
<html><head>
<meta name="description" content="Alpha &amp; beta">
<meta property="og:description" content="OG desc">
<title>T</title></head><body></body></html>
""")
    e = bsi.extract_page(p, tmp_path)
    assert e["summary"] == "Alpha & beta"


def test_url_priority_og_over_canonical_over_derived(tmp_path):
    tmp = tmp_path
    p = _write_page(tmp, "x.html", """
<html><head>
<meta property="og:url" content="https://jonathonhendersonphd.com/case-studies/x.html">
<link rel="canonical" href="https://other.example/canonical">
<meta name="description" content="d"><title>T</title></head><body></body></html>
""")
    e = bsi.extract_page(p, tmp)
    assert e["url"] == "https://jonathonhendersonphd.com/case-studies/x.html"

    p2 = _write_page(tmp, "y.html", """
<html><head><link rel="canonical" href="https://example.org/y.html">
<meta name="description" content="d"><title>T</title></head><body></body></html>
""")
    assert bsi.extract_page(p2, tmp)["url"] == "https://example.org/y.html"

    p3 = _write_page(tmp, "z.html", """
<html><head><meta name="description" content="d"><title>T</title></head><body></body></html>
""")
    # z.html sits in tmp, not under the repo root -> derived from the bare name
    assert bsi.extract_page(p3, tmp)["url"] == f"{bsi.SITE_ORIGIN}/z.html"


def test_tag_law_keywords_about_and_fallback(tmp_path):
    tmp = tmp_path
    p = _write_page(tmp, "k8s-eval.html", """
<html><head><title>T</title><meta name="description" content="d">
<script type="application/ld+json">
{"@type": "TechArticle", "headline": "H", "description": "D",
 "keywords": "Vulkan, ROCm, vulkan, "}
</script></head><body></body></html>
""")
    e = bsi.extract_page(p, tmp)
    assert e["tags"] == ["rocm", "vulkan"]  # lowercased, deduped, sorted

    p2 = _write_page(tmp, "about-tags.html", """
<html><head><title>T</title><meta name="description" content="d">
<script type="application/ld+json">
{"headline": "H", "description": "D", "about": ["Zero-Flicker", "viseme"]}
</script></head><body></body></html>
""")
    assert bsi.extract_page(p2, tmp)["tags"] == ["viseme", "zero-flicker"]

    p3 = _write_page(tmp, "no-tags.html", """
<html><head><title>T</title><meta name="description" content="d"></head><body></body></html>
""")
    assert bsi.extract_page(p3, tmp)["tags"] == ["case-study", "no", "tags"]


def test_malformed_ld_json_is_lenient(tmp_path):
    tmp = tmp_path
    p = _write_page(tmp, "broken.html", """
<html><head><title>T</title><meta name="description" content="d">
<script type="application/ld+json">{"headline": "H", "oops": }</script>
</head><body></body></html>
""")
    e = bsi.extract_page(p, tmp)  # must not raise
    assert e["tags"] == ["broken", "case-study"]  # sorted law


def test_fail_closed_missing_title_or_summary(tmp_path):
    tmp = tmp_path
    with pytest.raises(ValueError):
        bsi.extract_page(_write_page(tmp, "nt.html",
                                     "<html><head><meta name='description' content='d'></head></html>"), tmp)
    with pytest.raises(ValueError):
        bsi.extract_page(_write_page(tmp, "ns.html",
                                     "<html><head><title>T</title></head></html>"), tmp)


# --------------------------------------------------------------------------
# L4 — CLI laws: rc 0/2, compact --out, --json payload, drift.
# --------------------------------------------------------------------------

def test_cli_rc0_stdout_is_pretty_json():
    r = _run_cli()
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout)
    assert doc["schema"] == bsi.SCHEMA and doc["count"] == 6


def test_cli_rc2_missing_file_and_empty_dir(tmp_path):
    r = _run_cli("--files", str(tmp_path / "gone.html"))
    assert r.returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert _run_cli("--case-studies", str(empty)).returncode == 2


def test_cli_out_compact_and_json_payload(tmp_path):
    out = tmp_path / "idx.json"
    r = _run_cli("--out", str(out), "--json")
    assert r.returncode == 0, r.stderr
    raw = out.read_bytes()
    text = raw.decode("utf-8")
    assert text.endswith("\n")
    assert "\n" not in text[:-1]  # ONE compact line
    doc = json.loads(text)
    payload = json.loads(r.stdout)
    assert payload["count"] == doc["count"] == 6
    assert payload["sha256"] == hashlib.sha256(raw).hexdigest()
    assert payload["size_bytes"] == len(raw)


def test_committed_dogfood_has_not_drifted():
    assert DOGFOOD.is_file(), "runs/search-index/search_index.json missing — rebuild it"
    fresh = bsi.build_index(_real_paths(), ROOT)
    committed = json.loads(DOGFOOD.read_text(encoding="utf-8"))
    assert committed == fresh


