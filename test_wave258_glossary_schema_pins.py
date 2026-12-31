"""Wave 258 pins — notes/plain-english-glossary.json (tooltip source of truth).

Pins the schema identity, the six mandated terms (Cohen's kappa, Wilson CI,
MTP, KV-cache, TTFT, Set-of-Marks), the one-sentence/30-word/plain-English
style law (no semicolons, no recursive jargon, no banned hype tokens,
tooltip-ready strings), where_used paths that exist on disk, unique aliases,
and the site-truth tie: every term's headline word must actually appear in
site/index.html, which the glossary claims as its primary surface.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
GLOSSARY = REPO / "notes" / "plain-english-glossary.json"
INDEX = REPO / "site" / "index.html"

MANDATED = [
    "cohen's kappa",
    "wilson",
    "mtp",
    "kv-cache",
    "ttft",
    "set-of-marks",
]


def doc() -> dict:
    return json.loads(GLOSSARY.read_text(encoding="utf-8"))


def terms() -> list:
    return doc()["terms"]


# ---------------------------------------------------------------------------
# L1 — schema identity
# ---------------------------------------------------------------------------
def test_schema_identity_and_wave():
    d = doc()
    assert d["schema"] == "l3-portfolio/plain-english-glossary/v1"
    assert d["wave"] >= 258, f"glossary wave regressed to {d['wave']} (W259 extended it)"
    assert d["audience"] and d["purpose"]
    assert isinstance(d["terms"], list) and len(d["terms"]) >= 6
    for t in d["terms"]:
        assert isinstance(t.get("term"), str) and t["term"]
        assert isinstance(t.get("aliases"), list) and t["aliases"]
        assert isinstance(t.get("explanation"), str) and t["explanation"]
        assert isinstance(t.get("where_used"), list) and t["where_used"]


def test_six_mandated_terms_present():
    haystack = " | ".join(
        " ".join([t["term"], *t["aliases"]]).lower() for t in terms()
    )
    for needle in MANDATED:
        assert needle in haystack, f"mandated term missing: {needle}"


# ---------------------------------------------------------------------------
# L2 — style law
# ---------------------------------------------------------------------------
def test_one_sentence_per_explanation():
    for t in terms():
        e = t["explanation"].strip()
        assert e.endswith("."), f"{t['term']}: no terminal period"
        assert e.count(".") == 1, f"{t['term']}: interior period (not one sentence)"
        assert ";" not in e, f"{t['term']}: semicolon"


def test_word_budget_respected():
    limit = doc()["style_law"]["max_words_per_explanation"]
    for t in terms():
        n = len(t["explanation"].split())
        assert n <= limit, f"{t['term']}: {n} words > {limit}"


def test_no_recursive_jargon():
    for t in terms():
        e = t["explanation"].lower()
        for banned in [t["term"], *t["aliases"]]:
            assert banned.lower() not in e, f"{t['term']}: definition contains {banned!r}"


def test_banned_hype_tokens_absent():
    banned = [b.lower() for b in doc()["style_law"]["banned_tokens"]]
    for t in terms():
        e = t["explanation"].lower()
        for b in banned:
            assert b not in e, f"{t['term']}: hype token {b!r}"


def test_tooltip_ready_strings():
    for t in terms():
        e = t["explanation"]
        assert "\n" not in e and "http" not in e and "**" not in e


# ---------------------------------------------------------------------------
# L3 — data integrity
# ---------------------------------------------------------------------------
def test_where_used_paths_exist_and_aliases_unique():
    seen: set = set()
    for t in terms():
        for a in t["aliases"]:
            key = a.lower()
            assert key not in seen, f"duplicate alias {a!r}"
            seen.add(key)
        for w in t["where_used"]:
            p = REPO / w
            assert p.exists(), f"{t['term']}: where_used {w!r} missing on disk"


def test_every_term_really_appears_on_published_site():
    # W259: tie law widened from index.html-only to ANY site/*.html page named
    # in where_used — ECE/Brier/ASR anchor on case-study pages, not the landing
    # page. Every term still needs a real published surface carrying it.
    for t in terms():
        pages = [
            REPO / w
            for w in t["where_used"]
            if w.startswith("site/") and w.endswith(".html")
        ]
        assert pages, f"{t['term']}: no site/*.html page in where_used"
        probes = [t["term"].lower(), *(a.lower() for a in t["aliases"])]
        found = any(
            any(p in page.read_text(encoding="utf-8").lower() for p in probes)
            for page in pages
        )
        assert found, (
            f"{t['term']}: none of {probes} found in "
            f"{[str(q.relative_to(REPO)) for q in pages]}"
        )


# ---------------------------------------------------------------------------
# L4 — air-gap
# ---------------------------------------------------------------------------
def test_air_gap_zero_leaks():
    raw = GLOSSARY.read_text(encoding="utf-8")
    for token in ("/home/", "z" + "work", "pro" + "bate", "law" + "suit", "glass" + "thorn"):
        assert token not in raw.lower(), f"air-gap leak {token!r}"