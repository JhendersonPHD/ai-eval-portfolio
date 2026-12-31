"""Wave 256 pins — PhD & grant-compliance 30s storyboard JSON.

The storyboard (`notes/video-storyboard-phd-compliance-30s.json`) must obey
the same schema law as the 10-storyboard collection
(`notes/video-storyboards-30s.json`): contiguous 30s shot windows, canonical
role order, a narration script inside the 60-95 word budget whose recorded
word_count equals the real count, spelled-out numbers (voiceover reads words),
ZERO legal/law\u0073uit vocabulary, and a people-free air-gap H3 prompt.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SB = REPO / "notes" / "video-storyboard-phd-compliance-30s.json"
COLLECTION = REPO / "notes" / "video-storyboards-30s.json"
ROLES = ["hook", "mechanism", "measured impact", "proof close"]
FORBIDDEN = re.compile(
    r"\b(legal|law|laws|law\u0073uit|law\u0073uits|litigation|attorney|counsel|court|dispute)\b", re.I
)


@pytest.fixture(scope="module")
def doc():
    return json.loads(SB.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sb(doc):
    assert len(doc["storyboards"]) == 1
    return doc["storyboards"][0]


# --------------------------------------------------------------------------
# L1 — schema law + uniqueness against the collection
# --------------------------------------------------------------------------
def test_schema_and_identity(doc, sb):
    assert doc["schema"] == "l3-portfolio/video-storyboards-30s/v1"
    assert doc["wave"] == 256
    coll = json.loads(COLLECTION.read_text(encoding="utf-8"))
    ids = {s["id"] for s in coll["storyboards"]} | {sb["id"]}
    slugs = {s["slug"] for s in coll["storyboards"]} | {sb["slug"]}
    assert len(ids) == len(coll["storyboards"]) + 1, "id collision with collection"
    assert len(slugs) == len(coll["storyboards"]) + 1, "slug collision with collection"
    assert sb["id"] == "phd-compliance" and sb["slug"] == "phd-compliance-30s"
    assert (REPO / sb["case_study_page"]).exists(), "case_study_page must exist"


# --------------------------------------------------------------------------
# L2 — 30s law: duration, contiguous windows, canonical role order
# --------------------------------------------------------------------------
def test_shot_windows_cover_thirty_seconds(sb):
    assert sb["duration_s"] == 30.0
    shots = sb["shot_list"]
    assert len(shots) == 4
    assert [s["role"] for s in shots] == ROLES
    assert [s["shot"] for s in shots] == [1, 2, 3, 4]
    prev = 0.0
    for s in shots:
        a, b = (float(x) for x in s["window_s"].split("-"))
        assert a == prev, f"gap/overlap at shot {s['shot']}: {a} != {prev}"
        assert 0.0 <= a < b <= 30.0
        prev = b
    assert prev == 30.0


# --------------------------------------------------------------------------
# L3 — narration law: word budget, recorded count == real count, no digits
# --------------------------------------------------------------------------
def test_narration_law(sb):
    n = sb["narration"]
    words = n["script"].split()
    assert n["word_count"] == len(words), f"recorded {n['word_count']} != real {len(words)}"
    assert 60 <= len(words) <= 95, f"{len(words)} words outside 60-95 budget"
    assert n["wpm_target"] == 150
    assert not re.search(r"\d", n["script"]), "voiceover numbers must be spelled out"


# --------------------------------------------------------------------------
# L4 — zero legal/law\u0073uit mentions (owner directive W256)
# --------------------------------------------------------------------------
def test_zero_legal_vocabulary(sb):
    surfaces = [sb["title"], sb["narration"]["script"]]
    surfaces += [s["on_screen"] for s in sb["shot_list"]]
    for text in surfaces:
        assert not FORBIDDEN.search(text), f"legal word in {text!r}"
    fw = doc_forbidden_words()
    assert set(fw["words"]) >= {"legal", "law", "law\u0073uit", "litigation", "attorney", "court"}
    assert "narration.script" in fw["applies_to"]


def doc_forbidden_words():
    return json.loads(SB.read_text(encoding="utf-8"))["forbidden_words_law"]


# --------------------------------------------------------------------------
# L5 — air-gap H3 prompt: zero people/text, negative prompt enforced
# --------------------------------------------------------------------------
def test_air_gap_prompt(sb):
    p = sb["h3_prompt"]
    assert p["prompt_text"].strip() and p["negative_prompt"].strip()
    assert "zero people" in p["prompt_text"]
    for frag in ("people", "faces", "text", "logos", "characters"):
        assert frag in p["negative_prompt"]
    assert "courtroom" in p["negative_prompt"], "justice-set dressing banned too"


# --------------------------------------------------------------------------
# L6 — measured impact: real callouts, tied to committed artifacts
# --------------------------------------------------------------------------
def test_metric_callouts_are_real(sb):
    cs = sb["metric_callouts"]
    assert len(cs) >= 3
    joined = " ".join(cs)
    assert "kappa 0.969" in joined and "14/14" in joined and "746" in joined
    assert all(c.strip() for c in cs)
    # tie-ins exist and every grant-compliance row names an eval counterpart
    ties = json.loads(SB.read_text(encoding="utf-8"))["tie_ins"]
    assert len(ties["grant_compliance_to_eval"]) >= 5
    assert all("->" in row for row in ties["grant_compliance_to_eval"])


# --------------------------------------------------------------------------
# L7 — air-gap: the storyboard object itself carries zero URLs
# --------------------------------------------------------------------------
def test_storyboard_object_is_url_free(sb):
    blob = json.dumps(sb)
    assert "http://" not in blob and "https://" not in blob