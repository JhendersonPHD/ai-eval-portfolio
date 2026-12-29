#!/usr/bin/env python3
"""W371 mm2 — offline tests for scripts/port_reading_time_cli.py.

Pure tmp_path fixtures, no network, no clock, no RNG. Six tests:
  1. every law joins on one hand-built manifest (fired == LAW_ORDER),
     findings sort law-major, and W1 short-circuits the other laws for a
     stub so an empty case study reports ONE problem, not six
  2. clean manifest -> rc 0; an advisory-only manifest stays rc 0 until
     --strict-advisories flips it to rc 1; two identical invocations are
     byte-identical JSON
  3. input-law matrix: no docs, duplicate name, non-string markdown,
     missing file, non-JSON manifest, six bad knobs
  4. boundary rc 3: protected tree (the path must NEVER reach stderr),
     RFC1918 segment assembled at runtime, banned word redacted, and a
     sub-word near-miss that must NOT fire
  5. unit probes of the counting model: frontmatter split, fenced code
     stripped + censused (a different marker cannot close a fence), link
     text counted / image alt not, table separator skipped, heading words
     censused but never counted as prose
  6. the badge audit is rate-sensitive (a badge exact at 238 wpm becomes
     M1 at a slower rate — the tool checks the MATH, not the presence),
     the H1 title wrapper is never convicted by the balance laws, and each
     knob moves exactly its own verdicts
"""

import json
import math
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "port_reading_time_cli.py"

sys.path.insert(0, str(CLI.parent))
import port_reading_time_cli as pr  # noqa: E402

SCHEMA = "l3-portfolio/port-reading-time/v1"


def words(n: int, seed: str = "alpha bravo charlie delta echo") -> str:
    """Exactly n whitespace-separated word tokens."""
    toks = (seed + " ") * (n // 5 + 2)
    return " ".join(toks.split()[:n])


def doc_with_badge(body_md: str) -> str:
    """Insert the badge this tool would itself certify for this text, so the
    only findings left are the structural ones under test."""
    d = pr.parse_doc(body_md, dict(pr.DEFAULTS))
    return body_md.replace(
        "\n\n", f"\n\n<!-- reading-time: {d['minutes']} min | "
                f"words: {d['prose_words']} -->\n\n", 1)


# ---------------------------------------------------------------- fixtures

LOPSIDED = ("# Lopsided\n\n## Intro\n\n" + words(53) + "\n\n## Deep dive\n\n"
            + words(300) + "\n\n## Aside\n\n" + words(5) + "\n")
WALL = (words(130) + "\n\n# Wall\n\n## Context\n\n" + words(70) + "\n\n"
        "## Results\n\n" + words(70) + "\n")
CODELOG = ("# Code log\n\n## Snippet\n\n" + words(4) + "\n```python\n"
           "for i in range(9):\n    print(i)\n# lines\na = 1\nb = 2\nc = 3\n"
           "d = 4\ne = 5\nf = 6\ng = 7\nh = 8\n```\n")
SPIKY = ("# Spiky\n\n## Big\n\n" + words(170) + "\n\n## Small\n\n" + words(40)
         + "\n\n## Big again\n\n" + words(170) + "\n")
BALANCED = ("# Comment case\n\n## Context\n\n" + words(70) + "\n\n"
            "## Results\n\n" + words(70) + "\n")
FRONTED = ("# Front matter case\n\n## Context\n\n" + words(78) + "\n\n"
           "## Method\n\n" + words(76) + "\n\n## Results\n\n" + words(78) + "\n")

ALL_LAWS = {
    "schema": SCHEMA,
    "docs": [
        # headings + an HTML comment only: zero countable prose
        {"name": "stub", "markdown": "# Stub\n\n## Context\n\n## Results\n\n"
                                     "<!-- empty body -->\n"},
        {"name": "nobadge", "markdown": "# No badge\n\n## Context\n\n"
                                        + words(60) + "\n\n## Results\n\n"
                                        + words(60) + "\n"},
        {"name": "stale", "markdown": "# Stale\n\n"
                                     "<!-- reading-time: 9 min | words: 4000 -->\n\n"
                                     "## Context\n\n" + words(60) + "\n\n"
                                     "## Results\n\n" + words(60) + "\n"},
        {"name": "lopsided", "markdown": doc_with_badge(LOPSIDED)},
        {"name": "wall", "markdown": doc_with_badge(WALL)},
        {"name": "codelog", "markdown": doc_with_badge(CODELOG)},
    ],
}

ADVISORY_ONLY = {"schema": SCHEMA, "docs": [
    # 170/40 = 4.25 > 4.0 spikes both directions; 40 >= min-section-words and
    # 170/380 = 0.447 <= max-section-share keep B1/B2 out, so only A3 fires
    {"name": "spiky", "markdown": doc_with_badge(SPIKY)},
]}


def clean_manifest() -> dict:
    """Badge numbers MEASURED from each document's own text, so no constant
    in the fixture is hand-guessed."""
    d = pr.parse_doc(FRONTED, dict(pr.DEFAULTS))
    fm = ("---\ntitle: Front matter case\nword_count: %d\n"
          "reading_time_minutes: %d\n---\n\n" % (d["prose_words"], d["minutes"]))
    return {"schema": SCHEMA, "docs": [
        {"name": "fm-badge", "markdown": fm + FRONTED},
        {"name": "comment-badge", "markdown": doc_with_badge(BALANCED)},
    ]}


# ---------------------------------------------------------------- helpers

def run(tmp: Path, manifest: dict, *extra: str) -> subprocess.CompletedProcess:
    f = tmp / "manifest.json"
    f.write_text(json.dumps(manifest), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(CLI), "--file", str(f), *extra],
        capture_output=True, text=True)


