"""Wave 259 pins — scripts/build_glossary_tooltips.py + notes/tooltip-definitions.json.

L1 real artifact: schema identity + mandated five (order preserved), committed
bytes == fresh build (``--check`` rc 0), emitted explanations obey the style
law. L2 builder behavior on ``tmp_path`` mini glossaries: fail-closed missing
term, fail-closed style violations, where_used on-disk gate, alias resolution
to the canonical term, determinism + requested order, ``--check`` rc law
(0 fresh / 1 stale / 1 missing), ``--stdout`` non-write, ``--terms`` parsing
(subset order, duplicate/blank dedupe, unknown term). L3 air-gap zero leaks
on the emitted document and the glossary.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "scripts"))

import build_glossary_tooltips as bgt  # noqa: E402

OUTPUT = REPO / "notes" / "tooltip-definitions.json"
GLOSSARY = REPO / "notes" / "plain-english-glossary.json"
MANDATED_FIVE = ["ECE", "Brier", "ASR", "TTFT", "MTP"]

GOOD_EXPLANATION = (
    "A single number for how far stated confidence sits from real correctness."
)


def write_mini_glossary(tmp_path: Path, terms: list[dict], **overrides) -> Path:
    """Tiny fixture glossary under ``tmp_path`` (repo root = tmp_path)."""
    notes = tmp_path / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    (tmp_path / "site").mkdir(exist_ok=True)
    (tmp_path / "site" / "index.html").write_text("<html>mini</html>", encoding="utf-8")
    doc = {
        "schema": "l3-portfolio/plain-english-glossary/v1",
        "wave": 259,
        "style_law": {
            "banned_tokens": ["robust"],
            "max_words_per_explanation": 30,
        },
        "terms": terms,
    }
    doc.update(overrides)
    p = notes / "plain-english-glossary.json"
    p.write_text(json.dumps(doc, indent=1, sort_keys=True), encoding="utf-8")
    return p


def mini_entry(
    term: str = "ECE",
    aliases: tuple[str, ...] = ("expected calibration error",),
    explanation: str = GOOD_EXPLANATION,
    where_used: tuple[str, ...] = ("site/index.html",),
) -> dict:
    return {
        "term": term,
        "aliases": list(aliases),
        "explanation": explanation,
        "where_used": list(where_used),
    }


def load(glossary_path: Path) -> dict:
    return json.loads(glossary_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# L1 — real artifact
# ---------------------------------------------------------------------------
def test_output_schema_identity_and_mandated_five():
    out = json.loads(OUTPUT.read_text(encoding="utf-8"))
    gl = load(GLOSSARY)
    assert out["schema"] == "l3-portfolio/tooltip-definitions/v1"
    assert out["wave"] == 259
    assert out["builder"] == "scripts/build_glossary_tooltips.py"
    assert out["term_count"] == 5 == len(out["terms"])
    assert [t["term"] for t in out["terms"]] == MANDATED_FIVE
    assert out["source"] == {
        "schema": gl["schema"],
        "wave": gl["wave"],
        "path": "notes/plain-english-glossary.json",
    }


def test_committed_output_is_fresh():
    assert bgt.main(["--check"]) == 0


def test_emitted_explanations_obey_style_law():
    out = json.loads(OUTPUT.read_text(encoding="utf-8"))
    law = out["style_law"]
    limit = int(law["max_words_per_explanation"])
    for t in out["terms"]:
        e = t["explanation"].strip()
        assert e.endswith(".") and e.count(".") == 1 and ";" not in e, t["term"]
        assert len(e.split()) <= limit, t["term"]
        low = e.lower()
        for banned in [t["term"], *t["aliases"]]:
            assert banned.lower() not in low, f"{t['term']}: recursive {banned!r}"
        for tok in law["banned_tokens"]:
            assert str(tok).lower() not in low, f"{t['term']}: hype {tok!r}"
        assert "\n" not in t["explanation"], t["term"]
        assert "http" not in t["explanation"], t["term"]
        assert "**" not in t["explanation"], t["term"]


# ---------------------------------------------------------------------------
# L2 — builder behavior (tmp_path fixtures)
# ---------------------------------------------------------------------------
def test_missing_required_term_fails_closed(tmp_path):
    gl = write_mini_glossary(
        tmp_path,
        [
            mini_entry("ECE"),
            mini_entry("Brier", aliases=("brier score",)),
            mini_entry("ASR", aliases=("attack success rate",)),
            mini_entry("TTFT", aliases=("time to first token",)),
        ],
    )
    assert bgt.main(["--glossary", str(gl), "--terms", "ECE,Brier,ASR,TTFT,MTP", "--stdout"]) == 2


def test_style_violations_fail_closed(tmp_path):
    bad = {
        "semicolon": "A score; two clauses.",
        "interior_period": "One sentence. Two periods.",
        "no_terminal_period": "A score without a period",
        "too_long": " ".join(["word"] * 31) + ".",
        "recursive": "The ECE measures calibration drift.",
        "banned_token": "A robust single number here.",
        "newline": "Two lines\nhere.",
        "url": "See https://example.org for more.",
        "markdown": "A **bold** number.",
    }
    for name, expl in bad.items():
        gl = write_mini_glossary(tmp_path, [mini_entry("ECE", explanation=expl)])
        doc, v = bgt.build_document(load(gl), ["ECE"], tmp_path)
        assert doc is None and v, f"{name}: expected fail-closed violations"
    gl = write_mini_glossary(tmp_path, [mini_entry("ECE")])
    doc, v = bgt.build_document(load(gl), ["ECE"], tmp_path)
    assert doc is not None and not v, "green control must build"


def test_where_used_disk_gate(tmp_path):
    gl = write_mini_glossary(tmp_path, [mini_entry("ECE", where_used=())])
    doc, v = bgt.build_document(load(gl), ["ECE"], tmp_path)
    assert doc is None and any("where_used" in x for x in v)

    gl = write_mini_glossary(tmp_path, [mini_entry("ECE", where_used=("site/ghost.html",))])
    doc, v = bgt.build_document(load(gl), ["ECE"], tmp_path)
    assert doc is None and any("ghost.html" in x for x in v)

    (tmp_path / "runs" / "some-eval").mkdir(parents=True)
    gl = write_mini_glossary(tmp_path, [mini_entry("ECE", where_used=("runs/some-eval/",))])
    doc, v = bgt.build_document(load(gl), ["ECE"], tmp_path)
    assert doc is not None and not v


def test_alias_resolution_emits_canonical_term(tmp_path):
    entry = {
        "term": "Expected Calibration Error",
        "aliases": ["ECE", "calibration gap"],
        "explanation": GOOD_EXPLANATION,
        "where_used": ["site/index.html"],
    }
    gl = write_mini_glossary(tmp_path, [entry])
    doc, v = bgt.build_document(load(gl), ["ece"], tmp_path)
    assert not v, v
    assert [t["term"] for t in doc["terms"]] == ["Expected Calibration Error"]


def test_determinism_and_requested_order(tmp_path):
    gl = write_mini_glossary(
        tmp_path,
        [
            mini_entry("ECE"),
            mini_entry("Brier", aliases=("brier score",)),
            mini_entry("TTFT", aliases=("time to first token",)),
        ],
    )
    g = load(gl)
    d1, v1 = bgt.build_document(g, ["ECE", "Brier", "TTFT"], tmp_path)
    d2, v2 = bgt.build_document(g, ["ECE", "Brier", "TTFT"], tmp_path)
    assert not v1 and not v2
    assert bgt.serialize(d1) == bgt.serialize(d2), "non-deterministic bytes"
    assert [t["term"] for t in d1["terms"]] == ["ECE", "Brier", "TTFT"]
    d3, v3 = bgt.build_document(g, ["TTFT", "ECE", "Brier"], tmp_path)
    assert not v3
    assert [t["term"] for t in d3["terms"]] == ["TTFT", "ECE", "Brier"]


def test_check_rc_law(tmp_path):
    gl = write_mini_glossary(tmp_path, [mini_entry("ECE")])
    out = tmp_path / "notes" / "tooltip-definitions.json"
    assert bgt.main(["--glossary", str(gl), "--terms", "ECE"]) == 0
    assert out.exists()
    assert bgt.main(["--glossary", str(gl), "--terms", "ECE", "--check"]) == 0
    out.write_text(out.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert bgt.main(["--glossary", str(gl), "--terms", "ECE", "--check"]) == 1, "stale must drift"
    out.unlink()
    assert bgt.main(["--glossary", str(gl), "--terms", "ECE", "--check"]) == 1, "missing must drift"


def test_stdout_mode_never_writes(tmp_path):
    gl = write_mini_glossary(tmp_path, [mini_entry("ECE")])
    out = tmp_path / "notes" / "tooltip-definitions.json"
    out.write_text("MARKER", encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = bgt.main(["--glossary", str(gl), "--terms", "ECE", "--stdout"])
    assert rc == 0
    assert json.loads(buf.getvalue())["schema"] == bgt.SCHEMA_OUT
    assert out.read_text(encoding="utf-8") == "MARKER", "--stdout wrote the file"


def test_terms_flag_parsing_law(tmp_path):
    gl = write_mini_glossary(
        tmp_path,
        [mini_entry("ECE"), mini_entry("Brier", aliases=("brier score",))],
    )
    g = load(gl)
    doc, v = bgt.build_document(g, ["Brier", "ECE", "Brier", ""], tmp_path)
    assert not v, v
    assert [t["term"] for t in doc["terms"]] == ["Brier", "ECE"]
    assert doc["term_count"] == 2
    doc, v = bgt.build_document(g, ["ECE", "ghost term"], tmp_path)
    assert doc is None and any("ghost term" in x for x in v)
    assert bgt.main(["--glossary", str(gl), "--terms", " , "]) == 2


# ---------------------------------------------------------------------------
# L3 — air-gap
# ---------------------------------------------------------------------------
def test_air_gap_zero_leaks():
    for p in (OUTPUT, GLOSSARY):
        raw = p.read_text(encoding="utf-8").lower()
        for token in ("/home/", "z" + "work", "pro" + "bate", "law" + "suit", "glass" + "thorn"):
            assert token not in raw, f"{p.name}: air-gap leak {token!r}"