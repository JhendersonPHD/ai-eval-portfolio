"""Wave 266 — gen_case_digest.py pins (L1-L8).

Plain-English executive summary card generator: schema identity + rc law,
live content law, entity/whitespace normalization law, pb-cmp svg comparison
law, markdown render law, determinism law, fixture violation law (missing
card / missing title / sentence cap), --files subset + bullet char cap law.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "gen_case_digest.py"
SITE = REPO / "site" / "case-studies"


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, cwd=str(cwd or REPO),
    )


def live_doc() -> dict:
    r = run()
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# L1 — rc law + schema identity
def test_l1_rc_law_and_schema():
    doc = live_doc()
    assert doc["schema"] == "l3-portfolio/case-study-digests/v1"
    assert doc["case_count"] == len(doc["digests"]) == 6
    assert doc["violation_count"] == sum(len(d["violations"]) for d in doc["digests"]) == 0
    r = run("--site", str(REPO / "site" / "no-such-dir"))
    assert r.returncode == 2
    r2 = run("--files", "nope.html")
    assert r2.returncode == 2


# L2 — live content: every page digested with all three bullet lists
def test_l2_live_content_law():
    doc = live_doc()
    stems = sorted(p.stem for p in SITE.glob("*.html"))
    assert [d["slug"] for d in doc["digests"]] == stems
    for d in doc["digests"]:
        assert d["title"], d["slug"]
        for key in ("problem", "method", "result"):
            card = d[key]
            assert card is not None and card["bullets"], (d["slug"], key)
            assert card["text"], (d["slug"], key)
        assert any(ch.isdigit() for ch in "".join(d["result"]["bullets"])), d["slug"]


# L3 — normalization: no entity/tag remnants, no double spaces, tight parens
def test_l3_normalization_law():
    doc = live_doc()
    for d in doc["digests"]:
        fields = [d["title"]]
        for key in ("problem", "method", "result"):
            fields.extend(d[key]["bullets"])
            fields.append(d[key]["text"])
        for f in fields:
            assert not re.search(r"&[a-zA-Z#0-9]+;", f), (d["slug"], f)
            # opening tags can never reach data chunks (HTMLParser splits them);
            # escaped <video>/<50ms/-> are legitimate content, closers are the
            # only plausible remnant vector after html.unescape.
            assert not re.search(r"</[a-zA-Z]", f), (d["slug"], f)
            assert "  " not in f, (d["slug"], f)
            assert "( " not in f and " )" not in f, (d["slug"], f)


# L4 — comparison law: pb-cmp svg pairs Before/After on every live page
def test_l4_comparison_law():
    doc = live_doc()
    for d in doc["digests"]:
        c = d["comparison"]
        assert c is not None, d["slug"]
        assert c.get("before") and c.get("after"), (d["slug"], c)
        assert c.get("aria_label"), d["slug"]
    ukv = next(d for d in doc["digests"] if d["slug"] == "unified-kv-vulkan-inference-recovery")
    assert "3,072" in ukv["comparison"]["before"]
    assert "196,608" in ukv["comparison"]["after"]


# L5 — markdown render law
def test_l5_markdown_law():
    r = run("--format", "markdown")
    assert r.returncode == 0, r.stderr
    md = r.stdout
    assert md.startswith("# Case-Study Digest — 6 studies")
    assert md.count("\n## ") == 6
    for heading in ("**Problem**", "**What I Built**", "**Measured Impact**"):
        assert md.count(heading) == 6, heading
    assert "- " in md
    assert "**Before:**" in md and "**After:**" in md
    assert "aria_label" not in md


# L6 — determinism: byte-identical json across runs, slugs sorted
def test_l6_determinism_law():
    a, b = run(), run()
    assert a.stdout == b.stdout
    doc = json.loads(a.stdout)
    slugs = [d["slug"] for d in doc["digests"]]
    assert slugs == sorted(slugs)
    assert json.loads(a.stdout) == live_doc()


# L7 — fixture violation law: missing card, missing title, sentence cap
def test_l7_fixture_violation_law(tmp_path: Path):
    site = tmp_path / "case-studies"
    site.mkdir()
    (site / "broken.html").write_text(
        "<h1>Broken</h1><div class=\"pb-strip\">"
        "<div class=\"pb-card pb-problem\"><span class=\"pb-k\">Problem</span>"
        "<p>Alpha one. Beta two. Gamma three. Delta four. Epsilon five. Zeta six.</p></div>"
        "<div class=\"pb-card pb-built\"><span class=\"pb-k\">What I Built</span>"
        "<p>It built the thing.</p></div></div>",
        encoding="utf-8",
    )
    (site / "noth1.html").write_text(
        "<div class=\"pb-strip\">"
        "<div class=\"pb-card pb-problem\"><span class=\"pb-k\">Problem</span><p>P.</p></div>"
        "<div class=\"pb-card pb-built\"><span class=\"pb-k\">W</span><p>B.</p></div>"
        "<div class=\"pb-card pb-impact\"><span class=\"pb-k\">I</span><p>R.</p></div></div>",
        encoding="utf-8",
    )
    r = run("--site", str(site))
    assert r.returncode == 1, r.stderr
    doc = json.loads(r.stdout)
    by_slug = {d["slug"]: d for d in doc["digests"]}
    assert by_slug["broken"]["violations"] == ["missing_card:pb-impact"]
    br = by_slug["broken"]["problem"]
    assert len(br["bullets"]) == 4 and br["truncated"] is True
    assert by_slug["noth1"]["violations"] == ["missing_title"]


# L8 — --files subset + bullet char cap law
def test_l8_subset_and_cap_law():
    r = run("--files", "unified-kv-vulkan-inference-recovery.html")
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout)
    assert doc["case_count"] == 1
    assert doc["digests"][0]["slug"] == "unified-kv-vulkan-inference-recovery"
    full = live_doc()
    for d in full["digests"]:
        for key in ("problem", "method", "result"):
            for b in d[key]["bullets"]:
                assert len(b) <= 400, (d["slug"], key, len(b))