def report_of(tmp: Path, manifest: dict, *extra: str) -> dict:
    j = tmp / "out.json"
    proc = run(tmp, manifest, "--json-out", str(j), *extra)
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(j.read_text(encoding="utf-8"))


def docs(*pairs) -> dict:
    return {"schema": SCHEMA, "docs": [{"name": n, "markdown": m} for n, m in pairs]}


# ------------------------------------------------------------------ 1

def test_every_law_joins_on_one_manifest(tmp_path):
    rep = report_of(tmp_path, ALL_LAWS)
    fired = [f["law"] for f in rep["findings"]]
    assert set(fired) == set(pr.LAW_ORDER), fired
    # law-major: each law's first finding appears in LAW_ORDER order
    first = [l for i, l in enumerate(fired) if l not in fired[:i]]
    assert first == [l for l in pr.LAW_ORDER if l in fired], first
    assert all(f["severity"] == ("error" if f["law"] in pr.ERROR_LAWS else "advisory")
               for f in rep["findings"])
    assert all(f["detail"] == pr.LAW_TEXT[f["law"]] for f in rep["findings"])
    by = rep["by_law"]
    assert by["W1"] == 1 and by["M2"] == 1 and by["M1"] == 1 and by["A1"] == 1
    assert by["B1"] == 2 and by["B2"] == 2            # lopsided + codelog each
    assert by["A2"] == 1 and by["A3"] == 2, by        # 300<->5 both directions
    assert rep["exit"] == 1
    # W1 short-circuits: one empty doc is one problem, not six
    assert [f["law"] for f in rep["findings"] if f["doc"] == "stub"] == ["W1"]
    assert rep["per_doc"]["stub"]["prose_words"] == 0
    assert rep["per_doc"]["stub"]["heading_words"] == 3
    # stale is convicted on BOTH declared axes against recomputed truth
    stale = next(f for f in rep["findings"] if f["doc"] == "stale")
    assert "comment_words=4000 vs 120" in stale["message"], stale
    assert "comment_minutes=9 vs 1" in stale["message"], stale
    # badge_docs counts only comment/frontmatter declarations, not stub/nobadge
    assert rep["census"]["badge_docs"] == 4, rep["census"]
    assert rep["census"]["prose_words_total"] == sum(
        p["prose_words"] for p in rep["per_doc"].values())
    assert rep["knobs"]["wpm"] == 238 and rep["schema"] == SCHEMA


# ------------------------------------------------------------------ 2

def test_clean_manifest_and_strict_flip(tmp_path):
    rep = report_of(tmp_path, clean_manifest())
    assert rep["counts"] == {"docs": 2, "errors": 0, "advisories": 0}, rep["findings"]
    assert rep["exit"] == 0 and set(rep["by_law"].values()) == {0}
    for name in ("fm-badge", "comment-badge"):
        p = rep["per_doc"][name]
        assert p["declared"], name
        assert all(s["share"] <= 0.55 for s in p["sections"])
    cmpd = rep["per_doc"]["comment-badge"]["declared"]
    assert cmpd["comment_words"] == rep["per_doc"]["comment-badge"]["prose_words"]
    assert cmpd["comment_minutes"] == rep["per_doc"]["comment-badge"]["minutes"]
    # the frontmatter form certifies through fm_* keys, no comment needed
    fmp = rep["per_doc"]["fm-badge"]["declared"]
    assert "fm_words" in fmp and "fm_minutes" in fmp
    assert "comment_words" not in fmp
    assert fmp["fm_words"] == rep["per_doc"]["fm-badge"]["prose_words"]

    proc = run(tmp_path, ADVISORY_ONLY)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "2 advisories" in proc.stdout, proc.stdout
    proc = run(tmp_path, ADVISORY_ONLY, "--strict-advisories")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "strict" not in proc.stdout                 # rc carries the policy

    a, b = tmp_path / "a.json", tmp_path / "b.json"
    run(tmp_path, ALL_LAWS, "--json-out", str(a))
    run(tmp_path, ALL_LAWS, "--json-out", str(b))
    assert a.read_bytes() == b.read_bytes()
    md = tmp_path / "r.md"
    run(tmp_path, ALL_LAWS, "--md-out", str(md))
    text = md.read_text(encoding="utf-8")
    assert "## findings" in text and "| law | count |" in text
    assert "| W1 zero_prose_words | 1 |" in text


# ------------------------------------------------------------------ 3

def test_input_law_matrix(tmp_path):
    bad = [
        ({"schema": SCHEMA, "docs": []}, 'non-empty "docs" list'),
        ({"schema": SCHEMA}, 'non-empty "docs" list'),
        ({"schema": SCHEMA, "docs": ["nope"]}, "string name"),
        ({"schema": SCHEMA, "docs": [{"markdown": "hi"}]}, "string name"),
        ({"schema": SCHEMA, "docs": [{"name": "d", "markdown": "a"},
                                     {"name": "d", "markdown": "b"}]}, "duplicate"),
        ({"schema": SCHEMA, "docs": [{"name": "d", "markdown": 7}]}, "markdown string"),
    ]
    for man, needle in bad:
        proc = run(tmp_path, man)
        assert proc.returncode == 2, (needle, proc.stderr)
        assert "input law" in proc.stderr and needle in proc.stderr, proc.stderr

    f = tmp_path / "notjson.json"
    f.write_text("{oops", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 2 and "not JSON" in proc.stderr

    proc = subprocess.run([sys.executable, str(CLI), "--file",
                           str(tmp_path / "absent.json")],
                          capture_output=True, text=True)
    assert proc.returncode == 2 and "not found" in proc.stderr

    for knob, val in (("--wpm", "0"), ("--skim-multiplier", "0"),
                      ("--min-section-words", "-1"), ("--max-section-share", "1.5"),
                      ("--max-preamble-words", "-1"), ("--spike-ratio", "1")):
        proc = run(tmp_path, clean_manifest(), f"{knob}={val}")
        assert proc.returncode == 2, (knob, val, proc.stderr)
        assert f"input law: {knob}" in proc.stderr, proc.stderr


# ------------------------------------------------------------------ 4

def test_boundary_refusals(tmp_path):
    prot = tmp_path / "ZWork"
    prot.mkdir()
    f = prot / "manifest.json"
    f.write_text(json.dumps(clean_manifest()), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 3, proc.stderr
    assert "boundary law" in proc.stderr and "protected tree" in proc.stderr
    for leak in ("ZWork", str(prot)):
        assert leak not in proc.stderr, (leak, proc.stderr)

    quad = ".".join(str(v) for v in (192, 168, 1, 20))      # runtime-assembled
    lan = tmp_path / quad
    lan.mkdir()
    f2 = lan / "manifest.json"
    f2.write_text(json.dumps(clean_manifest()), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(f2)],
                          capture_output=True, text=True)
    assert proc.returncode == 3 and "RFC1918" in proc.stderr
    assert quad not in proc.stderr, proc.stderr

    proc = run(tmp_path, docs(("d", "# T\n\nprose with an " + "er" + "otic aside\n")))
    assert proc.returncode == 3, proc.stderr
    assert "[redacted]" in proc.stderr and "er" + "otic" not in proc.stderr
    assert "doc 'd' content" in proc.stderr

    # a longer word sharing the prefix is NOT the banned token: the
    # (?![a-z]) boundary must hold or every real page trips rc 3
    near = docs(("d", "# T\n\n" + words(60) + "\n\n## R\n\n" + words(60)
                 + "\n\nerotica non est verbum\n"))
    proc = run(tmp_path, near)
    assert proc.returncode != 3, proc.stderr

    # LAN guard unit probe: full dotted quads only. The earlier token-shape
    # pattern convicted ISO dates (2022-10-05 reads as "-10-"), refusing
    # every real case study; ranges per RFC 1918 (10/8, 172.16/12, 192.168/16).
    hit = pr.LAN.search
    assert not hit("published on 2022-10-05") and not hit("v3 10.20 release")
    assert not hit("172.32.1.1") and not hit("id 9192.168.1.20x")
    assert hit("host 192.168.1.20 ssh") and hit("http://10.0.0.1:8080")
    assert hit("node 172.16.5.7") and hit("172.31.255.1")


# ------------------------------------------------------------------ 5

def test_unit_probes():
    fm, body = pr.split_frontmatter("---\na: 1\n---\nbody text\n")
    assert fm.strip() == "a: 1" and body.strip() == "body text"
    assert pr.split_frontmatter("# no frontmatter\n") == ("", "# no frontmatter\n")
    assert pr.split_frontmatter("---\nunclosed\n") == ("", "---\nunclosed\n")

    prose, n = pr.strip_code("# H\n\n```py\nx = 1\n```\n\ntail\n")
    assert n == 3 and "x = 1" not in prose and "tail" in prose
    # a fence opened with ``` cannot be closed by ~~~
    prose, n = pr.strip_code("```\n~~~\nhidden\n```\n")
    assert "hidden" not in prose and n == 4
    # an unclosed fence swallows the rest of the doc (fail-closed counting)
    prose, n = pr.strip_code("before\n```\nafter\n")
    assert "after" not in prose and n == 2

    txt, imgs = pr.strip_inline("see [link text](http://x/y) and "
                                "![alt words here](z.png) plus <span>chip</span>")
    assert imgs == 1 and "link text" in txt and "alt words" not in txt
    assert "chip" in txt and "http://" not in txt
    assert pr.count_words(txt) == 6          # see, link, text, and, plus, chip
    txt, _ = pr.strip_inline("a <!-- hidden word count --> b")
    assert "hidden" not in txt and pr.count_words(txt) == 2

    assert pr.count_words("|---|:--:|") == 0
    assert pr.count_words("| alpha | bravo |") == 2
    assert pr.count_words("...") == 0 and pr.count_words("café résumé") == 2

    d = pr.parse_doc("# Only headings\n\n## A\n\n## B\n\n", dict(pr.DEFAULTS))
    assert d["prose_words"] == 0 and d["heading_words"] == 4
    assert [s["level"] for s in d["sections"]] == [1, 2, 2]

    d = pr.parse_doc("lead\n\n# T\n\n## H2\n\n" + words(50) + "\n\n### H3\n\n"
                     + words(20) + "\n", dict(pr.DEFAULTS))
    assert d["preamble_words"] == 1
    h2 = next(s for s in d["sections"] if s["title"] == "H2")
    assert h2["words"] == 70, h2                 # H3 body folds into the H2
    assert [s["level"] for s in d["sections"]] == [1, 2]
    assert d["prose_words"] == 71
    assert d["minutes"] == math.ceil(71 / 238) and d["minutes"] == 1
    assert d["skim_minutes"] == math.ceil(71 / (238 * 1.5))

    # separator rows and image alts never inflate the estimate
    d2 = pr.parse_doc("# T\n\n" + words(300) + "\n\n| a | b |\n|---|---|\n"
                      "| one | two |\n\n![x y z](i.png)\n", dict(pr.DEFAULTS))
    assert d2["prose_words"] == 304, d2          # 300 + 2 header + 2 data cells
    assert d2["images"] == 1

    assert pr.BADGE.search("<!-- reading-time: 4 min | words: 900 -->").groups() \
        == ("4", "900")
    assert pr.BADGE.search("<!-- reading-time: 4mins | words: 900 -->") is None
    assert pr.FM_WORDS.search("word_count: 12\n").group(1) == "12"
    assert pr.FM_MIN.search("reading_time_minutes: 3\n").group(1) == "3"


# ------------------------------------------------------------------ 6

def test_badge_audit_is_rate_sensitive_and_knobs_move_own_verdicts(tmp_path):
    man = clean_manifest()
    base = report_of(tmp_path, man)
    assert base["exit"] == 0 and base["by_law"]["M1"] == 0

    # same docs, slower assumed reader: the declared numbers are now WRONG.
    # This is how a stale badge survives a rate recalibration, and it proves
    # M1 audits the arithmetic rather than mere presence.
    slow = report_of(tmp_path, man, "--wpm", "120")
    assert slow["exit"] == 1 and slow["by_law"]["M1"] == 2, slow["by_law"]
    assert all(f["law"] == "M1" and "minutes" in f["message"]
               for f in slow["findings"]), slow["findings"]
    # A faster reader is NOT symmetric: 145 words still rounds to 1 minute at
    # 400 wpm and prose_words is rate-free, so nothing the page declared has
    # become false. M1 fires on a real disagreement, never on knob motion.
    fast = report_of(tmp_path, man, "--wpm", "400")
    assert fast["by_law"]["M1"] == 0 and fast["exit"] == 0, fast["by_law"]
    assert fast["per_doc"]["comment-badge"]["prose_words"] == \
        base["per_doc"]["comment-badge"]["prose_words"]

    # H1 title wrappers are censused but never convicted by the balance laws
    h1_titles = {s["title"] for p in base["per_doc"].values()
                 for s in p["sections"] if s["level"] == 1}
    assert h1_titles == {"Front matter case", "Comment case"}
    b1_msgs = [f["message"] for f in base["findings"] if f["law"] == "B1"]
    assert not any(t in m for t in h1_titles for m in b1_msgs)

    # loosen every balance knob: B/A-balance verdicts vanish, W1/M2/M1/A2 stay
    loose = report_of(tmp_path, ALL_LAWS, "--max-section-share=1.0",
                      "--spike-ratio=100", "--min-section-words=0",
                      "--max-preamble-words=500")
    assert loose["by_law"] == {"W1": 1, "M2": 1, "M1": 1, "B1": 0, "B2": 0,
                               "A1": 0, "A2": 1, "A3": 0}, loose["by_law"]
    assert loose["exit"] == 1, "A2 (code_heavy) is knob-free and still an advisory"
    # the word total is knob-free: loosening thresholds must not change math
    assert loose["census"]["prose_words_total"] == \
        report_of(tmp_path, ALL_LAWS)["census"]["prose_words_total"]

    base_all = report_of(tmp_path, ALL_LAWS)
    tight = report_of(tmp_path, ALL_LAWS, "--min-section-words=80")
    assert tight["by_law"]["B1"] > base_all["by_law"]["B1"], tight["by_law"]
    assert tight["by_law"]["B2"] == base_all["by_law"]["B2"]

    nostale = report_of(tmp_path, ALL_LAWS, "--max-section-share=0.3")
    assert nostale["by_law"]["B2"] > base_all["by_law"]["B2"]
